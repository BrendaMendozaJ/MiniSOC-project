"""Formato comun de eventos y alertas del Mini-SOC.

ESTE ARCHIVO ES EL CONTRATO ENTRE LOS 3 MODULOS. Si cambian un campo,
avisen a los otros dos antes de hacerlo.
"""
import json
from dataclasses import asdict, dataclass, field
from enum import IntEnum


class Severidad(IntEnum):
    INFO = 0
    BAJA = 1
    MEDIA = 2
    ALTA = 3


@dataclass
class Evento:
    """Lo que producen los detectores (camara, microfono, ...)."""
    t: float          # segundos desde que inicio la ejecucion
    fuente: str       # "camara" | "microfono"
    tipo: str         # "persona" | "sonido_anomalo"
    confianza: float  # 0.0 a 1.0
    datos: dict = field(default_factory=dict)  # ej. {"n_personas": 2}

    def a_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)


@dataclass
class Alerta:
    """Lo que produce el motor de correlacion a partir de los eventos."""
    t: float
    severidad: Severidad
    regla: str          # "R1", "R2", ...
    descripcion: str
