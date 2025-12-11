/**
 * Muestra una notificación toast en la esquina superior derecha de la pantalla.
 * Esta función es global y puede ser llamada desde cualquier script.
 * @param {string} message El mensaje a mostrar.
 * @param {string} type El tipo de notificación ('success', 'error', 'info').
 */
function showNotification(message, type = 'success') {
    // Buscar el contenedor de notificaciones, o crearlo si no existe.
    let container = document.getElementById('notification-container');
    if (!container) {
        container = document.createElement('div');
        container.id = 'notification-container';
        document.body.appendChild(container);
    }

    const notification = document.createElement('div');
    // Usar las clases definidas en style.css
    notification.className = `notification-item notification-${type}`;
    notification.textContent = message;

    container.appendChild(notification);

    // La animación CSS se encarga de la entrada y salida, solo lo removemos del DOM al final.
    // Duración total: 0.5s (slideIn) + 4.5s (pausa) + 0.5s (fadeOut) = 5.5s
    setTimeout(() => {
        notification.remove();
    }, 5500);
}

document.addEventListener('DOMContentLoaded', () => {
    // Inicializar iconos de Lucide
    lucide.createIcons();

    // --- GESTIÓN DEL TEMA (CLARO/OSCURO) ---
    const themeToggle = document.getElementById('theme-toggle');
    const currentTheme = localStorage.getItem('theme') || 'dark';

    // Aplicar tema al cargar la página
    if (currentTheme === 'light') {
        document.body.classList.add('light-theme');
        updateThemeIcon(true);
    }

    // Función para cambiar el icono del tema
    function updateThemeIcon(isLight) {
        const icon = isLight ? 'moon' : 'sun';
        themeToggle.innerHTML = `<i data-lucide="${icon}"></i>`;
        lucide.createIcons();
    }

    // Event listener para el botón de cambio de tema
    themeToggle.addEventListener('click', () => {
        const isLight = document.body.classList.toggle('light-theme');
        localStorage.setItem('theme', isLight ? 'light' : 'dark');
        updateThemeIcon(isLight);
    });

    // --- LÓGICA DE LA API (EJEMPLO) ---
    const reloadVectorsBtn = document.getElementById('reload-vectors-btn');
    if (reloadVectorsBtn) {
        reloadVectorsBtn.addEventListener('click', () => {
            fetch('/api/cameras/reload_vectors', { method: 'POST' })
                .then(response => response.json())
                .then(data => {
                    showNotification(data.message || 'Solicitud de recarga enviada.', 'info');
                })
                .catch(error => showNotification('Error al recargar vectores.', 'error'));
        });
    }

    // --- LÓGICA DEL DASHBOARD (CENTRO DE COMANDO) ---
    if (window.location.pathname === '/') {
        loadLiveCameras(); // Cargar cámaras en el dashboard
        loadLiveAlerts(); // Se mantiene la carga de alertas en vivo.
        // Refrescar las alertas cada 10 segundos
        setInterval(loadLiveAlerts, 10000);
    }

    // --- LÓGICA DE LA PÁGINA DE HISTORIAL ---
    if (window.location.pathname === '/historial') {
        loadHistory();
        setupVideoModal();
    }
});

/**
 * Carga las cámaras en vivo desde la API y las renderiza en el grid.
 */
