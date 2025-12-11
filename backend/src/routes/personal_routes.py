from flask import Blueprint, jsonify, request
from backend.src.services import personal_service # Asumimos un servicio para la lógica de personal

personal_bp = Blueprint('personal', __name__)

@personal_bp.route('/personal', methods=['GET', 'POST'])
def handle_personal():
    """Maneja la obtención y creación de registros de personal."""
    if request.method == 'POST':
        # Se modifica para aceptar 'multipart/form-data', que es el estándar para subir archivos.
        # Esto soluciona el error 415 (Unsupported Media Type).
        try:
            # Los campos de texto vienen en request.form
            nombre = request.form.get('nombre')
            apellido = request.form.get('apellido')
            rol = request.form.get('rol')
            # El archivo de imagen viene en request.files
            foto_file = request.files.get('foto')

            new_person = personal_service.create_person(nombre, apellido, rol, foto_file)
            return jsonify(new_person), 201
        except ValueError as e:
            return jsonify(error=str(e)), 400
        except Exception as e:
            return jsonify(error=f"Error interno al crear persona: {str(e)}"), 500
    else:
        # Lógica para obtener toda la lista de personal
        all_personal = personal_service.get_all()
        return jsonify(all_personal)

@personal_bp.route('/personal/<int:person_id>', methods=['POST', 'DELETE'])
def handle_single_person(person_id):
    """
    Maneja la actualización (POST) y eliminación (DELETE) de un registro de personal.
    """
    if request.method == 'POST':
        # Lógica de actualización (usando POST como workaround para PUT con FormData)
        try:
            nombre = request.form.get('nombre')
            apellido = request.form.get('apellido')
            rol = request.form.get('rol')
            foto_file = request.files.get('foto')

            updated = personal_service.update_person(person_id, nombre, apellido, rol, foto_file)
            if updated:
                return jsonify(message=f"Personal con ID {person_id} actualizado correctamente."), 200
            else:
                return jsonify(error=f"No se encontró personal con ID {person_id}."), 404
        except ValueError as e:
            return jsonify(error=str(e)), 400
        except Exception as e:
            return jsonify(error=f"Error interno al actualizar persona: {str(e)}"), 500

    elif request.method == 'DELETE':
        # Lógica de eliminación
        try:
            personal_service.delete_person(person_id)
            return jsonify(message=f"Personal con ID {person_id} eliminado correctamente."), 200
        except ValueError as e:
            return jsonify(error=str(e)), 404
        except Exception as e:
            return jsonify(error=f"Error interno al eliminar personal: {str(e)}"), 500

@personal_bp.route('/personal/<int:person_id>/embedding', methods=['GET'])
def get_person_embedding(person_id):
    """
    Obtiene el VECTOR de características faciales (embedding) de una persona.

    Concepto Matemático:
    Cada rostro se convierte en un vector v ∈ ℝⁿ (ej. n=128 o 512). Este vector
    es una representación numérica en un espacio multidimensional. La comparación
    entre dos vectores (usando distancia coseno o euclidiana) determina si
    pertenecen a la misma persona.

    Este endpoint simula la recuperación de ese vector fundamental para el tracking.
    """
    try:
        embedding_vector = personal_service.get_embedding_by_id(person_id)
        if embedding_vector:
            return jsonify({
                "description": f"Vector de características (embedding) para la persona con ID {person_id}.",
                "vector": embedding_vector
            })
        return jsonify(error="Persona o embedding no encontrado"), 404
    except Exception as e:
        return jsonify(error=f"Error al obtener el embedding: {str(e)}"), 500