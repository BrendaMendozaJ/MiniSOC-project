"""Mide el rendimiento del detector visual del Mini-SOC en una Jetson (o en cualquier equipo).

Usa la MISMA clase que la evaluacion (DetectorVisualVideo), asi la latencia por cuadro es comparable con la
medida en las laptops. Para cada dispositivo pedido (cpu, 0 = GPU) procesa un video grabado y guarda:
  - resumen_jetson.txt      latencia (media, mediana, p95, maxima), cuadros por segundo, CPU/GPU/RAM/temperatura
  - latencias_jetson.csv    latencia de cada cuadro
  - latencia_jetson.png     grafico de las latencias por dispositivo
  - tegrastats_<disp>.log   salida cruda de tegrastats (si existe), por si hay que revisar los numeros

Ejemplos:
    python jetson/medir_jetson.py --video datos/E4.mp4 --modelo prototipo_vision/yolov8n.pt
    python jetson/medir_jetson.py --video datos/E4.mp4 --modelo prototipo_vision/yolov8n.pt \
                                  --dispositivos cpu,0 --fp16 --cuadros 200

Solo se reportan los numeros que de verdad se midieron: si no hay tegrastats o GPU, esos campos dicen
"no disponible" y no se inventan.
"""
import argparse
import csv
import os
import platform
import re
import shutil
import statistics
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from minisoc.detector_visual import DetectorVisualVideo  # noqa: E402
from minisoc.evaluacion import normalizar_video  # noqa: E402
from minisoc.utilidades import guardar_figura, guardar_txt  # noqa: E402

NO_DISP = "no disponible"


def parsear_tegrastats(linea):
    """Extrae de UNA linea de tegrastats: RAM usada/total (MB), carga de GPU (GR3D_FREQ, %), carga media de
    los nucleos de CPU (%), temperatura maxima (C) y potencia total VDD_IN (mW). Lo que no aparezca queda en None.
    Formato esperado (puede variar un poco segun la version de JetPack):
        RAM 2345/7620MB (lfb 4x4MB) ... CPU [10%@1510,5%@1510,...] ... GR3D_FREQ 45% ... cpu@45.5C ... VDD_IN 4500mW/4400mW
    """
    d = {"ram_usada_mb": None, "ram_total_mb": None, "gpu_pct": None, "cpu_pct": None,
         "temp_max_c": None, "potencia_mw": None}
    m = re.search(r"RAM (\d+)/(\d+)MB", linea)
    if m:
        d["ram_usada_mb"], d["ram_total_mb"] = int(m.group(1)), int(m.group(2))
    m = re.search(r"GR3D_FREQ (\d+)%", linea)
    if m:
        d["gpu_pct"] = int(m.group(1))
    m = re.search(r"CPU \[([^\]]*)\]", linea)
    if m:
        cargas = [int(x) for x in re.findall(r"(\d+)%@", m.group(1))]   # "off" (nucleo apagado) no cuenta
        if cargas:
            d["cpu_pct"] = sum(cargas) / len(cargas)
    temps = [float(x) for x in re.findall(r"@(-?\d+(?:\.\d+)?)C", linea)]
    if temps:
        d["temp_max_c"] = max(temps)
    m = re.search(r"VDD_IN (\d+)mW", linea)
    if m:
        d["potencia_mw"] = int(m.group(1))
    return d


