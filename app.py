import atexit

# --- Importaciones de la Aplicación ---
from backend.src.services import camera_service
from backend.src.services.task_queue_service import task_queue_manager
from backend.src.app_factory import create_app

# --- Arranque de la Aplicación ---
if __name__ == '__main__':
    app = create_app()
    
    # --- Arranque de Servicios de Fondo ---
    task_queue_manager.start()

    if app.config['DEBUG']:
        print("🚀 [Modo Desarrollo] Iniciando webcam local (Cámara 0)...")
        camera_service.start_camera_worker(camera_id=0, source='0')

    camera_service.start_all_camera_workers()

    # --- Registro de Apagado Ordenado (Graceful Shutdown) ---
    def on_shutdown():
        print("\n--- Iniciando apagado ordenado de servicios ---")
        camera_service.stop_all_camera_workers()
        task_queue_manager.stop()
        print("--- Servicios detenidos. Saliendo. ---")
    atexit.register(on_shutdown)
    
    app.logger.info(f"Iniciando servidor en http://0.0.0.0:5000")
    app.run(host='0.0.0.0', port=5000, use_reloader=False)
