import cv2
import sounddevice as sd
import numpy as np
import threading
import queue
import time
import sys

from ultralytics import YOLO
from datetime import datetime
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from detector_anomalias import DetectorAnomalias
from nucleo_soc import NucleoSOC


class MiniSOCIntegrado:

    def __init__(self):

        print("Cargando modelo YOLO...")

        self.modelo = YOLO(str(Path(__file__).resolve().parent / "yolov8n.pt"))

        self.eventos = queue.Queue()
        self.ejecutando = True
        self.nucleo = NucleoSOC()

        # Configuracion de audio
        self.umbral_audio = 0.04
        self.intervalo_alerta = 5

        # Detector inteligente
        self.detector_anomalias = DetectorAnomalias()
        self.tiempo_aprendizaje = 10
        self.sonidos_normales = []
        self.entrenamiento_completado = False

        self.ultima_persona = 0
        self.ultimo_audio = 0
        self.ultima_anomalia = 0

        # Archivos
        self.carpeta = (
            Path(__file__).resolve().parent.parent / "resultados"
        )

        self.carpeta.mkdir(exist_ok=True)

        self.archivo = self.carpeta / "eventos_integrados.txt"

    def registrar_evento(self, sensor, descripcion, nivel):

        fecha = datetime.now().strftime("%d/%m/%Y %H:%M:%S")

        evento = (
            f"{fecha} | {sensor} | "
            f"{nivel} | {descripcion}"
        )

        print("\n[MINI SOC] " + evento)

        with open(
            self.archivo,
            "a",
            encoding="utf-8"
        ) as archivo:

            archivo.write(evento + "\n")

    def procesar_camara(self):

        camara = cv2.VideoCapture(0)

        if not camara.isOpened():

            self.eventos.put((
                "CAMARA",
                "No se pudo abrir la camara",
                "ERROR"
            ))

            self.ejecutando = False
            return

        print("[CAMARA] Sensor iniciado.")

        while self.ejecutando:

            correcto, imagen = camara.read()

            if not correcto:
                break

            resultados = self.modelo(
                imagen,
                verbose=False
            )

            cantidad = 0

            for resultado in resultados:

                for caja in resultado.boxes:

                    if int(caja.cls[0]) == 0:
                        cantidad += 1

            imagen_anotada = resultados[0].plot()

            cv2.putText(
                imagen_anotada,
                f"Personas: {cantidad}",
                (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                1,
                (0, 255, 0),
                2
            )

            cv2.imshow(
                "MINI SOC - Monitoreo",
                imagen_anotada
            )

            tiempo = time.time()

            if (
                cantidad > 0
                and tiempo - self.ultima_persona >= self.intervalo_alerta
            ):

                self.eventos.put((
                    "CAMARA",
                    f"{cantidad} persona(s) detectada(s)",
                    "ALERTA"
                ))

                self.ultima_persona = tiempo

            tecla = cv2.waitKey(1) & 0xFF

            if tecla == ord("q"):
                break

        camara.release()
        cv2.destroyAllWindows()

        self.ejecutando = False

    def procesar_audio(self):

        frecuencia = 16000
        tamano = frecuencia // 2

        print("[AUDIO] Sensor iniciado.")
        print("[AUDIO] Aprendiendo sonido ambiente durante 10 segundos...")

        inicio_aprendizaje = time.time()

        try:

            with sd.InputStream(
                samplerate=frecuencia,
                channels=1,
                dtype="float32",
                blocksize=tamano
            ) as microfono:

                while self.ejecutando:

                    audio, overflow = microfono.read(tamano)

                    audio = audio.flatten()

                    rms = float(np.sqrt(np.mean(audio ** 2)))

                    tiempo = time.time()

                    # Fase 1: aprendizaje del ambiente
                    if not self.entrenamiento_completado:

                        self.sonidos_normales.append(rms)

                        transcurrido = tiempo - inicio_aprendizaje

                        if transcurrido >= self.tiempo_aprendizaje:

                            self.detector_anomalias.entrenar(
                                self.sonidos_normales
                            )

                            self.entrenamiento_completado = (
                                self.detector_anomalias.entrenado
                            )

                            if self.entrenamiento_completado:

                                print(
                                    "[AUDIO] Aprendizaje completado. "
                                    "Monitoreo inteligente activado."
                                )

                            else:

                                print(
                                    "[AUDIO] No se pudo entrenar. "
                                    "Se necesitan mas muestras."
                                )

                        continue

                    # Fase 2: deteccion de anomalías
                    anomalia = self.detector_anomalias.detectar(rms)

                    if (
                        anomalia
                        and tiempo - self.ultima_anomalia
                        >= self.intervalo_alerta
                    ):

                        self.eventos.put((
                            "MICROFONO",
                            f"ANOMALIA SONORA detectada (RMS: {rms:.3f})",
                            "ALERTA"
                        ))

                        self.ultima_anomalia = tiempo

                    # Fase 3: umbral tradicional
                    if (
                        rms > self.umbral_audio
                        and tiempo - self.ultimo_audio
                        >= self.intervalo_alerta
                    ):

                        self.eventos.put((
                            "MICROFONO",
                            f"Sonido elevado (RMS: {rms:.3f})",
                            "ADVERTENCIA"
                        ))

                        self.ultimo_audio = tiempo

        except Exception as error:

            self.eventos.put((
                "MICROFONO",
                str(error),
                "ERROR"
            ))

            self.ejecutando = False

    def procesar_eventos(self):

        while self.ejecutando or not self.eventos.empty():

            try:

                sensor, descripcion, nivel = self.eventos.get(
                    timeout=0.5
                )

                # Registrar y clasificar el evento mediante el nucleo
                self.nucleo.registrar_evento(
                    sensor,
                    descripcion,
                    nivel
                )

                self.eventos.task_done()

            except queue.Empty:
                continue

        # Mostrar resumen al finalizar el monitoreo
        self.nucleo.mostrar_resumen()

    def ejecutar(self):

        print("\n========== MINI SOC ==========")
        print("Iniciando monitoreo simultaneo...")
        print("Aprendizaje de sonido: 10 segundos.")
        print("Umbral RMS:", self.umbral_audio)
        print("Presiona Q en la ventana de la camara para salir.")
        print("==============================\n")

        hilo_audio = threading.Thread(
            target=self.procesar_audio,
            daemon=True
        )

        hilo_eventos = threading.Thread(
            target=self.procesar_eventos,
            daemon=True
        )

        hilo_eventos.start()
        hilo_audio.start()

        try:

            self.procesar_camara()

        finally:

            self.ejecutando = False

            hilo_audio.join(timeout=3)
            hilo_eventos.join(timeout=3)

            print("\nMonitoreo finalizado.")
            print("Revisa la carpeta resultados.")


if __name__ == "__main__":

    sistema = MiniSOCIntegrado()
    sistema.ejecutar()
