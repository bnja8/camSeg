# database.py
from ..db.database.conexion import Conexion
import cx_Oracle
from datetime import datetime

# Se importa la función para extraer codificaciones faciales.
# Se asume que esta función existe y toma bytes de imagen y devuelve bytes de codificación.
# Si la ruta es incorrecta, ajústala según la estructura de tu proyecto.
from ..controllers.face_utils import extract_face_encoding

conn_cfg = Conexion()

def registrar_persona(nombre, apellido, rol):
    """
    Inserta una persona y devuelve su ID como int.
    Maneja distintos formatos que pueda devolver cx_Oracle.
    """
    sql = """
    INSERT INTO PERSONA (NOMBRE, APELLIDO, ROL)
    VALUES (:1, :2, :3)
    RETURNING ID INTO :4
    """
    with conn_cfg.get_connection() as conn:
        cur = conn.cursor()
        id_var = cur.var(cx_Oracle.NUMBER)
        cur.execute(sql, [nombre, apellido, rol, id_var])
        conn.commit()
        val = id_var.getvalue()
        # Normalizar posibles retornos: puede ser NUMBER, list, tuple
        if isinstance(val, (list, tuple)):
            val = val[0] if len(val) > 0 else None
        if val is None:
            raise ValueError("No se obtuvo ID al insertar persona.")
        return int(val)

def registrar_rostro(persona_id, codificacion_bytes, foto_bytes):
    sql = "INSERT INTO ROSTRO (PERSONA_ID, CODIFICACION, FOTO) VALUES (:1, :2, :3)"
    with conn_cfg.get_connection() as conn:
        cur = conn.cursor()
        # Para BLOBs a veces es mejor usar setinputsizes
        try:
            cur.setinputsizes(None, cx_Oracle.BLOB, cx_Oracle.BLOB)
        except Exception:
            pass
        cur.execute(sql, (persona_id, codificacion_bytes, foto_bytes))
        conn.commit()

def obtener_todos_los_rostros():
    sql = """
    SELECT P.ID, P.NOMBRE, P.APELLIDO, P.ROL, R.CODIFICACION, R.FOTO
    FROM PERSONA P
    JOIN ROSTRO R ON P.ID = R.PERSONA_ID
    """
    with conn_cfg.get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql)
        # Leer los LOBs a bytes mientras la conexión está abierta
        # para evitar errores de "LOB was already closed".
        processed_rows = []
        for row in cur.fetchall():
            pid, nombre, apellido, rol, codificacion_lob, foto_lob = row
            codificacion_bytes = None
            if codificacion_lob:
                codificacion_bytes = codificacion_lob.read()
            foto_bytes = foto_lob.read() if foto_lob else None
            processed_rows.append((pid, nombre, apellido, rol, codificacion_bytes, foto_bytes))
        return processed_rows

def obtener_embedding_por_persona_id(persona_id):
    """Obtiene la codificación del primer rostro asociado a una persona."""
    sql = """
    SELECT CODIFICACION FROM ROSTRO
    WHERE PERSONA_ID = :1 AND ROWNUM = 1
    """
    with conn_cfg.get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql, (persona_id,))
        row = cur.fetchone()
        if row and row[0]:
            # row[0] es un LOB
            return row[0].read()
    return None

def obtener_total_personas():
    """Cuenta el número total de personas registradas en la tabla PERSONA."""
    sql = "SELECT COUNT(ID) FROM PERSONA"
    with conn_cfg.get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql)
        total = cur.fetchone()[0]
        return total if total is not None else 0

def obtener_todos_los_desconocidos():
    """
    Obtiene todos los registros de la tabla DESCONOCIDOS.
    Lee los LOBs a bytes para evitar errores de conexión cerrada.
    """
    sql = "SELECT ID, FOTO, CODIFICACION, FECHA_HORA FROM DESCONOCIDOS"
    with conn_cfg.get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql)
        processed_rows = []
        for row in cur.fetchall():
            desc_id, foto_lob, codificacion_lob, fecha_hora = row
            foto_bytes = foto_lob.read() if foto_lob else None
            codificacion_bytes = codificacion_lob.read() if codificacion_lob else None
            processed_rows.append((desc_id, foto_bytes, codificacion_bytes, fecha_hora))
        return processed_rows

