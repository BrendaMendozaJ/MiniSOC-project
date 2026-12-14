"""Analiza una corrida de vista_en_vivo.py: compara las MARCAS del operador (e = entra, x = sale, a = aplauso)
con las ALERTAS que dio el motor, y resume el consumo de la Jetson medido con tegrastats.

Uso (lo llama jetson/prueba_vista.sh; tambien se puede correr solo):
    python jetson/analizar_vista.py --carpeta resultados_jetson/vista

Que SI es: cuantas marcas tuvieron alerta esperada dentro de una ventana, y cuanto tardo (aprox., incluye el
retraso humano de ~0,3 s al pulsar la tecla y el ciclo de 0,5-0,6 s del sistema).
Que NO es: un MTTD formal ni un recall sobre muchos casos; son pocos casos y la verdad-terreno son marcas manuales.
Las alertas sin marca cercana se listan como CANDIDATAS a falsa alarma: solo una persona puede confirmarlo.
"""
import argparse
import csv
import os
import re
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from jetson.medir_jetson import parsear_tegrastats, percentil  # noqa: E402

PATRON_ALERTA = re.compile(r"^\[\s*([\d.]+)s\]\s+ALERTA\s+(\w+)\s+\((R\d)\)\s*(.*)$")
ORDEN = {"BAJA": 1, "MEDIA": 2, "ALTA": 3}


