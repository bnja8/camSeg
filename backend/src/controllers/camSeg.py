# camSeg.py
import cv2
import time
import numpy as np
import os
from .face_utils import extraer_vector_de_frame, image_bytes_from_bgr, save_capture, FaceMeshManager, buscar_mejor_coincidencia
from .tracking_service import PersonTracker, UnidentifiedState, IdentifiedState # <-- IMPORTACIÓN CLAVE
from ..dao import database
import mediapipe as mp
from datetime import datetime, timedelta
import collections
import threading
import imageio
from backend.src.utils.drawing_utils import draw_watchdogs_ui
from ..services.event_service import IncidentNotifier
from ..services import notification_service

# --- MediaPipe Drawing Utilities ---
mp_drawing = mp.solutions.drawing_utils
mp_drawing_styles = mp.solutions.drawing_styles

# --- Path Configuration ---
# Construct an absolute path to the 'captures' directory inside 'backend'
# This makes the save path independent of where the script is run from.
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__)) # .../backend/src/controllers
_BACKEND_DIR = os.path.abspath(os.path.join(_SCRIPT_DIR, '..', '..')) # .../backend/
_PROJECT_ROOT = os.path.abspath(os.path.join(_BACKEND_DIR, '..')) # Raíz del proyecto (ej: .../web)
CAPTURES_FOLDER = os.path.join(_BACKEND_DIR, 'captures')
RECORDINGS_FOLDER = os.path.join(_BACKEND_DIR, 'recordings')

os.makedirs(CAPTURES_FOLDER, exist_ok=True) # Ensure the directory exists
os.makedirs(RECORDINGS_FOLDER, exist_ok=True)
print(f"ℹ️  Las capturas de desconocidos se guardarán en: {CAPTURES_FOLDER}")
print(f"ℹ️  Las grabaciones de incidentes se guardarán en: {RECORDINGS_FOLDER}")

# --- Estimación para cálculo de distancia física ---
# Asumimos un ancho de cara promedio en el mundo real (ej. 14 cm).
AVG_FACE_WIDTH_M = 0.14
# Distancia focal estimada de una webcam estándar en píxeles.
# Este valor es una APROXIMACIÓN y puede necesitar ajuste para cámaras específicas.
# Se basa en un campo de visión (FOV) horizontal de ~60 grados y un ancho de imagen de 640px.
FOCAL_LENGTH_ESTIMATE = 555

class CameraContext:
    """Encapsula los recursos compartidos y el estado de una única cámara."""
    def __init__(self):
        self.lock = threading.Lock()
        self.output_frame = None
        self.filters = {
            "detect_unknowns": True, "only_staff": False,
            "detect_loitering": True, "recognize_role": False
        }
        self.frame_buffer = collections.deque()

# --- Configuración de IA Avanzada (Comportamiento) ---
config_ia = {
    "loitering_threshold_seconds": 15,      # Tiempo para considerar merodeo
    "loitering_area_pixels": 50,            # Radio en píxeles para considerar que no se ha movido
    "face_tracking_disappeared_frames": 15, # Frames para dar por perdido un rostro
    "recording_pre_event_seconds": 5,       # Segundos a grabar ANTES del incidente
    "recording_post_event_seconds": 5,      # Segundos a grabar DESPUÉS del incidente
    "recording_fps": 15,                    # FPS del video grabado (ajustar según rendimiento)
    "tracker_distance_threshold": 0.5,      # Umbral de distancia coseno para el tracker (más bajo = más estricto)
}

UMBRAL = 0.40
CAPTURE_DELAY = 4.0  # segundos entre capturas
MIN_BOX_SIDE = 30    # tamaño mínimo de recorte en pixeles

# --- Configuración Dinámica ---
# Estos valores pueden ser modificados en tiempo de ejecución a través de la API.
config = {
    "repeated_dist_threshold": 0.45,
    "repeated_time_window_seconds": 10,
}

def cargar_vectores_bd():
    """Carga todos los vectores de la BD para matching y un mapa de fotos originales para display."""
    rows = database.obtener_todos_los_rostros()
    original_fotos_map = database.obtener_fotos_originales()
    ids = []
    nombres = []
    roles = []
    vects = []
    for r in rows:
        pid = int(r[0])
        nombre = f"{r[1]} {r[2]}"
        rol = r[3]
        codificacion_bytes = r[4]
        if codificacion_bytes is None:
            continue
        vec = np.frombuffer(codificacion_bytes, dtype=np.float32)
        if vec.size == 0:
            continue
        ids.append(pid)
        nombres.append(nombre)
        roles.append(rol)
        vects.append(vec)
    if len(vects) == 0:
        return ids, nombres, roles, {}, np.empty((0,0), dtype=np.float32)
    maxlen = max(v.shape[0] for v in vects)
    mat = np.zeros((len(vects), maxlen), dtype=np.float32)
    for i,v in enumerate(vects):
        mat[i,:v.shape[0]] = v
    norms = np.linalg.norm(mat, axis=1)
    norms[norms == 0] = 1.0
    mat = mat / norms.reshape(-1,1)
    return ids, nombres, roles, original_fotos_map, mat

