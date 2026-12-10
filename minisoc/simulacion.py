"""Escenario simulado con verdad-terreno, para probar el sistema SIN camara ni microfono."""
from dataclasses import dataclass


@dataclass
class Segmento:
    inicio: float
    fin: float
    tipo: str        # "persona" | "sonido"
    valor: int = 1   # numero de personas (solo para tipo "persona")


class Escenario:
    """Linea de tiempo: que pasa y cuando. Los incidentes son lo que el SOC debe detectar."""

    def __init__(self, duracion=80.0):
        self.duracion = duracion
        self.segmentos = [
            Segmento(5, 12, "persona", 1),    # persona sola: BAJA, no es incidente
            Segmento(15, 25, "persona", 1),   # persona + sonido: incidente ALTA
            Segmento(15, 25, "sonido"),
            Segmento(40, 48, "sonido"),       # sonido sin persona: incidente MEDIA
            Segmento(60, 70, "persona", 2),   # dos personas: incidente MEDIA
        ]
        # (inicio, fin, severidad minima esperada)
        self.incidentes = [(15, 25, "ALTA"), (40, 48, "MEDIA"), (60, 70, "MEDIA")]

    def activo(self, t, tipo):
        for s in self.segmentos:
            if s.tipo == tipo and s.inicio <= t < s.fin:
                return s
        return None
