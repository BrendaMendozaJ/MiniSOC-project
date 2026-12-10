"""Prueba del camino REAL de YOLO (sin camara): usa las 2 fotos de muestra que trae ultralytics
(zidane.jpg: 2 personas, bus.jpg: 4 personas) para armar un video de 30 s y comprobar que
`DetectorVisualVideo` y `DetectorVisualYOLO` cuentan personas con un modelo de verdad.

  0-10 s  : pared vacia            -> 0 personas
  10-20 s : zidane.jpg             -> 2 personas  (debe disparar la regla R2)
  20-30 s : bus.jpg                -> 3 o mas personas

Requiere:  pip install ultralytics opencv-python     (y el modelo: prototipo_vision/yolov8n.pt)
Ejecutar:  python -m pruebas.prueba_yolo_real [--modelo ruta/al/modelo.pt]

Esto valida el CODIGO (lectura de video, llamada a YOLO, conteo, latencia). NO mide el desempeno real
del sistema: para eso estan las grabaciones de los escenarios.
"""
import argparse
import os
import sys

from minisoc.evento import Evento
from minisoc.detector_visual import DetectorVisualVideo, DetectorVisualYOLO
from minisoc.fusion import MotorCorrelacion
from minisoc.utilidades import guardar_txt

TAM = (640, 480)
FPS = 10


class PruebaYoloReal:
    def __init__(self, modelo="prototipo_vision/yolov8n.pt", carpeta="resultados/prueba_yolo_real"):
        self.modelo = modelo
        self.carpeta = carpeta
        self.video = os.path.join(carpeta, "yolo_muestra.mp4")

    def _imagenes_muestra(self):
        import cv2
        import ultralytics
        base = os.path.join(os.path.dirname(ultralytics.__file__), "assets")
        imgs = {}
        for nombre in ("zidane.jpg", "bus.jpg"):
            img = cv2.imread(os.path.join(base, nombre))
            if img is None:
                raise RuntimeError(f"No se encontro {nombre} en {base}")
            imgs[nombre] = cv2.resize(img, TAM)
        return imgs

    def crear_video(self):
        import cv2
        import numpy as np
        os.makedirs(self.carpeta, exist_ok=True)
        imgs = self._imagenes_muestra()
        pared = np.full((TAM[1], TAM[0], 3), 200, dtype=np.uint8)
        out = cv2.VideoWriter(self.video, cv2.VideoWriter_fourcc(*"mp4v"), FPS, TAM)
        for i in range(30 * FPS):
            t = i / FPS
            out.write(pared if t < 10 else imgs["zidane.jpg"] if t < 20 else imgs["bus.jpg"])
        out.release()

    def _contar(self, detector, duracion=30.0, paso=0.5):
        detector.iniciar()
        conteos = []
        t = 0.0
        while t < duracion:
            evs = detector.leer_eventos(t)
            conteos.append((t, evs[0].datos["n_personas"] if evs else 0, evs[0].confianza if evs else 0.0))
            t += paso
        detector.cerrar()
        return conteos

    @staticmethod
    def _revisar(conteos):
        """Devuelve (lista de fallos, resumen por tramo)."""
        tramos = {"0-10 s (vacio)": [n for t, n, _ in conteos if t < 10],
                  "10-20 s (zidane)": [n for t, n, _ in conteos if 10 <= t < 20],
                  "20-30 s (bus)": [n for t, n, _ in conteos if t >= 20]}
        fallos = []
        if any(n != 0 for n in tramos["0-10 s (vacio)"]):
            fallos.append("hay personas detectadas en la pared vacia")
        if not all(n == 2 for n in tramos["10-20 s (zidane)"]):
            fallos.append(f"se esperaban 2 personas en zidane.jpg, salio {sorted(set(tramos['10-20 s (zidane)']))}")
        if not all(n >= 3 for n in tramos["20-30 s (bus)"]):
            fallos.append(f"se esperaban 3 o mas personas en bus.jpg, salio {sorted(set(tramos['20-30 s (bus)']))}")
        resumen = [f"{k}: personas detectadas = {sorted(set(v))}" for k, v in tramos.items()]
        return fallos, resumen

    def ejecutar(self):
        if not os.path.exists(self.modelo):
            sys.exit(f"No se encontro el modelo '{self.modelo}'. Usa --modelo ruta/al/yolov8n.pt")
        self.crear_video()
        lineas = ["PRUEBA DEL CAMINO REAL DE YOLO (fotos de muestra de ultralytics, NO grabaciones propias)",
                  f"Modelo: {self.modelo}", ""]
        fallos_total = []

        # 1) lectura de video archivo (modo evaluacion)
        det = DetectorVisualVideo(self.video, self.modelo)
        conteos = self._contar(det)
        fallos, resumen = self._revisar(conteos)
        lat = det.latencias_ms
        lineas += ["[DetectorVisualVideo]"] + resumen
        lineas.append(f"Latencia por cuadro (CPU): media {sum(lat) / len(lat):.0f} ms, maxima {max(lat):.0f} ms")
        fallos_total += [f"DetectorVisualVideo: {f}" for f in fallos]

        # 2) camara en vivo, usando el video como fuente (misma ruta de codigo que la camara)
        det2 = DetectorVisualYOLO(modelo=self.modelo, fuente_video=self.video)
        conteos2 = self._contar(det2, duracion=29.0, paso=1 / FPS)  # lee 1 cuadro por llamada, como la camara
        n_con_personas = sum(1 for _, n, _ in conteos2 if n > 0)
        lineas += ["", "[DetectorVisualYOLO con video como fuente]",
                   f"Lecturas con personas: {n_con_personas} de {len(conteos2)}"]
        if n_con_personas == 0:
            fallos_total.append("DetectorVisualYOLO no detecto personas")

        # 3) el motor reacciona con las reglas esperadas
        motor = MotorCorrelacion()
        reglas = []
        for t, n, conf in conteos:
            evs = [Evento(t, "camara", "persona", conf, {"n_personas": n})] if n else []
            reglas += [(a.t, a.regla) for a in motor.procesar(evs, t)]
        lineas += ["", f"Alertas del motor con estos eventos: {reglas}"]
        if not any(r == "R2" for _, r in reglas):
            fallos_total.append("el motor no emitio la regla R2 (2 o mas personas)")

        lineas += ["", "RESULTADO: " + ("OK" if not fallos_total else "FALLOS -> " + "; ".join(fallos_total))]
        print("\n".join(lineas))
        guardar_txt("resumen.txt", lineas, self.carpeta)
        return not fallos_total


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--modelo", default="prototipo_vision/yolov8n.pt")
    args = parser.parse_args()
    sys.exit(0 if PruebaYoloReal(args.modelo).ejecutar() else 1)
