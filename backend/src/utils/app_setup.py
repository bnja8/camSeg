import os
from flask import send_from_directory, Blueprint, request, jsonify, current_app

from ..controllers.face_utils import FaceMeshManager
from ..services import camera_service

# --- Blueprint para Rutas del Frontend ---
# Se agrupan las rutas que sirven páginas HTML en su propio Blueprint para mayor modularidad.
main_bp = Blueprint('main', __name__)

@main_bp.route('/')
def home():
    """Sirve la página de inicio."""
    return send_from_directory(current_app.config['PAGES_FOLDER'], 'home.html')

@main_bp.route('/<string:page_name>')
def serve_page(page_name):
    """
    Sirve dinámicamente cualquier página HTML desde la carpeta de páginas.
    """
    if '..' in page_name or page_name.startswith('/'):
        return "URL no válida", 400

    file_path = os.path.join(current_app.config['PAGES_FOLDER'], f"{page_name}.html")
    if os.path.exists(file_path):
        return send_from_directory(current_app.config['PAGES_FOLDER'], f"{page_name}.html")
    else:
        return "Página no encontrada", 404

# --- Blueprint para Conceptos Matemáticos ---
math_concepts_bp = Blueprint('math_concepts', __name__)

@math_concepts_bp.route('/math/system_vector', methods=['GET'])
def get_system_vector():
    """
    Endpoint de ejemplo que representa el estado del sistema como un vector.
    """
    system_state_vector = [75.5, 50.2, camera_service.get_active_camera_count()]
    return jsonify({
        "description": "Vector de estado del sistema [Uso CPU (%), Uso Memoria (%), Cámaras Activas]",
        "vector": system_state_vector
    })

# --- Manejadores de Ciclo de Vida de la Aplicación ---
def teardown_face_mesh_instance(exception=None):
    """
    Cierra la instancia de FaceMesh del hilo de la petición actual.
    """
    FaceMeshManager.close_thread_instances()

# --- Manejadores de Errores Globales ---
def register_error_handlers(app):
    @app.errorhandler(404)
    def not_found_error(error):
        if request.path.startswith('/api/'):
            return jsonify(error="Recurso no encontrado", message=str(error)), 404
        return "Ruta no encontrada", 404

    @app.errorhandler(400)
    def bad_request_error(error):
        return jsonify(error="Petición incorrecta", message=str(error)), 400

    @app.errorhandler(500)
    def internal_server_error(error):
        app.logger.error(f'Server Error: {error}')
        return jsonify(error="Error interno del servidor", message=str(error)), 500

# --- Rutas para Servir Archivos ---
def register_file_serving_routes(app):
    @app.route('/play/video/<path:filepath>')
    def serve_video(filepath):
        return send_from_directory(app.config['PROJECT_ROOT'], filepath)

    @app.route('/download/video/<path:filepath>')
    def download_video(filepath):
        return send_from_directory(app.config['PROJECT_ROOT'], filepath, as_attachment=True)

    @app.route('/favicon.ico')
    def favicon():
        return send_from_directory(app.config['PUBLIC_FOLDER'], 'favicon.ico', mimetype='image/vnd.microsoft.icon')