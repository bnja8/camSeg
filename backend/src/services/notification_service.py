# backend/src/services/notification_service.py
from .event_service import Observer
from ..dao import database
from .task_queue_service import Command, task_queue_manager
import imageio
import cv2
import os
from datetime import datetime
import time

def notificar_incidente(tipo_incidente, descripcion, persona_id=None):
    """
    Imprime una notificación de incidente en la consola.
    """
    print("\n" + "="*40)
    print("🚨 ALERTA DE SEGURIDAD (Notificación Local) 🚨")
    print("="*40)
    print(f"  TIPO:        {tipo_incidente}")
    print(f"  DESCRIPCIÓN: {descripcion}")
    if persona_id:
        print(f"  PERSONA ID:  {persona_id}")
    print("="*40 + "\n")

# --- Observadores de Incidentes ---

class ConsoleNotificationObserver(Observer):
    """Observador que imprime una notificación de incidente en la consola."""
    def update(self, subject, **kwargs):
        notificar_incidente(
            tipo_incidente=kwargs.get('incident_type'),
            descripcion=kwargs.get('description'),
            persona_id=kwargs.get('person_id')
        )

class VideoRecordingObserver(Observer):
    """
    Observador que, al ser notificado, encola un comando para grabar
    un clip de video del incidente en segundo plano.
    """
    def update(self, subject, **kwargs):
        camera_id = kwargs.get('camera_id')
        if camera_id is None: return

        # Evitar importación circular en el nivel superior del módulo
        from backend.src.services import camera_service
        from backend.src.controllers import camSeg

        worker = camera_service.camera_pool.get_worker(camera_id)
        if not worker:
            print(f"⚠️ [Observer] No se encontró worker para la cámara {camera_id} para grabar video.")
            return

        command = RecordIncidentVideoCommand(
            camera_id=camera_id,
            context=worker.context,
            incident_type=kwargs.get('incident_type'),
            description=kwargs.get('description'),
            person_id=kwargs.get('person_id'),
            evidencia_foto_bytes=kwargs.get('evidencia_foto_bytes'),
            frame_buffer=kwargs.get('frame_buffer'),
            # Pasar configuraciones estáticas necesarias para el comando
            recordings_folder=camSeg.RECORDINGS_FOLDER,
            project_root=camSeg._PROJECT_ROOT,
            config_ia=camSeg.config_ia
        )
        task_queue_manager.add_task(command)

# --- Comando para Grabación de Video ---

class RecordIncidentVideoCommand(Command):
    """Comando para grabar un clip de video de un incidente y registrarlo en la BD."""
    def __init__(self, camera_id, context, incident_type, description, person_id, evidencia_foto_bytes, frame_buffer, recordings_folder, project_root, config_ia):
        self.camera_id = camera_id
        self.context = context
        self.incident_type = incident_type
        self.description = description
        self.person_id = person_id
        self.evidencia_foto_bytes = evidencia_foto_bytes
        self.frame_buffer = frame_buffer
        self.recordings_folder = recordings_folder
        self.project_root = project_root
        self.config_ia = config_ia

    def execute(self):
        """Lógica de negocio para grabar el video y registrar el incidente."""
        try:
            today_str = datetime.now().strftime('%Y-%m-%d')
            now_str = datetime.now().strftime('%H%M%S')
            cam_folder = os.path.join(self.recordings_folder, today_str, f"CAM_{self.camera_id}")
            os.makedirs(cam_folder, exist_ok=True)
            video_filepath = os.path.join(cam_folder, f"{self.incident_type.upper()}_{now_str}.mp4")

            if not self.frame_buffer: return
            fps = float(self.config_ia["recording_fps"])

            with imageio.get_writer(video_filepath, fps=fps, codec='libx264', quality=8) as writer:
                for frame_bgr in self.frame_buffer:
                    writer.append_data(cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB))
                
                post_event_frames = int(self.config_ia["recording_post_event_seconds"] * fps)
                for _ in range(post_event_frames):
                    with self.context.lock:
                        current_frame_bgr = self.context.output_frame
                    if current_frame_bgr is not None:
                        writer.append_data(cv2.cvtColor(current_frame_bgr, cv2.COLOR_BGR2RGB))
                    time.sleep(1.0 / fps)
            relative_video_path = os.path.relpath(video_filepath, self.project_root).replace('\\', '/')
            database.registrar_incidente(
                tipo_incidente=self.incident_type, descripcion=self.description, persona_id=self.person_id,
                camara=f"CAM_{self.camera_id}", evidencia_foto_bytes=self.evidencia_foto_bytes,
                evidencia_video_path=relative_video_path
            )
            print(f"✅ [Command] Incidente y video grabados para CAM_{self.camera_id}.")
        except Exception as e:
            print(f"❌ [Command] Error durante la grabación del clip: {e}")