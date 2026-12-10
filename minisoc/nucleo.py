"""PERSONA 3 (Nucleo): orquestador. Une detectores, correlacion, respuesta y registro."""
import time


class MiniSOC:
    def __init__(self, detectores, motor, respuesta, registro):
        self.detectores = detectores
        self.motor = motor
        self.respuesta = respuesta
        self.registro = registro
        self.eventos = []
        self.alertas = []

    def ejecutar(self, duracion, paso=0.5, tiempo_real=False):
        """Simulado: el reloj avanza de a `paso` sin esperar. Real: usa el reloj del sistema."""
        for d in self.detectores:
            d.iniciar()
        inicio = time.time()
        t = 0.0
        try:
            while t < duracion:
                nuevos = []
                for d in self.detectores:
                    nuevos.extend(d.leer_eventos(t))
                for e in nuevos:
                    self.registro.evento(e)
                self.eventos.extend(nuevos)
                for alerta in self.motor.procesar(nuevos, t):
                    self.alertas.append(alerta)
                    self.registro.alerta(alerta)
                    acciones = self.respuesta.ejecutar(alerta)
                    self.registro.respuesta(alerta, acciones)
                t = (time.time() - inicio) if tiempo_real else (t + paso)
        finally:
            for d in self.detectores:
                d.cerrar()
        return self.alertas
