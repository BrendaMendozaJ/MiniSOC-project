"""PERSONA 3 (Nucleo): respuesta automatica (el 'SOAR' del Mini-SOC).

Cada severidad tiene un playbook (lista de acciones). Por ahora las acciones son
simbolicas; ideas para ampliarlas: guardar captura de la camara, sonido de alarma por
los parlantes, enviar un mensaje (Telegram / correo / AWS SNS).

Probar solo este modulo:   python -m minisoc.respuesta
"""
from .evento import Alerta, Severidad
from .utilidades import guardar_txt


class Respuesta:
    PLAYBOOKS = {
        Severidad.BAJA: ["registrar"],
        Severidad.MEDIA: ["registrar", "notificar"],
        Severidad.ALTA: ["registrar", "notificar", "alarma_sonora", "guardar_captura"],
    }

    def __init__(self, sonar=False):
        self.sonar = sonar  # True: emite el beep del sistema en alarma_sonora
        self.historial = []

    def ejecutar(self, alerta: Alerta):
        acciones = list(self.PLAYBOOKS.get(alerta.severidad, []))
        if "alarma_sonora" in acciones and self.sonar:
            print("\a", end="", flush=True)
        self.historial.append((alerta.t, alerta.severidad.name, acciones))
        return acciones

    @classmethod
    def demo(cls):
        resp = cls()
        lineas = ["DEMO Respuesta: playbooks por severidad"]
        for sev in (Severidad.BAJA, Severidad.MEDIA, Severidad.ALTA):
            acc = resp.ejecutar(Alerta(0.0, sev, "-", "prueba"))
            lineas.append(f"{sev.name}: {', '.join(acc)}")
        print("\n".join(lineas))
        guardar_txt("demo_respuesta.txt", lineas)


if __name__ == "__main__":
    Respuesta.demo()
