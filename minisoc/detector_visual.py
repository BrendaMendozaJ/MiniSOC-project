"""PERSONA 1 (Vision): detector de personas con la camara.

- DetectorVisualSimulado: datos falsos para probar el flujo (ya funciona).
- DetectorVisualYOLO: camara real + YOLO (la ruta de codigo esta probada con un video como fuente,
  ver pruebas/prueba_yolo_real.py; FALTA probarla con la camara real).
- DetectorVisualVideo: procesa un video grabado (evaluacion repetible y ejecucion en la nube).

Probar solo este modulo:   python -m minisoc.detector_visual
"""
import random
import time
from typing import List

import matplotlib.pyplot as plt

from .detector_base import DetectorBase
from .evento import Evento
from .simulacion import Escenario
from .utilidades import AVISO_SIMULADO, guardar_figura, guardar_txt


class DetectorVisualSimulado(DetectorBase):
    nombre = "camara_simulada"

    def __init__(self, escenario: Escenario, semilla: int = 7):
        self.esc = escenario
        self.rng = random.Random(semilla)
        # retardo de deteccion por segmento (la camara no detecta en el instante exacto)
        self.retardos = {i: self.rng.uniform(0.3, 1.5) for i in range(len(escenario.segmentos))}

    def leer_eventos(self, t: float) -> List[Evento]:
        for i, s in enumerate(self.esc.segmentos):
            if s.tipo == "persona" and s.inicio + self.retardos[i] <= t < s.fin:
                conf = min(0.99, max(0.5, self.rng.gauss(0.85, 0.06)))
                return [Evento(t, "camara", "persona", round(conf, 2), {"n_personas": s.valor})]
        return []

    @classmethod
    def demo(cls, duracion=80.0, paso=0.5):
        esc = Escenario(duracion)
        det = cls(esc)
        tiempos, personas = [], []
        t = 0.0
        while t < duracion:
            evs = det.leer_eventos(t)
            tiempos.append(t)
            personas.append(evs[0].datos["n_personas"] if evs else 0)
            t += paso
        detecciones = sum(1 for p in personas if p > 0)
        lineas = [AVISO_SIMULADO, "DEMO DetectorVisualSimulado",
                  f"Muestras: {len(personas)} | con persona detectada: {detecciones}",
                  f"Maximo de personas en escena: {max(personas)}"]
        print("\n".join(lineas))
        guardar_txt("demo_detector_visual.txt", lineas)
        fig, ax = plt.subplots(figsize=(9, 3))
        ax.step(tiempos, personas, where="post")
        ax.set_xlabel("Tiempo (s)")
        ax.set_ylabel("Personas detectadas")
        ax.set_title("Detector visual (simulado)")
        guardar_figura(fig, "demo_detector_visual.png")


def opciones_inferencia(dispositivo=None, media_precision=False):
    """Argumentos extra para la llamada a YOLO. Sin opciones devuelve {} y Ultralytics decide solo
    (usa la GPU si PyTorch la ve). En la Jetson sirve para comparar CPU (dispositivo="cpu") contra
    GPU (dispositivo=0) y probar FP16 (media_precision=True; solo en GPU)."""
    op = {}
    if dispositivo is not None:
        op["device"] = dispositivo
    if media_precision:
        op["half"] = True
    return op


