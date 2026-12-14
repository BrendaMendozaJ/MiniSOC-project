"""Vista EN VIVO del Mini-SOC en la Jetson: muestra la camara en la pantalla con las cajas de YOLO, el nivel
de sonido del microfono, el nivel de severidad y las alertas, para ver con los propios ojos que detecta el sistema.

Usa el mismo motor de correlacion (R1-R4), registro y respuesta que main.py, asi las alertas son las reales.

Ejecutar (en la pantalla de la Jetson, con el entorno activado):
    python jetson/vista_en_vivo.py --guiada

Teclas (con la ventana de la camara seleccionada):
    q  salir           s  guardar una captura de la pantalla en ~/capturas_minisoc/ (fuera del repositorio)
    e  marca "entra una persona"    x  marca "sale la persona"    a  marca "aplauso"
    d  marca "entran 2 o mas personas"
Las marcas las pone quien opera el teclado en el momento real (retraso humano ~0,3 s): sirven como verdad-terreno
aproximada para comparar luego con las alertas.

Al terminar guarda en resultados_jetson/vista/: registro_vista.txt/.jsonl, marcas.csv y resumen_vista.txt
(con la latencia de YOLO y los cuadros por segundo MEDIDOS). Con --grabar tambien guarda vista.mp4 (local; los .mp4
no se suben a GitHub). Las capturas y videos tienen caras: no los suban.
"""
import argparse
import collections
import csv
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from minisoc.detector_audio import DetectorAudioReal  # noqa: E402
from minisoc.detector_visual import opciones_inferencia  # noqa: E402
from minisoc.evento import Evento  # noqa: E402
from minisoc.fusion import MotorCorrelacion  # noqa: E402
from minisoc.registro import Registro  # noqa: E402
from minisoc.respuesta import Respuesta  # noqa: E402
from minisoc.utilidades import guardar_txt  # noqa: E402

COLORES = {"INFO": (200, 200, 200), "BAJA": (0, 200, 0), "MEDIA": (0, 165, 255), "ALTA": (0, 0, 255)}   # BGR
FASES_GUIADAS = [(0, "TODOS FUERA del cuadro y SILENCIO (tecla x al salir)"), (10, "ENTRA UNA persona, sin hacer ruido (e)"),
                 (20, "APLAUDAN 3 veces con la persona en cuadro (a)"), (30, "La persona SALE (x) y alguien aplaude (a)"),
                 (40, "ENTRAN 2 o 3 personas sin hacer ruido (d)")]
CICLO_S = 50          # la escena guiada se repite cada CICLO_S segundos (mas rondas = mas casos para evaluar)
TECLAS_MARCA = {ord("e"): "entra_persona", ord("x"): "sale_persona", ord("a"): "aplauso", ord("d"): "dos_personas"}


def detectar_camara(max_indice=4):
    """Primer indice de camara que entrega cuadros, o None."""
    for i in range(max_indice):
        cap = cv2.VideoCapture(i)
        ok = False
        for _ in range(5):                      # los primeros cuadros pueden salir negros
            ok, _f = cap.read()
        cap.release()
        if ok:
            return i
    return None


def detectar_microfono(fs=16000):
    """Indice del primer microfono de ENTRADA que abre a `fs` (prefiere los USB), o None."""
    import sounddevice as sd
    cand = []
    for i, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] > 0 and "tegra" not in d["name"].lower():
            n = d["name"].lower()
            prio = 0 if any(k in n for k in ("usb", "camera", "webcam")) else (1 if n in ("pulse", "default") else 2)
            cand.append((prio, i))
    for _p, i in sorted(cand):
        try:
            sd.check_input_settings(device=i, samplerate=fs, channels=1, dtype="float32")
            return i
        except Exception:                        # noqa: BLE001  (probar el siguiente)
            continue
    return None


