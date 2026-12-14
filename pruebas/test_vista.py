"""Prueba de la vista en vivo (jetson/vista_en_vivo.py) SIN camara, microfono, GPU ni pantalla.

    python -m unittest pruebas.test_vista -v

Usa un video sintetico como camara, un 'modelo' falso que cuenta manchas blancas y un microfono falso que
da un sonido anomalo despues de unos segundos. Comprueba que corre, genera alertas y guarda los archivos.
"""
import csv
import os
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

try:
    import cv2
    import numpy as np
except ImportError:
    cv2 = None

if cv2 is not None:
    from jetson.vista_en_vivo import VistaEnVivo
    from minisoc.evento import Evento


class _Cajas(list):
    def __init__(self, n):
        super().__init__([0] * n)
        self.conf = np.full(n, 0.9)


class _Resultado:
    def __init__(self, frame, n):
        self.frame, self.boxes = frame, _Cajas(n)

    def plot(self):
        return self.frame.copy()


def _modelo_falso(frame, **_kw):
    time.sleep(0.03)
    n = 1 if (frame[:, :, 0] > 200).mean() > 0.05 else 0
    return [_Resultado(frame, n)]


class _AudioFalso:
    nivel_rms, anomalo = 0.05, True

    def __init__(self):
        self.t0 = time.time()

    def iniciar(self):
        time.sleep(0.2)                                  # "calibracion"

    def leer_eventos(self, t):
        time.sleep(0.2)
        return [Evento(t, "microfono", "sonido_anomalo", 0.9, {"rms": 0.05})]

    def cerrar(self):
        pass


@unittest.skipUnless(cv2 is not None, "requiere opencv")
class PruebasVista(unittest.TestCase):
    def test_corre_con_video_y_guarda_resultados(self):
        with tempfile.TemporaryDirectory() as tmp:
            video = os.path.join(tmp, "v.mp4")
            out = cv2.VideoWriter(video, cv2.VideoWriter_fourcc(*"mp4v"), 10, (320, 240))
            for i in range(120):
                f = np.zeros((240, 320, 3), np.uint8)
                if i >= 20:                               # una "persona" (mancha blanca) desde el cuadro 20
                    cv2.rectangle(f, (40, 40), (200, 220), (255, 255, 255), -1)
                out.write(f)
            out.release()
            carpeta = os.path.join(tmp, "vista")
            v = VistaEnVivo(video, "falso", None, False, None, 0, carpeta, grabar=True, guiada=True,
                            mostrar=False, audio=_AudioFalso(), cargar_modelo=lambda: _modelo_falso)
            v.carpeta_capturas = os.path.join(tmp, "caps")
            alertas = v.ejecutar()
            self.assertGreaterEqual(len(alertas), 1, "debio emitir al menos una alerta")
            self.assertIn("ALTA", [a[1] for a in alertas])      # persona + sonido anomalo -> R1 ALTA
            for nombre in ("registro_vista.txt", "registro_vista.jsonl", "marcas.csv", "resumen_vista.txt", "vista.mp4"):
                self.assertTrue(os.path.exists(os.path.join(carpeta, nombre)), nombre)
            with open(os.path.join(carpeta, "resumen_vista.txt"), encoding="utf-8") as f:
                self.assertIn("Latencia de YOLO", f.read())

    def test_marcas_con_teclas_de_la_ventana(self):
        """Simula teclas en la ventana: una durante la calibracion (solo prueba de teclado) y tres reales."""
        with tempfile.TemporaryDirectory() as tmp:
            video = os.path.join(tmp, "v.mp4")
            out = cv2.VideoWriter(video, cv2.VideoWriter_fourcc(*"mp4v"), 10, (320, 240))
            for _ in range(150):
                out.write(np.full((240, 320, 3), 40, np.uint8))
            out.release()
            guion = {2: ord("e"), 50: ord("x"), 70: ord("a"), 90: ord("d")}
            llamadas = {"n": 0}

            def falsa_waitkey(_ms):
                llamadas["n"] += 1
                return guion.get(llamadas["n"], 255)

            carpeta = os.path.join(tmp, "vista")
            v = VistaEnVivo(video, "falso", None, False, None, 0, carpeta, mostrar=True,
                            audio=_AudioFalso(), cargar_modelo=lambda: _modelo_falso)
            v.carpeta_capturas = os.path.join(tmp, "caps")
            with mock.patch.object(cv2, "imshow"), mock.patch.object(cv2, "destroyAllWindows"), \
                    mock.patch.object(cv2, "waitKey", side_effect=falsa_waitkey):
                v.ejecutar()
            with open(os.path.join(carpeta, "marcas.csv"), encoding="utf-8", newline="") as f:
                marcas = [fila["marca"] for fila in csv.DictReader(f)]
            self.assertEqual(marcas, ["sale_persona", "aplauso", "dos_personas"])   # la 'e' fue prueba de teclado
            with open(os.path.join(carpeta, "teclas_debug.txt"), encoding="utf-8") as f:
                dep = f.read()
            self.assertIn("Teclas recibidas: 4 | marcas validas: 3", dep)       # e (prueba) + x + a + d
            self.assertIn("origen=ventana", dep)

    @unittest.skipUnless(sys.platform != "win32", "requiere pty")
    def test_lector_de_teclado_desde_una_terminal_real(self):
        import pty
        raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        maestro, esclavo = pty.openpty()
        codigo = ("import sys,time; sys.path.insert(0, %r); from jetson.vista_en_vivo import LectorTeclado; "
                  "l=LectorTeclado(); l.start(); t=time.time()\n"
                  "while not l.activo and time.time()-t < 10: time.sleep(0.05)\n"
                  "print('LISTO', flush=True); time.sleep(1.5); print('TECLAS=' + ''.join(l.sacar())); l.detener()"
                  % raiz)
        proc = subprocess.Popen([sys.executable, "-c", codigo], stdin=esclavo, stdout=subprocess.PIPE, text=True)
        self.assertEqual(proc.stdout.readline().strip(), "LISTO")
        os.write(maestro, b"ea")                         # dos teclas SIN Enter, ya en modo "una tecla"
        salida, _ = proc.communicate(timeout=15)
        os.close(maestro)
        os.close(esclavo)
        self.assertIn("TECLAS=ea", salida)

    def test_el_dibujo_no_falla_en_ningun_estado(self):
        v = VistaEnVivo(0, mostrar=False, audio=_AudioFalso(), cargar_modelo=lambda: _modelo_falso, guiada=True)
        v.alertas = [(1.0, "BAJA", "R4", "x"), (2.0, "MEDIA", "R3", "y"), (3.0, "ALTA", "R1", "z")]
        for calibrando in (True, False):
            img = v.dibujar(np.zeros((480, 640, 3), np.uint8), 12.0, 2, 30.0, 20.0, "ALTA", calibrando, "aplauso")
            self.assertEqual(img.shape, (480, 640, 3))


if __name__ == "__main__":
    unittest.main()
