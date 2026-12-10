"""PERSONA 3 (Nucleo): barrido de parametros del motor de correlacion (analisis de sensibilidad).

Idea: los detectores (YOLO, audio) son lentos, pero el motor de correlacion es barato. Por eso NO se
vuelve a procesar el video: se leen los eventos ya guardados (`registro.jsonl` de cada escenario) y se
re-ejecuta SOLO el motor con distintos valores de sus parametros, comparando contra las anotaciones.

Se varia UN parametro a la vez (los demas quedan en su valor por defecto), lo que permite ver el efecto
de cada uno, y ademas una rejilla 2D para el par mas importante (persistencia x ventana de persistencia).

Importante (honestidad): elegir parametros con los MISMOS escenarios con que se evalua da una cifra
optimista. Los resultados del barrido sirven para mostrar la sensibilidad y justificar los valores
elegidos, no para presentar el mejor caso como rendimiento esperado.

Probar solo este modulo (sin grabaciones):   python -m minisoc.barrido
"""
import csv
import glob
import json
import os

import matplotlib.pyplot as plt

from .anotaciones import Anotaciones
from .evento import Evento
from .fusion import MotorCorrelacion
from .metricas import Metricas
from .utilidades import AVISO_SIMULADO, CARPETA_RESULTADOS, guardar_figura, guardar_txt

POR_DEFECTO = dict(ventana_persona=2.0, ventana_sonido=3.0, enfriamiento=5.0,
                   min_persistencia=2, ventana_persistencia=1.5)

REJILLA = {
    "min_persistencia": [1, 2, 3, 4],
    "ventana_persistencia": [0.5, 1.0, 1.5, 2.0, 3.0],
    "ventana_persona": [1.0, 2.0, 3.0, 4.0, 5.0],
    "ventana_sonido": [1.0, 2.0, 3.0, 4.0, 6.0],
    "enfriamiento": [2.0, 5.0, 8.0, 12.0],
}


class EscenarioGrabado:
    """Eventos ya detectados + verdad-terreno de un escenario."""

    def __init__(self, nombre, eventos, incidentes, duracion):
        self.nombre = nombre
        self.eventos = eventos
        self.incidentes = incidentes
        self.duracion = duracion


