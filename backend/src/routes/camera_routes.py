from flask import Blueprint, jsonify, request
from backend.src.services import camera_service
# Importamos el evento compartido para poder dispararlo desde un endpoint.
from backend.src.services.camera_service import reload_event

camera_bp = Blueprint('camera', __name__)

@camera_bp.route('/cameras', methods=['GET'])
def get_cameras():
    """Obtiene la lista de todas las cámaras configuradas en el sistema."""
    try:
        # Leer el parámetro 'include_inactive' de la URL. Si no está, es False.
        include_inactive = request.args.get('include_inactive', 'false').lower() == 'true'
        cameras = camera_service.get_all_cameras_config(include_inactive=include_inactive)
        return jsonify(cameras)
    except Exception as e:
        return jsonify(error=f"Error al obtener las cámaras: {str(e)}"), 500

@camera_bp.route('/cameras/<int:camera_id>/frame_matrix_info', methods=['GET'])
def get_frame_matrix_info(camera_id):
    """
    Obtiene información sobre la MATRIZ que representa un frame de video.

    Concepto Matemático:
    Un frame de video es una matriz tridimensional de tamaño (alto x ancho x canales).
    - alto: número de filas de píxeles.
    - ancho: número de columnas de píxeles.
    - canales: 3 (para R, G, B).
    Todas las operaciones de visión por computadora (detección, transformaciones)
    son operaciones matriciales sobre estos datos.
    """
    try:
        info = camera_service.get_camera_frame_dimensions(camera_id)
        if info:
            return jsonify({
                "description": f"Dimensiones de la matriz de frame para la cámara {camera_id} (alto, ancho, canales).",
                "matrix_dimensions": info
            })
        return jsonify(error="Cámara no encontrada o inactiva"), 404
    except Exception as e:
        return jsonify(error=f"Error al obtener la información del frame: {str(e)}"), 500

@camera_bp.route('/cameras/reload_vectors', methods=['POST'])
def reload_vectors():
    """
    Dispara un evento para que todos los workers de cámara recarguen los
    vectores de rostros desde la base de datos.
    Esto es útil después de registrar nuevo personal.
    """
    try:
        print("ℹ️  Solicitud de recarga de vectores recibida a través de la API.")
        reload_event.set() # Dispara el evento que los hilos de camSeg están escuchando.
        return jsonify(message="Solicitud de recarga de vectores enviada a todos los workers."), 200
    except Exception as e:
        return jsonify(error=f"Error al solicitar la recarga de vectores: {str(e)}"), 500