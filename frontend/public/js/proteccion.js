document.addEventListener('DOMContentLoaded', () => {
    const recordingsGrid = document.getElementById('recordings-grid');

    const loadRecordings = async () => {
        if (!recordingsGrid) return;

        try {
            const response = await fetch('/api/recordings');
            if (!response.ok) {
                throw new Error(`Error del servidor: ${response.statusText}`);
            }
            const recordings = await response.json();

            recordingsGrid.innerHTML = ''; // Limpiar el placeholder

            if (recordings && recordings.length > 0) {
                recordings.forEach(rec => {
                    const videoCard = document.createElement('div');
                    videoCard.className = 'video-card';

                    const videoLink = document.createElement('a');
                    videoLink.href = rec.url; // URL para ver el video
                    videoLink.target = '_blank'; // Abrir en nueva pestaña

                    const thumbnail = document.createElement('div');
                    thumbnail.className = 'video-thumbnail';
                    thumbnail.innerHTML = `<span class="material-symbols-outlined">videocam</span>`;
                    
                    const info = document.createElement('div');
                    info.className = 'video-info';
                    
                    const title = document.createElement('h4');
                    title.textContent = rec.filename;
                    
                    const details = document.createElement('p');
                    details.textContent = `Cámara: ${rec.camera} | Fecha: ${rec.date}`;

                    info.appendChild(title);
                    info.appendChild(details);
                    videoLink.appendChild(thumbnail);
                    videoLink.appendChild(info);
                    videoCard.appendChild(videoLink);
                    recordingsGrid.appendChild(videoCard);
                });
            } else {
                recordingsGrid.innerHTML = '<p>No hay grabaciones de incidentes disponibles.</p>';
            }

        } catch (error) {
            console.error('Error al cargar las grabaciones:', error);
            recordingsGrid.innerHTML = '<p>Error al cargar las grabaciones. Verifique la conexión.</p>';
        }
    };

    loadRecordings();
});