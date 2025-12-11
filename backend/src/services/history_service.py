from backend.src.dao import database

def get_recent_incidents_with_video(limit=100):
    """
    Obtiene los incidentes recientes que tienen evidencia en video.
    Esta es la lógica de negocio para la página de historial.
    """
    return database.obtener_incidentes_recientes(limit, solo_con_video=True)

def get_paginated_history(page, per_page):
    """
    Obtiene una página de eventos del historial.
    La lógica de paginación se delega a la capa de acceso a datos (DAO).
    """
    return database.obtener_historial_paginado(page, per_page)

def calculate_stats():
    """
    Calcula estadísticas agregadas sobre los eventos del sistema.
    - total_count: Suma de todos los avistamientos en HISTORIAL.
    - by_type: Conteo de incidentes por tipo desde la tabla INCIDENTES.
    """
    total_events = database.contar_eventos_historial()
    incidents_by_type = database.contar_incidentes_por_tipo()

    return {
        "total_count": total_events,
        "by_type": incidents_by_type
    }