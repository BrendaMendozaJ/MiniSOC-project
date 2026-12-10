
from datetime import datetime
from pathlib import Path
import csv


class NucleoSOC:

    def __init__(self):

        self.carpeta = Path(__file__).resolve().parent / "resultados"
        self.carpeta.mkdir(exist_ok=True)

        self.archivo = self.carpeta / "eventos_soc.txt"
        self.archivo_csv = self.carpeta / "eventos_soc.csv"

        self.total_eventos = 0
        self.alertas = 0
        self.advertencias = 0
        self.informacion = 0
        self.errores = 0

        self.historial = []

        # Crear CSV con encabezados si no existe
        if not self.archivo_csv.exists():

            with open(
                self.archivo_csv,
                "w",
                newline="",
                encoding="utf-8"
            ) as archivo:

                escritor = csv.writer(archivo)

                escritor.writerow([
                    "Fecha",
                    "Hora",
                    "Sensor",
                    "Nivel",
                    "Descripcion"
                ])

    def clasificar_evento(self, nivel):

        nivel = nivel.upper()

        if nivel == "ALERTA":
            self.alertas += 1

        elif nivel == "ADVERTENCIA":
            self.advertencias += 1

        elif nivel == "ERROR":
            self.errores += 1

        else:
            self.informacion += 1

    def registrar_evento(self, sensor, descripcion, nivel):

        ahora = datetime.now()

        fecha = ahora.strftime("%d/%m/%Y")
        hora = ahora.strftime("%H:%M:%S")

        nivel = nivel.upper()

        evento = {
            "fecha": fecha,
            "hora": hora,
            "sensor": sensor,
            "nivel": nivel,
            "descripcion": descripcion
        }

        self.total_eventos += 1
        self.historial.append(evento)

        self.clasificar_evento(nivel)

        print("\n========== NUEVO EVENTO ==========")
        print("Fecha:", fecha)
        print("Hora:", hora)
        print("Sensor:", sensor)
        print("Nivel:", nivel)
        print("Descripcion:", descripcion)
        print("==================================")

        # Guardar en TXT
        with open(
            self.archivo,
            "a",
            encoding="utf-8"
        ) as archivo:

            archivo.write(
                f"{fecha} {hora} | {sensor} | "
                f"{nivel} | {descripcion}\n"
            )

        # Guardar en CSV
        with open(
            self.archivo_csv,
            "a",
            newline="",
            encoding="utf-8"
        ) as archivo:

            escritor = csv.writer(archivo)

            escritor.writerow([
                fecha,
                hora,
                sensor,
                nivel,
                descripcion
            ])

    def mostrar_resumen(self):

        print("\n========== RESUMEN MINI SOC ==========")

        print("Total de eventos:", self.total_eventos)
        print("Alertas:", self.alertas)
        print("Advertencias:", self.advertencias)
        print("Informacion:", self.informacion)
        print("Errores:", self.errores)

        print("--------------------------------------")

        print("Archivo TXT:", self.archivo)
        print("Archivo CSV:", self.archivo_csv)

        print("======================================")

    def ejecutar_prueba(self):

        print("Iniciando prueba del nucleo Mini-SOC...")

        self.registrar_evento(
            "CAMARA",
            "Persona detectada",
            "ALERTA"
        )

        self.registrar_evento(
            "MICROFONO",
            "Sonido elevado",
            "ADVERTENCIA"
        )

        self.registrar_evento(
            "CAMARA",
            "Deteccion informativa de prueba",
            "INFORMACION"
        )

        self.registrar_evento(
            "MICROFONO",
            "Error de prueba",
            "ERROR"
        )

        self.mostrar_resumen()


if __name__ == "__main__":

    nucleo = NucleoSOC()
    nucleo.ejecutar_prueba()
