import os
import logging

# --- Configuración Centralizada y Robusta ---
# Se utiliza una clase de configuración para centralizar todos los parámetros,
# mejorando la modularidad y facilitando la gestión de diferentes entornos (dev, prod, test).
class Config:
    """Clase de configuración base para la aplicación Flask."""
    SECRET_KEY = os.environ.get('SECRET_KEY', 'camseg_secret_key_default')
    # La ruta a la raíz del proyecto se calcula desde la ubicación de este archivo.
    PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
    PUBLIC_FOLDER = os.path.join(PROJECT_ROOT, 'frontend', 'public')
    PAGES_FOLDER = os.path.join(PROJECT_ROOT, 'frontend', 'pages')
    CAPTURES_FOLDER = os.path.join(PROJECT_ROOT, 'captures')
    DEBUG = False
    TESTING = False
    LOG_LEVEL = logging.INFO

class DevelopmentConfig(Config):
    """Configuración para el entorno de desarrollo."""
    DEBUG = True
    LOG_LEVEL = logging.DEBUG

class ProductionConfig(Config):
    """Configuración para el entorno de producción."""
    SECRET_KEY = os.environ.get('SECRET_KEY')

config_by_name = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}