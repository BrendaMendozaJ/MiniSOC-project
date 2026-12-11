# Validación sintética (NO son resultados de grabaciones reales)

Salidas de `python -m pruebas.ensayo_yolo_lote`, ejecutado el 11-dic-2026
con YOLO real (`yolov8n.pt`) sobre **escenarios sintéticos**: las personas son
fotografías de muestra y el aplauso es una ráfaga de ruido sintética.
Sirve para comprobar que la cadena completa (video -> YOLO -> audio -> motor
de correlación -> métricas) funciona. **No mide el desempeño del sistema en un
cuarto real** y no debe presentarse como tal.

Resumen (5 escenarios de 40 s, CPU de 2 núcleos sin GPU):

| Métrica | Valor |
|---|---|
| Incidentes detectados | 3 de 3 (recall 100 %) |
| Falsas alarmas | 0 |
| MTTD global | 0,67 s |
| Latencia visual media | 85 ms por cuadro |

Contenido: una carpeta por escenario (registro, resumen, línea de tiempo y
reporte HTML), `evaluacion_global.*`, `barrido.*` (sensibilidad a parámetros)
y `reporte_global.html`.
