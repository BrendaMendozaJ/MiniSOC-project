
import numpy as np
from sklearn.ensemble import IsolationForest


class DetectorAnomalias:
    def __init__(self):
        self.modelo = IsolationForest(
            contamination=0.10,
            n_estimators=200,
            random_state=42
        )
        self.entrenado = False

    def entrenar(self, sonidos_normales):
        if len(sonidos_normales) < 20:
            print("[AUDIO] No hay suficientes muestras para entrenar.")
            return

        datos = np.array(sonidos_normales).reshape(-1, 1)

        self.modelo.fit(datos)
        self.entrenado = True

        print("[AUDIO] Ambiente aprendido correctamente.")

    def detectar(self, nivel_sonido):

        if not self.entrenado:
            return False

        # Ignorar silencio o niveles prácticamente nulos
        if nivel_sonido <= 0.005:
            return False

        resultado = self.modelo.predict(
            np.array([[nivel_sonido]])
        )

        return resultado[0] == -1