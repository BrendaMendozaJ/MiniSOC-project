"""PERSONA 3 (Nucleo): motor de correlacion de eventos (el 'SIEM' del Mini-SOC).

Reglas actuales:
  R1  persona + sonido anomalo   -> ALTA
  R2  2 o mas personas           -> MEDIA
  R3  sonido anomalo sin persona -> MEDIA
  R4  una persona                -> BAJA
Se emite una alerta solo cuando el nivel SUBE (para no repetirla en cada muestra).

Filtro de persistencia: un sonido anomalo solo cuenta si se repite al menos
`min_persistencia` veces dentro de `ventana_persistencia` segundos. Asi un pico aislado
(ruido de una sola muestra) no dispara alertas falsas.

Probar solo este modulo:   python -m minisoc.fusion
"""
import matplotlib.pyplot as plt

from .evento import Alerta, Evento, Severidad
from .utilidades import guardar_figura, guardar_txt


class MotorCorrelacion:
    def __init__(self, ventana_persona=2.0, ventana_sonido=3.0, enfriamiento=5.0,
                 min_persistencia=2, ventana_persistencia=1.5):
        self.ventana_persona = ventana_persona
        self.ventana_sonido = ventana_sonido
        self.enfriamiento = enfriamiento
        self.min_persistencia = min_persistencia          # 1 = sin filtro
        self.ventana_persistencia = ventana_persistencia
        self._t_sonidos = []                              # tiempos de sonidos recientes
        self._t_sonido_confirmado = None                  # ultimo instante con sonido confirmado
        self.ultimo = {}            # tipo de evento -> ultimo Evento recibido
        self.nivel_actual = Severidad.INFO
        self._t_ultima_alerta = {}  # Severidad -> tiempo de la ultima alerta de ese nivel
        self.historial_nivel = []   # (t, nivel) para graficar

    def _vigente(self, tipo, t, ventana):
        e = self.ultimo.get(tipo)
        return e if (e is not None and t - e.t <= ventana) else None

    def _actualizar_sonido(self, eventos, t):
        """Aplica el filtro de persistencia a los eventos de sonido anomalo."""
        if any(e.tipo == "sonido_anomalo" for e in eventos):
            self._t_sonidos.append(t)
        self._t_sonidos = [x for x in self._t_sonidos if t - x <= self.ventana_persistencia]
        if len(self._t_sonidos) >= self.min_persistencia:
            self._t_sonido_confirmado = t
        vigente = (self._t_sonido_confirmado is not None
                   and t - self._t_sonido_confirmado <= self.ventana_sonido)
        return vigente

    def procesar(self, eventos, t):
        for e in eventos:
            if e.tipo != "sonido_anomalo":
                self.ultimo[e.tipo] = e
        persona = self._vigente("persona", t, self.ventana_persona)
        sonido = self._actualizar_sonido(eventos, t)
        n = persona.datos.get("n_personas", 1) if persona else 0

        if persona and sonido:
            nivel, regla, desc = Severidad.ALTA, "R1", "Presencia + sonido anomalo"
        elif n >= 2:
            nivel, regla, desc = Severidad.MEDIA, "R2", f"{n} personas en escena"
        elif sonido:
            nivel, regla, desc = Severidad.MEDIA, "R3", "Sonido anomalo sin presencia visible"
        elif persona:
            nivel, regla, desc = Severidad.BAJA, "R4", "Persona detectada"
        else:
            nivel, regla, desc = Severidad.INFO, "-", "Sin actividad"

        alertas = []
        ultima = self._t_ultima_alerta.get(nivel, -1e9)
        if nivel > self.nivel_actual and (t - ultima) >= self.enfriamiento:
            alertas.append(Alerta(t, nivel, regla, desc))
            self._t_ultima_alerta[nivel] = t
        self.nivel_actual = nivel
        self.historial_nivel.append((t, int(nivel)))
        return alertas

    @classmethod
    def demo(cls):
        """Flujo de eventos escrito a mano para ver que reglas se activan."""
        motor = cls()
        flujo = [
            (1.0, [Evento(1.0, "camara", "persona", 0.9, {"n_personas": 1})]),
            (2.0, [Evento(2.0, "camara", "persona", 0.9, {"n_personas": 1})]),
            (3.0, [Evento(3.0, "microfono", "sonido_anomalo", 0.8)]),
            (3.5, [Evento(3.5, "microfono", "sonido_anomalo", 0.8)]),
            (12.0, [Evento(12.0, "camara", "persona", 0.9, {"n_personas": 2})]),
            (20.0, [Evento(20.0, "microfono", "sonido_anomalo", 0.7)]),
            (20.5, [Evento(20.5, "microfono", "sonido_anomalo", 0.7)]),
            (30.0, [Evento(30.0, "microfono", "sonido_anomalo", 0.7)]),  # pico aislado: se ignora
        ]
        lineas = ["DEMO MotorCorrelacion (flujo escrito a mano)"]
        t = 0.0
        while t <= 25.0:
            evs = next((e for (te, e) in flujo if abs(te - t) < 1e-9), [])
            for a in motor.procesar(evs, t):
                lineas.append(f"t={a.t:5.1f}s  {a.severidad.name:5s} {a.regla}  {a.descripcion}")
            t += 0.5
        print("\n".join(lineas))
        guardar_txt("demo_fusion.txt", lineas)
        tt = [h[0] for h in motor.historial_nivel]
        nn = [h[1] for h in motor.historial_nivel]
        fig, ax = plt.subplots(figsize=(9, 3))
        ax.step(tt, nn, where="post")
        ax.set_yticks([0, 1, 2, 3])
        ax.set_yticklabels(["INFO", "BAJA", "MEDIA", "ALTA"])
        ax.set_xlabel("Tiempo (s)")
        ax.set_title("Nivel de severidad en el tiempo")
        guardar_figura(fig, "demo_fusion.png")


if __name__ == "__main__":
    MotorCorrelacion.demo()