function loadLiveCameras() {
    const grid = document.getElementById('camera-grid-container');
    if (!grid) return;

    grid.innerHTML = '<p class="empty-state">Cargando cámaras...</p>';

    fetch('/api/cameras')
        .then(response => response.json())
        .then(cameras => {
            grid.innerHTML = '';
            if (!cameras || cameras.length === 0) {
                grid.innerHTML = '<p class="empty-state">No se encontraron cámaras activas.</p>';
                return;
            }

            cameras.forEach(camera => {
                const filters = camera.FILTERS || {}; // Fallback a objeto vacío si no vienen filtros

                const camElement = document.createElement('div');
                camElement.className = 'camera-item';
                camElement.id = `camera-${camera.ID}`;
                camElement.innerHTML = `
                    <div class="camera-header">
                        <span class="camera-name">${camera.NOMBRE}</span>
                        <div class="camera-actions-left">
                            <button class="btn btn-sm btn-glass settings-btn" title="Filtros">
                                <i data-lucide="settings-2"></i>
                            </button>
                            <div class="filter-panel">
                                <label class="filter-toggle">
                                    <span>Detección de desconocidos</span>
                                    <div class="switch">
                                        <input type="checkbox" name="detect_unknowns" ${filters.detect_unknowns ? 'checked' : ''}>
                                    </div>
                                </label>
                                <label class="filter-toggle">
                                    <span>Sólo personal registrado</span>
                                    <div class="switch">
                                        <input type="checkbox" name="only_staff" ${filters.only_staff ? 'checked' : ''}>
                                    </div>
                                </label>
                                <label class="filter-toggle">
                                    <span>Detección de merodeo</span>
                                    <div class="switch">
                                        <input type="checkbox" name="detect_loitering" ${filters.detect_loitering ? 'checked' : ''}>
                                    </div>
                                </label>
                                <label class="filter-toggle">
                                    <span>Detección de vehículos</span>
                                    <div class="switch">
                                        <input type="checkbox" name="detect_vehicles" ${filters.detect_vehicles ? 'checked' : ''}>
                                    </div>
                                </label>
                                <label class="filter-toggle">
                                    <span>Reconocimiento de rol</span>
                                    <div class="switch">
                                        <input type="checkbox" name="recognize_role" ${filters.recognize_role ? 'checked' : ''}>
                                    </div>
                                </label>
                            </div>
                        </div>
                    </div>
                    <img src="/api/video_feed/${camera.ID}" alt="Video en vivo de ${camera.NOMBRE}">
                    <div class="recording-indicator">
                        <i data-lucide="dot"></i> Grabando
                    </div>
                    <div class="camera-actions-bottom">
                        <button class="btn btn-sm btn-glass manual-alert-btn">
                            <i data-lucide="siren"></i>
                            <span>Alerta Manual</span>
                        </button>
                        <button class="btn btn-sm btn-glass record-btn" data-state="idle">
                            <i data-lucide="circle"></i>
                            <span>Grabar Manual</span>
                        </button>
                    </div>
                `;
                grid.appendChild(camElement);

                // --- Event Listener para el botón de filtros ---
                const settingsBtn = camElement.querySelector('.settings-btn');
                const filterPanel = camElement.querySelector('.filter-panel');
                settingsBtn.addEventListener('click', (e) => {
                    e.stopPropagation();
                    filterPanel.classList.toggle('visible');
                });

                // --- Event Listeners para los toggles de filtros ---
                const filterToggles = camElement.querySelectorAll('.filter-panel input[type="checkbox"]');
                filterToggles.forEach(toggle => {
                    const parentLabel = toggle.closest('.filter-toggle');

                    // Aplicar clase inicial basada en el estado 'checked' para la carga de la página
                    if (toggle.checked) {
                        parentLabel.classList.add('is-active');
                    }

                    toggle.addEventListener('change', () => {
                        const filterName = toggle.name;
                        const filterValue = toggle.checked;

                        // Actualizar clase visualmente de inmediato para una respuesta rápida
                        parentLabel.classList.toggle('is-active', filterValue);

                        const payload = { [filterName]: filterValue };

                        fetch(`/api/cameras/${camera.ID}/filters`, {
                            method: 'POST',
                            headers: {
                                'Content-Type': 'application/json',
                            },
                            body: JSON.stringify(payload)
                        })
                        .then(response => {
                            if (!response.ok) {
                                // Si la respuesta no es OK, lanzar un error para que lo capture el .catch
                                throw new Error(`Error de API al actualizar el filtro '${filterName}'`);
                            }
                            return response.json();
                        })
                        .then(data => console.log(`Filtro '${filterName}' para cámara ${camera.ID} actualizado.`, data.new_filters))
                        .catch(error => {
                            console.error('Error en la petición de actualización de filtro:', error);
                            // Revertir el estado visual y del checkbox si la API falla
                            toggle.checked = !filterValue;
                            parentLabel.classList.toggle('is-active', !filterValue);
                        });
                    });
                });

                // --- Event Listener para el botón de grabación ---
                const recordBtn = camElement.querySelector('.record-btn');
                recordBtn.addEventListener('click', () => {
                    const currentState = recordBtn.getAttribute('data-state');
                    const icon = recordBtn.querySelector('i');
                    const text = recordBtn.querySelector('span');
                    const indicator = camElement.querySelector('.recording-indicator');

                    if (currentState === 'idle') {
                        recordBtn.setAttribute('data-state', 'recording');
                        recordBtn.classList.add('recording');
                        icon.setAttribute('data-lucide', 'square');
                        text.textContent = 'Detener Grabación';
                        indicator.style.display = 'flex';
                    } else {
                        recordBtn.setAttribute('data-state', 'idle');
                        recordBtn.classList.remove('recording');
                        icon.setAttribute('data-lucide', 'circle');
                        text.textContent = 'Grabar Manual';
                        indicator.style.display = 'none';
                    }
                    lucide.createIcons();
                });
            });

            // Ocultar paneles de filtro si se hace clic fuera
            document.addEventListener('click', (e) => {
                document.querySelectorAll('.filter-panel.visible').forEach(panel => {
                    if (!panel.contains(e.target) && !panel.previousElementSibling.contains(e.target)) {
                        panel.classList.remove('visible');
                    }
                });
            });

            lucide.createIcons();
        })
        .catch(error => {
            console.error('Error al cargar las cámaras:', error);
            grid.innerHTML = '<p class="empty-state" style="color: var(--danger);">Error al cargar las cámaras.</p>';
        });
}