def registrar_historial(persona_id, camara="cam0", fecha_hora=None):
    """Registra una entrada en el historial. Si fecha_hora es None, usa la fecha actual."""
    if fecha_hora:
        # Usar la fecha_hora proporcionada (viene de un registro de 'desconocido')
        sql = "INSERT INTO HISTORIAL (PERSONA_ID, FECHA_HORA, CAMARA) VALUES (:1, :2, :3)"
        params = (persona_id, fecha_hora, camara)
    else:
        # Dejar que la BD use el valor por defecto (CURRENT_TIMESTAMP) para FECHA_HORA
        sql = "INSERT INTO HISTORIAL (PERSONA_ID, CAMARA) VALUES (:1, :2)"
        params = (persona_id, camara)

    with conn_cfg.get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql, params)
        conn.commit()

def obtener_historial_reciente(limite=100):
    """Obtiene las entradas más recientes del historial de avistamientos, uniendo con la tabla de personas."""
    sql = """
    SELECT * FROM (
        SELECT h.ID, p.NOMBRE, p.APELLIDO, p.ROL, h.FECHA_HORA, h.CAMARA
        FROM HISTORIAL h
        JOIN PERSONA p ON h.PERSONA_ID = p.ID
        ORDER BY h.FECHA_HORA DESC
    )
    WHERE ROWNUM <= :1
    """
    with conn_cfg.get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql, (limite,))
        columnas = [d[0].upper() for d in cur.description]
        # Devolver una lista de diccionarios para facilitar la conversión a JSON
        return [dict(zip(columnas, row)) for row in cur.fetchall()]

def obtener_historial_paginado(page=1, per_page=10):
    """Obtiene el historial de forma paginada."""
    offset = (page - 1) * per_page
    sql = """
    SELECT h.ID, p.NOMBRE, p.APELLIDO, p.ROL, h.FECHA_HORA, h.CAMARA
    FROM HISTORIAL h
    JOIN PERSONA p ON h.PERSONA_ID = p.ID
    ORDER BY h.FECHA_HORA DESC
    OFFSET :offset ROWS FETCH NEXT :per_page ROWS ONLY
    """
    with conn_cfg.get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql, offset=offset, per_page=per_page)
        columnas = [d[0].upper() for d in cur.description]
        # Devolver una lista de diccionarios para facilitar la conversión a JSON
        return [dict(zip(columnas, row)) for row in cur.fetchall()]

def registrar_desconocido(foto_bytes, codificacion_bytes):
    sql = "INSERT INTO DESCONOCIDOS (FOTO, CODIFICACION, FECHA_HORA) VALUES (:1, :2, SYSTIMESTAMP)"
    with conn_cfg.get_connection() as conn:
        cur = conn.cursor()
        try:
            cur.setinputsizes(cx_Oracle.BLOB, cx_Oracle.BLOB)
        except Exception:
            pass
        cur.execute(sql, (foto_bytes, codificacion_bytes))
        conn.commit()

