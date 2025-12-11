import numpy as np

# --- Unidad 4: Sucesiones y Sumatorias ---

def moving_average(points, window_size=5):
    """
    Calcula la media móvil de una sucesión de puntos (vectores).
    Usa una sumatoria para promediar los últimos 'window_size' puntos.
    """
    if not points or window_size <= 0:
        return None
    
    # Tomamos los últimos 'window_size' puntos de la sucesión
    relevant_points = points[-window_size:]
    
    # Sumatoria de los componentes de los vectores
    sum_x = sum(p.x for p in relevant_points)
    sum_y = sum(p.y for p in relevant_points)
    
    count = len(relevant_points)
    
    # El promedio es la sumatoria dividida por el número de elementos
    return np.array([sum_x / count, sum_y / count])

# --- Unidad 4: Vectores ---

class Vector:
    """Clase para representar y operar con vectores en 2D."""
    def __init__(self, x=0, y=0):
        self.coords = np.array([x, y], dtype=float)

    @property
    def x(self):
        return self.coords[0]

    @property
    def y(self):
        return self.coords[1]

    def __repr__(self):
        return f"Vector(x={self.x}, y={self.y})"

    def __add__(self, other):
        """Suma de vectores."""
        return Vector(*(self.coords + other.coords))

    def __sub__(self, other):
        """Resta de vectores."""
        return Vector(*(self.coords - other.coords))

    def __mul__(self, scalar):
        """Multiplicación por un escalar."""
        return Vector(*(self.coords * scalar))

    def magnitude(self):
        """Calcula la magnitud (norma) del vector."""
        return np.linalg.norm(self.coords)

    def distance_to(self, other):
        """Calcula la distancia euclidiana a otro vector."""
        return np.linalg.norm(self.coords - other.coords)

# --- Unidad 4: Matrices y Transformaciones ---

def get_face_alignment_matrix(src_landmarks, target_landmarks):
    """
    Calcula la matriz de transformación afín para alinear un rostro.
    """
    import cv2
    return cv2.getAffineTransform(np.float32(src_landmarks), np.float32(target_landmarks))

def apply_transformation(image, matrix):
    """
    Aplica una matriz de transformación afín a una imagen.
    """
    import cv2
    rows, cols, _ = image.shape
    transformed_image = cv2.warpAffine(image, matrix, (cols, rows))
    return transformed_image