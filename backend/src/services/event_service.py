# backend/src/services/event_service.py
from abc import ABC, abstractmethod
from typing import List

# --- Patrón de Diseño: Observer (Observador) ---
# Este patrón define una dependencia de uno a muchos entre objetos, de modo que
# cuando un objeto (el Sujeto) cambia de estado, todos sus dependientes (los
# Observadores) son notificados y actualizados automáticamente.

class Observer(ABC):
    """
    La interfaz del Observador declara el método de actualización, utilizado por los sujetos.
    """
    @abstractmethod
    def update(self, subject: 'Subject', **kwargs) -> None:
        """
        Recibe la actualización del sujeto con datos del evento.
        """
        pass

class Subject(ABC):
    """
    La interfaz del Sujeto declara un conjunto de métodos para gestionar suscriptores.
    """
    @abstractmethod
    def subscribe(self, observer: Observer) -> None:
        """Añade un observador al sujeto."""
        pass

    @abstractmethod
    def unsubscribe(self, observer: Observer) -> None:
        """Elimina un observador del sujeto."""
        pass

    @abstractmethod
    def notify(self, **kwargs) -> None:
        """Notifica a todos los observadores sobre un evento."""
        pass

class PersonRegistry(Subject):
    """
    Sujeto Concreto y Singleton. Notifica a los observadores cuando se registra una nueva persona.
    El uso del patrón Singleton asegura que haya una única fuente de eventos de registro en toda la app.
    """
    _observers: List[Observer] = []
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(PersonRegistry, cls).__new__(cls)
        return cls._instance

    def subscribe(self, observer: Observer) -> None:
        print(f"ℹ️  [Event] Suscribiendo observador: {observer.__class__.__name__}")
        self._observers.append(observer)

    def unsubscribe(self, observer: Observer) -> None:
        self._observers.remove(observer)

    def notify(self, **kwargs) -> None:
        """Dispara la actualización en cada suscriptor."""
        print(f"ℹ️  [Event] Notificando a {len(self._observers)} observadores...")
        for observer in self._observers:
            # La lógica del observador puede ser pesada, idealmente se ejecutaría en un hilo/tarea aparte.
            observer.update(self, **kwargs)

# --- New Subject for Incidents ---
class IncidentNotifier(Subject):
    """
    Sujeto Concreto y Singleton. Notifica a los observadores cuando se detecta un incidente.
    """
    _observers: List[Observer] = []
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(IncidentNotifier, cls).__new__(cls)
        return cls._instance

    def subscribe(self, observer: Observer) -> None:
        print(f"ℹ️  [Event] Suscribiendo observador de incidentes: {observer.__class__.__name__}")
        self._observers.append(observer)

    def unsubscribe(self, observer: Observer) -> None:
        self._observers.remove(observer)

    def notify(self, **kwargs) -> None:
        """Dispara la actualización en cada suscriptor."""
        print(f"ℹ️  [Event] Notificando incidente a {len(self._observers)} observadores...")
        for observer in self._observers:
            observer.update(self, **kwargs)