def registrar_incidente(tipo_incidente, descripcion, persona_id=None, camara="cam0", evidencia_foto_bytes=None, evidencia_video_path=None):
    """Registra un nuevo incidente en la base de datos y notifica."""
    # NOTA: Se asume que la tabla INCIDENTES tiene una columna EVIDENCIA_VIDEO VARCHAR2(512)
    sql = """
    INSERT INTO INCIDENTES (TIPO_INCIDENTE, DESCRIPCION, PERSONA_ID, CAMARA, EVIDENCIA_FOTO, EVIDENCIA_VIDEO, ESTADO)
    VALUES (:1, :2, :3, :4, :5, :6, 'NUEVO')
    """
    with conn_cfg.get_connection() as conn:
        cur = conn.cursor()
        try:
            # El sexto parámetro (video_path) es VARCHAR2, no necesita un tipo especial
            cur.setinputsizes(None, None, None, None, cx_Oracle.BLOB, None)
        except Exception:
            pass # Ignorar si falla, cx_Oracle a menudo lo maneja bien
        cur.execute(sql, (tipo_incidente, descripcion, persona_id, camara, evidencia_foto_bytes, evidencia_video_path))
        conn.commit()

    # Después de confirmar en la BD, intentar notificar.
    # Se importa aquí para evitar dependencias circulares a nivel de módulo.
    try:
        from ..services import notification_service # Importación local relativa
        notification_service.notificar_incidente(
            tipo_incidente=tipo_incidente,
            descripcion=descripcion,
            persona_id=persona_id
        )
    except Exception as e:
        print(f"⚠️ Error al invocar el servicio de notificación: {e}")

def obtener_incidentes_recientes(limite=20, solo_con_video=False):
    """Obtiene los incidentes más recientes de la base de datos."""
    base_sql = """
    SELECT ID, TIPO_INCIDENTE, DESCRIPCION, PERSONA_ID, FECHA_HORA, CAMARA, ESTADO, EVIDENCIA_VIDEO
    FROM (
        SELECT ID, TIPO_INCIDENTE, DESCRIPCION, PERSONA_ID, FECHA_HORA, CAMARA, ESTADO, EVIDENCIA_VIDEO FROM INCIDENTES ORDER BY FECHA_HORA DESC
    )
    """
    # Añadir condición de filtrado si es necesario
    if solo_con_video:
        sql = f"{base_sql} WHERE EVIDENCIA_VIDEO IS NOT NULL AND ROWNUM <= :1"
    else:
        sql = f"{base_sql} WHERE ROWNUM <= :1"

    with conn_cfg.get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql, (limite,))
        columnas = [d[0].upper() for d in cur.description]
        return [dict(zip(columnas, row)) for row in cur.fetchall()]

def contar_eventos_historial():
    """Cuenta el número total de registros en la tabla HISTORIAL."""
    sql = "SELECT COUNT(*) FROM HISTORIAL"
    with conn_cfg.get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql)
        return cur.fetchone()[0]

def contar_incidentes_por_tipo():
    """Cuenta el número de incidentes agrupados por tipo."""
    sql = "SELECT TIPO_INCIDENTE, COUNT(*) FROM INCIDENTES GROUP BY TIPO_INCIDENTE"
    with conn_cfg.get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql)
        # Devolver un diccionario {tipo: conteo}
        return {tipo: conteo for tipo, conteo in cur.fetchall()}

def eliminar_desconocido(desconocido_id):
    sql = "DELETE FROM DESCONOCIDOS WHERE ID = :1"
    with conn_cfg.get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql, (desconocido_id,))
        conn.commit()

def obtener_camaras():
    """Obtiene todas las cámaras (activas e inactivas) de la base de datos."""
    sql = "SELECT ID, NOMBRE, TIPO, FUENTE, ESTADO, UBICACION FROM CAMERAS ORDER BY ID"
    with conn_cfg.get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql)
        columnas = [d[0].upper() for d in cur.description]
        return [dict(zip(columnas, row)) for row in cur.fetchall()]

def insertar_camara(nombre, tipo, fuente, ubicacion):
    """Inserta una nueva cámara con estado 'ACTIVA' y devuelve su ID."""
    sql = """
    INSERT INTO CAMERAS (NOMBRE, TIPO, FUENTE, UBICACION, ESTADO)
    VALUES (:1, :2, :3, :4, 'ACTIVA')
    RETURNING ID INTO :5
    """
    with conn_cfg.get_connection() as conn:
        cur = conn.cursor()
        id_var = cur.var(cx_Oracle.NUMBER)
        cur.execute(sql, [nombre, tipo, fuente, ubicacion, id_var])
        conn.commit()
        val = id_var.getvalue()
        return int(val[0]) if isinstance(val, (list, tuple)) else int(val)