def preprocess_frame(frame, apply_clahe=True, apply_sharpening=False):
    """
    Aplica técnicas de pre-procesamiento para mejorar la calidad de la imagen.
    - CLAHE: Mejora el contraste local, muy efectivo en condiciones de poca o mala iluminación.
    - Sharpening: Aumenta la nitidez, útil para imágenes ligeramente borrosas.
    """
    processed_frame = frame.copy()

    # 1. Corrección de Contraste Adaptativo (CLAHE) - RECOMENDADO
    if apply_clahe:
        # Convertir a espacio de color LAB para aplicar CLAHE solo en el canal de luminancia (L)
        # Esto evita la distorsión de colores.
        lab = cv2.cvtColor(processed_frame, cv2.COLOR_BGR2LAB)
        l, a, b = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        cl = clahe.apply(l)
        limg = cv2.merge((cl, a, b))
        processed_frame = cv2.cvtColor(limg, cv2.COLOR_LAB2BGR)

    # 2. Aumento de Nitidez (Sharpening) - Opcional
    if apply_sharpening:
        kernel = np.array([[-1, -1, -1], [-1, 9, -1], [-1, -1, -1]])
        processed_frame = cv2.filter2D(processed_frame, -1, kernel)

    return processed_frame

# --- Patrón de Diseño: Estrategia (para Análisis de Comportamiento) ---
# Se define una interfaz común para todas las reglas de comportamiento.
# Esto permite añadir nuevas reglas (ej. "corriendo", "aglomeración") sin
# modificar el bucle principal de procesamiento.

class BehaviorRule:
    """Clase base abstracta para una regla de análisis de comportamiento."""
    def __init__(self, config):
        self.config = config

    def analyze(self, person, frame_shape, **kwargs):
        """
        Analiza el estado de una persona y devuelve un 'incidente' si se activa la regla.
        Debe ser implementado por las subclases.
        """
        raise NotImplementedError

    def create_incident(self, person, incident_type, description, frame, camera_id, frame_buffer):
        """Método de utilidad para notificar un incidente a través del sistema de eventos."""
        print(f"🚨 ALERTA DE {incident_type.upper()}: Track ID {person.id}.")
        person.alerts.add(incident_type)

        x1, y1, x2, y2 = [int(c) for c in person.bbox]
        crop = frame[y1:y2, x1:x2].copy()

        if crop.size > 0:
            inc_foto_bytes = image_bytes_from_bgr(crop)
            # Crear una copia del buffer actual para pasarlo al evento
            buffer_copy = list(frame_buffer)

            # --- Patrón Observer ---
            # Notificar al sistema de eventos que ha ocurrido un incidente.
            # Los observadores (grabación, notificación, etc.) se encargarán del resto.
            IncidentNotifier().notify(
                incident_type=incident_type.upper(), description=description,
                person_id=person.state.pid if isinstance(person.state, IdentifiedState) else None,
                camera_id=camera_id, evidencia_foto_bytes=inc_foto_bytes,
                frame_buffer=buffer_copy
            )
            return {"type": incident_type, "description": description}
        return None

class LoiteringRule(BehaviorRule):
    """Estrategia para detectar comportamiento de merodeo."""
    def analyze(self, person, frame_shape, **kwargs):
        # Extraer argumentos necesarios del contexto
        frame = kwargs.get('frame')
        camera_id = kwargs.get('camera_id')
        frame_buffer = kwargs.get('frame_buffer')

        if 'loitering' in person.alerts:
            return None # La alerta ya fue generada para esta persona.

        current_center = person._get_center(person.bbox).coords
        dist_moved = np.linalg.norm(current_center - person.start_centroid)
        time_elapsed = time.time() - person.start_time

        threshold_seconds = self.config["loitering_threshold_seconds"]
        area_pixels = self.config["loitering_area_pixels"]

        if time_elapsed > threshold_seconds and dist_moved < area_pixels:
            description = f'Individuo (Track ID {person.id}) merodeando por {time_elapsed:.0f}s.'
            return self.create_incident(person, 'loitering', description, frame, camera_id, frame_buffer)
        
        return None