/**
 * Carga las alertas activas desde la API y las muestra en la lista.
 */
function loadLiveAlerts() {
    const container = document.getElementById('live-alerts-container');
    if (!container) return;

    fetch('/api/incidents')
        .then(response => response.json())
        .then(data => {
            // --- INICIO DE LA LÓGICA DE FILTRADO ---
            const uniqueAlerts = new Set();
            const filteredData = [];

            // Procesar en orden inverso para mantener la alerta más reciente de un grupo de duplicados
            for (const alert of data.reverse()) {
                let uniqueKey;
                const description = alert.DESCRIPCION || '';
                const type = alert.TIPO_INCIDENTE || '';

                // Crear una clave única para incidentes de merodeo basados en Track ID
                const match = description.match(/Track ID (\d+)/);
                if (type.toUpperCase().includes('MERODEO') && match) {
                    uniqueKey = `merodeo-track-${match[1]}`;
                } else {
                    // Para otras alertas, usar su propio ID como clave única
                    uniqueKey = `id-${alert.ID}`;
                }

                if (!uniqueAlerts.has(uniqueKey)) {
                    uniqueAlerts.add(uniqueKey);
                    filteredData.push(alert);
                }
            }
            // Revertir de nuevo para mostrar en orden cronológico (el más nuevo arriba)
            const finalData = filteredData.reverse();
            // --- FIN DE LA LÓGICA DE FILTRADO ---

            container.innerHTML = ''; // Limpiar alertas antiguas
            if (!finalData || finalData.length === 0) {
                container.innerHTML = '<p class="empty-state">No hay alertas nuevas.</p>';
                return;
            }

            finalData.forEach(alert => {
                const alertElement = document.createElement('div');
                const alertType = alert.TIPO_INCIDENTE || 'Alerta';
                const level = (alertType.includes('SOSPECHOSA') || alertType.includes('ROSTRO')) ? 'critical' : 'medium';

                alertElement.className = `alert-item ${level}`;
                alertElement.innerHTML = `
                    <div class="alert-icon"><i data-lucide="${getIncidentIcon(alertType)}"></i></div>
                    <div class="alert-details">
                        <strong>[${alertType.toUpperCase()}]</strong>
                        <p>${alert.DESCRIPCION || 'Sin descripción'} - ${new Date(alert.FECHA_HORA).toLocaleTimeString()}</p>
                    </div>
                    <div class="alert-actions">
                        <button class="btn btn-sm confirm-alert-btn" data-id="${alert.ID}">Confirmar</button>
                        ${level === 'critical' ? '<button class="btn btn-sm btn-danger">Escalar</button>' : ''}
                    </div>
                `;
                container.appendChild(alertElement);
            });

            // Añadir listeners a los nuevos botones de "Confirmar"
            container.querySelectorAll('.confirm-alert-btn').forEach(button => {
                button.addEventListener('click', (e) => {
                    const incidentId = e.currentTarget.dataset.id;
                    confirmAlert(incidentId, e.currentTarget);
                });
            });

            lucide.createIcons();
        })
        .catch(error => console.error('Error al cargar alertas:', error));
}

