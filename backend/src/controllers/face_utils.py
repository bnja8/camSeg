# reconocimiento/face_utils.py
import mediapipe as mp
import numpy as np
import cv2
import os
from datetime import datetime
import threading


# --- Patrón de Diseño: Multiton (variación con Thread-Local Storage) ---
# Se gestionan las instancias de FaceMesh para evitar su costosa reinicialización.
# Usando 'threading.local()', cada hilo de ejecución (ej. un worker de cámara o
# un hilo de petición de Flask) obtiene su propia instancia de FaceMesh, garantizando
# la seguridad en entornos concurrentes sin necesidad de bloqueos (locks).
class FaceMeshManager:
    """Gestiona instancias de FaceMesh para reutilización eficiente y segura en hilos."""
    _thread_local = threading.local()

    @classmethod
    def get_instance(cls, static_mode=False, max_faces=1, refine_landmarks=True, min_detection_confidence=0.5, min_tracking_confidence=0.5):
        """
        Obtiene una instancia de FaceMesh para el hilo actual.
        Crea una si no existe para este hilo y configuración (estática/dinámica).
        """
        attr_name = '_face_mesh_static' if static_mode else '_face_mesh_dynamic'

        if not hasattr(cls._thread_local, attr_name):
            # print(f"ℹ️  [Thread-{threading.get_ident()}] Creando instancia FaceMesh (static={static_mode})")
            instance = mp.solutions.face_mesh.FaceMesh(
                static_image_mode=static_mode,
                max_num_faces=max_faces,
                refine_landmarks=refine_landmarks,
                min_detection_confidence=min_detection_confidence,
                min_tracking_confidence=min_tracking_confidence
            )
            setattr(cls._thread_local, attr_name, instance)

        return getattr(cls._thread_local, attr_name)

    @classmethod
    def close_thread_instances(cls):
        """Cierra las instancias de FaceMesh del hilo actual."""
        for attr_name in ['_face_mesh_static', '_face_mesh_dynamic']:
            if hasattr(cls._thread_local, attr_name):
                getattr(cls._thread_local, attr_name).close()
                delattr(cls._thread_local, attr_name)

def extraer_vector_de_frame(frame_rgb, landmarks_obj=None):
    """
    Si landmarks_obj es None, procesa frame_rgb con FaceMesh y retorna (vector, landmarks_obj).
    Si landmarks_obj ya existe, construye el vector desde él.
    Utiliza FaceMeshManager para obtener una instancia eficiente.
    """
    h, w = frame_rgb.shape[:2]
    if landmarks_obj is None:
        # Usar el gestor para obtener una instancia de modo estático
        fm = FaceMeshManager.get_instance(static_mode=True, max_faces=1)
        res = fm.process(frame_rgb)
        if not res.multi_face_landmarks:
            return None, None
        landmarks_obj = res.multi_face_landmarks[0]

    coords = []
    for lm in landmarks_obj.landmark:
        coords.append(lm.x * w)
        coords.append(lm.y * h)
        coords.append(lm.z if hasattr(lm, 'z') else 0.0)
    vec = np.array(coords, dtype=np.float32)
    norm = np.linalg.norm(vec)
    if norm > 0:
        vec = vec / norm
    return vec, landmarks_obj

def buscar_mejor_coincidencia(vec, ids, nombres, roles, original_fotos_map, mat, umbral):
    """
    Busca la mejor coincidencia para un vector facial en una matriz de vectores conocidos.

    Args:
        original_fotos_map (dict): Un mapa de {persona_id: foto_bytes} con la foto original.
    """
    if mat.size == 0 or vec is None:
        return None, None, None, None, None
    
    # Asegurar que los vectores tengan la misma longitud para la comparación
    if vec.shape[0] != mat.shape[1]:
        L = min(vec.shape[0], mat.shape[1])
        v = vec[:L]
        m = mat[:,:L]
    else:
        v = vec
        m = mat
    
    vn = v / (np.linalg.norm(v) + 1e-8)
    # La matriz 'mat' ya está normalizada al cargarse desde la BD
    dists = np.linalg.norm(m - vn, axis=1)
    idx = int(np.argmin(dists))
    
    if dists[idx] < umbral:
        # Una vez encontrada la coincidencia, obtenemos el ID de la persona.
        persona_id_coincidente = ids[idx]
        # Usamos el ID para buscar la foto original en el mapa, no la foto asociada al vector específico.
        foto_original_bytes = original_fotos_map.get(persona_id_coincidente)
        return persona_id_coincidente, nombres[idx], roles[idx], foto_original_bytes, float(dists[idx])
    
    return None, None, None, None, None

def image_bytes_from_bgr(frame_bgr, quality=85):
    """
    Convierte frame (BGR OpenCV) a bytes JPG. Si la imagen está vacía retorna None.
    """
    if frame_bgr is None or getattr(frame_bgr, "size", 0) == 0:
        return None
    try:
        ret, buf = cv2.imencode('.jpg', frame_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
        if not ret:
            return None
        return buf.tobytes()
    except Exception as e:
        print("⚠ image_bytes_from_bgr error:", e)
        return None

def save_capture(face_bgr, folder="captures", prefix="unknown"):
    """Guarda la captura en disco y retorna la ruta, o None si falla."""
    if face_bgr is None or getattr(face_bgr, "size", 0) == 0:
        return None
    os.makedirs(folder, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    filename = f"{prefix}_{timestamp}.jpg"
    path = os.path.join(folder, filename)
    try:
        cv2.imwrite(path, face_bgr)
        return path
    except Exception as e:
        print("⚠ save_capture error:", e)
        return None

def extract_face_encoding(image_bytes):
    """
    Toma los bytes de una imagen, detecta un rostro y extrae su codificación vectorial.
    Devuelve la codificación como bytes, o None si no se detecta un rostro.
    """
    if not image_bytes:
        return None
    try:
        # 1. Decodificar los bytes de la imagen a un array de numpy
        nparr = np.frombuffer(image_bytes, np.uint8)

        # 2. Convertir el array a una imagen BGR de OpenCV
        frame_bgr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if frame_bgr is None:
            return None # No se pudo decodificar

        # 3. Convertir de BGR a RGB para MediaPipe
        frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)

        # 4. Extraer el vector (codificación) y devolverlo como bytes si existe
        vector, _ = extraer_vector_de_frame(frame_rgb)
        return vector.tobytes() if vector is not None else None
    except Exception as e:
        print(f"❌ Error en extract_face_encoding: {e}")
        return None