class MuestreadorSistema:
    """Anota CPU, GPU, RAM, temperatura y potencia mientras se mide. Usa `tegrastats` si existe (Jetson);
    si no, no inventa nada: los campos quedan vacios."""

    def __init__(self, ruta_log, intervalo_ms=500):
        self.ruta_log = ruta_log
        self.intervalo_ms = intervalo_ms
        self.muestras = []
        self._proc = None
        self._hilo = None
        self.disponible = shutil.which("tegrastats") is not None

    def _leer(self):
        with open(self.ruta_log, "w", encoding="utf-8") as log:
            for linea in self._proc.stdout:
                log.write(linea)
                self.muestras.append(parsear_tegrastats(linea))

    def iniciar(self):
        if not self.disponible:
            return
        try:
            self._proc = subprocess.Popen(["tegrastats", "--interval", str(self.intervalo_ms)],
                                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        except OSError:                        # p. ej. sin permisos: se mide solo la latencia
            self.disponible = False
            return
        self._hilo = threading.Thread(target=self._leer, daemon=True)
        self._hilo.start()

    def detener(self):
        if self._proc is not None:
            self._proc.terminate()
            self._proc.wait(timeout=5)
            self._hilo.join(timeout=5)

    def resumen(self):
        """Media y maximo de cada magnitud, o None si no hubo muestras."""
        res = {}
        for campo in ("cpu_pct", "gpu_pct", "ram_usada_mb", "temp_max_c", "potencia_mw"):
            vals = [m[campo] for m in self.muestras if m[campo] is not None]
            res[campo] = (sum(vals) / len(vals), max(vals)) if vals else None
        res["n_muestras"] = len(self.muestras)
        return res


def percentil(valores, p):
    v = sorted(valores)
    k = (len(v) - 1) * p / 100
    i = int(k)
    return v[i] + (v[min(i + 1, len(v) - 1)] - v[i]) * (k - i)


class MedidorJetson:
    """Corre el detector visual sobre un video para cada dispositivo y escribe los resultados."""

    def __init__(self, video, modelo="yolov8n.pt", dispositivos=("cpu",), cuadros=200, paso_s=0.5,
                 media_precision=False, carpeta="resultados_jetson", clase_visual=DetectorVisualVideo,
                 normalizar=True):
        self.video = video
        self.modelo = modelo
        self.dispositivos = list(dispositivos)
        self.cuadros = cuadros
        self.paso_s = paso_s
        self.media_precision = media_precision
        self.carpeta = carpeta
        self.clase_visual = clase_visual          # se puede reemplazar en pruebas
        self.normalizar = normalizar
        self.resultados = {}                      # dispositivo -> dict de metricas

    @staticmethod
    def info_sistema():
        info = [f"Equipo: {platform.node()} | {platform.platform()} | {platform.machine()}",
                f"Python {platform.python_version()}"]
        try:
            import torch
            info.append(f"PyTorch {torch.__version__} | CUDA disponible: {torch.cuda.is_available()}"
                        + (f" | GPU: {torch.cuda.get_device_name(0)}" if torch.cuda.is_available() else ""))
        except ImportError:
            info.append("PyTorch: no instalado")
        for nombre, cmd in (("Modo de energia (nvpmodel)", ["nvpmodel", "-q"]),):
            if shutil.which(cmd[0]):
                try:
                    out = subprocess.run(cmd, capture_output=True, text=True, timeout=10).stdout.strip()
                    info.append(f"{nombre}: " + " / ".join(x.strip() for x in out.splitlines() if x.strip()))
                except (OSError, subprocess.SubprocessError):
                    info.append(f"{nombre}: {NO_DISP}")
            else:
                info.append(f"{nombre}: {NO_DISP}")
        return info

    def _medir(self, dispositivo, video):
        dev = int(dispositivo) if str(dispositivo).isdigit() else dispositivo
        det = self.clase_visual(video, self.modelo, dispositivo=dev, media_precision=self.media_precision)
        muestreo = MuestreadorSistema(os.path.join(self.carpeta, f"tegrastats_{dispositivo}.log"))
        print(f"\n--- Dispositivo: {dispositivo} ---")
        det.iniciar()                                   # carga el modelo y hace el calentamiento
        duracion = det.duracion_s or (self.cuadros * self.paso_s)
        n = min(self.cuadros, max(1, int(duracion / self.paso_s)))
        muestreo.iniciar()
        t_ini = time.perf_counter()
        for i in range(n):
            det.leer_eventos(i * self.paso_s)
        total_s = time.perf_counter() - t_ini
        muestreo.detener()
        det.cerrar()
        lat = list(det.latencias_ms)
        if not lat:
            raise RuntimeError("No se midio ningun cuadro (el video esta vacio o no se pudo leer).")
        r = {"n": len(lat), "media": statistics.mean(lat), "mediana": statistics.median(lat),
             "p95": percentil(lat, 95), "max": max(lat), "min": min(lat),
             "fps_inferencia": 1000.0 / statistics.mean(lat), "total_s": total_s,
             "latencias": lat, "sistema": muestreo.resumen() if muestreo.disponible else None}
        print(f"  {r['n']} cuadros | media {r['media']:.1f} ms | p95 {r['p95']:.1f} ms | "
              f"{r['fps_inferencia']:.1f} cuadros/s (solo inferencia)")
        return r

    @staticmethod
    def _linea_sistema(nombre, par, unidad):
        return f"  {nombre}: media {par[0]:.1f}{unidad}, maxima {par[1]:.1f}{unidad}" if par else f"  {nombre}: {NO_DISP}"

    def ejecutar(self):
        os.makedirs(self.carpeta, exist_ok=True)
        video = normalizar_video(self.video) if self.normalizar else self.video
        for disp in self.dispositivos:
            self.resultados[disp] = self._medir(disp, video)
        self._guardar()
        return self.resultados

    def _guardar(self):
        lineas = ["MEDICION DEL DETECTOR VISUAL (YOLO)", f"Video: {os.path.basename(self.video)} | "
                  f"modelo: {self.modelo} | FP16: {'si' if self.media_precision else 'no'}"]
        lineas += self.info_sistema() + [""]
        for disp, r in self.resultados.items():
            lineas += [f"[Dispositivo: {disp}]",
                       f"  Cuadros medidos: {r['n']}",
                       f"  Latencia por cuadro (ms): media {r['media']:.1f} | mediana {r['mediana']:.1f} | "
                       f"p95 {r['p95']:.1f} | min {r['min']:.1f} | max {r['max']:.1f}",
                       f"  Cuadros por segundo (solo inferencia): {r['fps_inferencia']:.1f}"]
            s = r["sistema"]
            if s and s["n_muestras"]:
                lineas += [self._linea_sistema("CPU", s["cpu_pct"], " %"),
                           self._linea_sistema("GPU (GR3D)", s["gpu_pct"], " %"),
                           self._linea_sistema("RAM usada", s["ram_usada_mb"], " MB"),
                           self._linea_sistema("Temperatura", s["temp_max_c"], " C"),
                           self._linea_sistema("Potencia (VDD_IN)", s["potencia_mw"], " mW"),
                           f"  Muestras de tegrastats: {s['n_muestras']}"]
            else:
                lineas.append(f"  CPU/GPU/RAM/temperatura/potencia: {NO_DISP} (tegrastats no se ejecuto)")
            lineas.append("")
        ruta = guardar_txt("resumen_jetson.txt", lineas, self.carpeta)
        with open(os.path.join(self.carpeta, "latencias_jetson.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["dispositivo", "cuadro", "latencia_ms"])
            for disp, r in self.resultados.items():
                for i, v in enumerate(r["latencias"]):
                    w.writerow([disp, i, f"{v:.3f}"])
        fig, ax = plt.subplots(1, 2, figsize=(11, 4))
        for disp, r in self.resultados.items():
            ax[0].plot(r["latencias"], lw=0.8, label=f"{disp} (media {r['media']:.0f} ms)")
        ax[0].set_xlabel("Cuadro")
        ax[0].set_ylabel("Latencia (ms)")
        ax[0].set_title("Latencia por cuadro")
        ax[0].legend()
        ax[1].boxplot([r["latencias"] for r in self.resultados.values()])
        ax[1].set_xticklabels(list(self.resultados))     # (sin "labels=": cambia de nombre entre versiones)
        ax[1].set_ylabel("Latencia (ms)")
        ax[1].set_title("Distribucion por dispositivo")
        guardar_figura(fig, "latencia_jetson.png", self.carpeta)
        print("\n" + "\n".join(lineas))
        print(f"Resultados guardados en {self.carpeta}/ ({os.path.basename(ruta)}, latencias_jetson.csv, "
              "latencia_jetson.png)")


def dispositivos_por_defecto():
    """cpu, y 0 si PyTorch ve una GPU CUDA."""
    disp = ["cpu"]
    try:
        import torch
        if torch.cuda.is_available():
            disp.append("0")
    except ImportError:
        pass
    return disp


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Mide latencia y FPS del detector visual (Jetson)")
    parser.add_argument("--video", required=True, help="video grabado (p. ej. datos/E4.mp4)")
    parser.add_argument("--modelo", default="prototipo_vision/yolov8n.pt")
    parser.add_argument("--dispositivos", default=None, help="lista separada por comas: cpu,0 (por defecto: cpu y GPU si hay)")
    parser.add_argument("--cuadros", type=int, default=200, help="cuadros a medir por dispositivo")
    parser.add_argument("--fp16", action="store_true", help="media precision (solo GPU)")
    parser.add_argument("--resultados", default="resultados_jetson")
    args = parser.parse_args()
    disp = args.dispositivos.split(",") if args.dispositivos else dispositivos_por_defecto()
    MedidorJetson(args.video, args.modelo, disp, args.cuadros, media_precision=args.fp16,
                  carpeta=args.resultados).ejecutar()
