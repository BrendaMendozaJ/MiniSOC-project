"""PERSONA 3 (Nucleo): reporte HTML estatico de una ejecucion (reemplaza a un dashboard con servidor).

Genera UN archivo .html autocontenido (sin internet, sin Streamlit): contadores, metricas, linea de
tiempo en SVG, tabla de alertas con su respuesta automatica y lista de eventos. Se abre con doble clic
en el navegador, se puede mandar por correo o imprimir como PDF para el informe.

Tambien genera una pagina indice con el resumen de varios escenarios (modo lote).

Probar solo este modulo:   python -m minisoc.reporte
"""
import os
import time
from html import escape

from .utilidades import AVISO_SIMULADO, CARPETA_RESULTADOS

COLORES = {"BAJA": "#d4a900", "MEDIA": "#e8730c", "ALTA": "#d62839", "INFO": "#6b7a8c"}

CSS = """
body{font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;margin:0;background:#f4f6f9;color:#1c2733}
main{max-width:1040px;margin:0 auto;padding:24px 20px 60px}
h1{margin:0 0 4px;font-size:26px} h2{margin:32px 0 10px;font-size:18px;border-bottom:2px solid #dde3ea;padding-bottom:6px}
.sub{color:#5b6b7c;margin:0 0 18px;font-size:14px}
.aviso{background:#fff3cd;border:1px solid #e6c34a;border-radius:8px;padding:10px 14px;margin:14px 0;font-weight:600}
.tarjetas{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}
.tarjeta{background:#fff;border:1px solid #dde3ea;border-radius:10px;padding:14px}
.tarjeta .n{font-size:28px;font-weight:700} .tarjeta .t{font-size:12px;color:#5b6b7c;text-transform:uppercase;letter-spacing:.04em}
table{border-collapse:collapse;width:100%;background:#fff;border:1px solid #dde3ea;border-radius:8px;font-size:14px}
th,td{padding:8px 10px;border-bottom:1px solid #eef1f5;text-align:left;vertical-align:top} th{background:#eef2f6;font-size:12px;text-transform:uppercase;letter-spacing:.04em}
.insignia{display:inline-block;color:#fff;border-radius:999px;padding:2px 10px;font-size:12px;font-weight:700}
.ok{color:#1b7f3b;font-weight:700} .mal{color:#d62839;font-weight:700}
.grafico{background:#fff;border:1px solid #dde3ea;border-radius:10px;padding:10px;overflow-x:auto}
details{background:#fff;border:1px solid #dde3ea;border-radius:8px;padding:8px 12px;margin-top:10px}
summary{cursor:pointer;font-weight:600} pre{font-size:12px;overflow-x:auto;margin:8px 0 0}
a{color:#0b5cad} .pie{margin-top:36px;color:#7a8896;font-size:12px}
"""


def _insignia(nombre):
    return f'<span class="insignia" style="background:{COLORES.get(nombre, "#6b7a8c")}">{escape(nombre)}</span>'


def _pct(valor):
    return f"{valor:.0%}" if valor is not None else "n/d"


def _tarjeta(numero, titulo):
    return f'<div class="tarjeta"><div class="n">{escape(str(numero))}</div><div class="t">{escape(titulo)}</div></div>'