# --- Patrón de Diseño: Decorator ---
# Los decoradores de reglas permiten añadir funcionalidades o condiciones a las
# reglas de comportamiento existentes sin modificar su código. Esto sigue el
# Principio Abierto/Cerrado.

class RuleDecorator(BehaviorRule):
    """
    Clase base abstracta para los Decoradores de Reglas (Componente Decorador).
    Sigue la interfaz de BehaviorRule y envuelve otro objeto BehaviorRule.
    """
    _wrapped_rule: BehaviorRule = None

    def __init__(self, rule: BehaviorRule):
        # El decorador no tiene su propia config, delega al objeto que envuelve.
        # Por lo tanto, no se llama a super().__init__().
        self._wrapped_rule = rule

    @property
    def config(self):
        return self._wrapped_rule.config

    def analyze(self, person, frame_shape, **kwargs):
        # La implementación base simplemente delega la llamada.
        return self._wrapped_rule.analyze(person, frame_shape, **kwargs)

class IdentifiedStateDecorator(RuleDecorator):
    """
    Decorador Concreto: solo ejecuta la regla envuelta si la persona está
    en un estado de identificación específico (o su negación).
    """
    def __init__(self, rule: BehaviorRule, required_state: type, negate: bool = False):
        super().__init__(rule)
        self._required_state = required_state
        self._negate = negate # Si es True, la regla se aplica si el estado NO es el requerido.

    def analyze(self, person, frame_shape, **kwargs):
        is_correct_state = isinstance(person.state, self._required_state)
        
        # Determina si la condición se cumple basado en el flag 'negate'
        should_run = is_correct_state if not self._negate else not is_correct_state

        if should_run:
            # Si la condición se cumple, delega el análisis a la regla envuelta.
            return self._wrapped_rule.analyze(person, frame_shape, **kwargs)
        
        return None

from datetime import time as dt_time

class TimeOfDayDecorator(RuleDecorator):
    """
    Decorador Concreto: solo ejecuta la regla envuelta si la hora actual está
    dentro de un rango específico.
    """
    def __init__(self, rule: BehaviorRule, start_time: dt_time, end_time: dt_time):
        super().__init__(rule)
        self._start_time = start_time
        self._end_time = end_time

    def analyze(self, person, frame_shape, **kwargs):
        now = datetime.now().time()
        
        # Manejar rangos que cruzan la medianoche (ej. 22:00 a 06:00)
        if self._start_time <= self._end_time:
            is_in_range = self._start_time <= now <= self._end_time
        else: # El rango cruza la medianoche
            is_in_range = now >= self._start_time or now <= self._end_time

        if is_in_range:
            # Si la condición se cumple, delega el análisis a la regla envuelta.
            return self._wrapped_rule.analyze(person, frame_shape, **kwargs)
            
        return None