class DetectorVisualYOLO(DetectorBase):
    """Camara real + YOLO. Probada con un video como fuente (fuente_video=...); falta probarla con la camara
    real. La Persona 1 debe medir FPS/latencia en su equipo.

    Requiere: pip install ultralytics opencv-python
    Ideas para la Persona 1: guardar capturas con cajas, leer un video grabado
    (fuente_video="prueba1.mp4") para evaluar de forma repetible, medir latencia.
    """
    nombre = "camara"

    def __init__(self, indice_camara=0, modelo="yolo11n.pt", confianza_min=0.4, fuente_video=None,
                 dispositivo=None, media_precision=False):
        self.indice = indice_camara
        self.modelo_ruta = modelo
        self.confianza_min = confianza_min
        self.fuente = fuente_video
        self.dispositivo = dispositivo            # None = automatico; "cpu" o 0 (GPU) para forzarlo (Jetson)
        self.media_precision = media_precision    # FP16 (solo tiene efecto en GPU)
        self.ultima_latencia_ms = 0.0
        self._cap = None
        self._modelo = None

    def iniciar(self):
        import cv2  # importacion tardia: el modo simulado no la necesita
        from ultralytics import YOLO

        import numpy as np

        self._modelo = YOLO(self.modelo_ruta)
        self._modelo(np.zeros((480, 640, 3), dtype=np.uint8), verbose=False,
                     **opciones_inferencia(self.dispositivo, self.media_precision))  # calentamiento (1a inferencia lenta)
        self._cap = cv2.VideoCapture(self.fuente if self.fuente is not None else self.indice)
        if not self._cap.isOpened():
            raise RuntimeError("No se pudo abrir la camara/video. Revisa permisos del sistema.")

    def leer_eventos(self, t: float) -> List[Evento]:
        ok, frame = self._cap.read()
        if not ok:
            return []
        t0 = time.perf_counter()
        res = self._modelo(frame, verbose=False, classes=[0], conf=self.confianza_min,
                           **opciones_inferencia(self.dispositivo, self.media_precision))[0]  # clase 0 = persona
        self.ultima_latencia_ms = (time.perf_counter() - t0) * 1000
        n = len(res.boxes)
        if n == 0:
            return []
        return [Evento(t, "camara", "persona", float(res.boxes.conf.mean()), {"n_personas": n})]

    def cerrar(self):
        if self._cap is not None:
            self._cap.release()


class DetectorVisualVideo(DetectorBase):
    """Procesa un video grabado: en cada instante t toma el cuadro de ese segundo y cuenta personas.

    La parte de OpenCV/seek esta probada con video sintetico; la llamada a YOLO (Ultralytics) NO
    esta probada: la Persona 1 debe validarla. Guarda la latencia por cuadro en `latencias_ms`.
    Requiere: pip install ultralytics opencv-python
    """
    nombre = "camara_video"

    def __init__(self, ruta_video, modelo="yolo11n.pt", confianza_min=0.4, dispositivo=None,
                 media_precision=False):
        self.ruta = ruta_video
        self.modelo_ruta = modelo
        self.confianza_min = confianza_min
        self.dispositivo = dispositivo            # None = automatico; "cpu" o 0 (GPU) para forzarlo (Jetson)
        self.media_precision = media_precision    # FP16 (solo tiene efecto en GPU)
        self.latencias_ms = []
        self.fps_video = None
        self.duracion_s = None
        self._cap = None
        self._cv2 = None
        self._modelo = None

    def _cargar_modelo(self):
        from ultralytics import YOLO  # importacion tardia
        return YOLO(self.modelo_ruta)

    def _contar_personas(self, frame):
        """Devuelve (numero_de_personas, confianza_media). Se puede reemplazar en pruebas."""
        res = self._modelo(frame, verbose=False, classes=[0], conf=self.confianza_min,
                           **opciones_inferencia(self.dispositivo, self.media_precision))[0]  # 0 = persona
        n = len(res.boxes)
        return n, (float(res.boxes.conf.mean()) if n else 0.0)

    def iniciar(self):
        import cv2  # importacion tardia
        self._cv2 = cv2
        self._cap = cv2.VideoCapture(self.ruta)
        if not self._cap.isOpened():
            raise RuntimeError(f"No se pudo abrir el video: {self.ruta}")
        self.fps_video = self._cap.get(cv2.CAP_PROP_FPS) or 30.0
        n_cuadros = self._cap.get(cv2.CAP_PROP_FRAME_COUNT)
        self.duracion_s = n_cuadros / self.fps_video if n_cuadros and n_cuadros > 0 else None
        self._modelo = self._cargar_modelo()
        if self._modelo is not None:
            self._calentar()

    def _calentar(self):
        """La primera inferencia es mucho mas lenta (inicializacion). Se hace una de calentamiento para que
        la latencia medida despues sea la de funcionamiento normal."""
        import numpy as np
        self._contar_personas(np.zeros((480, 640, 3), dtype=np.uint8))

    def leer_eventos(self, t: float) -> List[Evento]:
        self._cap.set(self._cv2.CAP_PROP_POS_FRAMES, int(round(t * self.fps_video)))
        ok, frame = self._cap.read()
        if not ok:
            return []
        t0 = time.perf_counter()
        n, conf = self._contar_personas(frame)
        self.latencias_ms.append((time.perf_counter() - t0) * 1000)
        if n == 0:
            return []
        return [Evento(t, "camara", "persona", round(conf, 2), {"n_personas": n})]

    def cerrar(self):
        if self._cap is not None:
            self._cap.release()


if __name__ == "__main__":
    DetectorVisualSimulado.demo()