class ReporteHTML:
    ANCHO, MARGEN_IZQ = 960, 90

    def __init__(self, titulo="Reporte Mini-SOC", simulado=False, subtitulo=""):
        self.titulo = titulo
        self.simulado = simulado
        self.subtitulo = subtitulo

    # ---------- grafico: linea de tiempo en SVG (sin librerias) ----------
    def _svg_linea_tiempo(self, duracion, historial_nivel, eventos, alertas, incidentes):
        duracion = max(duracion, 1.0)
        izq, ancho = self.MARGEN_IZQ, self.ANCHO - self.MARGEN_IZQ - 20
        filas = {"camara": (30, 28), "microfono": (66, 28)}          # y, alto
        y_sev, alto_sev = 112, 90

        def x(t):
            return izq + (t / duracion) * ancho

        partes = [f'<svg viewBox="0 0 {self.ANCHO} 250" width="100%" role="img" '
                  f'aria-label="Linea de tiempo de eventos y alertas">']
        for ini, fin, nivel in incidentes or []:   # zonas de incidente real (verdad-terreno)
            color = "#d62839" if nivel == "ALTA" else "#e8730c"
            partes.append(f'<rect x="{x(ini):.1f}" y="22" width="{max(x(fin) - x(ini), 1):.1f}" height="192" '
                          f'fill="{color}" opacity="0.12"/>')
        for nombre, (y, alto) in filas.items():
            partes.append(f'<text x="{izq - 8}" y="{y + alto / 2 + 4}" text-anchor="end" font-size="12" '
                          f'fill="#44546a">{"Camara" if nombre == "camara" else "Microfono"}</text>')
            partes.append(f'<line x1="{izq}" x2="{izq + ancho}" y1="{y + alto}" y2="{y + alto}" stroke="#e3e8ee"/>')
        paso = 0.5
        ancho_tick = max(ancho * paso / duracion, 1.0)
        for e in eventos:
            if e.fuente in filas:
                y, alto = filas[e.fuente]
                color = "#2b6cb0" if e.fuente == "camara" else "#2f855a"
                partes.append(f'<rect x="{x(e.t):.1f}" y="{y + 4}" width="{ancho_tick:.1f}" height="{alto - 8}" '
                              f'fill="{color}" opacity="0.85"/>')
        # severidad en escalera
        partes.append(f'<text x="{izq - 8}" y="{y_sev - 4}" text-anchor="end" font-size="12" '
                      f'fill="#44546a">Severidad</text>')
        for nivel, nombre in ((1, "BAJA"), (2, "MEDIA"), (3, "ALTA")):
            yy = y_sev + alto_sev - nivel * alto_sev / 3.4
            partes.append(f'<line x1="{izq}" x2="{izq + ancho}" y1="{yy:.1f}" y2="{yy:.1f}" stroke="#e3e8ee"/>')
            partes.append(f'<text x="{izq - 8}" y="{yy + 4:.1f}" text-anchor="end" font-size="10" '
                          f'fill="#7a8896">{nombre}</text>')
        if historial_nivel:
            puntos, previo = [], None
            for t, nivel in historial_nivel:
                yy = y_sev + alto_sev - nivel * alto_sev / 3.4
                if previo is not None:
                    puntos.append(f"{x(t):.1f},{previo:.1f}")
                puntos.append(f"{x(t):.1f},{yy:.1f}")
                previo = yy
            partes.append(f'<polyline points="{" ".join(puntos)}" fill="none" stroke="#44546a" stroke-width="1.6"/>')
        for a in alertas:
            yy = y_sev + alto_sev - int(a.severidad) * alto_sev / 3.4
            partes.append(f'<circle cx="{x(a.t):.1f}" cy="{yy:.1f}" r="6" fill="{COLORES[a.severidad.name]}" '
                          f'stroke="#fff" stroke-width="1.5"><title>{a.t:.1f} s - {a.severidad.name} '
                          f'({escape(a.regla)}): {escape(a.descripcion)}</title></circle>')
        # eje de tiempo
        marca = 5 if duracion <= 60 else 10 if duracion <= 180 else 30
        t = 0
        while t <= duracion:
            partes.append(f'<line x1="{x(t):.1f}" x2="{x(t):.1f}" y1="214" y2="219" stroke="#7a8896"/>')
            partes.append(f'<text x="{x(t):.1f}" y="232" text-anchor="middle" font-size="10" fill="#7a8896">{t:g}</text>')
            t += marca
        partes.append(f'<text x="{izq + ancho / 2}" y="246" text-anchor="middle" font-size="11" '
                      f'fill="#44546a">Tiempo (s)  -  zona sombreada = incidente real anotado</text>')
        partes.append("</svg>")
        return "".join(partes)

    # ---------- reporte de UNA ejecucion ----------
    def generar(self, soc, duracion, incidentes=None, metricas=None, nombre="reporte.html",
                carpeta=CARPETA_RESULTADOS, max_eventos=600):
        eventos, alertas = soc.eventos, soc.alertas
        acciones = [a for (_, _, a) in soc.respuesta.historial]
        if len(acciones) != len(alertas):
            acciones = [[] for _ in alertas]
        historial = getattr(soc.motor, "historial_nivel", [])

        n_cam = sum(e.fuente == "camara" for e in eventos)
        n_mic = sum(e.fuente == "microfono" for e in eventos)
        por_sev = {s: sum(a.severidad.name == s for a in alertas) for s in ("BAJA", "MEDIA", "ALTA")}
        h = [f"<!doctype html><html lang='es'><head><meta charset='utf-8'><title>{escape(self.titulo)}</title>",
             f"<meta name='viewport' content='width=device-width,initial-scale=1'><style>{CSS}</style></head><body><main>",
             f"<h1>{escape(self.titulo)}</h1><p class='sub'>{escape(self.subtitulo)} Duracion analizada: {duracion:.0f} s</p>"]
        if self.simulado:
            h.append(f"<div class='aviso'>{escape(AVISO_SIMULADO.strip('* '))}</div>")

        h.append("<h2>Resumen</h2><div class='tarjetas'>")
        h += [_tarjeta(len(eventos), "Eventos"), _tarjeta(n_cam, "de camara"), _tarjeta(n_mic, "de microfono"),
              _tarjeta(len(alertas), "Alertas"), _tarjeta(por_sev["ALTA"], "Alertas ALTA"),
              _tarjeta(por_sev["MEDIA"], "Alertas MEDIA"), _tarjeta(por_sev["BAJA"], "Alertas BAJA")]
        h.append("</div>")

        if metricas is not None:
            mttd = f"{metricas['mttd_s']:.2f} s" if metricas["mttd_s"] is not None else "n/d"
            h.append("<h2>Metricas de desempeno</h2><div class='tarjetas'>")
            h += [_tarjeta(f"{metricas['detectados']}/{metricas['incidentes_total']}", "Incidentes detectados"),
                  _tarjeta(_pct(metricas["recall"]), "Recall"), _tarjeta(_pct(metricas["precision"]), "Precision"),
                  _tarjeta(mttd, "MTTD"), _tarjeta(metricas["falsas_alarmas"], "Falsas alarmas")]
            h.append("</div>")
            if metricas["por_incidente"]:
                h.append("<table style='margin-top:12px'><tr><th>Incidente (s)</th><th>Esperado</th><th>Resultado</th></tr>")
                for ini, fin, nivel, ok, ret in metricas["por_incidente"]:
                    res = (f"<span class='ok'>detectado</span> a los +{ret} s" if ok
                           else "<span class='mal'>NO detectado</span>")
                    h.append(f"<tr><td>{ini:g} - {fin:g}</td><td>{_insignia(nivel)}</td><td>{res}</td></tr>")
                h.append("</table>")

        h.append("<h2>Linea de tiempo</h2><div class='grafico'>")
        h.append(self._svg_linea_tiempo(duracion, historial, eventos, alertas, incidentes))
        h.append("</div>")

        h.append("<h2>Alertas y respuesta automatica</h2>")
        if alertas:
            h.append("<table><tr><th>t (s)</th><th>Severidad</th><th>Regla</th><th>Descripcion</th><th>Respuesta</th></tr>")
            for a, acc in zip(alertas, acciones):
                h.append(f"<tr><td>{a.t:.1f}</td><td>{_insignia(a.severidad.name)}</td><td>{escape(a.regla)}</td>"
                         f"<td>{escape(a.descripcion)}</td><td>{escape(', '.join(acc))}</td></tr>")
            h.append("</table>")
        else:
            h.append("<p>No se emitieron alertas.</p>")

        h.append(f"<details><summary>Eventos detectados ({len(eventos)})</summary><pre>")
        for e in eventos[:max_eventos]:
            h.append(escape(f"{e.t:7.2f}s  {e.fuente}/{e.tipo}  conf={e.confianza:.2f}  {e.datos}") + "\n")
        if len(eventos) > max_eventos:
            h.append(f"... ({len(eventos) - max_eventos} eventos mas en registro.jsonl)")
        h.append("</pre></details>")
        h.append(f"<p class='pie'>Generado el {time.strftime('%d/%m/%Y %H:%M')} por el Mini-SOC multimodal.</p>")
        h.append("</main></body></html>")

        os.makedirs(carpeta, exist_ok=True)
        ruta = os.path.join(carpeta, nombre)
        with open(ruta, "w", encoding="utf-8") as f:
            f.write("".join(h))
        return ruta

    # ---------- pagina indice del modo lote ----------
    @staticmethod
    def indice_global(resultados, lineas_globales, carpeta, nombre="reporte_global.html"):
        """`resultados`: lista de dicts de EvaluadorEscenario (con clave 'reporte' = ruta relativa)."""
        h = ["<!doctype html><html lang='es'><head><meta charset='utf-8'><title>Evaluacion global Mini-SOC</title>",
             f"<meta name='viewport' content='width=device-width,initial-scale=1'><style>{CSS}</style></head><body><main>",
             "<h1>Evaluacion global del Mini-SOC</h1><p class='sub'>Resumen de todos los escenarios evaluados</p>",
             "<table><tr><th>Escenario</th><th>Incidentes</th><th>Recall</th><th>Falsas alarmas</th><th>MTTD</th><th>Detalle</th></tr>"]
        for r in resultados:
            m = r["metricas"]
            enlace = f"<a href='{escape(r['reporte'])}'>ver reporte</a>" if r.get("reporte") else ""
            if m is None:
                h.append(f"<tr><td>{escape(r['nombre'])}</td><td colspan='4'>sin anotaciones</td><td>{enlace}</td></tr>")
                continue
            mttd = f"{m['mttd_s']:.2f} s" if m["mttd_s"] is not None else "n/d"
            h.append(f"<tr><td>{escape(r['nombre'])}</td><td>{m['detectados']}/{m['incidentes_total']}</td>"
                     f"<td>{_pct(m['recall'])}</td><td>{m['falsas_alarmas']}</td><td>{mttd}</td><td>{enlace}</td></tr>")
        h.append("</table><h2>Total</h2><pre>" + escape("\n".join(lineas_globales)) + "</pre>")
        h.append(f"<p class='pie'>Generado el {time.strftime('%d/%m/%Y %H:%M')}.</p></main></body></html>")
        os.makedirs(carpeta, exist_ok=True)
        ruta = os.path.join(carpeta, nombre)
        with open(ruta, "w", encoding="utf-8") as f:
            f.write("".join(h))
        return ruta

    @classmethod
    def demo(cls):
        """Corre el escenario simulado y genera el reporte (sin camara ni microfono)."""
        from .detector_audio import DetectorAudioSimulado
        from .detector_visual import DetectorVisualSimulado
        from .fusion import MotorCorrelacion
        from .metricas import Metricas
        from .nucleo import MiniSOC
        from .registro import Registro
        from .respuesta import Respuesta
        from .simulacion import Escenario

        esc = Escenario(80)
        soc = MiniSOC([DetectorVisualSimulado(esc), DetectorAudioSimulado(esc)], MotorCorrelacion(),
                      Respuesta(), Registro())
        soc.ejecutar(esc.duracion)
        r = Metricas(esc.incidentes).evaluar(soc.alertas)
        ruta = cls("Mini-SOC: demo simulada", simulado=True).generar(soc, esc.duracion, esc.incidentes, r,
                                                                    "demo_reporte.html")
        print(f"Reporte guardado en {ruta}")


if __name__ == "__main__":
    ReporteHTML.demo()
