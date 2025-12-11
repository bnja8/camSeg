document.addEventListener('DOMContentLoaded', () => {

    // --- Funciones de la API ---

    const api = {
        getStatus: () => fetch('/api/status'),
        getIncidents: () => fetch('/api/incidentes'),
        getCameras: () => fetch('/api/cameras'),
        registrar: (formData) => fetch('/api/registrar', {
            method: 'POST',
            body: formData,
        }),
        recargar: () => fetch('/api/recargar', {
            method: 'POST'
        }),
    };

    // --- Lógica de UI ---

    // Se obtienen los elementos aquí para poder comprobar si existen en la página actual
    const messageContainer = document.getElementById('message-container');
    const totalPersonasEl = document.getElementById('total-personas-value');
    const incidentList = document.getElementById('incident-list');

    const showMessage = (text, type = 'success') => {
        // Si el contenedor de mensajes no existe en la página actual (como en home.html),
        // usar un alert como fallback para no romper el script.
        if (!messageContainer) {
            alert(text);
            return;
        }
        messageContainer.textContent = text;
        messageContainer.className = `message-box ${type}`;
        messageContainer.style.display = 'block';
        setTimeout(() => {
            messageContainer.style.display = 'none';
        }, 5000);
    };

    // --- Carga de Datos Inicial ---

    const loadInitialData = async () => {
        try {
            // Cargar total de personas
            if (totalPersonasEl) {
                const statusRes = await api.getStatus();
                if (statusRes.ok) {
                    const data = await statusRes.json();
                    totalPersonasEl.textContent = data.total_personas;
                } else {
                    totalPersonasEl.textContent = 'Error';
                }
            }

            // Cargar incidentes recientes
            if (incidentList) {
                const incidentsRes = await api.getIncidents();
                if (incidentsRes.ok) {
                    const incidents = await incidentsRes.json();
                    renderIncidents(incidents);
                } else {
                    renderIncidents([]);
                }
            }

        } catch (error) {
            console.error('Error al cargar datos iniciales:', error);
            if (totalPersonasEl) totalPersonasEl.textContent = 'Error';
            if (incidentList) renderIncidents([]);
        }
    };
    
    const renderIncidents = (incidents) => {
        if (!incidentList) return; // Salir si la lista no existe en esta página
        incidentList.innerHTML = ''; // Limpiar lista
        if (incidents && incidents.length > 0) {
            incidents.forEach(inc => {
                const li = document.createElement('li');
                const fecha = new Date(inc.FECHA_HORA).toLocaleString();
                li.innerHTML = `<strong>[${inc.TIPO_INCIDENTE}]</strong> ${inc.DESCRIPCION}<br><small>${fecha}</small>`;
                incidentList.appendChild(li);
            });
        } else {
            const li = document.createElement('li');
            li.className = 'placeholder';
            li.textContent = 'No hay incidentes recientes.';
            incidentList.appendChild(li);
        }
    };


    // --- Event Listeners ---

    // Lógica para el formulario de registro (solo si existe en la página)
    const registroForm = document.getElementById('registro-form');
    if (registroForm) {
        const fileInput = document.getElementById('foto');
        const fileNameEl = document.getElementById('file-name');
        const submitBtn = registroForm.querySelector('.btn-submit');
        const btnText = submitBtn.querySelector('.btn-text');
        const spinner = submitBtn.querySelector('.spinner');

        const setLoading = (isLoading) => {
            if (isLoading) {
                btnText.style.display = 'none';
                spinner.style.display = 'block';
                submitBtn.disabled = true;
            } else {
                btnText.style.display = 'inline';
                spinner.style.display = 'none';
                submitBtn.disabled = false;
            }
        };

        fileInput.addEventListener('change', () => {
            if (fileInput.files.length > 0) {
                fileNameEl.textContent = fileInput.files[0].name;
            } else {
                fileNameEl.textContent = 'Subir Foto (JPG/PNG)';
            }
        });

        registroForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            setLoading(true);

            const formData = new FormData(registroForm);
            
            try {
                const response = await api.registrar(formData);
                const result = await response.json();

                if (response.ok) {
                    showMessage(result.message, 'success');
                    registroForm.reset();
                    fileNameEl.textContent = 'Subir Foto (JPG/PNG)';
                    loadInitialData(); // Recargar datos para actualizar el contador
                } else {
                    showMessage(result.error || 'Ocurrió un error desconocido.', 'error');
                }
            } catch (error) {
                showMessage('Error de conexión al registrar.', 'error');
                console.error('Error en el formulario de registro:', error);
            } finally {
                setLoading(false);
            }
        });
    }

    // Lógica para el botón de recargar (solo si existe)
    const recargarBtn = document.getElementById('recargar-btn');
    if (recargarBtn) {
        recargarBtn.addEventListener('click', async () => {
            try {
                const response = await api.recargar();
                const result = await response.json();
                if (response.ok) {
                    showMessage(result.message, 'success');
                }
            } catch (error) {
                showMessage('Error de conexión al recargar.', 'error');
                console.error('Error al recargar vectores:', error);
            }
        });
    }

    // --- Lógica para mostrar cámaras (en páginas como proteccion.html) ---
    // La lógica para mostrar las cámaras en el dashboard principal
    // ha sido centralizada en `command_center.js`.
    // Se ha eliminado el código redundante de este archivo.

    // Cargar datos al iniciar la página
    loadInitialData();
});
