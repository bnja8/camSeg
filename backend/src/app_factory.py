import os
import logging
from flask import Flask
from flask_cors import CORS

# --- Importaciones de la Aplicación ---
from .config import config_by_name
from .utils.app_setup import (
    main_bp,
    math_concepts_bp,
    teardown_face_mesh_instance,
    register_error_handlers,
    register_file_serving_routes
)
from .routes.camera_routes import camera_bp
from .routes.personal_routes import personal_bp
from .routes.history_routes import history_bp
from .routes.incident_routes import incident_bp
from .routes.api_routes import api_bp as video_stream_bp
from .services.event_service import PersonRegistry, IncidentNotifier
from .controllers.registro import UnknownAssociationObserver
from .services.notification_service import ConsoleNotificationObserver, VideoRecordingObserver

def create_app(config_name=None):
    """Crea y configura una instancia de la aplicación Flask."""
    
    if config_name is None:
        config_name = os.environ.get('FLASK_ENV', 'default')
    config_class = config_by_name[config_name]

    # --- Creación de la Instancia de Flask ---
    # Se utiliza `__name__` para que Flask pueda determinar correctamente la ruta raíz
    # de la aplicación. Pasar un string como 'backend' puede fallar si el módulo
    # no se puede resolver a una ruta de archivo específica.
    app = Flask(__name__, static_folder=config_class.PUBLIC_FOLDER, static_url_path='')
    app.config.from_object(config_class)

    if config_name == 'production' and not app.config.get('SECRET_KEY'):
        raise ValueError("No se ha configurado la SECRET_KEY para el entorno de producción.")

    if not os.path.isdir(app.config['PUBLIC_FOLDER']):
        raise RuntimeError(f"La carpeta de archivos públicos no se encuentra en: {app.config['PUBLIC_FOLDER']}")
    if not os.path.isdir(app.config['PAGES_FOLDER']):
        raise RuntimeError(f"La carpeta de páginas no se encuentra en: {app.config['PAGES_FOLDER']}")
    os.makedirs(app.config['CAPTURES_FOLDER'], exist_ok=True)

    logging.basicConfig(level=app.config['LOG_LEVEL'], format='%(asctime)s - %(levelname)s - %(message)s')

    CORS(app)

    # --- Registro de Blueprints ---
    app.register_blueprint(main_bp)
    app.register_blueprint(video_stream_bp, url_prefix='/api')
    app.register_blueprint(camera_bp, url_prefix='/api')
    app.register_blueprint(personal_bp, url_prefix='/api')
    app.register_blueprint(history_bp, url_prefix='/api')
    app.register_blueprint(incident_bp, url_prefix='/api')
    app.register_blueprint(math_concepts_bp, url_prefix='/api')

    # --- Configuración del Patrón Observer ---
    registry = PersonRegistry()
    association_observer = UnknownAssociationObserver()
    registry.subscribe(association_observer)

    incident_notifier = IncidentNotifier()
    incident_notifier.subscribe(ConsoleNotificationObserver())
    incident_notifier.subscribe(VideoRecordingObserver())
 
    # --- Registro de Manejadores de Ciclo de Vida y Errores ---
    app.teardown_appcontext(teardown_face_mesh_instance)
    register_error_handlers(app)
    register_file_serving_routes(app)

    return app