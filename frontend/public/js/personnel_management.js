document.addEventListener('DOMContentLoaded', () => {
    // --- Elementos del DOM ---
    const personnelList = document.getElementById('personnel-list');
    const noPersonnelMessage = document.getElementById('no-personnel-message');
    const addPersonnelForm = document.getElementById('addPersonnelForm');

    // Modal de edición
    const editModal = document.getElementById('editPersonnelModal');
    const editForm = document.getElementById('editPersonnelForm');
    const closeModalButtons = document.querySelectorAll('.close-button');

    // Elementos para la vista previa de la foto
    const newPersonnelPhotoInput = document.getElementById('newPersonnelPhoto');
    const newPersonnelPhotoPreview = document.getElementById('newPersonnelPhotoPreview');
    const editPersonnelPhotoInput = document.getElementById('editPersonnelPhoto');
    const editPersonnelPhotoPreview = document.getElementById('editPersonnelPhotoPreview');


    // --- Funciones ---

    // Cargar y mostrar la lista de personal
    const loadPersonnel = async () => {
        try {
            // Se añade { cache: 'no-cache' } para asegurar que siempre se obtienen los datos más recientes del servidor,
            // evitando que el navegador muestre una lista obsoleta después de registrar, editar o eliminar a una persona.
            const response = await fetch('/api/personal', { cache: 'no-cache' });
            if (!response.ok) {
                throw new Error('Error al cargar el personal.');
            }
            const personnel = await response.json();

            personnelList.innerHTML = ''; // Limpiar lista actual

            if (personnel.length === 0) {
                if(noPersonnelMessage) noPersonnelMessage.style.display = 'block';
            } else {
                if(noPersonnelMessage) noPersonnelMessage.style.display = 'none';
                personnel.forEach(person => {
                    const personElement = document.createElement('div');
                    personElement.className = 'personnel-item';
                    personElement.dataset.personnelId = person.ID;
                    personElement.dataset.firstName = person.NOMBRE;
                    personElement.dataset.lastName = person.APELLIDO;
                    personElement.dataset.role = person.ROL;

                    // SOLUCIÓN: Se reemplaza el archivo de imagen por un SVG incrustado (Data URI).
                    // Esto elimina la dependencia de un archivo físico y el error 404.
                    const placeholderSvg = 'data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" fill="%238892b0"><circle cx="50" cy="35" r="20"/><path d="M15 95 C 15 70, 85 70, 85 95 Z"/></svg>';
                    const fotoSrc = person.FOTO ? `data:image/jpeg;base64,${person.FOTO}` : placeholderSvg;

                    personElement.innerHTML = `
                        <div class="personnel-photo">
                            <img src="${fotoSrc}" alt="Foto de ${person.NOMBRE}">
                        </div>
                        <div class="personnel-info">
                            <strong>${person.NOMBRE} ${person.APELLIDO}</strong><br>
                            <small>${person.ROL}</small>
                        </div>
                        <div class="personnel-actions">
                            <button class="btn btn-sm edit-personnel-btn" title="Editar Personal"><i data-lucide="pencil"></i></button>
                            <button class="btn btn-sm btn-danger delete-personnel-btn" title="Eliminar"><i data-lucide="trash-2"></i></button>
                        </div>
                    `;
                    personnelList.appendChild(personElement);
                });
            }
            lucide.createIcons(); // Re-renderizar iconos de Lucide
        } catch (error) {
            console.error('Error:', error);
            showNotification(error.message, 'error');
            if(noPersonnelMessage) {
                noPersonnelMessage.style.display = 'block';
                noPersonnelMessage.textContent = 'Error al cargar datos del personal.';
            }
        }
    };

    // Función para recargar los vectores de IA
    const reloadIAVectors = async () => {
        try {
            // Corregir la URL del endpoint para recargar los vectores.
            const response = await fetch('/api/cameras/reload_vectors', { method: 'POST' });
            const result = await response.json();
            if (response.ok) {
                console.log('Señal de recarga de vectores IA enviada.');
                showNotification(result.message, 'info');
            } else {
                throw new Error(result.error || 'No se pudo enviar la señal de recarga.');
            }
        } catch (error) {
            console.error('Error al recargar vectores IA:', error);
            showNotification(error.message, 'error');
        }
    };

    // Función para configurar la vista previa de la foto
    const setupPhotoPreview = (inputElement, previewElement) => {
        inputElement.addEventListener('change', () => {
            const file = inputElement.files[0];
            if (file) {
                previewElement.src = URL.createObjectURL(file);
                previewElement.style.display = 'block';
            } else {
                previewElement.src = '#';
                previewElement.style.display = 'none';
            }
        });
    };


    // --- Manejadores de Eventos ---

    // Registrar nuevo personal
    addPersonnelForm.addEventListener('submit', async (e) => {
        e.preventDefault();

        // Se construye manualmente el objeto FormData para asegurar que las claves ('nombre', 'apellido', 'rol')
        // coincidan exactamente con lo que espera el backend de Flask (request.form.get).
        // Esto soluciona el error 400 (Bad Request) causado por un desajuste en los nombres de los campos.
        const formData = new FormData();
        const nombre = document.getElementById('newPersonnelFirstName').value;
        const apellido = document.getElementById('newPersonnelLastName').value;
        const rol = document.getElementById('newPersonnelRole').value;
        const fotoInput = document.getElementById('newPersonnelPhoto');

        formData.append('nombre', nombre);
        formData.append('apellido', apellido);
        formData.append('rol', rol);
        if (fotoInput.files.length > 0) {
            formData.append('foto', fotoInput.files[0]);
        }

        const submitButton = document.getElementById('addPersonnelSubmit');
        submitButton.disabled = true;
        submitButton.textContent = 'Registrando...';

        try {
            const response = await fetch('/api/personal', { method: 'POST', body: formData });
            const result = await response.json();
            if (!response.ok) throw new Error(result.error || 'Error al registrar personal.');

            showNotification(result.message || 'Personal registrado con éxito.');
            addPersonnelForm.reset();
            newPersonnelPhotoPreview.style.display = 'none'; // Ocultar vista previa
            await loadPersonnel();
            await reloadIAVectors();
        } catch (error) {
            showNotification(error.message, 'error');
        } finally {
            submitButton.disabled = false;
            submitButton.textContent = 'Registrar Personal';
        }
    });

    // Abrir modal de edición o eliminar personal (delegación de eventos)
    personnelList.addEventListener('click', (e) => {
        const editBtn = e.target.closest('.edit-personnel-btn');
        const deleteBtn = e.target.closest('.delete-personnel-btn');

        if (editBtn) {
            const personItem = editBtn.closest('.personnel-item');
            document.getElementById('editPersonnelId').value = personItem.dataset.personnelId;
            document.getElementById('editPersonnelFirstName').value = personItem.dataset.firstName;
            document.getElementById('editPersonnelLastName').value = personItem.dataset.lastName;
            document.getElementById('editPersonnelRole').value = personItem.dataset.role;
            editModal.style.display = 'block';
        }

        if (deleteBtn) {
            const personItem = deleteBtn.closest('.personnel-item');
            const personId = personItem.dataset.personnelId;
            const personName = `${personItem.dataset.firstName} ${personItem.dataset.lastName}`;
            if (confirm(`¿Estás seguro de que quieres eliminar a ${personName}? Esta acción no se puede deshacer.`)) {
                handleDeletePersonnel(personId);
            }
        }
    });

    // Cerrar el modal
    const closeModal = () => {
        editModal.style.display = 'none';
        editPersonnelPhotoPreview.style.display = 'none'; // Ocultar vista previa
        editForm.reset(); // Limpiar el formulario del modal
    };

    closeModalButtons.forEach(button => button.addEventListener('click', closeModal));
    window.addEventListener('click', (e) => {
        if (e.target == editModal) {
            closeModal();
        }
    });

    // Guardar cambios del personal editado
    editForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const personId = document.getElementById('editPersonnelId').value;

        // Construir FormData manualmente para asegurar que las claves son correctas ('nombre', 'apellido', 'rol')
        // y evitar errores 400 por desajuste de nombres de campos.
        const formData = new FormData();
        formData.append('nombre', document.getElementById('editPersonnelFirstName').value);
        formData.append('apellido', document.getElementById('editPersonnelLastName').value);
        formData.append('rol', document.getElementById('editPersonnelRole').value);
        
        const fotoInput = document.getElementById('editPersonnelPhoto');
        if (fotoInput.files.length > 0) {
            formData.append('foto', fotoInput.files[0]);
        }

        try {
            // Se usa POST al endpoint del ID como workaround para enviar FormData, que es problemático con PUT.
            const response = await fetch(`/api/personal/${personId}`, { method: 'POST', body: formData });
            const result = await response.json();
            if (!response.ok) throw new Error(result.error || 'Error al actualizar los datos.');

            showNotification(result.message || 'Datos actualizados con éxito.');
            closeModal();
            await loadPersonnel();
            await reloadIAVectors();
        } catch (error) {
            showNotification(error.message, 'error');
        }
    });

    // Función para manejar la eliminación
    const handleDeletePersonnel = async (personId) => {
        try {
            const response = await fetch(`/api/personal/${personId}`, { method: 'DELETE' });
            const result = await response.json();
            if (!response.ok) throw new Error(result.error || 'Error al eliminar el registro.');

            showNotification(result.message || 'Personal eliminado con éxito.');
            await loadPersonnel();
            await reloadIAVectors();
        } catch (error) {
            showNotification(error.message, 'error');
        }
    };

    // --- Carga Inicial ---
    setupPhotoPreview(newPersonnelPhotoInput, newPersonnelPhotoPreview);
    setupPhotoPreview(editPersonnelPhotoInput, editPersonnelPhotoPreview);
    loadPersonnel();
});