class AudioConNivel(DetectorAudioReal):
    """Igual que DetectorAudioReal, pero recuerda el nivel del ultimo bloque para dibujarlo en pantalla."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.nivel_rms = 0.0
        self.anomalo = False

    def leer_eventos(self, t):
        x = self._grabar_features()
        es_anomalia, puntaje = self.modelo.evaluar(x)
        self.nivel_rms, self.anomalo = float(x[0]), bool(es_anomalia)
        if es_anomalia:
            return [Evento(t, "microfono", "sonido_anomalo", round(min(0.99, max(0.5, puntaje)), 2),
                           {"rms": round(x[0], 4)})]
        return []


class HiloAudio(threading.Thread):
    """Calibra y lee el microfono en un hilo aparte (cada lectura bloquea 0,5 s) para que la imagen no se trabe."""

    def __init__(self, audio):
        super().__init__(daemon=True)
        self.audio = audio
        self.eventos = collections.deque()
        self.listo = threading.Event()        # True cuando termino la calibracion (o fallo)
        self.parar = threading.Event()
        self.error = None
        self.t0 = None                        # instante en que empieza la escena (despues de calibrar)

    def run(self):
        try:
            self.audio.iniciar()              # calibra ~20 s
            self.t0 = time.time()
            self.listo.set()
            while not self.parar.is_set():
                for e in self.audio.leer_eventos(time.time() - self.t0):
                    self.eventos.append(e)
        except Exception as ex:               # noqa: BLE001
            self.error = ex
            self.listo.set()
        finally:
            try:
                self.audio.cerrar()
            except Exception:                 # noqa: BLE001
                pass

    def sacar(self):
        sacados = []
        while self.eventos:
            sacados.append(self.eventos.popleft())
        return sacados


class LectorTeclado(threading.Thread):
    """Lee teclas de la TERMINAL sin Enter (si la ventana de la camara no recibe el teclado, sirve la terminal).
    Solo actua si la entrada es una terminal real; si no, no hace nada."""

    def __init__(self):
        super().__init__(daemon=True)
        self.cola = collections.deque()
        self.parar = threading.Event()
        self.activo = False

    def run(self):
        try:
            import select
            import termios
            import tty
            if not sys.stdin.isatty():
                return
            fd = sys.stdin.fileno()
            viejo = termios.tcgetattr(fd)
        except (ImportError, OSError, ValueError):
            return
        try:
            tty.setcbreak(fd)
            self.activo = True
            while not self.parar.is_set():
                listos, _, _ = select.select([fd], [], [], 0.1)
                if listos:
                    datos = os.read(fd, 32)        # os.read (no sys.stdin.read): sin bufer de Python que esconda teclas
                    for ch in datos.decode("utf-8", "ignore"):
                        self.cola.append(ch)
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, viejo)

    def sacar(self):
        out = []
        while self.cola:
            out.append(self.cola.popleft())
        return out

    def detener(self):
        self.parar.set()
        if self.is_alive():
            self.join(timeout=1.0)


class VistaEnVivo:
    def __init__(self, camara=0, modelo="prototipo_vision/yolov8n.pt", dispositivo=None, media_precision=False,
                 microfono=None, segundos=0, carpeta="resultados_jetson/vista", grabar=False, guiada=False,
                 mostrar=True, audio=None, cargar_modelo=None, confianza=0.4):
        self.camara = camara
        self.modelo_ruta = modelo
        self.dispositivo = dispositivo
        self.media_precision = media_precision
        self.segundos = segundos              # 0 = hasta presionar q
        self.carpeta = carpeta
        self.grabar = grabar
        self.guiada = guiada
        self.mostrar = mostrar
        self.confianza = confianza
        self.audio = audio if audio is not None else AudioConNivel(dispositivo=microfono)
        self.cargar_modelo = cargar_modelo or self._cargar_yolo
        self.carpeta_capturas = os.path.join(os.path.expanduser("~"), "capturas_minisoc")
        self.marcas, self.alertas, self.latencias_ms = [], [], []
        self.teclas_log = []          # TODAS las teclas recibidas (ventana o terminal), para diagnosticar

    def _cargar_yolo(self):
        from ultralytics import YOLO
        return YOLO(self.modelo_ruta)

    def _abrir_camara(self):
        if isinstance(self.camara, int):
            cap = cv2.VideoCapture(self.camara)
            cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))   # mas cuadros por segundo por USB
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        else:
            cap = cv2.VideoCapture(self.camara)                              # (pruebas: un video como fuente)
        if not cap.isOpened():
            raise RuntimeError(f"No se pudo abrir la camara/video: {self.camara}")
        return cap

    # ---------------------------------------------------------------- dibujo
    @staticmethod
    def _texto(img, texto, org, escala=0.6, color=(255, 255, 255), grosor=1):
        """Texto sobre un fondo negro (legible sobre cualquier imagen)."""
        (ancho, alto), base = cv2.getTextSize(texto, cv2.FONT_HERSHEY_SIMPLEX, escala, grosor)
        x, y = org
        cv2.rectangle(img, (x - 3, y - alto - 4), (x + ancho + 3, y + base + 2), (0, 0, 0), -1)
        cv2.putText(img, texto, org, cv2.FONT_HERSHEY_SIMPLEX, escala, color, grosor, cv2.LINE_AA)

    def dibujar(self, img, t, n, ms, fps, nivel, calibrando, marca):
        h, w = img.shape[:2]
        franja = img.copy()
        cv2.rectangle(franja, (0, 0), (w, 52), (0, 0, 0), -1)
        cv2.rectangle(franja, (0, h - 24 * (min(len(self.alertas), 4) + 1) - 6), (w, h), (0, 0, 0), -1)
        img = cv2.addWeighted(franja, 0.55, img, 0.45, 0)
        tiempo = "calibrando" if calibrando else f"t={t:5.1f}s"
        self._texto(img, f"{tiempo}  personas:{n}  YOLO:{ms:.0f} ms  {fps:.0f} FPS", (8, 20))
        self._texto(img, f"NIVEL: {nivel}", (w - 190, 22), 0.75, COLORES.get(nivel, (255, 255, 255)), 2)
        # nivel de sonido (dB respecto a 1.0, de -60 a 0)
        rms = max(getattr(self.audio, "nivel_rms", 0.0), 1e-6)
        db = 20 * np.log10(rms)
        largo = int(np.clip((db + 60) / 60, 0, 1) * 160)
        anomalo = bool(getattr(self.audio, "anomalo", False))
        cv2.rectangle(img, (60, 32), (60 + 160, 46), (90, 90, 90), 1)
        cv2.rectangle(img, (60, 32), (60 + largo, 46), (0, 0, 255) if anomalo else (0, 200, 0), -1)
        self._texto(img, "Audio", (8, 44), 0.5)
        if anomalo:
            self._texto(img, "SONIDO ANOMALO", (232, 44), 0.55, (0, 0, 255), 2)
        if calibrando:
            self._texto(img, "CALIBRANDO AUDIO ~20 s: nadie en cuadro y SILENCIO", (8, h // 2), 0.8, (0, 215, 255), 2)
        elif self.guiada:
            fase = [txt for ini, txt in FASES_GUIADAS if (t % CICLO_S) >= ini][-1]
            self._texto(img, f">>> RONDA {int(t // CICLO_S) + 1}: {fase}", (8, h // 2), 0.8, (255, 255, 0), 2)
        if marca:
            self._texto(img, f"marca: {marca}", (w - 260, 80), 0.6, (255, 255, 0), 2)
        for i, (ta, sev, regla, desc) in enumerate(self.alertas[-4:]):
            y = h - 8 - 24 * (len(self.alertas[-4:]) - 1 - i)
            self._texto(img, f"[{ta:6.2f}s] {sev} ({regla}) {desc}", (8, y), 0.55, COLORES.get(sev, (255, 255, 255)))
        return img

    # ---------------------------------------------------------------- bucle principal
    def ejecutar(self):
        os.makedirs(self.carpeta, exist_ok=True)
        os.makedirs(self.carpeta_capturas, exist_ok=True)
        print("Cargando YOLO...")
        modelo = self.cargar_modelo()
        extra = opciones_inferencia(self.dispositivo, self.media_precision)
        modelo(np.zeros((480, 640, 3), np.uint8), verbose=False, **extra)    # calentamiento
        cap = self._abrir_camara()
        hilo = HiloAudio(self.audio)
        hilo.start()
        motor, registro, respuesta = MotorCorrelacion(), Registro(), Respuesta(sonar=False)
        escritor, ultimo_paso, marca, t_marca = None, None, "", 0.0
        lector = LectorTeclado()
        if self.mostrar:
            lector.start()
        instantes = collections.deque(maxlen=30)
        n = 0
        try:
            while True:
                ok, frame = cap.read()
                if not ok:
                    break
                if hilo.error is not None:
                    raise RuntimeError(f"Fallo el microfono: {hilo.error}")
                ahora = time.time()
                calibrando = not hilo.listo.is_set()
                t = None if calibrando else ahora - hilo.t0
                ti = time.perf_counter()
                res = modelo(frame, verbose=False, classes=[0], conf=self.confianza, **extra)[0]
                ms = (time.perf_counter() - ti) * 1000
                n = len(res.boxes)
                imagen = res.plot()
                if not calibrando:
                    self.latencias_ms.append(ms)
                    if ultimo_paso is None or t - ultimo_paso >= 0.5:      # misma cadencia que main.py
                        ultimo_paso = t
                        nuevos = hilo.sacar()
                        if n:
                            nuevos.append(Evento(t, "camara", "persona", round(float(res.boxes.conf.mean()), 2),
                                                 {"n_personas": n}))
                        for e in nuevos:
                            registro.evento(e)
                        for a in motor.procesar(nuevos, t):
                            registro.alerta(a)
                            registro.respuesta(a, respuesta.ejecutar(a))
                            self.alertas.append((a.t, a.severidad.name, a.regla, a.descripcion))
                    if self.segundos and t >= self.segundos:
                        break
                instantes.append(ahora)
                fps = (len(instantes) - 1) / (instantes[-1] - instantes[0]) if len(instantes) > 1 else 0.0
                if ahora - t_marca > 2.0:
                    marca = ""
                imagen = self.dibujar(imagen, t or 0.0, n, ms, fps, motor.nivel_actual.name, calibrando, marca)
                if self.grabar:
                    if escritor is None:
                        escritor = cv2.VideoWriter(os.path.join(self.carpeta, "vista.mp4"),
                                                   cv2.VideoWriter_fourcc(*"mp4v"), 15,
                                                   (imagen.shape[1], imagen.shape[0]))
                    escritor.write(imagen)
                if self.mostrar:
                    try:
                        cv2.imshow("Mini-SOC Jetson  (q salir | s captura | e entra | d dos+ | x sale | a aplauso)", imagen)
                    except cv2.error as ex:
                        raise RuntimeError("No se pudo abrir la ventana. Ejecuten desde la pantalla de la Jetson "
                                           "(o con export DISPLAY=:0) y con opencv-python (no 'headless').") from ex
                    k_ventana = cv2.waitKey(1) & 0xFF
                    k_terminal = [ord(c.lower()) for c in lector.sacar() if ord(c) < 256]
                    if k_ventana != 255:
                        self.teclas_log.append((-1.0 if t is None else round(t, 2), "ventana", k_ventana))
                    for k in k_terminal:
                        self.teclas_log.append((-1.0 if t is None else round(t, 2), "terminal", k))
                    teclas = [k_ventana] + k_terminal
                    salir = False
                    for tecla in teclas:
                        if tecla == ord("q"):
                            salir = True
                        elif tecla == ord("s"):
                            ruta = os.path.join(self.carpeta_capturas, time.strftime("captura_%Y%m%d_%H%M%S.jpg"))
                            cv2.imwrite(ruta, imagen)
                            print(f"Captura guardada: {ruta}")
                        elif tecla in TECLAS_MARCA:
                            if calibrando:       # prueba de teclado: confirma que las teclas llegan, no se registra
                                marca, t_marca = f"teclado OK: {chr(tecla)}", ahora
                                print(f"teclado OK ({chr(tecla)}); aun calibrando, esta prueba no se registra")
                            else:
                                marca, t_marca = TECLAS_MARCA[tecla], ahora
                                self.marcas.append((round(t, 2), marca))
                                print(f"[{t:7.2f}s] MARCA {marca}")
                    if salir:
                        break
        finally:
            try:
                self._guardar_teclas(lector.activo)
            except OSError:
                pass
            lector.detener()
            hilo.parar.set()
            cap.release()
            if escritor is not None:
                escritor.release()
            if self.mostrar:
                cv2.destroyAllWindows()
        hilo.join(timeout=2)
        registro.guardar("registro_vista", self.carpeta)
        self._guardar(registro)
        return self.alertas

    def _guardar_teclas(self, lector_activo):
        with open(os.path.join(self.carpeta, "teclas_debug.txt"), "w", encoding="utf-8") as f:
            f.write("DIAGNOSTICO DE TECLAS (todas las que llego al programa)\n")
            f.write(f"Lector de la terminal activo: {'si' if lector_activo else 'NO (entrada no es una terminal)'}\n")
            f.write(f"Teclas recibidas: {len(self.teclas_log)} | marcas validas: {len(self.marcas)}\n")
            for t, origen, k in self.teclas_log:
                f.write(f"  t={t:7.2f}s{' (calibrando)' if t < 0 else ''}  origen={origen:8s}  tecla={chr(k) if 32 <= k < 127 else k!r}\n")
            if not self.teclas_log:
                f.write("  (ninguna: ni la ventana ni la terminal recibieron teclas)\n")

    def _guardar(self, registro):
        with open(os.path.join(self.carpeta, "marcas.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["t_s", "marca"])
            w.writerows(self.marcas)
        lat = sorted(self.latencias_ms)
        por_sev = collections.Counter(a[1] for a in self.alertas)
        lineas = ["VISTA EN VIVO DEL MINI-SOC (observacion; sin verdad-terreno salvo las marcas del operador)",
                  f"Modelo: {self.modelo_ruta} | dispositivo: {self.dispositivo if self.dispositivo is not None else 'auto'}"
                  f" | FP16: {'si' if self.media_precision else 'no'}",
                  f"Alertas: {len(self.alertas)} (" + ", ".join(f"{k}: {v}" for k, v in sorted(por_sev.items())) + ")",
                  f"Marcas del operador: {len(self.marcas)} (ver marcas.csv)"]
        if lat:
            lineas.append(f"Latencia de YOLO por cuadro: media {sum(lat) / len(lat):.1f} ms | mediana {lat[len(lat) // 2]:.1f}"
                          f" | p95 {lat[int(0.95 * (len(lat) - 1))]:.1f} | max {lat[-1]:.1f} ms ({len(lat)} cuadros)")
        lineas += ["", "Alertas:"] + [f"  [{t:6.2f}s] {s} ({r}) {d}" for t, s, r, d in self.alertas]
        guardar_txt("resumen_vista.txt", lineas, self.carpeta)
        print("\n" + "\n".join(lineas))
        print(f"\nGuardado en {self.carpeta}/")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Vista en vivo del Mini-SOC (camara en pantalla con YOLO)")
    ap.add_argument("--camara", type=int, default=None, help="indice de la camara (por defecto se detecta)")
    ap.add_argument("--microfono", type=int, default=None, help="indice del microfono (por defecto se detecta)")
    ap.add_argument("--modelo", default="prototipo_vision/yolov8n.pt")
    ap.add_argument("--dispositivo", default="0", help="cpu o 0 (GPU)")
    ap.add_argument("--fp16", action="store_true")
    ap.add_argument("--segundos", type=float, default=0, help="duracion de la escena tras calibrar (0 = hasta q)")
    ap.add_argument("--guiada", action="store_true", help="muestra en pantalla las fases de la escena")
    ap.add_argument("--grabar", action="store_true", help="guarda vista.mp4 (local)")
    ap.add_argument("--carpeta", default="resultados_jetson/vista")
    a = ap.parse_args()
    cam = a.camara if a.camara is not None else detectar_camara()
    mic = a.microfono if a.microfono is not None else detectar_microfono()
    if cam is None or mic is None:
        sys.exit(f"No encontre {'camara' if cam is None else 'microfono'}. Revisen las conexiones "
                 "(ls /dev/video*, python -m sounddevice) o indiquen --camara / --microfono.")
    print(f"Camara: {cam} | microfono: {mic}")
    disp = int(a.dispositivo) if a.dispositivo.isdigit() else a.dispositivo
    VistaEnVivo(cam, a.modelo, disp, a.fp16, mic, a.segundos, a.carpeta, a.grabar, a.guiada).ejecutar()
