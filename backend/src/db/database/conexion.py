# conexion.py
import cx_Oracle
from contextlib import contextmanager

class Conexion:
    def __init__(self, user="poo", password="123", dsn="localhost:1521/xe"):
        self.user = user
        self.password = password
        self.dsn = dsn

    @contextmanager
    def get_connection(self):
        conn = None
        try:
            conn = cx_Oracle.connect(self.user, self.password, self.dsn)
            yield conn
        except Exception as e:
            print(f"❌ Error en operación con Oracle: {e}")
            raise
        finally:
            if conn:
                conn.close()
