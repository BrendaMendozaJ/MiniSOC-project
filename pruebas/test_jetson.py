"""Pruebas de las herramientas para la Jetson (corren en cualquier equipo, sin Jetson ni GPU).

    python -m unittest pruebas.test_jetson -v

Ojo: la linea de tegrastats de abajo es un EJEMPLO con el formato documentado; hay que confirmar en la
Jetson real que el analizador la lee bien (el script guarda la salida cruda en tegrastats_<disp>.log).
"""
import os
import tempfile
import unittest

try:
    import cv2
    import numpy as np
except ImportError:
    cv2 = None

from jetson.medir_jetson import MedidorJetson, parsear_tegrastats, percentil
from minisoc.detector_visual import opciones_inferencia

LINEA = ("12-11-2026 16:30:00 RAM 2345/7620MB (lfb 4x4MB) SWAP 0/3810MB (cached 0MB) "
         "CPU [10%@1510,20%@1510,off,30%@1510,40%@1510,5%@1510] GR3D_FREQ 45% "
         "cpu@45.5C soc2@44.1C tj@46.2C VDD_IN 4500mW/4400mW VDD_CPU_GPU_CV 1200mW/1100mW")


class PruebasAnalizador(unittest.TestCase):
    def test_lee_los_campos_de_una_linea_de_tegrastats(self):
        d = parsear_tegrastats(LINEA)
        self.assertEqual((d["ram_usada_mb"], d["ram_total_mb"]), (2345, 7620))
        self.assertEqual(d["gpu_pct"], 45)
        self.assertAlmostEqual(d["cpu_pct"], 21.0)          # el nucleo "off" no cuenta
        self.assertEqual(d["temp_max_c"], 46.2)
        self.assertEqual(d["potencia_mw"], 4500)

    def test_lo_que_no_aparece_queda_en_none(self):
        d = parsear_tegrastats("linea rara sin datos")
        self.assertTrue(all(v is None for v in d.values()))

    def test_percentil(self):
        self.assertEqual(percentil([1, 2, 3, 4, 5], 50), 3)
        self.assertAlmostEqual(percentil(list(range(1, 101)), 95), 95.05)

    def test_opciones_de_inferencia(self):
        self.assertEqual(opciones_inferencia(), {})
        self.assertEqual(opciones_inferencia("cpu"), {"device": "cpu"})
        self.assertEqual(opciones_inferencia(0, True), {"device": 0, "half": True})


@unittest.skipUnless(cv2 is not None, "requiere opencv")
class PruebasMedidor(unittest.TestCase):
    def test_mide_y_guarda_txt_csv_y_png(self):
        from pruebas.prueba_modo_archivo import DetectorVisualVideoPrueba
        with tempfile.TemporaryDirectory() as tmp:
            ruta = os.path.join(tmp, "v.mp4")
            out = cv2.VideoWriter(ruta, cv2.VideoWriter_fourcc(*"mp4v"), 10, (320, 240))
            for i in range(100):                              # 10 s
                f = np.zeros((240, 320, 3), np.uint8)
                if i >= 50:
                    cv2.rectangle(f, (40, 60), (160, 230), (255, 255, 255), -1)
                out.write(f)
            out.release()
            carpeta = os.path.join(tmp, "res")
            r = MedidorJetson(ruta, "sin_modelo", ["cpu", "0"], cuadros=10, carpeta=carpeta,
                              clase_visual=DetectorVisualVideoPrueba, normalizar=False).ejecutar()
            self.assertEqual(set(r), {"cpu", "0"})
            self.assertEqual(r["cpu"]["n"], 10)
            self.assertGreater(r["cpu"]["fps_inferencia"], 0)
            for nombre in ("resumen_jetson.txt", "latencias_jetson.csv", "latencia_jetson.png"):
                self.assertTrue(os.path.exists(os.path.join(carpeta, nombre)), nombre)
            with open(os.path.join(carpeta, "resumen_jetson.txt"), encoding="utf-8") as f:
                self.assertIn("no disponible", f.read())      # sin tegrastats no se inventan numeros


if __name__ == "__main__":
    unittest.main()
