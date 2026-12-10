
import cv2
from ultralytics import YOLO
from pathlib import Path
from datetime import datetime


class DetectorPersonas:

    def __init__(self):
        print("Cargando modelo YOLO...")
        self.modelo = YOLO(str(Path(__file__).resolve().parent / "integracion" / "yolov8n.pt"))

        self.carpeta = Path("resultados")
        self.carpeta.mkdir(exist_ok=True)

        self.personas_detectadas = 0

    def ejecutar(self):

        camara = cv2.VideoCapture(0)

        if not camara.isOpened():
            print("ERROR: No se pudo abrir la cámara.")
            return

        print("Cámara iniciada correctamente.")
        print("Presiona Q para salir.")
        print("Presiona S para guardar una imagen.")

        while True:

            correcto, imagen = camara.read()

            if not correcto:
                print("Error al capturar imagen.")
                break

            resultados = self.modelo(
                imagen,
                verbose=False
            )

            cantidad = 0

            for resultado in resultados:

                for caja in resultado.boxes:

                    clase = int(caja.cls[0])

                    # Clase 0 = persona
                    if clase == 0:
                        cantidad += 1

            self.personas_detectadas = cantidad

            imagen_anotada = resultados[0].plot()

            cv2.imshow(
                "MINI SOC - Deteccion de personas",
                imagen_anotada
            )

            print(
                f"\rPersonas detectadas: {cantidad}",
                end=""
            )

            tecla = cv2.waitKey(1) & 0xFF

            if tecla == ord("s"):

                nombre = datetime.now().strftime(
                    "captura_%Y%m%d_%H%M%S.jpg"
                )

                ruta = self.carpeta / nombre

                cv2.imwrite(str(ruta), imagen_anotada)

                print(f"\nImagen guardada: {ruta}")

            elif tecla == ord("q"):
                break

        camara.release()
        cv2.destroyAllWindows()

        print("\nPrueba finalizada.")


if __name__ == "__main__":

    detector = DetectorPersonas()
    detector.ejecutar()
