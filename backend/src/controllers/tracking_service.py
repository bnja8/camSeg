import numpy as np
from scipy.spatial.distance import cdist
from collections import deque
import time
# La importación ahora es relativa.
from .linear_algebra import Vector, moving_average
from .face_utils import buscar_mejor_coincidencia
from ..dao import database
from abc import ABC, abstractmethod

# --- Patrón de Diseño: State ---
# Se modela el estado de una persona (Identificada vs. No Identificada) usando objetos.
# Esto elimina la necesidad de `if/else` basados en flags booleanos (ej. `is_identified`)
# y encapsula el comportamiento específico de cada estado en su propia clase.

class PersonState(ABC):
    """Interfaz para los estados de una persona trackeada."""
    
    @abstractmethod
    def handle_identification(self, person, ids, names, roles, original_fotos_map, matrix, umbral):
        """Maneja la lógica de identificación para este estado."""
        pass

    @abstractmethod
    def get_display_info(self, person, distance_m, filters):
        """Obtiene el texto a mostrar para este estado."""
        pass

    @abstractmethod
    def get_color(self):
        """Obtiene el color del cuadro delimitador para este estado."""
        pass

    @abstractmethod
    def should_be_displayed(self, filters):
        """Determina si la persona debe ser mostrada según los filtros."""
        return True

class UnidentifiedState(PersonState):
    """Estado para una persona que aún no ha sido reconocida."""
    
    def handle_identification(self, person, ids, names, roles, original_fotos_map, matrix, umbral):
        pid, pname, prole, pfoto_bytes, dist = buscar_mejor_coincidencia(person.embedding, ids, names, roles, original_fotos_map, matrix, umbral)
        if pid:
            # Transición de estado: de No Identificado a Identificado
            person.change_state(IdentifiedState(pid, pname, prole, pfoto_bytes))

    def get_display_info(self, person, distance_m, filters):
        return f"Desconocido #{person.id} | ~{distance_m:.1f}m"

    def get_color(self):
        return (0, 0, 255)  # Rojo

    def should_be_displayed(self, filters):
        return filters.get("detect_unknowns", True)

class IdentifiedState(PersonState):
    """Estado para una persona que ha sido reconocida."""
    def __init__(self, pid, name, role, photo_bytes):
        self.pid = pid
        self.name = name
        self.role = role
        self.photo_bytes = photo_bytes

    def handle_identification(self, person, ids, names, roles, original_fotos_map, matrix, umbral):
        pass  # Ya está identificado, no hacer nada.

    def get_display_info(self, person, distance_m, filters):
        display_text = self.name
        if filters.get("recognize_role", False):
            display_text = f"{self.name} ({self.role})"
        display_text += f" | ~{distance_m:.1f}m"
        return display_text

    def get_color(self):
        return (0, 255, 255)  # Amarillo

    def should_be_displayed(self, filters):
        if filters.get("only_staff", False):
            return self.role and 'personal' in self.role.lower()
        return True

class TrackedPerson:
    """
    Representa a una persona seguida por el sistema.
    Mantiene un ID persistente y un historial de posiciones para predicción.
    """
    def __init__(self, person_id, detection, embedding):
        self.id = person_id
        self.embedding = embedding  # Vector de características faciales
        self.bbox = detection['bbox']

        # --- Gestión de Estado (Patrón State) ---
        self.state = UnidentifiedState()

        self.start_time = time.time()
        self.alerts = set()
        self.start_centroid = self._get_center(self.bbox).coords
        
        # Historial de posiciones (centro del bbox) para predicción y suavizado
        self.positions = deque(maxlen=10)
        self.positions.append(self._get_center(self.bbox))
        
        self.velocity = Vector(0, 0) # Vector de velocidad
        self.smoothed_position = self._get_center(self.bbox) # Posición suavizada

        self.time_since_update = 0 # Frames desde la última vez que se vio
        self.hits = 1 # Número de frames consecutivos detectado

    def change_state(self, new_state: PersonState):
        """Cambia el estado de la persona y maneja la lógica de transición."""
        # print(f"Track ID {self.id} cambiando estado a {type(new_state).__name__}")
        self.state = new_state
        # Si el nuevo estado es 'Identified', registrar el avistamiento en el historial.
        if isinstance(new_state, IdentifiedState):
            try:
                database.registrar_historial(new_state.pid)
            except Exception as e:
                print(f"⚠ registrar_historial error en cambio de estado: {e}")

    def reset_identification_state(self):
        """Vuelve al estado no identificado, útil al recargar la BD."""
        self.change_state(UnidentifiedState())

    # --- Métodos delegados al objeto de estado ---
    def handle_identification(self, ids, names, roles, original_fotos_map, matrix, umbral):
        self.state.handle_identification(self, ids, names, roles, original_fotos_map, matrix, umbral)

    def get_display_info(self, distance_m, filters):
        return self.state.get_display_info(self, distance_m, filters)

    def get_color(self):
        return self.state.get_color()

    def should_be_displayed(self, filters):
        return self.state.should_be_displayed(filters)

    def _get_center(self, bbox):
        """Calcula el centro de un bounding box."""
        x1, y1, x2, y2 = bbox
        return Vector((x1 + x2) / 2, (y1 + y2) / 2)

    def update(self, detection, embedding):
        """Actualiza el estado de la persona con una nueva detección."""
        self.bbox = detection['bbox']
        new_position = self._get_center(self.bbox)

        # Actualizar velocidad (Vector)
        if len(self.positions) > 1:
            # v = (pos_actual - pos_anterior) / dt (asumimos dt=1 frame)
            self.velocity = new_position - self.positions[-1]

        self.positions.append(new_position)
        
        # Suavizar posición usando sumatorias (media móvil)
        smoothed = moving_average(list(self.positions))
        if smoothed is not None:
            self.smoothed_position = Vector(*smoothed)

        # Promediar el embedding para hacerlo más robusto
        # Se pondera el nuevo embedding para que el vector se adapte a cambios leves.
        self.embedding = (self.embedding * 0.9) + (embedding * 0.1)
        
        self.time_since_update = 0
        self.hits += 1

    def predict_next_position(self):
        """Predice la siguiente posición basándose en la velocidad actual."""
        # pos_predicha = pos_actual + velocidad * dt (asumimos dt=1)
        return self.smoothed_position + self.velocity


