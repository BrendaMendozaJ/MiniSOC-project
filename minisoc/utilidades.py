"""Funciones comunes para guardar resultados (txt y png) en 'resultados/'."""
import os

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
