"""Prueba de la normalizacion de video (necesita opencv y ffmpeg; si faltan, se omite).

    python -m unittest pruebas.test_video -v

Arma un video de velocidad de cuadros VARIABLE (5 fps - 20 fps - 5 fps, 10 s cada tramo; persona visible
entre los 10 y los 20 s del reproductor) y comprueba que, tras `normalizar_video`, el detector ve a la
persona en el momento correcto.
"""
import os
import subprocess
import tempfile
import unittest

try:
    import cv2
    import numpy as np
except ImportError:          # sin opencv se omite
    cv2 = None

from minisoc.utilidades import buscar_ffmpeg


@unittest.skipUnless(cv2 is not None and buscar_ffmpeg(), "requiere opencv y ffmpeg")
class PruebasNormalizarVideo(unittest.TestCase):
    @staticmethod
    def _tramo(ruta, fps, segundos, persona):
        out = cv2.VideoWriter(ruta, cv2.VideoWriter_fourcc(*"mp4v"), fps, (320, 240))
        for _ in range(int(fps * segundos)):
            f = np.zeros((240, 320, 3), np.uint8)
            if persona:
                cv2.rectangle(f, (40, 60), (160, 230), (255, 255, 255), -1)
            out.write(f)
        out.release()

    @staticmethod
    def _intervalo(ruta):
        from pruebas.prueba_modo_archivo import DetectorVisualVideoPrueba
        d = DetectorVisualVideoPrueba(ruta, None)
        d.iniciar()
        ts = [i * 0.5 for i in range(60) if d.leer_eventos(i * 0.5)]
        d.cerrar()
        return min(ts), max(ts)

    def test_la_normalizacion_alinea_el_video_variable_con_el_reproductor(self):
        from minisoc.evaluacion import normalizar_video
        with tempfile.TemporaryDirectory() as tmp:
            for nombre, fps, persona in (("a", 5, False), ("b", 20, True), ("c", 5, False)):
                self._tramo(os.path.join(tmp, nombre + ".mp4"), fps, 10, persona)
            with open(os.path.join(tmp, "l.txt"), "w") as f:
                f.write("file 'a.mp4'\nfile 'b.mp4'\nfile 'c.mp4'\n")
            vfr = os.path.join(tmp, "vfr.mp4")
            subprocess.run([buscar_ffmpeg(), "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i",
                            os.path.join(tmp, "l.txt"), "-c", "copy", vfr], check=True)
            ini0, _ = self._intervalo(vfr)
            self.assertGreater(abs(ini0 - 10.0), 1.0, "el video de prueba deberia estar desalineado sin normalizar")
            ini, fin = self._intervalo(normalizar_video(vfr))
            self.assertAlmostEqual(ini, 10.0, delta=0.5)
            self.assertAlmostEqual(fin, 19.5, delta=0.5)


if __name__ == "__main__":
    unittest.main()
