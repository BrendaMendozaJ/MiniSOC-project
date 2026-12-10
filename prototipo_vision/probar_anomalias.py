
from detector_anomalias import DetectorAnomalias

# Crear el detector
detector = DetectorAnomalias()

# Simular niveles de sonido normales
sonidos_normales = [
    0.010, 0.012, 0.015, 0.018, 0.020,
    0.011, 0.014, 0.016, 0.019, 0.022,
    0.013, 0.017, 0.021, 0.023, 0.024,
    0.012, 0.015, 0.018, 0.020, 0.016,
    0.014, 0.019, 0.022, 0.011, 0.017,
    0.013, 0.016, 0.018, 0.021, 0.015
]

# Entrenar el modelo
detector.entrenar(sonidos_normales)

# Probar diferentes niveles de sonido
pruebas = [0.015, 0.020, 0.030, 0.10, 0.20]

print("\n--- RESULTADOS DE LA PRUEBA ---")

for sonido in pruebas:
    anomalia = detector.detectar(sonido)

    if anomalia:
        print(f"[ALERTA] Sonido inusual detectado: {sonido}")
    else:
        print(f"[NORMAL] Nivel de sonido: {sonido}")
