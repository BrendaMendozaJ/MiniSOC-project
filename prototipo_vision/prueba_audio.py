
import sounddevice as sd
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path
from datetime import datetime


class DetectorAudio:

    def __init__(self):
        self.duracion = 10
        self.frecuencia = 16000
        self.umbral = 0.08

        self.carpeta = Path("resultados")
        self.carpeta.mkdir(exist_ok=True)

    def ejecutar(self):

        print("Iniciando prueba de micrófono...")
        print("Habla, aplaude o produce algunos sonidos.")

        try:
            audio = sd.rec(
                int(self.duracion * self.frecuencia),
                samplerate=self.frecuencia,
                channels=1,
                dtype="float32"
            )

            sd.wait()

        except Exception as error:
            print("Error al capturar audio:", error)
            return

        audio = audio.flatten()

        tamano_bloque = self.frecuencia // 2
        niveles = []

        for i in range(0, len(audio), tamano_bloque):

            bloque = audio[i:i + tamano_bloque]

            if len(bloque) > 0:

                rms = np.sqrt(np.mean(bloque ** 2))
                niveles.append(rms)

        alertas = sum(
            nivel > self.umbral
            for nivel in niveles
        )

        print("\nPRUEBA FINALIZADA")
        print("Bloques analizados:", len(niveles))
        print("Alertas por sonido elevado:", alertas)

        archivo = self.carpeta / "registro_audio.txt"

        with open(archivo, "w", encoding="utf-8") as f:

            f.write(f"Fecha: {datetime.now()}\n")
            f.write(f"Alertas: {alertas}\n")
            f.write(f"Niveles de sonido: {niveles}\n")

        plt.plot(niveles)
        plt.axhline(
            self.umbral,
            linestyle="--",
            label="Umbral de alerta"
        )

        plt.title("Analisis de sonido - Mini SOC")
        plt.xlabel("Intervalos de 0.5 segundos")
        plt.ylabel("Nivel de sonido RMS")
        plt.legend()

        plt.savefig(
            self.carpeta / "grafico_audio.png"
        )

        plt.show()

        print("Resultados guardados en la carpeta resultados.")


if __name__ == "__main__":

    detector = DetectorAudio()
    detector.ejecutar()
