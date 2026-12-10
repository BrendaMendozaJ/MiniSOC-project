"""PERSONA 3 (Nucleo): registro de eventos, alertas y respuestas (consola + .txt + .jsonl).

Probar solo este modulo:   python -m minisoc.registro
"""
from .evento import Alerta, Evento, Severidad
from .utilidades import CARPETA_RESULTADOS, guardar_txt


class Registro:
    def __init__(self, mostrar_eventos=False):
        self.mostrar_eventos = mostrar_eventos  # False: los eventos van al archivo, no a la consola
        self.lineas = []
        self.jsonl = []

    def _emitir(self, texto, consola=True):
        self.lineas.append(texto)
        if consola:
            print(texto)

    def evento(self, e: Evento):
        self._emitir(f"[{e.t:7.2f}s] EVENTO  {e.fuente}/{e.tipo} conf={e.confianza:.2f} {e.datos}",
                     self.mostrar_eventos)
        self.jsonl.append(e.a_json())

    def alerta(self, a: Alerta):
        self._emitir(f"[{a.t:7.2f}s] ALERTA  {a.severidad.name} ({a.regla}) {a.descripcion}")

    def respuesta(self, a: Alerta, acciones):
        self._emitir(f"[{a.t:7.2f}s]   RESPUESTA: {', '.join(acciones)}")

    def guardar(self, base="registro", carpeta=CARPETA_RESULTADOS):
        guardar_txt(f"{base}.txt", self.lineas, carpeta)
        guardar_txt(f"{base}.jsonl", self.jsonl, carpeta)

    @classmethod
    def demo(cls):
        reg = cls(mostrar_eventos=True)
        e = Evento(1.0, "camara", "persona", 0.9, {"n_personas": 1})
        reg.evento(e)
        a = Alerta(1.0, Severidad.BAJA, "R4", "Persona detectada")
        reg.alerta(a)
        reg.respuesta(a, ["registrar"])
        reg.guardar("demo_registro")


if __name__ == "__main__":
    Registro.demo()
