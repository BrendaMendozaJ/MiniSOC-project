"""PERSONA 2 (Audio): detector de sonidos anomalos con el microfono.

- ModeloAnomaliaAudio: IsolationForest entrenado con sonido "normal" (calibracion).
- DetectorAudioSimulado: datos falsos para probar el flujo (ya funciona).
- DetectorAudioReal: microfono real (SIN PROBAR: punto de partida de la Persona 2).
- DetectorAudioArchivo: lee un .wav grabado (para evaluar de forma repetible y para correr en la nube).

Nivel avanzado (opcional, si la prueba de Whisper funciona): crear DetectorVoz que
transcriba con faster-whisper y clasifique con pysentimiento, y emita Evento("microfono",
"voz_toxica", ...). Habria que agregar una regla nueva en fusion.py (coordinar con Persona 3).

Probar solo este modulo:   python -m minisoc.detector_audio
"""
import random
from typing import List, Tuple

import matplotlib.pyplot as plt
import numpy as np
from sklearn.ensemble import IsolationForest

from .detector_base import DetectorBase
from .evento import Evento
from .simulacion import Escenario
from .utilidades import AVISO_SIMULADO, guardar_figura, guardar_txt


def caracteristicas_audio(x, fs):
    """[rms, centroide (Hz), fraccion de energia en <500 Hz, 500-2000 Hz, >2000 Hz] de un bloque mono.

    El nivel (rms) detecta ruidos fuertes; el centroide y las fracciones por banda describen el
    "timbre" (grave/agudo), asi IsolationForest puede detectar sonidos distintos aunque el
    volumen sea parecido.
    """
    x = np.asarray(x, dtype=np.float32)
    rms = float(np.sqrt(np.mean(x ** 2)))
    espectro = np.abs(np.fft.rfft(x))
    freqs = np.fft.rfftfreq(len(x), 1.0 / fs)
    total = float(espectro.sum()) + 1e-9
    centroide = float((freqs * espectro).sum() / total)
    energia = espectro ** 2
    e_total = float(energia.sum()) + 1e-12
    bajas = float(energia[freqs < 500].sum()) / e_total
    medias = float(energia[(freqs >= 500) & (freqs < 2000)].sum()) / e_total
    altas = float(energia[freqs >= 2000].sum()) / e_total
    return [rms, centroide, bajas, medias, altas]


class ModeloAnomaliaAudio:
    """Aprende como suena lo normal y marca lo que se sale. Caracteristicas: ver caracteristicas_audio().

    Dos criterios combinados (basta con que se cumpla uno):
      1) IsolationForest: detecta cambios en la combinacion nivel + timbre.
      2) Regla de nivel: el volumen (RMS) sube mas de `umbral_z` desviaciones respecto a la
         calibracion, en escala logaritmica. Cubre el caso en que el timbre no cambia pero el
         volumen si. `piso_sigma_log` evita que una calibracion muy "limpia" (varianza casi 0)
         vuelva la regla demasiado sensible: 0.2 equivale a exigir ~2.2 veces el volumen normal
         con umbral_z=4. Persona 2: ajusten ambos con sus grabaciones.
    """

    def __init__(self, contaminacion="auto", semilla=7, umbral_z=4.0, piso_sigma_log=0.2,
                 margen_iso=0.01):
        self.modelo = IsolationForest(n_estimators=100, contamination=contaminacion,
                                      random_state=semilla)
        self.umbral_z = umbral_z
        self.piso_sigma_log = piso_sigma_log
        self.margen_iso = margen_iso  # cuanto por encima del peor bloque normal debe quedar el puntaje
        self._umbral_iso = 0.5
        self.entrenado = False
        self._mu = 0.0
        self._sigma = 1.0

    def entrenar(self, X):
        X = np.asarray(X)
        self.modelo.fit(X)
        # umbral propio: peor puntaje visto en la calibracion + un margen. Usar predict() directo
        # marcaba ~9 % de bloques normales nuevos como anomalos con calibraciones cortas.
        self._umbral_iso = float((-self.modelo.score_samples(X)).max()) + self.margen_iso
        log_rms = np.log(np.maximum(X[:, 0], 1e-6))
        self._mu = float(log_rms.mean())
        self._sigma = max(float(log_rms.std()), self.piso_sigma_log)
        self.entrenado = True

    def evaluar(self, x) -> Tuple[bool, float]:
        x = np.asarray(x).reshape(1, -1)
        puntaje = float(-self.modelo.score_samples(x)[0])  # mayor = mas anomalo
        es_iso = puntaje > self._umbral_iso
        z = (np.log(max(float(x[0, 0]), 1e-6)) - self._mu) / self._sigma
        es_nivel = z > self.umbral_z
        if es_nivel:  # la confianza crece con que tan por encima del umbral esta el volumen
            puntaje = max(puntaje, 0.5 + 0.49 * (1.0 - float(np.exp(-(z - self.umbral_z) / self.umbral_z))))
        return bool(es_iso or es_nivel), puntaje


