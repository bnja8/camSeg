camSeg project (packaged) - v2

Files included:
- app.py               : Flask dashboard and starts camSeg in background
- camSeg.py            : camera loop (MediaPipe) with dedup capture logic
- registro.py          : helper to register person from uploaded image
- reconocimiento/face_utils.py : face vector extraction and capture utils
- conexion.py, database.py : Oracle DB connection and basic queries

Instructions:
1) Install dependencies:
   pip install opencv-python mediapipe numpy flask cx_Oracle pillow imageio imageio-ffmpeg

2) Ensure Oracle Instant Client is installed and available for cx_Oracle,
   and that the DSN in conexion.py is correct.

3) Create DB tables in Oracle (SQLDeveloper) as described in project:
   PERSONA, ROSTRO, HISTORIAL, DESCONOCIDOS

4) Run:
   python app.py

Notes:
- captures folder will be created automatically and saved locally.
- To reload vectors after registering new personnel press 'r' in the camSeg window or use the recargar button.