class AnalizadorVista:
    def __init__(self, carpeta="resultados_jetson/vista", ventana_s=6.0, antes_s=0.5):
        self.carpeta = carpeta
        self.ventana_s = ventana_s      # una alerta cuenta si llega hasta ventana_s despues de la marca
        self.antes_s = antes_s          # o hasta antes_s antes (la marca humana puede llegar tarde)
        self.alertas = []               # (t, severidad, regla, descripcion)
        self.marcas = []                # (t, nombre)

    # ---------------------------------------------------------------- lectura
    def leer(self):
        ruta = os.path.join(self.carpeta, "registro_vista.txt")
        if os.path.exists(ruta):
            with open(ruta, encoding="utf-8") as f:
                for linea in f:
                    m = PATRON_ALERTA.match(linea.strip())
                    if m:
                        self.alertas.append((float(m.group(1)), m.group(2), m.group(3), m.group(4)))
        ruta = os.path.join(self.carpeta, "marcas.csv")
        if os.path.exists(ruta):
            with open(ruta, encoding="utf-8", newline="") as f:
                for fila in csv.DictReader(f):
                    try:
                        self.marcas.append((float(fila["t_s"]), fila["marca"].strip()))
                    except (KeyError, ValueError, TypeError):
                        continue
        self.marcas.sort()
        self.alertas.sort()

    # ---------------------------------------------------------------- marcas vs alertas
    def _buscar(self, t_marca, reglas, usadas):
        """Primera alerta aun no usada, de las reglas dadas, dentro de la ventana de la marca."""
        for i, (ta, sev, regla, _d) in enumerate(self.alertas):
            if i in usadas or regla not in reglas:
                continue
            if t_marca - self.antes_s <= ta <= t_marca + self.ventana_s:
                return i
        return None

    def comparar(self):
        """Devuelve (lineas_de_texto, resumen_dict)."""
        usadas, filas = set(), []
        presente = False
        res = {"entra": [0, 0, []], "dos": [0, 0, []], "aplauso_con": [0, 0, []], "aplauso_sin": [0, 0, []]}
        for t, marca in self.marcas:
            if marca == "entra_persona":
                presente = True
                i = self._buscar(t, ("R4", "R2", "R1"), usadas)
                clave, esperado = "entra", "alerta de persona (R4/R2/R1)"
            elif marca == "dos_personas":
                presente = True
                i = self._buscar(t, ("R2", "R1"), usadas)
                clave, esperado = "dos", "R2 MEDIA (2 o mas personas)"
            elif marca == "sale_persona":
                presente = False
                filas.append(f"  [{t:7.2f}s] sale_persona      -> (no se espera alerta)")
                continue
            elif marca == "aplauso":
                clave = "aplauso_con" if presente else "aplauso_sin"
                regla_esperada = "R1" if presente else "R3"
                esperado = "R1 ALTA (persona + sonido)" if presente else "R3 MEDIA (sonido sin persona)"
                i = self._buscar(t, ("R1", "R3"), usadas)     # cualquier alerta de sonido; luego se revisa la regla
            else:
                continue
            res[clave][0] += 1
            if i is None:
                filas.append(f"  [{t:7.2f}s] {marca:<16} -> SIN alerta esperada: {esperado}")
            else:
                usadas.add(i)
                ta, sev, regla, _d = self.alertas[i]
                lat = ta - t
                res[clave][1] += 1
                res[clave][2].append(lat)
                nota = ""
                if marca == "aplauso" and regla != regla_esperada:
                    nota = (f"  <- regla distinta de la esperada ({regla_esperada}): "
                            "hay persona en cuadro sin marcar, o YOLO no la vio")
                filas.append(f"  [{t:7.2f}s] {marca:<16} -> {sev} ({regla}) a los {ta:.2f}s  ({lat:+.2f} s){nota}")
        # alertas que ninguna marca explica
        cerca = []
        for ta, sev, regla, desc in self.alertas:
            explicada = any((t - self.antes_s <= ta <= t + self.ventana_s) and m in ("entra_persona", "aplauso")
                            for t, m in self.marcas)
            if not explicada:
                cerca.append(f"  [{ta:7.2f}s] {sev} ({regla}) {desc}")
        return filas, res, cerca

    # ---------------------------------------------------------------- recursos
    def recursos(self):
        ruta = os.path.join(self.carpeta, "tegrastats_vista.log")
        if not os.path.exists(ruta):
            return ["  (no hay tegrastats_vista.log: no se midio el consumo en esta corrida)"]
        cpu, gpu, ram, temp, pot, mayor = [], [], [], [], [], []
        with open(ruta, encoding="utf-8", errors="ignore") as f:
            for linea in f:
                d = parsear_tegrastats(linea)
                if d["gpu_pct"] is None:
                    continue
                gpu.append(d["gpu_pct"])
                if d["cpu_pct"] is not None:
                    cpu.append(d["cpu_pct"])
                if d["ram_usada_mb"] is not None:
                    ram.append(d["ram_usada_mb"])
                if d["temp_max_c"] is not None:
                    temp.append(d["temp_max_c"])
                if d["potencia_mw"] is not None:
                    pot.append(d["potencia_mw"])
                m = re.search(r"CPU \[(.*?)\]", linea)
                if m:
                    nucleos = [int(x) for x in re.findall(r"(\d+)%@", m.group(1))]
                    if nucleos:
                        mayor.append(max(nucleos))
        if not gpu:
            return ["  (tegrastats_vista.log vacio o con otro formato)"]

        def fila(nombre, v, unidad, dec=1):
            return (f"  {nombre:<26} media {statistics.mean(v):8.{dec}f} | mediana {statistics.median(v):8.{dec}f}"
                    f" | p95 {percentil(v, 95):8.{dec}f} | max {max(v):8.{dec}f} {unidad}")
        out = [f"  {len(gpu)} muestras de tegrastats (1 por segundo, toda la corrida)"]
        if cpu:
            out.append(fila("CPU (media de nucleos)", cpu, "%"))
        if mayor:
            out.append(fila("CPU (nucleo mas cargado)", mayor, "%"))
        out.append(fila("GPU", gpu, "%"))
        if ram:
            out.append(fila("RAM usada", ram, "MB", 0))
        if temp:
            out.append(fila("Temperatura max sensores", temp, "C"))
        if pot:
            out.append(fila("Potencia VDD_IN", pot, "mW", 0))
        return out

    # ---------------------------------------------------------------- informe
    def informe(self):
        self.leer()
        filas, res, sin_marca = self.comparar()
        L = ["ANALISIS DE LA PRUEBA EN PANTALLA (Jetson Orin Nano)", "=" * 56]
        n_marcas = len([m for _t, m in self.marcas])
        L.append(f"Alertas del motor: {len(self.alertas)} | Marcas del operador: {n_marcas}")
        if n_marcas == 0:
            L += ["", "!! SIN MARCAS: no hay verdad-terreno, no se puede evaluar aciertos.",
                  "   Repitan haciendo CLIC en la ventana del video antes de pulsar e / x / a."]
        else:
            L += ["", f"MARCAS vs ALERTAS (ventana: hasta {self.ventana_s:.0f} s despues de la marca)", *filas, ""]
            etiquetas = {"entra": "Entradas de UNA persona", "dos": "Entradas de 2 o mas personas (R2)", "aplauso_con": "Aplausos CON persona (alerta de sonido)",
                         "aplauso_sin": "Aplausos SIN persona (alerta de sonido)"}
            L.append("RESUMEN")
            for clave, (n, ok, lats) in res.items():
                if n == 0:
                    continue
                extra = ""
                if lats:
                    extra = (f" | marca->alerta (con signo; negativo = la marca humana llego tarde): "
                             f"media {statistics.mean(lats):+.2f} s, max {max(lats):+.2f} s")
                L.append(f"  {etiquetas[clave]:<38} {ok}/{n} con alerta esperada{extra}")
            L.append("  (pocos casos: son observaciones de esta prueba, no un recall generalizable)")
        L += ["", f"ALERTAS SIN MARCA CERCANA: {len(sin_marca)}  (candidatas a falsa alarma; confirmarlo a ojo)"]
        L += sin_marca or ["  ninguna"]
        L += ["", "CONSUMO DE LA JETSON (tegrastats)", *self.recursos()]
        ruta = os.path.join(self.carpeta, "resumen_vista.txt")
        if os.path.exists(ruta):
            with open(ruta, encoding="utf-8") as f:
                for linea in f:
                    if linea.startswith(("Latencia", "Modelo")):
                        L.append(linea.rstrip())
        L += ["", "Nota: tiempos con marcas incluyen ~0,3 s de retraso humano. NO es MTTD formal."]
        return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--carpeta", default="resultados_jetson/vista")
    ap.add_argument("--ventana", type=float, default=6.0)
    args = ap.parse_args()
    a = AnalizadorVista(args.carpeta, ventana_s=args.ventana)
    texto = a.informe()
    print(texto)
    with open(os.path.join(args.carpeta, "analisis_vista.txt"), "w", encoding="utf-8") as f:
        f.write(texto + "\n")
    print(f"\nGuardado en {os.path.join(args.carpeta, 'analisis_vista.txt')}")


if __name__ == "__main__":
    main()
