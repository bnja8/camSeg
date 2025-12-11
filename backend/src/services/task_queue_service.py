# backend/src/services/task_queue_service.py
import queue
import threading
from abc import ABC, abstractmethod

import os
# --- Patrón de Diseño: Command y Producer-Consumer ---
# Se define un sistema de cola de tareas para ejecutar trabajos pesados en segundo plano.
#
# 1. Command: Cada tarea se encapsula en un objeto 'Command'. Esto permite tratar
#    las operaciones como objetos que se pueden encolar y pasar.
# 2. Producer-Consumer:
#    - El 'Productor' (ej. un observador de eventos) crea un comando y lo añade a la cola.
#    - El 'Consumidor' (un pool de workers) saca comandos de la cola y los ejecuta en paralelo.
#
# Esto desacopla la invocación de la tarea de su ejecución, haciendo que la aplicación
# principal (ej. las respuestas de la API) sea mucho más rápida y responsiva.

class Command(ABC):
    """Interfaz para un comando ejecutable."""
    @abstractmethod
    def execute(self):
        pass

class TaskQueue:
    """
    Gestiona una cola de tareas y un pool de workers para procesarlas en paralelo.
    Implementado como un Singleton para asegurar una única cola en toda la app.
    """
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(TaskQueue, cls).__new__(cls)
                cls._instance._initialized = False
        return cls._instance

    def __init__(self, num_workers=None):
        if self._initialized:
            return
        
        if num_workers is None:
            # Un buen valor por defecto es 2 workers por núcleo de CPU, ideal para tareas con I/O.
            # Se asegura un mínimo de 2 workers.
            num_workers = max(2, (os.cpu_count() or 1) * 2)

        self._task_queue = queue.Queue()
        self._num_workers = num_workers
        self._worker_threads = []
        self._stop_event = threading.Event()
        self._initialized = True
        print(f"🔧 [TaskQueue] Inicializado para {self._num_workers} workers.")

    def add_task(self, command: Command):
        """Añade un nuevo comando a la cola de tareas (Productor)."""
        print(f"📥 [TaskQueue] Tarea '{command.__class__.__name__}' encolada.")
        self._task_queue.put(command)

    def _worker(self):
        """El método del consumidor que se ejecuta en un hilo de fondo."""
        thread_name = threading.current_thread().name
        print(f"👷 [{thread_name}] Worker iniciado. Esperando tareas...")
        while not self._stop_event.is_set():
            try:
                # El timeout permite que el bucle verifique el _stop_event periódicamente.
                command = self._task_queue.get(timeout=1)
                
                print(f"⚙️  [{thread_name}] Procesando tarea '{command.__class__.__name__}'...")
                command.execute()
                self._task_queue.task_done()
                print(f"👍 [{thread_name}] Tarea '{command.__class__.__name__}' completada.")
            except queue.Empty:
                # Esto es normal, simplemente significa que la cola está vacía.
                continue
            except Exception as e:
                print(f"❌ [{thread_name}] Error ejecutando tarea: {e}")
        print(f"🛑 [{thread_name}] Worker detenido.")

    def start(self):
        """Inicia el pool de hilos de workers."""
        if not self._worker_threads and not self._stop_event.is_set():
            self._stop_event.clear()
            for i in range(self._num_workers):
                thread = threading.Thread(target=self._worker, daemon=True, name=f"TaskWorker-{i+1}")
                thread.start()
                self._worker_threads.append(thread)
            print(f"🚀 [TaskQueue] Pool de {self._num_workers} workers iniciado.")

    def stop(self):
        """Detiene todos los hilos de workers de forma ordenada."""
        if not self._worker_threads: return
        
        print("⏳ [TaskQueue] Esperando que se completen las tareas en cola...")
        self._task_queue.join() # Bloquea hasta que todas las tareas sean procesadas (task_done).
        
        print("🛑 [TaskQueue] Enviando señal de parada a los workers...")
        self._stop_event.set()
        
        for thread in self._worker_threads:
            thread.join(timeout=2.0)
        
        self._worker_threads = []
        print("✅ [TaskQueue] Todos los workers detenidos.")

# Instancia Singleton que será usada en toda la aplicación
task_queue_manager = TaskQueue()