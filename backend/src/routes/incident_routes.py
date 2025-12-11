from flask import Blueprint, jsonify, request
from backend.src.dao import database

incident_bp = Blueprint('incident', __name__)

@incident_bp.route('/incidents', methods=['GET'])
def get_incidents():
    """
    Obtiene los incidentes más recientes.
    """
    try:
        limite = request.args.get('limit', 20, type=int)
        incidents = database.obtener_incidentes_recientes(limite)
        return jsonify(incidents)
    except Exception as e:
        return jsonify(error=f"Error al obtener los incidentes: {str(e)}"), 500

@incident_bp.route('/incidents/<int:incident_id>/status', methods=['PATCH'])
def update_incident_status(incident_id):
    """
    Actualiza el estado de un incidente (ej. 'NUEVO' -> 'VISTO').
    """
    data = request.get_json()
    new_status = data.get('status')

    if not new_status:
        return jsonify(error="El campo 'status' es requerido."), 400

    try:
        if database.actualizar_estado_incidente(incident_id, new_status):
            return jsonify(message=f"Estado del incidente {incident_id} actualizado a '{new_status}'."), 200
        return jsonify(error=f"No se encontró el incidente con ID {incident_id}."), 404
    except Exception as e:
        return jsonify(error=f"Error al actualizar el incidente: {str(e)}"), 500

@incident_bp.route('/incidents/<int:incident_id>/confirm', methods=['POST'])
def confirm_incident(incident_id):
    """
    Confirma un incidente, cambiando su estado a 'VISTO'.
    Este es un atajo para PATCH /incidents/<id>/status con { "status": "VISTO" }.
    """
    try:
        if database.actualizar_estado_incidente(incident_id, 'VISTO'):
            return jsonify(message=f"Incidente {incident_id} confirmado."), 200
        return jsonify(error=f"No se encontró el incidente con ID {incident_id}."), 404
    except Exception as e:
        return jsonify(error=f"Error al confirmar el incidente: {str(e)}"), 500