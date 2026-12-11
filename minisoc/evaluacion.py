"""PERSONA 3 (Nucleo): evalua el Mini-SOC sobre grabaciones reales (video .mp4 + audio .wav).

EvaluadorEscenario corre UN escenario y calcula las metricas contra sus anotaciones.
(Para varios escenarios a la vez, ver evaluar_lote.py en la raiz del proyecto.)
"""
import os
import subprocess

from .anotaciones import Anotaciones
from .detector_audio import DetectorAudioArchivo
from .detector_visual import DetectorVisualVideo
from .fusion import MotorCorrelacion
from .metricas import Metricas
from .nucleo import MiniSOC
from .registro import Registro
from .reporte import ReporteHTML
from .respuesta import Respuesta
from .utilidades import buscar_ffmpeg, guardar_txt

EXTENSIONES_VIDEO = (".mp4", ".mov", ".mkv", ".avi", ".webm")


def convertir_a_wav(ruta, forzar=False):
    """Devuelve la ruta de un .wav mono a 16 kHz. Si `ruta` ya es .wav se devuelve igual.
    Para otros formatos (m4a, mov, mp4...) usa ffmpeg y crea el .wav junto al original."""
    if ruta.lower().endswith(".wav") and not forzar:
        return ruta
    destino = os.path.splitext(ruta)[0] + ".wav"
    if os.path.exists(destino) and not forzar:
        return destino
    ffmpeg = buscar_ffmpeg()
    if ffmpeg is None:
        raise RuntimeError("Falta ffmpeg para convertir a .wav. Instalalo con: pip install imageio-ffmpeg "
                           "(o brew install ffmpeg). En Colab ya viene instalado.")
    subprocess.run([ffmpeg, "-loglevel", "error", "-y", "-i", ruta, "-vn", "-ac", "1",
                    "-ar", "16000", destino], check=True)
    return destino


def normalizar_video(ruta, fps=10, forzar=False):
    """Devuelve la ruta de una copia del video con velocidad de cuadros CONSTANTE (`<video>.cfr.mp4`).

    Las grabaciones de webcam suelen tener velocidad variable. El detector busca el cuadro numero
    `t x fps`, asi que con velocidad variable la deteccion se corre respecto al tiempo del reproductor
    (en una prueba extrema, 2,5 s) y se desalinea de las anotaciones. La copia tambien trae un cuadro
    clave por segundo, lo que hace mas rapida y exacta la busqueda de cuadros. El original no se toca.
    Sin ffmpeg se avisa y se usa el video original."""
    destino = os.path.splitext(ruta)[0] + ".cfr.mp4"
    if os.path.exists(destino) and not forzar and os.path.getmtime(destino) >= os.path.getmtime(ruta):
        return destino
    ffmpeg = buscar_ffmpeg()
    if ffmpeg is None:
        print("AVISO: sin ffmpeg no se normaliza la velocidad de cuadros; si la grabacion es de velocidad "
              "variable, los tiempos pueden desalinearse (pip install imageio-ffmpeg).")
        return ruta
    subprocess.run([ffmpeg, "-loglevel", "error", "-y", "-i", ruta, "-vf", f"fps={fps}", "-an",
                    "-c:v", "libx264", "-preset", "veryfast", "-g", str(fps), "-pix_fmt", "yuv420p", destino],
                   check=True)
    return destino


class EvaluadorEscenario:
    def __init__(self, nombre, video=None, audio=None, anotaciones=None, audio_calibracion=None,
                 calibracion_s=20.0, carpeta="resultados", paso=0.5, modelo="yolo11n.pt",
                 clase_visual=DetectorVisualVideo, dispositivo=None, media_precision=False):
        if video is None and audio is None:
            raise ValueError("Se necesita al menos un video o un audio.")
        self.nombre = nombre
        self.video = video
        self.audio = audio
        self.anotaciones = anotaciones
        self.audio_calibracion = audio_calibracion
        self.calibracion_s = calibracion_s
        self.carpeta = carpeta
        self.paso = paso
        self.modelo = modelo
        self.clase_visual = clase_visual  # se puede reemplazar en pruebas
        self.dispositivo = dispositivo            # solo Jetson/GPU: None = automatico
        self.media_precision = media_precision

    def _duracion(self, anot, video):
        if anot is not None and anot.duracion:
            return anot.duracion
        duraciones = []
        if self.audio:
            fs, x = DetectorAudioArchivo.leer_wav(self.audio)
            duraciones.append(len(x) / fs)
        if video:
            import cv2
            cap = cv2.VideoCapture(video)
            fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
            n = cap.get(cv2.CAP_PROP_FRAME_COUNT)
            cap.release()
            if n and n > 0:
                duraciones.append(n / fps)
        if not duraciones:
            raise RuntimeError("No se pudo determinar la duracion; agreguela en el .json de anotaciones.")
        return min(duraciones)

    def ejecutar(self):
        anot = Anotaciones.cargar(self.anotaciones) if self.anotaciones else None
        video = normalizar_video(self.video) if self.video else None   # velocidad de cuadros constante
        duracion = self._duracion(anot, video)
        detectores = []
        visual = None
        if video:
            extra = {}                    # solo se pasan si se pidieron (asi las clases de prueba no cambian)
            if self.dispositivo is not None:
                extra["dispositivo"] = self.dispositivo
            if self.media_precision:
                extra["media_precision"] = True
            visual = self.clase_visual(video, self.modelo, **extra)
            detectores.append(visual)
        if self.audio:
            detectores.append(DetectorAudioArchivo(self.audio, self.audio_calibracion, self.calibracion_s))

        registro = Registro()
        print(f"\n=== Escenario: {self.nombre} ({duracion:.0f} s) ===")
        soc = MiniSOC(detectores, MotorCorrelacion(), Respuesta(sonar=False), registro)
        alertas = soc.ejecutar(duracion, self.paso)

        os.makedirs(self.carpeta, exist_ok=True)
        registro.guardar("registro", self.carpeta)
        resumen = [f"ESCENARIO: {self.nombre}", f"Duracion analizada: {duracion:.1f} s",
                   f"Alertas emitidas: {len(alertas)} | eventos: {len(soc.eventos)}"]
        resultado = {"nombre": self.nombre, "alertas": len(alertas), "metricas": None,
                     "latencia_ms_media": None, "latencia_ms_max": None}
        if visual is not None and getattr(visual, "latencias_ms", None):
            lat = visual.latencias_ms
            resultado["latencia_ms_media"] = sum(lat) / len(lat)
            resultado["latencia_ms_max"] = max(lat)
            resumen.append(f"Latencia de deteccion visual: media {resultado['latencia_ms_media']:.0f} ms, "
                           f"maxima {resultado['latencia_ms_max']:.0f} ms")
        if anot is not None:
            r = Metricas(anot.incidentes).evaluar(alertas)
            resultado["metricas"] = r
            resumen += Metricas.a_lineas(r)
            Metricas.linea_tiempo(anot, alertas, "linea_tiempo.png", self.carpeta)
        else:
            resumen.append("(Sin anotaciones: no se calcularon metricas contra verdad-terreno)")
        ReporteHTML(f"Mini-SOC: escenario {self.nombre}").generar(
            soc, duracion, anot.incidentes if anot else None, resultado["metricas"], carpeta=self.carpeta)
        resultado["reporte"] = os.path.join(os.path.basename(self.carpeta), "reporte.html")
        print("\n".join(resumen))
        guardar_txt("resumen.txt", resumen, self.carpeta)
        return resultado