class DetectorAudioSimulado(DetectorBase):
    nombre = "microfono_simulado"

    def __init__(self, escenario: Escenario, semilla: int = 7, prob_ruido_falso=0.004):
        self.esc = escenario
        self.rng = random.Random(semilla)
        self.prob_ruido_falso = prob_ruido_falso
        self.modelo = ModeloAnomaliaAudio(semilla=semilla)
        self.historial = []  # (t, rms, es_anomalia)

    def _features(self, t):
        if self.esc.activo(t, "sonido") or self.rng.random() < self.prob_ruido_falso:
            return [self.rng.gauss(0.15, 0.03), self.rng.gauss(3000, 300)]
        return [self.rng.gauss(0.02, 0.005), self.rng.gauss(1500, 200)]

    def iniciar(self):
        # calibracion: 60 bloques de silencio "normal"
        base = [[self.rng.gauss(0.02, 0.005), self.rng.gauss(1500, 200)] for _ in range(60)]
        self.modelo.entrenar(base)

    def leer_eventos(self, t: float) -> List[Evento]:
        x = self._features(t)
        es_anomalia, puntaje = self.modelo.evaluar(x)
        self.historial.append((t, x[0], es_anomalia))
        if es_anomalia:
            conf = round(min(0.99, max(0.5, puntaje)), 2)
            return [Evento(t, "microfono", "sonido_anomalo", conf, {"rms": round(x[0], 3)})]
        return []

    @classmethod
    def demo(cls, duracion=80.0, paso=0.5):
        det = cls(Escenario(duracion))
        det.iniciar()
        t = 0.0
        n_eventos = 0
        while t < duracion:
            n_eventos += len(det.leer_eventos(t))
            t += paso
        lineas = [AVISO_SIMULADO, "DEMO DetectorAudioSimulado",
                  f"Bloques: {len(det.historial)} | marcados como anomalos: {n_eventos}"]
        print("\n".join(lineas))
        guardar_txt("demo_detector_audio.txt", lineas)
        tt = [h[0] for h in det.historial]
        rms = [h[1] for h in det.historial]
        an = [h for h in det.historial if h[2]]
        fig, ax = plt.subplots(figsize=(9, 3))
        ax.plot(tt, rms, lw=0.8, label="RMS")
        ax.scatter([h[0] for h in an], [h[1] for h in an], c="red", s=14, label="anomalia")
        ax.set_xlabel("Tiempo (s)")
        ax.set_ylabel("Nivel (RMS)")
        ax.set_title("Detector de audio (simulado)")
        ax.legend()
        guardar_figura(fig, "demo_detector_audio.png")


class DetectorAudioReal(DetectorBase):
    """Microfono real. SIN PROBAR. La Persona 2 debe completarlo, calibrar y evaluar.

    Requiere: pip install sounddevice numpy scikit-learn
    Cada llamada a leer_eventos graba un bloque de `bloque_s` segundos (bloqueante).
    """
    nombre = "microfono"

    def __init__(self, segundos_calibracion=20, bloque_s=0.5, fs=16000, dispositivo=None):
        self.dispositivo = dispositivo   # indice o nombre del microfono (sounddevice); None = el predeterminado
        self.segundos_calibracion = segundos_calibracion
        self.bloque_s = bloque_s
        self.fs = fs
        self.modelo = ModeloAnomaliaAudio()
        self._sd = None

    def _grabar_features(self):
        audio = self._sd.rec(int(self.bloque_s * self.fs), samplerate=self.fs, channels=1, dtype="float32",
                           device=self.dispositivo)
        self._sd.wait()
        return caracteristicas_audio(audio[:, 0], self.fs)

    def iniciar(self):
        import sounddevice as sd  # importacion tardia
        self._sd = sd
        print(f"Calibrando {self.segundos_calibracion} s: guarden silencio / ruido normal...")
        n = int(self.segundos_calibracion / self.bloque_s)
        self.modelo.entrenar([self._grabar_features() for _ in range(n)])

    def leer_eventos(self, t: float) -> List[Evento]:
        x = self._grabar_features()
        es_anomalia, puntaje = self.modelo.evaluar(x)
        if es_anomalia:
            return [Evento(t, "microfono", "sonido_anomalo", round(min(0.99, max(0.5, puntaje)), 2),
                           {"rms": round(x[0], 4)})]
        return []


