from flask import Blueprint, Response, jsonify
from backend.src.services import camera_service

api_bp = Blueprint('api', __name__)

def gen_frames(camera_id):
    """
    Generador que produce una SUCESIÓN de MATRICES de imagen.
    
    Concepto Matemático:
    El stream de video es una sucesión F = {M_1, M_2, M_3, ...}, donde cada M_t
    es la matriz de píxeles del frame en el instante t. Esta función itera
    sobre esa sucesión y la codifica para su transmisión web.
    """
    while True:
        # El servicio de cámara nos da el siguiente término de la sucesión (el frame más reciente)
        frame_matrix = camera_service.get_latest_frame(camera_id)
        if frame_matrix is None:
            # Podríamos enviar una imagen de "cámara no disponible"
            continue
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame_matrix + b'\r\n')

@api_bp.route('/video_feed/<int:camera_id>')
def video_feed(camera_id):
    """Ruta que sirve el stream de video de una cámara específica."""
    return Response(gen_frames(camera_id), mimetype='multipart/x-mixed-replace; boundary=frame')