class PersonTracker:
    """
    Servicio de seguimiento que asigna IDs persistentes a las personas detectadas.
    """
    def __init__(self, distance_threshold=0.6, max_misses=15):
        self.tracked_people = {}  # {id: TrackedPerson}
        self.next_person_id = 0 # Contador para el próximo ID de seguimiento
        self.distance_threshold = distance_threshold  # Umbral para considerar una cara como la misma persona
        self.max_misses = max_misses  # Frames a esperar antes de eliminar un track

    def update(self, detections, embeddings):
        """
        Actualiza el tracker con las nuevas detecciones de un frame.
        """
        if not self.tracked_people:
            # Si no hay nadie trackeado, registrar a todos como nuevos
            for i, (det, emb) in enumerate(zip(detections, embeddings)):
                self._register_new_person(det, emb)
            return list(self.tracked_people.values())

        if not detections or embeddings.size == 0:
            # Si no hay detecciones, incrementar el contador de misses para todos
            for person in self.tracked_people.values():
                person.time_since_update += 1
            self._cleanup_stale_tracks()
            return list(self.tracked_people.values())

        # --- Lógica de Coincidencia (Matching) ---
        track_ids = list(self.tracked_people.keys())
        if not track_ids: # Si no hay tracks, no se puede construir la matriz
            # Registrar todas las detecciones como nuevas
            for i, (det, emb) in enumerate(zip(detections, embeddings)):
                self._register_new_person(det, emb)
            return list(self.tracked_people.values())

        track_embeddings = np.array([p.embedding for p in self.tracked_people.values()])
        
        # Matriz de distancias: calcula la distancia coseno entre cada persona seguida y cada nueva detección.
        # Esta es una operación matricial eficiente.
        distance_matrix = cdist(track_embeddings, embeddings, 'cosine')
        
        matched_indices = set()
        matched_track_ids = set()

        # Algoritmo de asignación (Hungarian podría ser más óptimo, pero greedy es suficiente y más simple)
        # Iterar sobre las detecciones para encontrar el mejor track para cada una.
        for det_idx, (detection, embedding) in enumerate(zip(detections, embeddings)):
            if det_idx in matched_indices:
                continue
            
            # Encontrar el track más cercano a esta detección
            distances = distance_matrix[:, det_idx]
            best_track_idx = np.argmin(distances)
            track_id = track_ids[best_track_idx]

            if distances[best_track_idx] < self.distance_threshold and track_id not in matched_track_ids:
                self.tracked_people[track_id].update(detection, embedding)
                matched_indices.add(det_idx)
                matched_track_ids.add(track_id)
                
        # Registrar nuevas personas para las detecciones no asignadas
        unmatched_detections_indices = set(range(len(detections))) - matched_indices
        for idx in unmatched_detections_indices:
            self._register_new_person(detections[idx], embeddings[idx])
            
        # Incrementar misses para tracks no actualizados
        unmatched_track_ids = set(track_ids) - matched_track_ids
        for track_id in unmatched_track_ids:
            self.tracked_people[track_id].time_since_update += 1

        self._cleanup_stale_tracks()
        return list(self.tracked_people.values())

    def _register_new_person(self, detection, embedding):
        new_id = self.next_person_id
        self.tracked_people[new_id] = TrackedPerson(new_id, detection, embedding)
        self.next_person_id += 1

    def _cleanup_stale_tracks(self):
        stale_ids = [
            pid for pid, person in self.tracked_people.items() 
            if person.time_since_update > self.max_misses
        ]
        for pid in stale_ids:
            del self.tracked_people[pid]