def actualizar_camara(camera_id, nombre, fuente, ubicacion):
    """Actualiza los detalles de una cámara existente."""
    sql = "UPDATE CAMERAS SET NOMBRE = :1, FUENTE = :2, UBICACION = :3 WHERE ID = :4"
    with conn_cfg.get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql, (nombre, fuente, ubicacion, camera_id))
        conn.commit()
        return cur.rowcount > 0

def eliminar_camara(camera_id):
    """Elimina permanentemente una cámara de la base de datos."""
    sql = "DELETE FROM CAMERAS WHERE ID = :1"
    with conn_cfg.get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql, (camera_id,))
        conn.commit()
        # No es un error si no se encuentra, podría haber sido eliminado en otra petición.
        return True

def obtener_personal():
    """
    Obtiene toda la información de las personas registradas, incluyendo
    una foto representativa para cada una.
    Usa una subconsulta para obtener solo el primer rostro (foto) de cada persona.
    """
    sql = """
    SELECT p.ID, p.NOMBRE, p.APELLIDO, p.ROL, r.FOTO
    FROM PERSONA p
    LEFT JOIN (
        SELECT 
            PERSONA_ID, 
            FOTO,
            ROW_NUMBER() OVER(PARTITION BY PERSONA_ID ORDER BY ID) as rn
        FROM ROSTRO
    ) r ON p.ID = r.PERSONA_ID AND r.rn = 1
    ORDER BY p.APELLIDO, p.NOMBRE
    """
    with conn_cfg.get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql)
        columnas = [d[0].upper() for d in cur.description]
        # Leer LOBs mientras la conexión está abierta
        processed_rows = []
        for row in cur.fetchall():
            row_dict = dict(zip(columnas, row))
            foto_lob = row_dict.get('FOTO')
            if foto_lob:
                row_dict['FOTO'] = foto_lob.read()
            processed_rows.append(row_dict)
        return processed_rows

def insertar_personal(nombre, apellido, rol, foto_bytes=None):
    """
    Inserta una nueva persona y su rostro si se proporciona una foto.
    Realiza todo en una transacción para garantizar la integridad de los datos.
    Devuelve una tupla (persona_id, codificacion_bytes).
    """
    persona_id = None
    codificacion_bytes = None
    with conn_cfg.get_connection() as conn:
        cur = conn.cursor()
        try:
            # 1. Insertar en la tabla PERSONA y obtener el ID
            sql_persona = "INSERT INTO PERSONA (NOMBRE, APELLIDO, ROL) VALUES (:1, :2, :3) RETURNING ID INTO :4"
            id_var = cur.var(cx_Oracle.NUMBER)
            cur.execute(sql_persona, [nombre, apellido, rol, id_var])
            
            val = id_var.getvalue()
            persona_id = int(val[0]) if isinstance(val, (list, tuple)) and len(val) > 0 else int(val)

            if not persona_id:
                raise ValueError("No se pudo obtener el ID de la nueva persona.")

            # 2. Si hay foto, procesarla e insertarla en ROSTRO
            if foto_bytes:
                codificacion_bytes = extract_face_encoding(foto_bytes)
                if codificacion_bytes is None:
                    raise ValueError("No se pudo detectar un rostro en la imagen proporcionada. El registro fue cancelado.")
                
                sql_rostro = "INSERT INTO ROSTRO (PERSONA_ID, CODIFICACION, FOTO) VALUES (:1, :2, :3)"
                cur.setinputsizes(None, cx_Oracle.BLOB, cx_Oracle.BLOB)
                cur.execute(sql_rostro, (persona_id, codificacion_bytes, foto_bytes))

            conn.commit()
            return persona_id, codificacion_bytes
        except Exception as e:
            conn.rollback()
            print(f"❌ Error en la transacción de insertar_personal: {e}")
            raise e

