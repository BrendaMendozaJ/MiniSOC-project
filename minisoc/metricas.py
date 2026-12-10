"""PERSONA 3 (Nucleo): metricas de desempeno (MTTD, recall, falsas alarmas) y linea de tiempo.

Un 'incidente' es (inicio, fin, severidad_minima). Se considera DETECTADO si hay una alerta
con severidad >= la esperada dentro del incidente (con una pequena tolerancia al final).
Una alerta MEDIA o ALTA fuera de todo incidente cuenta como FALSA ALARMA.
Si un escenario no tiene incidentes, recall y MTTD no aplican ("n/d"): solo importan las falsas alarmas.

Probar solo este modulo:   python -m minisoc.metricas
"""
import matplotlib.pyplot as plt

from .evento import Alerta, Severidad
from .simulacion import Escenario
from .utilidades import CARPETA_RESULTADOS, guardar_figura, guardar_txt

NIVELES = {"MEDIA": Severidad.MEDIA, "ALTA": Severidad.ALTA}


def _pct(valor):
    return f"{valor:.0%}" if valor is not None else "n/d"


class Metricas:
    def __init__(self, incidentes, tolerancia=2.0):
        self.incidentes = incidentes
        self.tolerancia = tolerancia

    def _dentro(self, t):
        return any(ini <= t <= fin + self.tolerancia for ini, fin, _ in self.incidentes)

    def evaluar(self, alertas):
        relevantes = [a for a in alertas if a.severidad >= Severidad.MEDIA]
        por_incidente, retardos = [], []
        for ini, fin, nivel in self.incidentes:
            req = NIVELES[nivel]
            cand = [a for a in relevantes
                    if ini <= a.t <= fin + self.tolerancia and a.severidad >= req]
            if cand:
                retardo = min(a.t for a in cand) - ini
                retardos.append(retardo)
                por_incidente.append((ini, fin, nivel, True, round(retardo, 2)))
            else:
                por_incidente.append((ini, fin, nivel, False, None))
        falsas = [a for a in relevantes if not self._dentro(a.t)]
        detectados = len(retardos)
        total = len(self.incidentes)
        return {
            "incidentes_total": total,
            "detectados": detectados,
            "recall": detectados / total if total else None,
            "mttd_s": sum(retardos) / len(retardos) if retardos else None,
            "retardos": retardos,
            "falsas_alarmas": len(falsas),
            "precision": (detectados / (detectados + len(falsas))
                          if (detectados + len(falsas)) else None),
            "por_incidente": por_incidente,
        }

    @staticmethod
    def a_lineas(r):
        mttd = f"{r['mttd_s']:.2f} s" if r["mttd_s"] is not None else "n/d"
        lineas = ["METRICAS DE DESEMPENO",
                  f"Incidentes: {r['incidentes_total']} | detectados: {r['detectados']}",
                  f"Recall: {_pct(r['recall'])} | Precision (por incidente): {_pct(r['precision'])}",
                  f"MTTD (tiempo medio de deteccion): {mttd}",
                  f"Falsas alarmas (MEDIA/ALTA fuera de incidentes): {r['falsas_alarmas']}"]
        if r["por_incidente"]:
            lineas.append("Detalle por incidente:")
            for ini, fin, nivel, ok, ret in r["por_incidente"]:
                estado = f"detectado en +{ret} s" if ok else "NO detectado"
                lineas.append(f"  [{ini:g}-{fin:g}s] esperado >= {nivel}: {estado}")
        return lineas

    @staticmethod
    def linea_tiempo(escenario, alertas, nombre="linea_tiempo.png", carpeta=CARPETA_RESULTADOS):
        """Arriba: lo que ocurre (segmentos simulados o incidentes anotados). Abajo: las alertas."""
        colores = {Severidad.BAJA: "gold", Severidad.MEDIA: "orange", Severidad.ALTA: "red"}
        fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 4.5), sharex=True)
        segmentos = getattr(escenario, "segmentos", [])
        if segmentos:
            filas = {"persona": 1, "sonido": 0}
            for s in segmentos:
                a1.barh(filas[s.tipo], s.fin - s.inicio, left=s.inicio, height=0.6,
                        color="tab:blue" if s.tipo == "persona" else "tab:green")
            a1.set_yticks([0, 1])
            a1.set_yticklabels(["sonido", "persona"])
            a1.set_title("Lo que realmente ocurre (verdad-terreno)")
        else:
            for ini, fin, nivel in escenario.incidentes:
                a1.barh(0, fin - ini, left=ini, height=0.6,
                        color="red" if nivel == "ALTA" else "orange")
                a1.text((ini + fin) / 2, 0, nivel, ha="center", va="center", fontsize=8)
            a1.set_yticks([])
            a1.set_title("Incidentes anotados (verdad-terreno)")
        for ini, fin, _ in escenario.incidentes:
            a2.axvspan(ini, fin, color="lightgrey", alpha=0.6)
        for a in alertas:
            a2.scatter(a.t, int(a.severidad), c=colores.get(a.severidad, "gray"), s=60, zorder=3)
        a2.set_yticks([1, 2, 3])
        a2.set_yticklabels(["BAJA", "MEDIA", "ALTA"])
        a2.set_xlabel("Tiempo (s)")
        a2.set_title("Alertas emitidas por el SOC (zona gris = incidente real)")
        if getattr(escenario, "duracion", None):
            a2.set_xlim(0, escenario.duracion)
        fig.tight_layout()
        guardar_figura(fig, nombre, carpeta)

    @classmethod
    def demo(cls):
        esc = Escenario()
        alertas = [Alerta(16.0, Severidad.ALTA, "R1", "x"), Alerta(41.0, Severidad.MEDIA, "R3", "x"),
                   Alerta(30.0, Severidad.MEDIA, "R3", "falsa")]
        r = cls(esc.incidentes).evaluar(alertas)
        lineas = ["DEMO Metricas (alertas inventadas)"] + cls.a_lineas(r)
        print("\n".join(lineas))
        guardar_txt("demo_metricas.txt", lineas)


if __name__ == "__main__":
    Metricas.demo()
