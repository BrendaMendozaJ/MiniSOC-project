"""Clase base de todos los detectores."""
from abc import ABC, abstractmethod
from typing import List

from .evento import Evento


class DetectorBase(ABC):
    """Cada detector (camara, microfono, ...) hereda de aqui."""

    nombre = "detector"

    def iniciar(self):
        """Abre el dispositivo / calibra. Se llama una vez antes del bucle."""

    @abstractmethod
    def leer_eventos(self, t: float) -> List[Evento]:
        """Devuelve los eventos detectados en el instante t (lista vacia si no hay)."""

    def cerrar(self):
        """Libera el dispositivo."""
