# registro.py
import cv2
import numpy as np
from .face_utils import extraer_vector_de_frame, image_bytes_from_bgr
from ..dao import database
from ..services.event_service import Observer, PersonRegistry
from ..services.task_queue_service import Command, task_queue_manager

# Umbral para asociar desconocidos. Puede ser el mismo o diferente al de tiempo real.
UMBRAL_ASOCIACION = 0.40


# --- Patrón de Diseño: Observer ---
# La clase `UnknownAssociationObserver` actúa como un "suscriptor" que "escucha"
# los eventos de registro. Cuando se registra alguien nuevo, su método `update`
# se activa.
class UnknownAssociationObserver(Observer):
    """
    Observador que, al ser notificado de un nuevo registro, crea y encola
    un comando para asociar desconocidos en segundo plano.
    """
    def update(self, subject: PersonRegistry, **kwargs) -> None:
        persona_id = kwargs.get('persona_id')
        vector_nuevo = kwargs.get('vector_nuevo')

        if not persona_id or vector_nuevo is None:
            return

        # --- Patrón Producer-Consumer ---
        # En lugar de ejecutar la tarea pesada aquí, se crea un objeto Command
        # y se añade a la cola de tareas. La API puede responder inmediatamente.
        command = AssociateUnknownsCommand(persona_id, vector_nuevo)
        task_queue_manager.add_task(command)


# --- Patrón de Diseño: Command ---
# La lógica para asociar desconocidos se encapsula en un objeto 'Command'.
# Este objeto contiene todo lo necesario para ejecutar la tarea de forma independiente.
class AssociateUnknownsCommand(Command):
    """Comando para buscar y asociar registros de desconocidos a una nueva persona."""
    def __init__(self, persona_id, vector_nuevo):
        self.persona_id = persona_id
        self.vector_nuevo = vector_nuevo

    def execute(self):
        """Lógica de negocio para buscar y asociar desconocidos."""
        print(f"→ [Command] Ejecutando asociación para Persona ID {self.persona_id}...")
        asociados_count = 0
        try:
            desconocidos = database.obtener_todos_los_desconocidos()
            if not desconocidos:
                return

            vector_nuevo_norm = self.vector_nuevo / (np.linalg.norm(self.vector_nuevo) + 1e-8)
            
            for desc_id, foto_bytes, cod_bytes, fecha_hora in desconocidos:
                if cod_bytes is None or foto_bytes is None:
                    continue

                vector_desconocido = np.frombuffer(cod_bytes, dtype=np.float32)
                if vector_desconocido.size == 0:
                    continue

                vector_desconocido_norm = vector_desconocido / (np.linalg.norm(vector_desconocido) + 1e-8)
                
                L = min(vector_nuevo_norm.shape[0], vector_desconocido_norm.shape[0])
                dist = np.linalg.norm(vector_nuevo_norm[:L] - vector_desconocido_norm[:L])

                if dist < UMBRAL_ASOCIACION:
                    try:
                        database.registrar_rostro(self.persona_id, cod_bytes, foto_bytes)
                        database.registrar_historial(self.persona_id, fecha_hora=fecha_hora)
                        database.eliminar_desconocido(desc_id)
                        asociados_count += 1
                        print(f"✔ [Command] Desconocido ID {desc_id} asociado a Persona ID {self.persona_id}.")
                    except Exception as e:
                        print(f"⚠ [Command] Error asociando desconocido ID {desc_id}: {e}")
            
            if asociados_count > 0:
                print(f"→ [Command] Se asociaron {asociados_count} registros de desconocidos.")
        
        except Exception as e:
            print(f"⚠ [Command] Ocurrió un error durante la asociación: {e}")

def registrar_persona_desde_imagen(bgr_image, nombre, apellido, rol):
    """
    Procesa una imagen, extrae el rostro y utiliza el PersonRegistry para
    registrar a la persona. El registro desencadenará a los observadores suscritos.
    """
    if bgr_image is None:
        raise ValueError("Imagen vacía")
    rgb = cv2.cvtColor(bgr_image, cv2.COLOR_BGR2RGB)
    vec, lm = extraer_vector_de_frame(rgb)
    if vec is None:
        raise ValueError("No se detectó rostro en la imagen.")
    jpg_bytes = image_bytes_from_bgr(bgr_image)

    # Obtener la instancia del registro (Singleton) y registrar a la persona.
    # Esto notificará automáticamente a los observadores (como UnknownAssociationObserver).
    registry = PersonRegistry()
    persona_id = _register_person_and_notify(registry, nombre, apellido, rol, vec, jpg_bytes)
    
    # La función ahora solo se preocupa por el registro y devuelve el ID.
    # La lógica de asociación es manejada por el observador de forma desacoplada.
    # NOTA: El valor de retorno ha cambiado. El código que llama a esta función
    # ya no recibirá `num_asociados`.
    return persona_id

def _register_person_and_notify(registry: PersonRegistry, nombre, apellido, rol, vector, jpg_bytes):
    """Función de ayuda para la lógica de registro y notificación."""
    persona_id = database.registrar_persona(nombre, apellido, rol)
    if isinstance(persona_id, (list, tuple)):
        persona_id = int(persona_id[0])
    else:
        persona_id = int(persona_id)
    
    database.registrar_rostro(persona_id, vector.astype('float32').tobytes(), jpg_bytes)
    
    print(f"✔ Persona ID {persona_id} registrada. Notificando a los suscriptores.")
    registry.notify(persona_id=persona_id, vector_nuevo=vector)
    return persona_id
