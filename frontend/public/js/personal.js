document.addEventListener('DOMContentLoaded', () => {
    const personalGrid = document.getElementById('personal-grid');

    const setupPersonalPage = () => {
        if (!personalGrid) return;

        const loadPersonal = async () => {
            try {
            const response = await fetch('/api/personal');
            if (!response.ok) {
                throw new Error(`Error del servidor: ${response.statusText}`);
            }
            const personal = await response.json();

            personalGrid.innerHTML = ''; // Limpiar el placeholder

            if (personal && personal.length > 0) {
                personal.forEach(persona => {
                    const card = document.createElement('div');
                    card.className = 'personal-card';
                    card.dataset.personId = persona.ID; // Guardar el ID en la tarjeta

                    const img = document.createElement('img');
                    // La API ya devuelve un data URL (base64)
                    img.src = persona.FOTO || '/img/placeholder-avatar.png'; // Usar un placeholder si no hay foto
                    img.alt = `Foto de ${persona.NOMBRE}`;

                    const info = document.createElement('div');
                    info.className = 'personal-info';

                    const nombre = document.createElement('h3');
                    nombre.textContent = `${persona.NOMBRE} ${persona.APELLIDO}`;

                    const rol = document.createElement('p');
                    rol.textContent = persona.ROL;

                    // Crear botón de eliminar
                    const deleteBtn = document.createElement('button');
                    deleteBtn.className = 'delete-btn';
                    deleteBtn.innerHTML = `<span class="material-symbols-outlined">delete</span>`;
                    deleteBtn.title = 'Eliminar persona';

                    info.appendChild(nombre);
                    info.appendChild(rol);
                    card.appendChild(img);
                    card.appendChild(info);
                    card.appendChild(deleteBtn); // Añadir botón a la tarjeta

                    personalGrid.appendChild(card);
                });
            } else {
                personalGrid.innerHTML = '<p>No hay personal registrado en el sistema.</p>';
            }
            } catch (error) {
                console.error('Error al cargar el personal:', error);
                personalGrid.innerHTML = '<p>Error al cargar la lista de personal. Verifique la conexión.</p>';
            }
        };

        const handleDelete = async (e) => {
            const deleteButton = e.target.closest('.delete-btn');
            if (!deleteButton) return;

            const card = deleteButton.closest('.personal-card');
            if (!card) return;

            const personId = card.dataset.personId;
            const personName = card.querySelector('h3').textContent;

            if (confirm(`¿Estás seguro de que quieres eliminar a ${personName}? Esta acción no se puede deshacer.`)) {
                try {
                    const response = await fetch(`/api/personal/${personId}`, {
                        method: 'DELETE',
                    });

                    if (response.ok) {
                        card.style.transition = 'opacity 0.3s ease, transform 0.3s ease';
                        card.style.opacity = '0';
                        card.style.transform = 'scale(0.95)';
                        setTimeout(() => {
                            card.remove();
                            if (personalGrid.children.length === 0) {
                                personalGrid.innerHTML = '<p>No hay personal registrado en el sistema.</p>';
                            }
                        }, 300);
                    } else {
                        const result = await response.json();
                        alert(`Error al eliminar: ${result.error || 'Error desconocido del servidor.'}`);
                    }
                } catch (error) {
                    console.error('Error de red al eliminar persona:', error);
                    alert('Error de conexión. No se pudo eliminar a la persona.');
                }
            }
        };

        personalGrid.addEventListener('click', handleDelete);
        loadPersonal();
    };

    setupPersonalPage();
});