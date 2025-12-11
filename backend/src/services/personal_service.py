import base64
from backend.src.dao import database
from backend.src.controllers import registro
import numpy as np
import cv2

def get_all():
    """
    Obtiene todo el personal y prepara los datos para ser enviados como JSON.
    La foto (BLOB) se codifica en Base64.
    """
    personal_list = database.obtener_personal()
    for person in personal_list:
        if person.get('FOTO'):
            # Codificar los bytes de la imagen a base64 para poder enviarla en JSON
            person['FOTO'] = base64.b64encode(person['FOTO']).decode('utf-8')
    return personal_list

def create_person(nombre, apellido, rol, foto_file=None):
    """
    Crea una nueva persona a partir de los datos de un formulario.
    Espera 'nombre', 'apellido', 'rol' y opcionalmente un objeto de archivo de foto.
    """
    # Validación más específica para un mejor feedback en caso de error 400.
    if not nombre or not nombre.strip():
        raise ValueError("El campo 'nombre' es requerido y no puede estar vacío.")
    if not apellido or not apellido.strip():
        raise ValueError("El campo 'apellido' es requerido y no puede estar vacío.")
    if not rol or not rol.strip():
        raise ValueError("El campo 'rol' es requerido y no puede estar vacío.")

    if not foto_file:
        raise ValueError("Se requiere una foto para el registro.")

    # --- Refactorización para usar el patrón Observer ---
    # Se delega la lógica de registro a `registrar_persona_desde_imagen`, que ya
    # está correctamente desacoplada y utiliza el sistema de eventos para tareas
    # post-registro (como la asociación de desconocidos).
    foto_bytes = foto_file.read()
    nparr = np.frombuffer(foto_bytes, np.uint8)
    bgr_image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

    if bgr_image is None:
        raise ValueError("El archivo de imagen no es válido o está corrupto.")

    persona_id = registro.registrar_persona_desde_imagen(bgr_image, nombre, apellido, rol)

    return {"id": persona_id, "nombre": nombre, "apellido": apellido, "rol": rol}

def update_person(person_id, nombre, apellido, rol, foto_file=None):
    """
    Actualiza los datos de una persona existente.
    """
    # Validación de campos
    if not nombre or not nombre.strip():
        raise ValueError("El campo 'nombre' es requerido y no puede estar vacío.")
    if not apellido or not apellido.strip():
        raise ValueError("El campo 'apellido' es requerido y no puede estar vacío.")
    if not rol or not rol.strip():
        raise ValueError("El campo 'rol' es requerido y no puede estar vacío.")

    foto_bytes = foto_file.read() if foto_file else None

    # Llamar a la función de la base de datos que ya existe
    return database.actualizar_personal(person_id, nombre, apellido, rol, foto_bytes)

def get_embedding_by_id(person_id):
    """Obtiene el vector de embedding de la primera cara registrada para una persona."""
    embedding_bytes = database.obtener_embedding_por_persona_id(person_id)
    if embedding_bytes:
        vector = np.frombuffer(embedding_bytes, dtype=np.float32)
        return vector.tolist()
    return None

def delete_person(person_id):
    """
    Llama a la capa de base de datos para eliminar a una persona y todos sus datos asociados.
    La función del DAO se encarga de la transacción y lanza una excepción si algo sale mal.
    """
    database.eliminar_personal(person_id)
    # No es necesario devolver nada, una excepción indicará un fallo.