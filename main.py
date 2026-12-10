"""Mini-SOC multimodal - PC5 Proyecto Final Aplicado.

    python main.py --simulado            # sin camara ni microfono (datos falsos)
    python main.py --real --segundos 60 --modelo yolov8n.pt  # camara + microfono reales
    python main.py --archivos --video datos/E4.mp4 --audio datos/E4.wav --anotaciones datos/E4.json \
                   --audio-calibracion datos/calibracion.wav
    (para varios escenarios a la vez: python evaluar_lote.py --carpeta datos)
"""
import argparse

from minisoc.detector_audio import DetectorAudioReal, DetectorAudioSimulado
from minisoc.detector_visual import DetectorVisualSimulado, DetectorVisualYOLO
from minisoc.evaluacion import EvaluadorEscenario, convertir_a_wav
from minisoc.fusion import MotorCorrelacion
from minisoc.metricas import Metricas
from minisoc.nucleo import MiniSOC
from minisoc.registro import Registro
from minisoc.reporte import ReporteHTML
from minisoc.respuesta import Respuesta
from minisoc.simulacion import Escenario
from minisoc.utilidades import AVISO_SIMULADO, guardar_txt


class AplicacionMiniSOC:
    """Arma el sistema segun el modo y guarda todos los resultados."""

    def __init__(self, simulado: bool, segundos: float, modelo: str = "yolo11n.pt"):
        self.simulado = simulado
        self.segundos = segundos
        self.modelo = modelo
        self.registro = Registro()

    def ejecutar(self):
        if self.simulado:
            esc = Escenario(self.segundos)
            detectores = [DetectorVisualSimulado(esc), DetectorAudioSimulado(esc)]
            print(AVISO_SIMULADO)
        else:
            esc = None
            detectores = [DetectorVisualYOLO(modelo=self.modelo), DetectorAudioReal()]

        soc = MiniSOC(detectores, MotorCorrelacion(), Respuesta(sonar=not self.simulado), self.registro)
        alertas = soc.ejecutar(self.segundos, tiempo_real=not self.simulado)
        self.registro.guardar("registro_ejecucion")

        resumen = [f"Alertas emitidas: {len(alertas)}",
                   f"Eventos registrados: {len(soc.eventos)}"]
        r = None
        if esc is not None:
            r = Metricas(esc.incidentes).evaluar(alertas)
            resumen = [AVISO_SIMULADO] + resumen + Metricas.a_lineas(r)
            Metricas.linea_tiempo(esc, alertas)
        titulo = "Mini-SOC: ejecucion simulada" if self.simulado else "Mini-SOC: ejecucion en vivo"
        ReporteHTML(titulo, simulado=self.simulado).generar(
            soc, self.segundos, esc.incidentes if esc else None, r)
        print("\n" + "\n".join(resumen))
        guardar_txt("resumen_ejecucion.txt", resumen)
        print("\nResultados guardados en la carpeta resultados/ (abre resultados/reporte.html en el navegador)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Mini-SOC multimodal")
    modo = parser.add_mutually_exclusive_group()
    modo.add_argument("--simulado", action="store_true", help="datos falsos (por defecto)")
    modo.add_argument("--real", action="store_true", help="camara + microfono reales")
    modo.add_argument("--archivos", action="store_true", help="video/audio grabados")
    parser.add_argument("--segundos", type=float, default=80.0)
    parser.add_argument("--video", default=None)
    parser.add_argument("--audio", default=None, help=".wav (o m4a/mov: se convierte con ffmpeg)")
    parser.add_argument("--anotaciones", default=None, help=".json con los incidentes reales")
    parser.add_argument("--audio-calibracion", default=None)
    parser.add_argument("--calibracion-s", type=float, default=20.0)
    parser.add_argument("--modelo", default="yolo11n.pt")
    parser.add_argument("--nombre", default="escenario")
    parser.add_argument("--resultados", default="resultados")
    args = parser.parse_args()
    if args.archivos:
        audio = convertir_a_wav(args.audio) if args.audio else None
        cal = convertir_a_wav(args.audio_calibracion) if args.audio_calibracion else None
        EvaluadorEscenario(args.nombre, args.video, audio, args.anotaciones, cal, args.calibracion_s,
                           args.resultados, modelo=args.modelo).ejecutar()
    else:
        AplicacionMiniSOC(simulado=not args.real, segundos=args.segundos, modelo=args.modelo).ejecutar()
