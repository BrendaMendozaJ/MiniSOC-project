"""Prueba del modo archivo con datos SINTETICOS (sin camara, microfono ni YOLO).

Genera un video con cuadrados blancos (que hacen de "personas") y un audio con una rafaga fuerte
(que hace de "aplauso"), con sus anotaciones, y ejecuta la evaluacion por lote. Sirve para
comprobar que el flujo completo funciona en su computadora o en Colab ANTES de usar grabaciones
reales. Aqui el conteo de personas lo hace un detector de manchas blancas, no YOLO.

    python -m pruebas.prueba_modo_archivo
"""
import json
import os

import numpy as np
from scipy.io import wavfile

from evaluar_lote import EvaluadorLote
from minisoc.detector_visual import DetectorVisualVideo
from minisoc.utilidades import AVISO_SIMULADO, guardar_txt

FS = 16000


class DetectorVisualVideoPrueba(DetectorVisualVideo):
    """Reemplaza a YOLO por un contador de manchas blancas (solo para esta prueba)."""

    def _cargar_modelo(self):
        return None

    def _contar_personas(self, frame):
        gris = self._cv2.cvtColor(frame, self._cv2.COLOR_BGR2GRAY)
        _, bw = self._cv2.threshold(gris, 200, 255, self._cv2.THRESH_BINARY)
        contornos, _ = self._cv2.findContours(bw, self._cv2.RETR_EXTERNAL, self._cv2.CHAIN_APPROX_SIMPLE)
        n = sum(1 for c in contornos if self._cv2.contourArea(c) > 300)
        return n, (0.9 if n else 0.0)


class PruebaModoArchivo:
    def __init__(self, carpeta="datos_sinteticos", duracion=50, fps=10, semilla=3):
        self.carpeta = carpeta
        self.duracion = duracion
        self.fps = fps
        self.rng = np.random.default_rng(semilla)

    def _audio(self, ruta, rafaga=None):
        x = self.rng.normal(0, 0.01, int(self.duracion * FS))
        if rafaga:
            a, b = int(rafaga[0] * FS), int(rafaga[1] * FS)
            x[a:b] = self.rng.normal(0, 0.15, b - a)
        wavfile.write(ruta, FS, (np.clip(x, -1, 1) * 32767).astype(np.int16))

    def _video(self, ruta):
        import cv2
        w, h = 320, 240
        out = cv2.VideoWriter(ruta, cv2.VideoWriter_fourcc(*"mp4v"), self.fps, (w, h))
        for i in range(self.duracion * self.fps):
            t = i / self.fps
            frame = np.zeros((h, w, 3), np.uint8)
            if 10 <= t < 35 or 40 <= t < 48:
                cv2.rectangle(frame, (40, 80), (90, 130), (255, 255, 255), -1)   # persona 1
            if 40 <= t < 48:
                cv2.rectangle(frame, (200, 90), (250, 140), (255, 255, 255), -1)  # persona 2
            out.write(frame)
        out.release()

    def generar(self):
        os.makedirs(self.carpeta, exist_ok=True)
        wavfile_cal = os.path.join(self.carpeta, "calibracion.wav")
        x = self.rng.normal(0, 0.01, 20 * FS)
        wavfile.write(wavfile_cal, FS, (x * 32767).astype(np.int16))
        base = os.path.join(self.carpeta, "ES_sintetico")
        self._audio(base + ".wav", rafaga=(20, 26))
        self._video(base + ".mp4")
        anot = {"nombre": "ES_sintetico", "duracion": self.duracion, "incidentes": [
            {"inicio": 20, "fin": 26, "severidad": "ALTA", "descripcion": "persona + rafaga de ruido"},
            {"inicio": 40, "fin": 48, "severidad": "MEDIA", "descripcion": "dos personas"}]}
        with open(base + ".json", "w", encoding="utf-8") as f:
            json.dump(anot, f)
        return wavfile_cal

    def ejecutar(self):
        print(AVISO_SIMULADO)
        cal = self.generar()
        lote = EvaluadorLote(self.carpeta, os.path.join("resultados", "prueba_modo_archivo"),
                             audio_calibracion=cal, clase_visual=DetectorVisualVideoPrueba)
        lote.ejecutar()
        guardar_txt("prueba_modo_archivo.txt",
                    [AVISO_SIMULADO, "Prueba del modo archivo con datos sinteticos completada.",
                     f"Escenarios evaluados: {len(lote.resultados)}"],
                    os.path.join("resultados", "prueba_modo_archivo"))


if __name__ == "__main__":
    PruebaModoArchivo().ejecutar()