# --- Patrón de Diseño: Fachada (Facade) y Encapsulamiento ---
# La clase `CameraProcessor` encapsula toda la lógica compleja de procesamiento de una cámara.
# Actúa como una 'Fachada', proporcionando una interfaz simple (`run()`) para un subsistema complejo.
# Esto oculta la complejidad interna y reduce el acoplamiento con el resto de la aplicación.
class CameraProcessor:
    def __init__(self, camera_id, cam_index, reload_event, stop_event, context: CameraContext):
        self.camera_id = camera_id
        self.cam_index = cam_index
        self.reload_event = reload_event
        self.stop_event = stop_event
        self.context = context

        # --- Estado Encapsulado ---
        self.ids, self.nombres, self.roles, self.original_fotos_map, self.mat = [], [], [], {}, np.empty((0,0))
        self.ultimo_desconocido_vectors = [] # Reemplaza la variable global

        self.tracker = PersonTracker(
            distance_threshold=config_ia["tracker_distance_threshold"],
            max_misses=config_ia["face_tracking_disappeared_frames"]
        )
        
        buffer_size = int(config_ia["recording_fps"] * config_ia["recording_pre_event_seconds"])
        self.context.frame_buffer = collections.deque(maxlen=buffer_size)

        # --- GESTIÓN DE RECURSOS (Patrón Multiton con Thread-Local) ---
        # Se obtiene la instancia de FaceMesh a través del gestor.
        # Esto asegura que cada hilo de cámara tenga su propia instancia,
        # evitando conflictos y la costosa reinicialización en cada frame.
        self.face_mesh = FaceMeshManager.get_instance(
            static_mode=False, max_faces=6, refine_landmarks=True,
            min_detection_confidence=0.4, min_tracking_confidence=0.4
        )

        # --- Inyección de Dependencias (Estrategias de Comportamiento) ---
        # Se instancia y se inyecta la regla de merodeo. Se pueden añadir más.
        # Patrón Decorator: Se envuelve la regla base con decoradores para añadir
        # condiciones adicionales de forma dinámica y sin modificar la regla original.
        
        # 1. Regla base: detectar merodeo.
        loitering_rule = LoiteringRule(config_ia)

        # 2. Decorador: solo aplicar la regla de merodeo a personas no identificadas.
        unidentified_loitering_rule = IdentifiedStateDecorator(
            rule=loitering_rule, 
            required_state=UnidentifiedState, 
            negate=False # Se aplica si SÍ es UnidentifiedState
        )

        # 3. Decorador anidado: aplicar la regla anterior solo de noche (ej. 10 PM a 6 AM)
        night_loitering_rule = TimeOfDayDecorator(
            rule=unidentified_loitering_rule,
            start_time=dt_time(22, 0), # 10 PM
            end_time=dt_time(6, 0)     # 6 AM
        )

        self.behavior_rules = [
            # Ejemplo: Detecta merodeo solo en desconocidos y solo de noche.
            night_loitering_rule
        ]

    def _load_db_vectors(self):
        """Carga o recarga los vectores de rostros desde la base de datos."""
        self.ids, self.nombres, self.roles, self.original_fotos_map, self.mat = cargar_vectores_bd()
        print(f"✔ [CAM {self.camera_id}] Vectores cargados de BD: {len(self.ids)} (fotos originales: {len(self.original_fotos_map)})")

    def _handle_reload(self):
        """Maneja el evento de recarga de datos."""
        self._load_db_vectors()
        print(f"→ [CAM {self.camera_id}] Vectores recargados. Reiniciando estados de identificación.")
        for person in self.tracker.tracked_people.values():
            person.reset_identification_state()
        self.reload_event.clear()

    def _process_person(self, person, frame):
        """Procesa una única persona trackeada: identificación, análisis y visualización."""
        x1, y1, x2, y2 = [int(c) for c in person.bbox]
        box_w, box_h = x2 - x1, y2 - y1
        if box_w < MIN_BOX_SIDE or box_h < MIN_BOX_SIDE:
            return

        # --- Identificación (Patrón State) ---
        # Se delega la lógica de identificación al estado actual de la persona.
        # El estado 'Unidentified' buscará en la BD y transicionará a 'Identified' si hay coincidencia.
        person.handle_identification(self.ids, self.nombres, self.roles, self.original_fotos_map, self.mat, UMBRAL)

        # --- Aplicación de Filtros de Cámara ---
        current_filters = self.context.filters
        if not person.should_be_displayed(current_filters):
            return

        # --- Análisis de Comportamiento (Patrón Estrategia) ---
        alerts_text = []
        if current_filters.get("detect_loitering", True):
            for rule in self.behavior_rules:
                incident = rule.analyze(
                    person, 
                    frame.shape, 
                    frame=frame, 
                    camera_id=self.camera_id, 
                    frame_buffer=self.context.frame_buffer
                )
                if incident:
                    alerts_text.append(incident['type'].upper())

        # --- Visualización ---
        self._draw_person_info(frame, person, box_w, alerts_text, current_filters)

    def _draw_person_info(self, frame, person, box_w, alerts_text, filters):
        """Dibuja la interfaz de usuario y la información de la persona en el frame."""
        x1, y1, x2, y2 = [int(c) for c in person.bbox]
        face_location = (y1, x2, y2, x1) # Convertir a formato (top, right, bottom, left)
        person_data = None

        if isinstance(person.state, IdentifiedState):
            person_data = {
                'ID': person.state.pid,
                'nombre': person.state.name,
                'rol': person.state.role,
                'foto_bytes': person.state.photo_bytes
            }
        
        # Llamar a la nueva función de dibujo
        draw_watchdogs_ui(frame, face_location, person_data)

        # La lógica de registrar desconocidos se mantiene, pero se activa por el estado.
        if isinstance(person.state, UnidentifiedState):
            crop = frame[y1:y2, x1:x2].copy()
            if crop.size > 0:
                self._register_unknown_if_needed(crop, person.embedding, person.id)

        # La lógica para dibujar alertas se puede mantener o integrar en la nueva UI.
        # Por ahora, la mantenemos separada para no perder la funcionalidad.
        if alerts_text:
            y_offset = y2 + 20
            alert_str = " / ".join(alerts_text)
            cv2.putText(frame, alert_str, (x1, y_offset), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 165, 255), 2)

    def _is_repeated_unknown(self, vector_actual):
        """Comprueba si un desconocido es repetido usando el buffer de instancia."""
        ahora = datetime.now()
        time_window = timedelta(seconds=config["repeated_time_window_seconds"])
        self.ultimo_desconocido_vectors = [t for t in self.ultimo_desconocido_vectors if (ahora - t[1]) < time_window]

        vector_actual_norm = vector_actual / (np.linalg.norm(vector_actual) + 1e-8)
        for v, ts, path in self.ultimo_desconocido_vectors:
            v_norm = v / (np.linalg.norm(v) + 1e-8)
            L = min(v_norm.shape[0], vector_actual_norm.shape[0])
            dist = np.linalg.norm(v_norm[:L] - vector_actual_norm[:L])
            if dist < config["repeated_dist_threshold"]:
                return True
        return False

    def _register_unknown_if_needed(self, crop_bgr, vector_actual, track_id):
        """Registra un desconocido si no es una repetición reciente."""
        if self._is_repeated_unknown(vector_actual):
            return
        
        path = save_capture(crop_bgr, folder=CAPTURES_FOLDER, prefix="unknown")
        if path:
            print(f"✔ Captura de desconocido #{track_id} guardada en: {path}")
            jpg_bytes = image_bytes_from_bgr(crop_bgr)
            try:
                codificacion_bytes = vector_actual.astype('float32').tobytes()
                database.registrar_desconocido(jpg_bytes, codificacion_bytes)
                self.ultimo_desconocido_vectors.append((vector_actual.copy(), datetime.now(), path))
            except Exception as e:
                print("⚠ Error guardando desconocido en BD:", e)
        else:
            print("⚠ save_capture() no devolvió una ruta. La captura falló.")

    def run(self):
        """Bucle principal de procesamiento de la cámara."""
        self._load_db_vectors()
        
        cap = cv2.VideoCapture(self.cam_index)
        if not cap.isOpened():
            print(f"Error: no se pudo abrir la cámara {self.camera_id} (fuente: {self.cam_index}).")
            return

        try:
            while not self.stop_event or not self.stop_event.is_set():
                if self.reload_event.is_set():
                    self._handle_reload()

                ret, frame = cap.read()
                if not ret or frame is None:
                    time.sleep(0.01)
                    continue

                frame = preprocess_frame(frame, apply_clahe=False, apply_sharpening=False)
                self.context.frame_buffer.append(frame.copy())

                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                res = self.face_mesh.process(rgb)

                current_detections = []
                current_embeddings = []
                if res.multi_face_landmarks:
                    for face_landmarks in res.multi_face_landmarks:
                        xs = [lm.x for lm in face_landmarks.landmark]
                        ys = [lm.y for lm in face_landmarks.landmark]
                        x1, y1 = int(min(xs) * frame.shape[1]), int(min(ys) * frame.shape[0])
                        x2, y2 = int(max(xs) * frame.shape[1]), int(max(ys) * frame.shape[0])
                        vec, _ = extraer_vector_de_frame(rgb, landmarks_obj=face_landmarks)
                        if vec is not None:
                            current_detections.append({'bbox': (x1, y1, x2, y2)})
                            current_embeddings.append(vec)

                tracked_people = self.tracker.update(current_detections, np.array(current_embeddings) if current_embeddings else np.array([]))

                for person in tracked_people:
                    self._process_person(person, frame)

                with self.context.lock:
                    self.context.output_frame = frame.copy()

        finally:
            cap.release()
            # --- LIBERACIÓN DE RECURSOS ---
            # Se asegura que la instancia de FaceMesh para este hilo se cierre correctamente.
            FaceMeshManager.close_thread_instances()
            with self.context.lock:
                self.context.output_frame = None
            print(f"Cámara {self.camera_id} liberada y bucle principal finalizado.")

def main_loop(reload_event, cam_index, stop_event, camera_id, context: CameraContext):
    """
    Función de punto de entrada que instancia y ejecuta el procesador de la cámara.
    Esto mantiene la compatibilidad con la forma en que se inician los hilos en `camera_service`.
    """
    try:
        processor = CameraProcessor(camera_id, cam_index, reload_event, stop_event, context)
        processor.run()
    except Exception as e:
        print(f"❌ Error fatal en el hilo de la cámara {camera_id}: {e}")
        # Opcional: limpiar recursos si es necesario
        if context and context.lock:
            with context.lock:
                context.output_frame = None

if __name__ == "__main__":
    import threading
    # Crear un evento dummy para ejecución standalone
    dummy_event = threading.Event()
    main_loop(dummy_event)