class BarridoParametros:
    def __init__(self, escenarios, paso=0.5, simulado=False):
        if not escenarios:
            raise ValueError("No hay escenarios para el barrido.")
        self.escenarios = escenarios
        self.paso = paso
        self.simulado = simulado
        self.filas = []          # una fila por combinacion evaluada

    # ---------- carga ----------
    @staticmethod
    def leer_eventos(ruta_jsonl):
        eventos = []
        with open(ruta_jsonl, encoding="utf-8") as f:
            for linea in f:
                if linea.strip():
                    d = json.loads(linea)
                    eventos.append(Evento(d["t"], d["fuente"], d["tipo"], d["confianza"], d.get("datos", {})))
        return eventos

    @classmethod
    def desde_carpetas(cls, carpeta_resultados, carpeta_datos, paso=0.5):
        """Une resultados/<escenario>/registro.jsonl con datos/<escenario>.json."""
        escenarios = []
        for ruta in sorted(glob.glob(os.path.join(carpeta_resultados, "*", "registro.jsonl"))):
            base = os.path.basename(os.path.dirname(ruta))
            ruta_json = os.path.join(carpeta_datos, base + ".json")
            if not os.path.exists(ruta_json):
                print(f"AVISO: no hay anotaciones '{ruta_json}'; se omite '{base}'.")
                continue
            anot = Anotaciones.cargar(ruta_json)
            eventos = cls.leer_eventos(ruta)
            duracion = anot.duracion or (max((e.t for e in eventos), default=0.0) + 5.0)
            escenarios.append(EscenarioGrabado(base, eventos, anot.incidentes, duracion))
        return cls(escenarios, paso)

    # ---------- re-ejecucion del motor ----------
    def _alertas(self, esc, params):
        """Repite lo que hace MiniSOC.ejecutar, pero solo con el motor (sin detectores)."""
        por_paso = {}
        for e in esc.eventos:
            por_paso.setdefault(round(e.t / self.paso), []).append(e)
        motor = MotorCorrelacion(**params)
        alertas, i = [], 0
        while i * self.paso < esc.duracion:
            alertas += motor.procesar(por_paso.get(i, []), i * self.paso)
            i += 1
        return alertas

    def evaluar(self, params):
        total = detectados = falsas = 0
        retardos = []
        for esc in self.escenarios:
            r = Metricas(esc.incidentes).evaluar(self._alertas(esc, params))
            total += r["incidentes_total"]
            detectados += r["detectados"]
            falsas += r["falsas_alarmas"]
            retardos += r["retardos"]
        return {"incidentes": total, "detectados": detectados, "falsas_alarmas": falsas,
                "recall": detectados / total if total else None,
                "mttd_s": sum(retardos) / len(retardos) if retardos else None}

    # ---------- barrido ----------
    def ejecutar(self, rejilla=None):
        rejilla = rejilla or REJILLA
        self.una_dimension = {}
        for nombre, valores in rejilla.items():
            resultados = []
            for v in valores:
                params = dict(POR_DEFECTO, **{nombre: v})
                r = self.evaluar(params)
                resultados.append((v, r))
                self.filas.append({"barrido": nombre, "valor": v, **r})
            self.una_dimension[nombre] = resultados
        self.dos_d = {}
        for p in rejilla["min_persistencia"]:
            for w in rejilla["ventana_persistencia"]:
                r = self.evaluar(dict(POR_DEFECTO, min_persistencia=p, ventana_persistencia=w))
                self.dos_d[(p, w)] = r
                self.filas.append({"barrido": "2D persistencia x ventana", "valor": f"{p} x {w:g}", **r})
        return self.una_dimension

    @staticmethod
    def _mejor(nombre, resultados):
        """Mejor valor: mas incidentes detectados, luego menos falsas alarmas, luego menor MTTD;
        a igualdad se prefiere el valor por defecto (no cambiar sin evidencia)."""
        def clave(item):
            v, r = item
            mttd = r["mttd_s"] if r["mttd_s"] is not None else 1e9
            return (-r["detectados"], r["falsas_alarmas"], round(mttd, 2), v != POR_DEFECTO[nombre])
        return min(resultados, key=clave)

    # ---------- salidas ----------
    def lineas(self):
        n_inc = sum(len(e.incidentes) for e in self.escenarios)
        L = ["BARRIDO DE PARAMETROS DEL MOTOR DE CORRELACION"]
        if self.simulado:
            L.append(AVISO_SIMULADO)
        L += [f"Escenarios: {len(self.escenarios)} | incidentes anotados: {n_inc}",
              "Se varia un parametro a la vez; los demas quedan en su valor por defecto "
              f"({', '.join(f'{k}={v:g}' for k, v in POR_DEFECTO.items())}).", ""]
        for nombre, resultados in self.una_dimension.items():
            L.append(f"{nombre}  (por defecto = {POR_DEFECTO[nombre]:g})")
            L.append(f"  {'valor':>8} | {'detectados':>10} | {'falsas alarmas':>14} | {'MTTD':>7}")
            mejor_v = self._mejor(nombre, resultados)[0]
            for v, r in resultados:
                mttd = f"{r['mttd_s']:.2f} s" if r["mttd_s"] is not None else "n/d"
                marca = ""
                if v == POR_DEFECTO[nombre]:
                    marca += "  <- por defecto"
                if v == mejor_v:
                    marca += "  <- mejor en estos datos"
                L.append(f"  {v:>8g} | {r['detectados']:>5}/{r['incidentes']:<4} | {r['falsas_alarmas']:>14} | {mttd:>7}{marca}")
            L.append("")
        L += ["LECTURA DEL RESULTADO",
              "- Si el valor por defecto ya es el mejor, no hay razon para cambiarlo.",
              "- Un parametro cuyo cambio no altera nada es poco sensible: se puede dejar como esta.",
              "- Con pocos escenarios, el 'mejor' puede ser casualidad: no lo presenten como rendimiento esperado.",
              f"- En barrido_2d.png, si ventana_persistencia < (min_persistencia - 1) x {self.paso:g} s es imposible "
              "juntar las repeticiones exigidas: ahi la caida de detecciones es por construccion, no un hallazgo."]
        return L

    def guardar(self, carpeta=CARPETA_RESULTADOS):
        guardar_txt("barrido.txt", self.lineas(), carpeta)
        ruta_csv = os.path.join(carpeta, "barrido.csv")
        with open(ruta_csv, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["barrido", "valor", "incidentes", "detectados", "recall", "falsas_alarmas", "mttd_s"])
            for fila in self.filas:
                w.writerow([fila["barrido"], fila["valor"], fila["incidentes"], fila["detectados"],
                            "" if fila["recall"] is None else round(fila["recall"], 3), fila["falsas_alarmas"],
                            "" if fila["mttd_s"] is None else round(fila["mttd_s"], 3)])
        self._figura_1d(carpeta)
        self._figura_2d(carpeta)

    def _figura_1d(self, carpeta):
        nombres = list(self.una_dimension)
        fig, ejes = plt.subplots(3, len(nombres), figsize=(3.1 * len(nombres), 7.5), sharey="row")
        filas = [("Recall (%)", lambda r: None if r["recall"] is None else 100 * r["recall"], "tab:blue"),
                 ("Falsas alarmas", lambda r: r["falsas_alarmas"], "tab:red"),
                 ("MTTD (s)", lambda r: r["mttd_s"], "tab:green")]
        for j, nombre in enumerate(nombres):
            valores = [v for v, _ in self.una_dimension[nombre]]
            for i, (etiqueta, f, color) in enumerate(filas):
                ax = ejes[i][j]
                ys = [f(r) if f(r) is not None else float("nan") for _, r in self.una_dimension[nombre]]
                ax.plot(valores, ys, "o-", color=color)
                ax.axvline(POR_DEFECTO[nombre], color="grey", linestyle="--", linewidth=1)
                ax.grid(alpha=0.3)
                tope = max([y for fila in self.una_dimension.values() for _, r in fila
                            for y in [f(r)] if y is not None] or [1])
                ax.set_ylim(*{0: (0, 105), 1: (-0.2, max(tope, 1) + 0.8), 2: (0, tope * 1.2 or 1)}[i])
                if i == 1:
                    ax.yaxis.set_major_locator(plt.MaxNLocator(integer=True))
                if j == 0:
                    ax.set_ylabel(etiqueta)
                if i == 0:
                    ax.set_title(nombre, fontsize=10)
                if i == 2:
                    ax.set_xlabel("valor")
        fig.suptitle("Sensibilidad del motor de correlacion (linea gris = valor por defecto)"
                     + ("  [DATOS SIMULADOS]" if self.simulado else ""), y=1.0)
        fig.tight_layout()
        guardar_figura(fig, "barrido.png", carpeta)

    def _figura_2d(self, carpeta):
        ps = sorted({p for p, _ in self.dos_d})
        ws = sorted({w for _, w in self.dos_d})
        fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 3.8))
        for ax, clave, titulo, mapa in ((a1, "falsas_alarmas", "Falsas alarmas", "Reds"),
                                        (a2, "detectados", "Incidentes detectados", "Blues")):
            m = [[self.dos_d[(p, w)][clave] for w in ws] for p in ps]
            tope = max(max(fila) for fila in m) or 1
            im = ax.imshow(m, cmap=mapa, aspect="auto", vmin=0, vmax=tope)
            ax.set_xticks(range(len(ws)))
            ax.set_xticklabels([f"{w:g}" for w in ws])
            ax.set_yticks(range(len(ps)))
            ax.set_yticklabels(ps)
            ax.set_xlabel("ventana_persistencia (s)")
            ax.set_ylabel("min_persistencia")
            ax.set_title(titulo)
            for i in range(len(ps)):
                for j in range(len(ws)):
                    ax.text(j, i, m[i][j], ha="center", va="center", fontsize=10,
                            color="white" if m[i][j] > tope / 2 else "black")
            fig.colorbar(im, ax=ax, fraction=0.04)
        fig.tight_layout()
        guardar_figura(fig, "barrido_2d.png", carpeta)

    # ---------- demo con el escenario simulado ----------
    @classmethod
    def demo(cls):
        from .detector_audio import DetectorAudioSimulado
        from .detector_visual import DetectorVisualSimulado
        from .nucleo import MiniSOC
        from .registro import Registro
        from .respuesta import Respuesta
        from .simulacion import Escenario

        esc = Escenario(80)
        soc = MiniSOC([DetectorVisualSimulado(esc), DetectorAudioSimulado(esc)], MotorCorrelacion(),
                      Respuesta(), Registro())
        soc.ejecutar(esc.duracion)
        barrido = cls([EscenarioGrabado("simulado", soc.eventos, esc.incidentes, esc.duracion)], simulado=True)
        barrido.ejecutar()
        print("\n".join(barrido.lineas()))
        barrido.guardar()
        print("Guardado: resultados/barrido.txt, barrido.csv, barrido.png, barrido_2d.png")


if __name__ == "__main__":
    BarridoParametros.demo()
