"""Verdad-terreno de un video real: que incidentes ocurren y cuando (anotados por ustedes).

Formato del archivo .json (ver datos/plantilla_anotaciones.json):
    {
      "nombre": "E4_persona_y_aplauso",
      "duracion": 60,
      "incidentes": [
        {"inicio": 25, "fin": 31, "severidad": "ALTA", "descripcion": "Persona visible y aplausos"}
      ]
    }
- Tiempos en segundos desde el inicio del video.
- `severidad` es la MINIMA esperada: "MEDIA" o "ALTA".
- Una persona sola (BAJA) NO es incidente. Si el escenario no tiene incidentes: "incidentes": [].

Probar solo este modulo:   python -m minisoc.anotaciones
"""
import json

from .metricas import NIVELES
from .utilidades import guardar_txt


class Anotaciones:
    """Misma interfaz que Escenario para Metricas.linea_tiempo: duracion, segmentos, incidentes."""

    def __init__(self, nombre, duracion, incidentes, descripciones=None):
        self.nombre = nombre
        self.duracion = duracion
        self.incidentes = incidentes          # lista de (inicio, fin, severidad)
        self.descripciones = descripciones or []
        self.segmentos = []                   # no se conocen en videos reales

    @classmethod
    def cargar(cls, ruta):
        with open(ruta, encoding="utf-8") as f:
            datos = json.load(f)
        incidentes, descripciones = [], []
        for i, inc in enumerate(datos.get("incidentes", []), start=1):
            ini, fin, sev = float(inc["inicio"]), float(inc["fin"]), str(inc["severidad"]).upper()
            if fin <= ini:
                raise ValueError(f"{ruta}: incidente {i}: 'fin' debe ser mayor que 'inicio'")
            if sev not in NIVELES:
                raise ValueError(f"{ruta}: incidente {i}: severidad '{sev}' invalida (use MEDIA o ALTA)")
            incidentes.append((ini, fin, sev))
            descripciones.append(inc.get("descripcion", ""))
        duracion = datos.get("duracion")
        return cls(datos.get("nombre", ruta), float(duracion) if duracion else None,
                   incidentes, descripciones)

    @classmethod
    def demo(cls):
        import os
        import tempfile
        ejemplo = {"nombre": "demo", "duracion": 60,
                   "incidentes": [{"inicio": 25, "fin": 31, "severidad": "ALTA", "descripcion": "prueba"}]}
        with tempfile.TemporaryDirectory() as tmp:
            ruta = os.path.join(tmp, "demo.json")
            with open(ruta, "w", encoding="utf-8") as f:
                json.dump(ejemplo, f)
            a = cls.cargar(ruta)
        lineas = ["DEMO Anotaciones", f"Nombre: {a.nombre} | duracion: {a.duracion} s",
                  f"Incidentes cargados: {a.incidentes}"]
        print("\n".join(lineas))
        guardar_txt("demo_anotaciones.txt", lineas)


if __name__ == "__main__":
    Anotaciones.demo()
