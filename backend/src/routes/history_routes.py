from flask import Blueprint, jsonify, request
from backend.src.services import history_service

history_bp = Blueprint('history', __name__)

@history_bp.route('/history', methods=['GET'])
def get_history():
    """
    Obtiene la SUCESIÓN de eventos del historial.
    Cada evento en la lista es un término de la sucesión H = {h_1, h_2, ..., h_n}
    ordenada por tiempo.
    """
    try:
        # La lógica de negocio se delega completamente al servicio.
        history_events = history_service.get_recent_incidents_with_video()
        return jsonify(history_events)
    except Exception as e:
        # Manejo de errores específico para este blueprint
        return jsonify(error=f"Error al obtener el historial: {str(e)}"), 500

@history_bp.route('/history/stats', methods=['GET'])
def get_history_stats():
    """
    Aplica una SUMATORIA sobre la sucesión de eventos para calcular estadísticas.
    
    Concepto Matemático:
    - Total de Eventos = Σ_{i=1}^{n} 1, donde n es el número total de eventos.
    - Total de Alertas = Σ_{i=1}^{n} f(h_i), donde f(h_i) = 1 si h_i es una alerta, y 0 en otro caso.
    
    Este endpoint demuestra cómo las operaciones de agregación son una aplicación
    directa de las sumatorias sobre una sucesión de datos.
    """
    try:
        stats = history_service.calculate_stats()
        return jsonify({
            "description": "Estadísticas generadas aplicando sumatorias sobre la sucesión de eventos del historial.",
            "total_events": stats.get("total_count", 0),
            "events_by_type": stats.get("by_type", {})
        })
    except Exception as e:
        return jsonify(error=f"Error al calcular estadísticas: {str(e)}"), 500