class DetectorAudioArchivo(DetectorBase):
    """Lee un audio .wav grabado y lo procesa en bloques de `bloque_s` segundos.

    Calibracion (como aprende lo "normal"):
      - con `ruta_calibracion`: usa ese .wav (silencio/ruido normal del mismo cuarto y microfono), o
      - sin ella: usa los primeros `calibracion_s` segundos del propio audio y no emite eventos ahi.
    Es causal: en el instante t analiza el bloque que acaba de terminar, [t - bloque_s, t).
    SIN PROBAR con grabaciones reales (si con audio sintetico): la Persona 2 debe validarlo.
    Para convertir m4a/mov/mp4 a wav:  ffmpeg -i entrada.mov -vn -ac 1 -ar 16000 salida.wav
    """
    nombre = "microfono_archivo"

    def __init__(self, ruta_audio, ruta_calibracion=None, calibracion_s=20.0, bloque_s=0.5,
                 contaminacion="auto"):
        self.ruta_audio = ruta_audio
        self.ruta_calibracion = ruta_calibracion
        self.calibracion_s = calibracion_s
        self.bloque_s = bloque_s
        self.modelo = ModeloAnomaliaAudio(contaminacion=contaminacion)
        self.duracion_s = None
        self._x = None
        self._fs = None
        self._t_inicio_deteccion = 0.0

    @staticmethod
    def leer_wav(ruta):
        from scipy.io import wavfile  # scipy ya viene con scikit-learn
        fs, x = wavfile.read(ruta)
        tipo = x.dtype
        x = x.astype(np.float32)
        if tipo == np.int16:
            x /= 32768.0
        elif tipo == np.int32:
            x /= 2147483648.0
        elif tipo == np.uint8:
            x = (x - 128.0) / 128.0
        if x.ndim == 2:
            x = x.mean(axis=1)  # a mono
        return int(fs), x

    def _caracteristicas_bloques(self, x, fs, desde_s=0.0, hasta_s=None):
        n = int(self.bloque_s * fs)
        ini = int(desde_s * fs)
        fin = len(x) if hasta_s is None else min(len(x), int(hasta_s * fs))
        return [caracteristicas_audio(x[i:i + n], fs) for i in range(ini, fin - n + 1, n)]

    def iniciar(self):
        self._fs, self._x = self.leer_wav(self.ruta_audio)
        self.duracion_s = len(self._x) / self._fs
        if self.ruta_calibracion:
            fs_c, xc = self.leer_wav(self.ruta_calibracion)
            feats = self._caracteristicas_bloques(xc, fs_c)
            self._t_inicio_deteccion = 0.0
        else:
            feats = self._caracteristicas_bloques(self._x, self._fs, 0.0, self.calibracion_s)
            self._t_inicio_deteccion = self.calibracion_s
        if len(feats) < 10:
            raise RuntimeError("Calibracion insuficiente: se necesitan al menos 5 s de audio normal.")
        self.modelo.entrenar(feats)

    def leer_eventos(self, t: float) -> List[Evento]:
        if t < self._t_inicio_deteccion:
            return []
        n = int(self.bloque_s * self._fs)
        i = int(round((t - self.bloque_s) * self._fs))
        if i < 0 or i + n > len(self._x):
            return []
        x = caracteristicas_audio(self._x[i:i + n], self._fs)
        es_anomalia, puntaje = self.modelo.evaluar(x)
        if es_anomalia:
            return [Evento(t, "microfono", "sonido_anomalo", round(min(0.99, max(0.5, puntaje)), 2),
                           {"rms": round(x[0], 4)})]
        return []


if __name__ == "__main__":
    DetectorAudioSimulado.demo()
