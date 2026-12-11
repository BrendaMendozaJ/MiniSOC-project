"""Evalua TODOS los escenarios grabados de una carpeta y junta las metricas en un resumen global.

Estructura esperada de la carpeta de datos (ver docs/GUIA_ESCENARIOS.md):
    datos/
      calibracion.wav            (o .m4a/.mov: se convierte solo con ffmpeg)
      E1_sin_eventos.mp4  +  E1_sin_eventos.json
      E2_persona_sola.mp4 +  E2_persona_sola.json
      ...
El audio se extrae del propio video con ffmpeg si no existe un .wav con el mismo nombre.

    python evaluar_lote.py --carpeta datos --audio-calibracion datos/calibracion.wav
"""
import argparse
import glob
import os

import matplotlib.pyplot as plt

from minisoc.evaluacion import EXTENSIONES_VIDEO, EvaluadorEscenario, convertir_a_wav
from minisoc.reporte import ReporteHTML
from minisoc.utilidades import guardar_figura, guardar_txt


class EvaluadorLote:
    def __init__(self, carpeta_datos, carpeta_resultados="resultados", audio_calibracion=None,
                 calibracion_s=20.0, modelo="yolo11n.pt", clase_visual=None, dispositivo=None,
                 media_precision=False):
        self.carpeta_datos = carpeta_datos
        self.carpeta_resultados = carpeta_resultados
        self.audio_calibracion = audio_calibracion
        self.calibracion_s = calibracion_s
        self.modelo = modelo
        self.clase_visual = clase_visual
        self.dispositivo = dispositivo            # solo Jetson/GPU: None = automatico
        self.media_precision = media_precision
        self.resultados = []

    def _buscar_video(self, base):
        for ext in EXTENSIONES_VIDEO:
            ruta = os.path.join(self.carpeta_datos, base + ext)
            if os.path.exists(ruta):
                return ruta
        return None

    def descubrir(self):
        escenarios = []
        for json_ruta in sorted(glob.glob(os.path.join(self.carpeta_datos, "*.json"))):
            base = os.path.splitext(os.path.basename(json_ruta))[0]
            if base.startswith("plantilla"):
                continue
            video = self._buscar_video(base)
            wav = os.path.join(self.carpeta_datos, base + ".wav")
            if video is not None and not os.path.exists(wav):
                wav = convertir_a_wav(video)  # extrae el audio del video
            elif not os.path.exists(wav):
                wav = None
            if video is None and wav is None:
                print(f"AVISO: '{base}' tiene .json pero no video ni audio; se omite.")
                continue
            escenarios.append((base, video, wav, json_ruta))
        return escenarios

    def ejecutar(self):
        cal = convertir_a_wav(self.audio_calibracion) if self.audio_calibracion else None
        escenarios = self.descubrir()
        if not escenarios:
            raise SystemExit(f"No se encontraron escenarios (.json + video/audio) en '{self.carpeta_datos}'.")
        extra = {"clase_visual": self.clase_visual} if self.clase_visual else {}
        extra.update(dispositivo=self.dispositivo, media_precision=self.media_precision)
        for base, video, wav, json_ruta in escenarios:
            ev = EvaluadorEscenario(base, video=video, audio=wav, anotaciones=json_ruta,
                                    audio_calibracion=cal, calibracion_s=self.calibracion_s,
                                    carpeta=os.path.join(self.carpeta_resultados, base),
                                    modelo=self.modelo, **extra)
            self.resultados.append(ev.ejecutar())
        self._resumen_global()

    def _resumen_global(self):
        total = detectados = falsas = 0
        retardos, latencias = [], []
        nombres, det_por, tot_por, fa_por = [], [], [], []
        lineas = ["EVALUACION GLOBAL DEL MINI-SOC", f"Escenarios evaluados: {len(self.resultados)}", ""]
        for r in self.resultados:
            m = r["metricas"]
            if m is None:
                continue
            total += m["incidentes_total"]
            detectados += m["detectados"]
            falsas += m["falsas_alarmas"]
            retardos += m["retardos"]
            if r["latencia_ms_media"] is not None:
                latencias.append(r["latencia_ms_media"])
            nombres.append(r["nombre"])
            det_por.append(m["detectados"])
            tot_por.append(m["incidentes_total"])
            fa_por.append(m["falsas_alarmas"])
            lineas.append(f"{r['nombre']}: incidentes {m['detectados']}/{m['incidentes_total']}, "
                          f"falsas alarmas {m['falsas_alarmas']}")
        recall = f"{detectados / total:.0%}" if total else "n/d"
        precision = f"{detectados / (detectados + falsas):.0%}" if (detectados + falsas) else "n/d"
        mttd = f"{sum(retardos) / len(retardos):.2f} s" if retardos else "n/d"
        lineas += ["", f"Incidentes totales: {total} | detectados: {detectados} | recall: {recall}",
                   f"Falsas alarmas totales: {falsas} | precision (por incidente): {precision}",
                   f"MTTD global: {mttd}"]
        if latencias:
            lineas.append(f"Latencia visual media (promedio de escenarios): {sum(latencias) / len(latencias):.0f} ms")
        print("\n" + "\n".join(lineas))
        guardar_txt("evaluacion_global.txt", lineas, self.carpeta_resultados)
        ReporteHTML.indice_global(self.resultados, lineas, self.carpeta_resultados)
        if nombres:
            fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4))
            x = range(len(nombres))
            a1.bar([i - 0.2 for i in x], tot_por, width=0.4, label="incidentes reales")
            a1.bar([i + 0.2 for i in x], det_por, width=0.4, label="detectados")
            a1.set_xticks(list(x))
            a1.set_xticklabels(nombres, rotation=35, ha="right", fontsize=8)
            a1.set_title("Incidentes por escenario")
            a1.legend()
            a2.bar(list(x), fa_por, color="tab:red")
            a2.set_xticks(list(x))
            a2.set_xticklabels(nombres, rotation=35, ha="right", fontsize=8)
            a2.set_title("Falsas alarmas por escenario")
            fig.tight_layout()
            guardar_figura(fig, "evaluacion_global.png", self.carpeta_resultados)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluacion por lote de escenarios grabados")
    parser.add_argument("--carpeta", default="datos")
    parser.add_argument("--audio-calibracion", default=None,
                        help="audio de calibracion (silencio/ruido normal); si falta, se usan "
                             "los primeros --calibracion-s segundos de cada audio")
    parser.add_argument("--calibracion-s", type=float, default=20.0)
    parser.add_argument("--modelo", default="yolo11n.pt")
    parser.add_argument("--resultados", default="resultados",
                        help="en la Jetson usar otra carpeta (p. ej. resultados_jetson/evaluacion) para no pisar "
                             "los resultados de las laptops")
    parser.add_argument("--dispositivo", default=None, help="cpu o 0 (GPU); por defecto automatico")
    parser.add_argument("--fp16", action="store_true", help="YOLO en media precision (solo GPU)")
    args = parser.parse_args()
    disp = int(args.dispositivo) if args.dispositivo and args.dispositivo.isdigit() else args.dispositivo
    EvaluadorLote(args.carpeta, args.resultados, args.audio_calibracion,
                  args.calibracion_s, args.modelo, dispositivo=disp, media_precision=args.fp16).ejecutar()