def actualizar_personal(persona_id, nombre, apellido, rol, foto_bytes=None):
    """
    Actualiza los datos de una persona. Si se proporciona una nueva foto,
    reemplaza todos los rostros existentes por el nuevo.
    """
    with conn_cfg.get_connection() as conn:
        cur = conn.cursor()
        try:
            # 1. Actualizar la tabla PERSONA
            sql_update_persona = "UPDATE PERSONA SET NOMBRE = :1, APELLIDO = :2, ROL = :3 WHERE ID = :4"
            cur.execute(sql_update_persona, (nombre, apellido, rol, persona_id))
            
            if cur.rowcount == 0:
                return False # La persona no existía

            # 2. Si se proporcionó una nueva foto, actualizar el rostro
            if foto_bytes:
                codificacion_bytes = extract_face_encoding(foto_bytes)
                if codificacion_bytes is None:
                    raise ValueError("No se pudo detectar un rostro en la nueva imagen. La actualización de la foto fue cancelada.")

                cur.execute("DELETE FROM ROSTRO WHERE PERSONA_ID = :1", (persona_id,))
                sql_insert_rostro = "INSERT INTO ROSTRO (PERSONA_ID, CODIFICACION, FOTO) VALUES (:1, :2, :3)"
                cur.setinputsizes(None, cx_Oracle.BLOB, cx_Oracle.BLOB)
                cur.execute(sql_insert_rostro, (persona_id, codificacion_bytes, foto_bytes))

            conn.commit()
            return True
        except Exception as e:
            conn.rollback()
            print(f"❌ Error en la transacción de actualizar_personal: {e}")
            raise e

def eliminar_personal(persona_id):
    """
    Elimina a una persona y todos sus datos asociados (rostros, historial).
    Los incidentes asociados se desvinculan (PERSONA_ID = NULL).
    """
    with conn_cfg.get_connection() as conn:
        cur = conn.cursor()
        try:
            # 1. Eliminar rostros asociados
            cur.execute("DELETE FROM ROSTRO WHERE PERSONA_ID = :1", (persona_id,))
            print(f"DB: Eliminados {cur.rowcount} rostros para persona ID {persona_id}.")

            # 2. Eliminar historial de avistamientos
            cur.execute("DELETE FROM HISTORIAL WHERE PERSONA_ID = :1", (persona_id,))
            print(f"DB: Eliminados {cur.rowcount} registros de historial para persona ID {persona_id}.")

            # 3. Desvincular incidentes (más seguro que eliminarlos)
            cur.execute("UPDATE INCIDENTES SET PERSONA_ID = NULL WHERE PERSONA_ID = :1", (persona_id,))
            print(f"DB: Desvinculados {cur.rowcount} incidentes para persona ID {persona_id}.")

            # 4. Finalmente, eliminar a la persona
            cur.execute("DELETE FROM PERSONA WHERE ID = :1", (persona_id,))
            if cur.rowcount == 0:
                raise ValueError(f"No se encontró ninguna persona con el ID {persona_id} para eliminar.")

            conn.commit()
        except Exception as e:
            conn.rollback()
            print(f"❌ Error al eliminar personal ID {persona_id}: {e}")
            raise e

def actualizar_estado_incidente(incident_id, nuevo_estado):
    """Actualiza el estado de un incidente específico."""
    sql = "UPDATE INCIDENTES SET ESTADO = :1 WHERE ID = :2"
    with conn_cfg.get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql, (nuevo_estado, incident_id))
        conn.commit()
        return cur.rowcount > 0

def obtener_fotos_originales():
    """
    Obtiene la primera foto registrada (la original) para cada persona.
    Devuelve un diccionario que mapea persona_id -> foto_bytes.
    """
    sql = """
    SELECT p.ID, r.FOTO
    FROM PERSONA p
    JOIN (
        SELECT 
            PERSONA_ID, 
            FOTO,
            ROW_NUMBER() OVER(PARTITION BY PERSONA_ID ORDER BY ID ASC) as rn
        FROM ROSTRO
    ) r ON p.ID = r.PERSONA_ID AND r.rn = 1
    WHERE r.FOTO IS NOT NULL
    """
    with conn_cfg.get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql)
        return {pid: foto_lob.read() for pid, foto_lob in cur.fetchall() if foto_lob}