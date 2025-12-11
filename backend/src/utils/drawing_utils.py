import cv2
import numpy as np
import os

# --- Path Resolution Helper ---
# Se define la ruta base del backend para resolver rutas de imágenes relativas.
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_BACKEND_DIR = os.path.abspath(os.path.join(_SCRIPT_DIR, '..', '..'))

def draw_watchdogs_ui(frame, face_location, person_data=None):
    """
    Dibuja una interfaz de reconocimiento facial estilo "Watch Dogs" sobre un fotograma.

    Args:
        frame: El fotograma de video (array de numpy) sobre el que se dibujará.
        face_location: Una tupla (top, right, bottom, left) con las coordenadas del rostro.
        person_data (dict, optional): Un diccionario con los datos de la persona reconocida.
                                      Puede incluir 'nombre', 'rol', 'ID', 'foto_path' (ruta a imagen)
                                      o 'foto_bytes' (imagen en memoria como bytes).
                                      Debe contener 'nombre'. Si es None, se trata como desconocido.
    """
    top, right, bottom, left = face_location
    
    if person_data:
        # --- Persona Reconocida ---
        color = (50, 255, 255)  # Amarillo/cian característico
        thickness = 2
        line_len_h = int((right - left) * 0.15)
        line_len_v = int((bottom - top) * 0.15)
        
        # Esquinas del recuadro
        # Arriba-izquierda
        cv2.line(frame, (left, top), (left + line_len_h, top), color, thickness)
        cv2.line(frame, (left, top), (left, top + line_len_v), color, thickness)
        # Arriba-derecha
        cv2.line(frame, (right, top), (right - line_len_h, top), color, thickness)
        cv2.line(frame, (right, top), (right, top + line_len_v), color, thickness)
        # Abajo-izquierda
        cv2.line(frame, (left, bottom), (left + line_len_h, bottom), color, thickness)
        cv2.line(frame, (left, bottom), (left, bottom - line_len_v), color, thickness)
        # Abajo-derecha
        cv2.line(frame, (right, bottom), (right - line_len_h, bottom), color, thickness)
        cv2.line(frame, (right, bottom), (right, bottom - line_len_v), color, thickness)

        # --- Configuración de la Caja de Información ---
        info_box_x_start = right + 15
        info_box_y_start = top
        thumb_size = (80, 80)
        padding = 10
        text_area_width = 180
        
        box_width = thumb_size[0] + text_area_width + (padding * 3)
        box_height = thumb_size[1] + (padding * 2)

        # --- Dibujar Fondo Semitransparente ---
        overlay = frame.copy()
        bg_color = (20, 20, 20)
        alpha = 0.7

        x1_bg = info_box_x_start
        y1_bg = info_box_y_start
        x2_bg = min(x1_bg + box_width, frame.shape[1] - 1)
        y2_bg = min(y1_bg + box_height, frame.shape[0] - 1)
        
        cv2.rectangle(overlay, (x1_bg, y1_bg), (x2_bg, y2_bg), bg_color, -1)
        cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0, frame)
        cv2.rectangle(frame, (x1_bg, y1_bg), (x2_bg, y2_bg), color, 1)

        # --- Línea Conectora ---
        cv2.line(frame, (right, top + (bottom - top) // 2), (x1_bg, top + (bottom - top) // 2), color, 1)

        # --- Cargar y Colocar Foto de Perfil ---
        photo_path = person_data.get('foto_path')  # Para compatibilidad con rutas de archivo
        photo_bytes = person_data.get('foto_bytes') # Para datos de imagen en memoria
        thumbnail = None

        # Prioridad 1: Cargar desde bytes si están disponibles
        if photo_bytes:
            try:
                nparr = np.frombuffer(photo_bytes, np.uint8)
                photo = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
                if photo is not None:
                    thumbnail = cv2.resize(photo, thumb_size, interpolation=cv2.INTER_AREA)
            except Exception:
                thumbnail = None  # Falló la decodificación

        # Prioridad 2: Cargar desde ruta de archivo si los bytes no estaban o fallaron
        if thumbnail is None and photo_path:
            absolute_photo_path = os.path.join(_BACKEND_DIR, photo_path) if not os.path.isabs(photo_path) else photo_path
            if os.path.exists(absolute_photo_path):
                photo = cv2.imread(absolute_photo_path)
                if photo is not None:
                    thumbnail = cv2.resize(photo, thumb_size, interpolation=cv2.INTER_AREA)

        # Si no hay foto, crear un placeholder.
        if thumbnail is None:
            thumbnail = np.full((thumb_size[1], thumb_size[0], 3), (50, 50, 50), dtype=np.uint8)
            cv2.putText(thumbnail, "?", (thumb_size[0]//2 - 10, thumb_size[1]//2 + 15), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (80,80,80), 3)

        # Posición para el thumbnail dentro de la caja de información.
        y1_thumb, x1_thumb = y1_bg + padding, x1_bg + padding
        y2_thumb, x2_thumb = y1_thumb + thumb_size[1], x1_thumb + thumb_size[0]

        if y2_thumb < frame.shape[0] and x2_thumb < frame.shape[1]:
            frame[y1_thumb:y2_thumb, x1_thumb:x2_thumb] = thumbnail
            cv2.rectangle(frame, (x1_thumb, y1_thumb), (x2_thumb, y2_thumb), color, 1)

        # --- Dibujar Texto de Información ---
        nombre = person_data.get('nombre', 'Desconocido').upper()
        rol = person_data.get('rol', 'Sin rol')
        pid = person_data.get('ID', 'N/A')

        font = cv2.FONT_HERSHEY_SIMPLEX
        text_x = x2_thumb + padding
        text_y = y1_bg + padding

        # Dibujar Nombre
        cv2.putText(frame, nombre, (text_x, text_y + 25), font, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
        # Dibujar ID y Rol
        cv2.putText(frame, f"ID: {pid}", (text_x, text_y + 50), font, 0.5, (200, 200, 200), 1, cv2.LINE_AA)
        cv2.putText(frame, f"ROL: {rol}", (text_x, text_y + 70), font, 0.5, (200, 200, 200), 1, cv2.LINE_AA)

    else:
        # --- Persona Desconocida ---
        color = (0, 0, 255)  # Rojo
        thickness = 2
        line_len_h = int((right - left) * 0.15)
        line_len_v = int((bottom - top) * 0.15)

        # Esquinas del recuadro en rojo
        # Arriba-izquierda
        cv2.line(frame, (left, top), (left + line_len_h, top), color, thickness)
        cv2.line(frame, (left, top), (left, top + line_len_v), color, thickness)
        # Arriba-derecha
        cv2.line(frame, (right, top), (right - line_len_h, top), color, thickness)
        cv2.line(frame, (right, top), (right, top + line_len_v), color, thickness)
        # Abajo-izquierda
        cv2.line(frame, (left, bottom), (left + line_len_h, bottom), color, thickness)
        cv2.line(frame, (left, bottom), (left, bottom - line_len_v), color, thickness)
        # Abajo-derecha
        cv2.line(frame, (right, bottom), (right - line_len_h, bottom), color, thickness)
        cv2.line(frame, (right, bottom), (right, bottom - line_len_v), color, thickness)
        
        # Texto "DESCONOCIDO"
        font = cv2.FONT_HERSHEY_SIMPLEX
        text = "DESCONOCIDO"
        text_size = cv2.getTextSize(text, font, 0.5, 2)[0]
        text_x = left + (right - left - text_size[0]) // 2
        text_y = bottom + 25
        cv2.putText(frame, text, (text_x, text_y), font, 0.5, color, 2)