function confirmAlert(incidentId, button) {
    button.disabled = true;
    button.innerHTML = '<i data-lucide="loader-2" class="spin"></i>';
    lucide.createIcons();

    fetch(`/api/incidents/${incidentId}/confirm`, { method: 'POST' })
        .then(response => {
            if (!response.ok) throw new Error('Fallo al confirmar la alerta.');
            return response.json();
        })
        .then(data => {
            console.log(data.message);
            const alertItem = button.closest('.alert-item');
            if (alertItem) {
                alertItem.style.transition = 'opacity 0.5s ease';
                alertItem.style.opacity = '0';
                setTimeout(() => alertItem.remove(), 500);
            }
        })
        .catch(error => {
            console.error('Error:', error);
            button.disabled = false;
            button.textContent = 'Error';
            setTimeout(() => { button.textContent = 'Confirmar'; }, 2000);
        });
}

function getIncidentIcon(type) {
    const upperType = type.toUpperCase();
    if (upperType.includes('MERODEO')) return 'person-standing';
    if (upperType.includes('SOSPECHOSA')) return 'alert-triangle';
    if (upperType.includes('ROSTRO')) return 'user-x';
    if (upperType.includes('CARRERA')) return 'run';
    return 'siren';
}

/**
 * Carga el historial de incidentes desde la API y lo renderiza.
 */
function loadHistory() {
    const container = document.getElementById('history-list-container');
    if (!container) return;

    container.innerHTML = '<p class="empty-state">Cargando historial...</p>';

    fetch('/api/history')
        .then(response => response.json())
        .then(data => {
            container.innerHTML = '';
            if (!data || data.length === 0) {
                container.innerHTML = '<p class="empty-state">No hay eventos en el historial.</p>';
                return;
            }

            data.forEach(item => {
                // Solo mostrar items que tengan evidencia en video
                if (!item.EVIDENCIA_VIDEO) return;

                const videoPath = item.EVIDENCIA_VIDEO.trim(); // Usar la ruta completa relativa desde la DB
                const videoFilename = videoPath.split(/[\\/]/).pop(); // Obtener solo el nombre para mostrar

                const itemElement = document.createElement('div');
                itemElement.className = 'history-item';
                itemElement.innerHTML = `
                    <div class="history-icon"><i data-lucide="${getIncidentIcon(item.TIPO_INCIDENTE)}"></i></div>
                    <div class="history-details">
                        <strong>${videoFilename}</strong>
                        <small>Cámara: ${item.CAMARA || 'N/A'} | Fecha: ${new Date(item.FECHA_HORA).toLocaleString()}</small>
                    </div>
                    <div class="history-actions">
                        <button class="btn btn-sm play-video-btn" title="Reproducir" data-video-path="${videoPath}"><i data-lucide="play-circle"></i></button>
                        <a href="/download/video/${videoPath}" class="btn btn-sm" title="Descargar"><i data-lucide="download"></i></a>
                    </div>
                `;
                container.appendChild(itemElement);
            });

            lucide.createIcons();
        })
        .catch(error => {
            console.error('Error al cargar el historial:', error);
            container.innerHTML = '<p class="empty-state" style="color: var(--danger);">Error al cargar el historial.</p>';
        });
}

/**
 * Configura la funcionalidad del modal de video.
 */
function setupVideoModal() {
    const modal = document.getElementById('video-modal');
    const closeBtn = document.getElementById('modal-close-btn');
    const videoPlayer = document.getElementById('modal-video-player');
    const historyContainer = document.getElementById('history-list-container');

    if (!modal || !closeBtn || !videoPlayer || !historyContainer) return;

    // Cerrar el modal
    const closeModal = () => {
        modal.style.display = 'none';
        videoPlayer.pause();
        videoPlayer.src = ''; // Limpiar la fuente
    };

    closeBtn.onclick = closeModal;
    window.onclick = (event) => {
        if (event.target == modal) {
            closeModal();
        }
    };

    // Abrir el modal al hacer clic en un botón de reproducción
    historyContainer.addEventListener('click', (event) => {
        const playButton = event.target.closest('.play-video-btn');
        if (playButton) {
            const path = playButton.dataset.videoPath;
            if (path) {
                videoPlayer.src = `/play/video/${path}`;
                modal.style.display = 'block';
                videoPlayer.play().catch(e => console.error("Error al reproducir video:", e));
            }
        }
    });
}