"""Funciones comunes para guardar resultados (txt y png) en 'resultados/'."""
import os
import shutil

import matplotlib

matplotlib.use("Agg")  # guarda a archivo, no abre ventanas
import matplotlib.pyplot as plt  # noqa: E402

CARPETA_RESULTADOS = "resultados"
AVISO_SIMULADO = "*** DATOS SIMULADOS: solo para probar el flujo. NO usar como resultado final. ***"


def guardar_txt(nombre, lineas, carpeta=CARPETA_RESULTADOS):
    os.makedirs(carpeta, exist_ok=True)
    ruta = os.path.join(carpeta, nombre)
    with open(ruta, "w", encoding="utf-8") as f:
        f.write("\n".join(lineas) + "\n")
    return ruta


def guardar_figura(fig, nombre, carpeta=CARPETA_RESULTADOS):
    os.makedirs(carpeta, exist_ok=True)
    ruta = os.path.join(carpeta, nombre)
    fig.savefig(ruta, dpi=120, bbox_inches="tight")
    plt.close(fig)
    return ruta


def buscar_ffmpeg():
    """Ruta del ejecutable de ffmpeg, o None si no hay.

    Primero el ffmpeg instalado en el sistema (brew, apt, Colab). Si no existe, el que trae el paquete
    pip `imageio-ffmpeg` (pip install imageio-ffmpeg), que no necesita Homebrew ni compilar nada."""
    ruta = shutil.which("ffmpeg")
    if ruta:
        return ruta
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:       # paquete ausente o binario no disponible
        return None
