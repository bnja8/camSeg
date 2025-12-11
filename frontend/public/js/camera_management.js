document.addEventListener('DOMContentLoaded', () => {
    // --- Elementos del DOM ---
    const cameraListContainer = document.querySelector('.camera-list');
    const notificationsContainer = document.getElementById('camera-notifications');
    const addCameraForm = document.getElementById('addCameraForm');
    const addCameraSubmitBtn = document.getElementById('addCameraSubmit');

    // Modal de edición
    const editModal = document.getElementById('editCameraModal');
    const editForm = document.getElementById('editCameraForm');
    const closeModalButtons = document.querySelectorAll('.modal .close-button');

    // --- Funciones ---

    const showNotification = (message, type = 'success') => {
        const notification = document.createElement('div');
        notification.className = `notification ${type}`;
        notification.textContent = message;
        notificationsContainer.appendChild(notification);
        setTimeout(() => {
            notification.style.opacity = '0';
            setTimeout(() => notification.remove(), 500);
        }, 5000);
    };

    const renderCamera = (camera) => {
        const statusClass = camera.ESTADO === 'ACTIVA' ? 'online' : 'offline';
        const statusTitle = camera.ESTADO === 'ACTIVA' ? 'Activa' : 'Inactiva';
        const previewContent = camera.ESTADO === 'ACTIVA'
            ? `<img src="/api/video_feed/${camera.ID}" alt="preview">`
            : `<div class="camera-preview placeholder"><i data-lucide="video-off"></i></div>`;

        const cameraElement = document.createElement('div');
        cameraElement.className = 'camera-item';
        cameraElement.dataset.cameraId = camera.ID;

        cameraElement.innerHTML = `
            <div class="camera-info">
                <span class="status ${statusClass}" title="${statusTitle}"></span>
                <strong>${camera.NOMBRE}</strong><br>
                <small>${camera.UBICACION || 'Sin ubicación'} | ${camera.FUENTE}</small>
            </div>
            ${previewContent}
            <div class="camera-actions">
                <button class="btn btn-sm edit-camera-btn" title="Editar Cámara"><i data-lucide="pencil"></i></button>
                <button class="btn btn-sm btn-danger delete-camera-btn" title="Eliminar Cámara"><i data-lucide="trash-2"></i></button>
            </div>
        `;
        
        // Guardar datos en el elemento para el modal de edición
        cameraElement.dataset.name = camera.NOMBRE;
        cameraElement.dataset.source = camera.FUENTE;
        cameraElement.dataset.location = camera.UBICACION || '';

        return cameraElement;
    };

    const loadCameras = async () => {
        cameraListContainer.innerHTML = '<p class="empty-state">Cargando cámaras...</p>';
        try {
            const response = await fetch('/api/cameras?include_inactive=true');
            if (!response.ok) throw new Error('No se pudo cargar la lista de cámaras.');
            
            const cameras = await response.json();
            cameraListContainer.innerHTML = '';

            if (cameras.length === 0) {
                cameraListContainer.innerHTML = '<p class="empty-state">No hay cámaras registradas en el sistema.</p>';
                return;
            }

            cameras.forEach(camera => {
                const camElement = renderCamera(camera);
                cameraListContainer.appendChild(camElement);
            });

            lucide.createIcons();

        } catch (error) {
            cameraListContainer.innerHTML = `<p class="empty-state error">${error.message}</p>`;
            showNotification(error.message, 'error');
        }
    };

    // --- Manejadores de Eventos ---

    // Añadir nueva cámara
    addCameraForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const name = document.getElementById('newCameraName').value;
        const source = document.getElementById('newCameraSource').value;
        const location = document.getElementById('newCameraLocation').value;

        if (!name || !source || !location) {
            showNotification('Todos los campos son requeridos.', 'error');
            return;
        }

        addCameraSubmitBtn.disabled = true;
        addCameraSubmitBtn.textContent = 'Guardando...';

        try {
            const response = await fetch('/api/cameras', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ name, source, location })
            });
            const result = await response.json();
            if (!response.ok) throw new Error(result.error || 'Error al añadir la cámara.');

            showNotification(result.message);
            addCameraForm.reset();
            
            // Añadir la nueva cámara a la lista sin recargar toda la página
            const camElement = renderCamera(result.camera);
            cameraListContainer.appendChild(camElement);
            lucide.createIcons();

        } catch (error) {
            showNotification(error.message, 'error');
        } finally {
            addCameraSubmitBtn.disabled = false;
            addCameraSubmitBtn.textContent = 'Probar Conexión y Guardar';
        }
    });

    // Delegación de eventos para Editar y Eliminar
    cameraListContainer.addEventListener('click', (e) => {
        const editBtn = e.target.closest('.edit-camera-btn');
        const deleteBtn = e.target.closest('.delete-camera-btn');
        const cameraItem = e.target.closest('.camera-item');

        if (!cameraItem) return;
        const cameraId = cameraItem.dataset.cameraId;

        // Abrir modal de edición
        if (editBtn) {
            document.getElementById('editCameraId').value = cameraId;
            document.getElementById('editCameraName').value = cameraItem.dataset.name;
            document.getElementById('editCameraSource').value = cameraItem.dataset.source;
            document.getElementById('editCameraLocation').value = cameraItem.dataset.location;
            editModal.style.display = 'block';
        }

        // Eliminar cámara
        if (deleteBtn) {
            if (confirm(`¿Estás seguro de que quieres eliminar la cámara "${cameraItem.dataset.name}"? Esta acción es permanente.`)) {
                handleDeleteCamera(cameraId, cameraItem);
            }
        }
    });

    const handleDeleteCamera = async (cameraId, element) => {
        try {
            const response = await fetch(`/api/cameras/${cameraId}`, { method: 'DELETE' });
            const result = await response.json();
            if (!response.ok) throw new Error(result.error || 'Error al eliminar.');

            showNotification(result.message);
            element.style.transition = 'opacity 0.5s ease';
            element.style.opacity = '0';
            setTimeout(() => element.remove(), 500);

        } catch (error) {
            showNotification(error.message, 'error');
        }
    };

    // Guardar cambios del modal de edición
    editForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const id = document.getElementById('editCameraId').value;
        const name = document.getElementById('editCameraName').value;
        const source = document.getElementById('editCameraSource').value;
        const location = document.getElementById('editCameraLocation').value;

        try {
            const response = await fetch(`/api/cameras/${id}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ name, source, location })
            });
            const result = await response.json();
            if (!response.ok) throw new Error(result.error || 'Error al actualizar.');

            showNotification(result.message);
            closeModal();
            // Recargar la lista para reflejar los cambios (especialmente el reinicio del worker)
            loadCameras();

        } catch (error) {
            showNotification(error.message, 'error');
        }
    });

    // Cerrar el modal
    const closeModal = () => {
        editModal.style.display = 'none';
        editForm.reset();
    };
    closeModalButtons.forEach(button => button.addEventListener('click', closeModal));
    window.addEventListener('click', (e) => {
        if (e.target == editModal) closeModal();
    });

    // --- Carga Inicial ---
    loadCameras();
});