import threading
import time
import cv2
from backend.src.dao import database
from backend.src.controllers import camSeg
from backend.src.controllers.camSeg import CameraContext

# El evento de recarga se define aquí, en el servicio que gestiona los workers.
# Otras partes de la app (como las rutas API) pueden importarlo desde aquí para disparar una recarga.
reload_event = threading.Event()

# --- Patrón de Diseño: Object Pool ---
# Se implementa un 'Pool' para gestionar los 'CameraWorker'. Este patrón es ideal para
# manejar un conjunto de objetos pesados y con estado, como son los procesadores de cámara.
# - Encapsulación: Cada 'CameraWorker' encapsula su propio hilo, evento de parada y recursos.
# - Reutilización: El pool no destruye los workers, los 'libera' (detiene) y los puede
#   'adquirir' (reiniciar) de nuevo, ahorrando costes de inicialización.
# - Gestión Centralizada: El 'CameraWorkerPool' (Singleton) proporciona un único punto
#   de control para todos los workers de la aplicación.

class CameraWorker:
    """
    Encapsula un hilo de procesamiento de cámara, su estado y sus recursos.
    """
    def __init__(self, camera_id, source):
        self.camera_id = camera_id
        self.source = source
        self.thread = None
        self.stop_event = threading.Event()
        self.context = CameraContext()

    def start(self):
        """Inicia el hilo del worker si no está activo."""
        if self.is_active(): return
        self.stop_event.clear()
        try:
            cam_index = int(self.source)
        except (ValueError, TypeError):
            cam_index = self.source
        
        self.thread = threading.Thread(
            target=camSeg.main_loop,
            args=(reload_event, cam_index, self.stop_event, self.camera_id, self.context),
            daemon=True
        )
        self.thread.start()
        print(f"🚀 Worker para la cámara {self.camera_id} iniciado.")

    def stop(self):
        """Detiene el hilo del worker si está activo."""
        if not self.is_active(): return
        self.stop_event.set()
        self.thread.join(timeout=5.0)
        if self.thread.is_alive():
            print(f"⚠️ El worker de la cámara {self.camera_id} no se detuvo en 5 segundos.")
        self.thread = None
        print(f"🛑 Worker para la cámara {self.camera_id} detenido.")

    def is_active(self):
        """Comprueba si el hilo del worker está en ejecución."""
        return self.thread is not None and self.thread.is_alive()

class CameraWorkerPool:
    """Pool Singleton para gestionar todos los CameraWorker de la aplicación."""
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(CameraWorkerPool, cls).__new__(cls)
                cls._instance._pool = {}  # {camera_id: CameraWorker}
        return cls._instance

    def acquire_worker(self, camera_id, source):
        """Obtiene un worker del pool, lo crea si no existe y lo inicia si está inactivo."""
        if camera_id not in self._pool:
            print(f"🏊 [Pool] Creando nuevo worker para cámara {camera_id}.")
            self._pool[camera_id] = CameraWorker(camera_id, source)
        
        worker = self._pool[camera_id]
        if not worker.is_active():
            worker.start()
        else:
            print(f"ℹ️ [Pool] Worker para cámara {camera_id} ya estaba activo.")
        return worker

    def release_worker(self, camera_id):
        """Libera un worker, deteniéndolo y limpiando sus recursos compartidos."""
        worker = self._pool.get(camera_id)
        if worker and worker.is_active():
            print(f"🏊 [Pool] Liberando worker para cámara {camera_id}.")
            worker.stop()
        else:
            print(f"ℹ️ [Pool] Worker para cámara {camera_id} no estaba activo para liberar.")

    def get_worker(self, camera_id):
        """Obtiene un worker del pool por su ID."""
        return self._pool.get(camera_id)

    def get_active_workers(self):
        """Devuelve una lista de todos los workers activos."""
        return [w for w in self._pool.values() if w.is_active()]

# Instancia Singleton del pool que será usada en toda la aplicación.
camera_pool = CameraWorkerPool()

# --- Fachada del Servicio (simplificada gracias al Pool) ---

def start_camera_worker(camera_id, source):
    """Inicia un worker para una cámara usando el pool."""
    camera_pool.acquire_worker(camera_id, source)

def stop_camera_worker(camera_id):
    """Detiene un worker de cámara usando el pool."""
    camera_pool.release_worker(camera_id)

def restart_camera_worker(camera_id):
    """Reinicia el worker de una cámara, útil para aplicar cambios de configuración."""
    print(f"🔄 Reiniciando worker para la cámara {camera_id}...")
    
    try:
        camaras = database.obtener_camaras()
        cam_info = next((c for c in camaras if c['ID'] == camera_id), None)
        if not cam_info:
            print(f"❌ Error al reiniciar: No se encontró la cámara {camera_id} en la BD.")
            return
        source = cam_info['FUENTE']
        stop_camera_worker(camera_id)
        time.sleep(1) # Pausa para asegurar que los recursos (ej. webcam) se liberen.
        start_camera_worker(camera_id, source)
    except Exception as e:
        print(f"❌ Error al obtener datos de la cámara para reiniciar: {e}")

def stop_all_camera_workers():
    """Detiene todos los workers de cámara activos de forma ordenada."""
    print("--- Deteniendo todos los workers de cámaras ---")
    active_workers = camera_pool.get_active_workers()
    if not active_workers:
        print("ℹ️ No hay workers de cámara activos para detener.")
        return
    for worker in active_workers:
        camera_pool.release_worker(worker.camera_id)

def is_worker_active(camera_id):
    """Verifica si el hilo de una cámara está actualmente en ejecución."""
    worker = camera_pool.get_worker(camera_id)
    return worker is not None and worker.is_active()

def start_all_camera_workers():
    """Obtiene todas las cámaras con estado 'ACTIVA' de la BD e inicia sus workers."""
    print("--- Iniciando todos los workers de cámaras activas ---")
    try:
        cameras = [cam for cam in database.obtener_camaras() if cam.get('ESTADO', '').upper() == 'ACTIVA']
        if not cameras:
            print("⚠️ No se encontraron cámaras activas en la base de datos.")
            return
        for cam in cameras:
            start_camera_worker(cam['ID'], cam['FUENTE'])
    except Exception as e:
        print(f"❌ Error crítico al iniciar los workers: {e}")
        print("   Asegúrate de que la conexión a la base de datos es correcta.")

def get_latest_frame(camera_id):
    """
    Obtiene el último frame procesado de una cámara, ya codificado como bytes JPEG.
    Esta función es utilizada por el generador de streaming en api_routes.py.
    """
    worker = camera_pool.get_worker(camera_id)
    if not worker:
        return None

    frame_bytes = None
    with worker.context.lock:
        frame_bgr = worker.context.output_frame
    
    if frame_bgr is not None and frame_bgr.size > 0:
        # Codificar el frame a bytes JPEG para el stream
        ret, buffer = cv2.imencode('.jpg', frame_bgr)
        if ret:
            frame_bytes = buffer.tobytes()
    return frame_bytes

def get_active_camera_count():
    """Cuenta cuántos workers de cámara están actualmente activos."""
    return len(camera_pool.get_active_workers())

def get_all_cameras_config(include_inactive=False):
    """
    Obtiene la configuración de las cámaras desde la base de datos.
    Por defecto, solo devuelve las cámaras activas.
    """
    all_cameras = database.obtener_camaras()
    if include_inactive:
        return all_cameras
    else:
        # Filtra para devolver solo las cámaras cuyo estado es 'ACTIVA'
        return [cam for cam in all_cameras if cam.get('ESTADO', '').upper() == 'ACTIVA']