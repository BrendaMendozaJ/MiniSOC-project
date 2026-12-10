"""ENSAYO GENERAL de la cadena real: video .mov con audio -> ffmpeg -> YOLO real -> audio -> motor -> metricas.

Arma 5 escenarios de 40 s con el MISMO formato que las grabaciones reales (carpeta `datos_ensayo/` con
`E?_*.mov` + `E?_*.json` + `calibracion.mov`) y corre `evaluar_lote.py` con YOLO de verdad.
  - Las personas son FOTOS reales de muestra (ultralytics: zidane.jpg), no una camara.
  - El "aplauso" es una rafaga de ruido SINTETICA, no un aplauso real.
Sirve para descubrir errores de la cadena (formatos, ffmpeg, rutas, YOLO) ANTES de usar grabaciones propias.
NO mide el desempeno real del sistema: las cifras de aqui no van al informe.

Requiere:  pip install ultralytics opencv-python scipy imageio-ffmpeg   (o ffmpeg instalado)
Ejecutar:  python -m pruebas.ensayo_yolo_lote [--modelo prototipo_vision/yolov8n.pt]
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

import numpy as np
from scipy.io import wavfile

from evaluar_lote import EvaluadorLote
from minisoc.barrido import BarridoParametros
from minisoc.utilidades import buscar_ffmpeg, guardar_txt

FS, FPS, TAM, DURACION = 16000, 10, (640, 480), 40
AVISO = "*** ENSAYO CON FOTOS DE MUESTRA Y AUDIO SINTETICO: valida la cadena, NO son resultados del proyecto ***"

# nombre: (persona_visible, n_personas, rafaga, incidentes[(ini, fin, sev)])
ESCENARIOS = {
    "E1_sin_eventos": (None, 0, None, []),
    "E2_persona_sola": ((8, 35), 1, None, []),
    "E3_aplauso_sin_persona": (None, 0, (15, 21), [(15, 21, "MEDIA")]),
    "E4_persona_y_aplauso": ((8, 35), 1, (15, 21), [(15, 21, "ALTA")]),
    "E5_dos_personas": ((10, 30), 2, None, [(10, 30, "MEDIA")]),
}


class EnsayoYoloLote:
    def __init__(self, modelo="prototipo_vision/yolov8n.pt", carpeta="datos_ensayo",
                 salida="resultados/ensayo_yolo_lote", semilla=5):
        self.modelo, self.carpeta, self.salida = modelo, carpeta, salida
        self.rng = np.random.default_rng(semilla)

    # ---------- material de prueba ----------
    def _fotos(self):
        import cv2
        import ultralytics
        zid = cv2.imread(os.path.join(os.path.dirname(ultralytics.__file__), "assets", "zidane.jpg"))
        if zid is None:
            raise RuntimeError("No se encontro zidane.jpg dentro de ultralytics.")
        una = zid[:, : zid.shape[1] // 2 + 60]                       # recorte con UNA persona
        lienzo = np.full((TAM[1], TAM[0], 3), 200, np.uint8)
        h = TAM[1]
        w = int(una.shape[1] * h / una.shape[0])
        lienzo[:, :w] = cv2.resize(una, (w, h))
        return {"pared": np.full((TAM[1], TAM[0], 3), 200, np.uint8),
                1: lienzo, 2: cv2.resize(zid, TAM)}

    def _audio(self, ruta, rafaga):
        x = self.rng.normal(0, 0.01, DURACION * FS)
        if rafaga:
            a, b = int(rafaga[0] * FS), int(rafaga[1] * FS)
            x[a:b] = self.rng.normal(0, 0.15, b - a)
        wavfile.write(ruta, FS, (np.clip(x, -1, 1) * 32767).astype(np.int16))

    def _video_mov(self, destino, fotos, visible, n_personas, rafaga, duracion=DURACION):
        """Video (sin audio) con OpenCV y luego se le agrega el audio con ffmpeg -> .mov, como QuickTime."""
        import cv2
        mudo, wav = destino + ".mudo.mp4", destino + ".tmp.wav"
        out = cv2.VideoWriter(mudo, cv2.VideoWriter_fourcc(*"mp4v"), FPS, TAM)
        for i in range(duracion * FPS):
            t = i / FPS
            out.write(fotos[n_personas] if visible and visible[0] <= t < visible[1] else fotos["pared"])
        out.release()
        self._audio(wav, rafaga)
        subprocess.run([buscar_ffmpeg(), "-loglevel", "error", "-y", "-i", mudo, "-i", wav, "-c:v", "copy",
                        "-c:a", "aac", destino], check=True)
        os.remove(mudo)
        os.remove(wav)

    def generar(self):
        if buscar_ffmpeg() is None:
            sys.exit("Falta ffmpeg (pip install imageio-ffmpeg).")
        shutil.rmtree(self.carpeta, ignore_errors=True)
        os.makedirs(self.carpeta)
        fotos = self._fotos()
        self._video_mov(os.path.join(self.carpeta, "calibracion.mov"), fotos, None, 0, None)
        for nombre, (visible, n, rafaga, incidentes) in ESCENARIOS.items():
            self._video_mov(os.path.join(self.carpeta, nombre + ".mov"), fotos, visible, n, rafaga)
            anot = {"nombre": nombre, "duracion": DURACION,
                    "incidentes": [{"inicio": a, "fin": b, "severidad": s} for a, b, s in incidentes]}
            with open(os.path.join(self.carpeta, nombre + ".json"), "w", encoding="utf-8") as f:
                json.dump(anot, f)

    # ---------- ejecucion y verificacion ----------
    def ejecutar(self):
        if not os.path.exists(self.modelo):
            sys.exit(f"No se encontro el modelo '{self.modelo}'. Usa --modelo ruta/al/yolov8n.pt")
        print(AVISO)
        self.generar()
        lote = EvaluadorLote(self.carpeta, self.salida,
                             audio_calibracion=os.path.join(self.carpeta, "calibracion.mov"),
                             modelo=self.modelo)
        lote.ejecutar()                                      # YOLO real (clase_visual por defecto)

        L = [AVISO, f"Modelo: {self.modelo}", "", "VERIFICACION POR ESCENARIO"]
        fallos = []
        for r in lote.resultados:
            m = r["metricas"]
            ok = m["detectados"] == m["incidentes_total"] and m["falsas_alarmas"] == 0
            L.append(f"{r['nombre']}: detectados {m['detectados']}/{m['incidentes_total']}, "
                     f"falsas alarmas {m['falsas_alarmas']}  -> {'OK' if ok else 'REVISAR'}")
            if not ok:
                fallos.append(r["nombre"])
            if not os.path.exists(os.path.join(self.salida, r["nombre"], "reporte.html")):
                fallos.append(r["nombre"] + " (sin reporte.html)")
        for esperado in ("evaluacion_global.txt", "evaluacion_global.png", "reporte_global.html"):
            if not os.path.exists(os.path.join(self.salida, esperado)):
                fallos.append("falta " + esperado)
        barrido = BarridoParametros.desde_carpetas(self.salida, self.carpeta)
        barrido.ejecutar()
        barrido.guardar(self.salida)
        L += ["", "Barrido de parametros generado: barrido.txt / .csv / .png / _2d.png",
              "", "RESULTADO: " + ("OK" if not fallos else "REVISAR -> " + ", ".join(fallos))]
        print("\n" + "\n".join(L))
        guardar_txt("ensayo.txt", L, self.salida)
        return not fallos


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--modelo", default="prototipo_vision/yolov8n.pt")
    args = parser.parse_args()
    sys.exit(0 if EnsayoYoloLote(args.modelo).ejecutar() else 1)
