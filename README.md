# Mini-SOC multimodal - PC5 Proyecto Final Aplicado

Sistema que combina **camara** (YOLO) y **microfono** (anomalias de audio), correlaciona los
eventos con reglas, asigna severidad y responde automaticamente. Todo en Python con POO.

## Tres formas de correrlo

| Modo | Para que sirve | Comando |
|---|---|---|
| `--simulado` | Probar el flujo sin hardware (datos falsos) | `python main.py --simulado` |
| `--archivos` / lote | **Evaluar con grabaciones reales** (laptop o Colab) | `python evaluar_lote.py --carpeta datos --audio-calibracion datos/calibracion.mov` |
| `--real` | Demo en vivo con camara y microfono | `python main.py --real --segundos 60 --modelo prototipo_vision/yolov8n.pt` |

```
pip install -r requirements.txt     # base: numpy, scikit-learn, matplotlib, scipy
python main.py --simulado           # resultados en resultados/
python -m pruebas.prueba_modo_archivo   # prueba el modo archivo con datos sinteticos (sin YOLO)
```
**Analisis de sensibilidad** (despues de evaluar el lote): `python barrido_parametros.py --resultados resultados --datos datos`
re-ejecuta solo el motor de correlacion con distintos parametros sobre los eventos ya guardados (no repite YOLO ni audio) y
genera `barrido.txt`, `barrido.csv`, `barrido.png` y `barrido_2d.png`. Sin grabaciones: `python barrido_parametros.py --simulado`.

Cada ejecucion genera ademas un **reporte HTML** (`resultados/reporte.html`; en modo lote, `reporte_global.html` con enlaces por escenario): se abre con doble clic en el navegador, sin servidor.

**Los resultados simulados y sinteticos NO se usan en el informe**: son solo para probar el flujo.

Grabaciones reales: ver **docs/GUIA_ESCENARIOS.md** (que grabar, como anotarlo, como correrlo) y, para el dia de
grabacion, **docs/CHECKLIST_JUEVES.md** (paso a paso hasta tener los numeros del informe).
Nube: abrir **notebooks/MiniSOC_Colab.ipynb** en Google Colab (no hay camara en Colab, solo se procesan archivos;
necesita `MiniSOC-project.zip` y la carpeta `datos/` dentro de `MiniSOC/` en Drive).

Documentacion: **docs/ARQUITECTURA.md** (flujo, reglas, parametros, metricas; base de los capitulos 4 y 5 del informe),
**docs/ENSAYO_BASE.md** (ensayo tecnico de toda la cadena + guion base con tiempos para ensayar la exposicion).

**Pruebas automaticas** (sin camara ni microfono): `python -m unittest pruebas.test_reglas -v` (24 pruebas: reglas R1-R4,
persistencia, enfriamiento, respuesta, metricas, anotaciones y una guarda de regresion del escenario simulado).
Prueba de YOLO real (requiere `pip install ultralytics`): `python -m pruebas.prueba_yolo_real`.
Ensayo de toda la cadena con YOLO real y 5 escenarios sinteticos (requiere ultralytics y ffmpeg; en Mac: `pip install imageio-ffmpeg`):
`python -m pruebas.ensayo_yolo_lote` (validacion del codigo, **no** son resultados del proyecto).
Normalizacion de video de velocidad variable: `python -m unittest pruebas.test_video -v`.

Cada modulo se prueba por separado: `python -m minisoc.detector_visual`, `...detector_audio`,
`...fusion`, `...respuesta`, `...registro`, `...metricas`, `...reporte`, `...barrido`, `...anotaciones`.

## Estructura del repositorio

```
MiniSOC/
  main.py, evaluar_lote.py     # punto de entrada (nucleo del equipo)
  minisoc/                     # paquete: detectores, correlacion, respuesta, registro, metricas
  datos/                       # anotaciones .json de los escenarios (los videos/audios NO se suben, ver .gitignore)
  docs/                        # GUIA_ESCENARIOS, CHECKLIST_JUEVES, ARQUITECTURA, ENSAYO_BASE
  notebooks/MiniSOC_Colab.ipynb
  pruebas/                     # pruebas automaticas, prueba de YOLO real y ensayo de la cadena completa
  prototipo_vision/            # primer prototipo funcional con camara y microfono reales (ver abajo)
```

### `prototipo_vision/` (prototipo con hardware real)
Scripts independientes que ya corren con camara y microfono: `deteccion_personas.py` (YOLO), `prueba_audio.py`,
`detector_anomalias.py` (IsolationForest sobre RMS), `nucleo_soc.py` (registro TXT/CSV), `integracion/mini_soc_integrado.py`
(camara + microfono en hilos) y `dashboard.py`. Se ejecutan desde dentro de esa carpeta, no desde la raiz.
Diferencia con el nucleo: el prototipo emite como maximo un evento cada 5 s por sensor y no correlaciona fuentes
ni asigna severidad; el nucleo (`minisoc/`) recibe eventos continuos y hace la correlacion.

## Como trabajar en equipo con Git
- Repositorio **privado** (hay fotos con caras de los integrantes en `evidencias/`).
- Una rama por persona (`vision`, `audio`, `nucleo`) y se une a `main` con Pull Request; antes de empezar: `git pull`.
- **No subir** videos ni audios (van a Drive; el `.gitignore` ya los bloquea) ni cambiar `minisoc/evento.py` sin avisar.
- Si dos personas editan el mismo archivo, avisar antes: es lo que mas conflictos genera.

## Reglas del curso (PC5)
- Cada script en Python con **POO**.
- Cada script muestra resultados en **consola** y los guarda en **.txt** y **.png**.
- Los 3 integrantes deben poder explicar TODO el sistema, aunque cada uno lidere un modulo.

## Integrantes

- Brenda Cecilia Mendoza Jaime (Nucleo)
- Dulce Hernandez
- Steven Yalico

Curso: Algoritmos y Estructuras de Datos II (BMA20) - PC5 Proyecto Final Aplicado.

## Reparto de roles

| | Persona 1 - VISION | Persona 2 - AUDIO | Persona 3 - NUCLEO |
|---|---|---|---|
| Archivo(s) | `detector_visual.py` | `detector_audio.py` | `fusion.py`, `respuesta.py`, `registro.py`, `metricas.py`, `reporte.py`, `barrido.py`, `anotaciones.py`, `evaluacion.py`, `nucleo.py`, `main.py`, `evaluar_lote.py` |
| Tarea principal | Validar `DetectorVisualVideo` (YOLO sobre videos) y `DetectorVisualYOLO` (camara en vivo) | Validar `DetectorAudioArchivo` y `DetectorAudioReal`; ajustar umbrales con grabaciones | Reglas, playbooks, anotaciones, metricas, evaluacion por lote e integracion |
| Mide | FPS, latencia por cuadro, personas bien contadas | Falsos positivos por minuto, deteccion de aplausos/golpes/voz | MTTD, recall, precision, falsas alarmas, latencia sensor->alerta |
| Extra | Capturas con cajas al activarse ALTA | (Opcional) `DetectorVoz`: Whisper + toxicidad | Notificacion (Telegram/AWS SNS) si sobra tiempo |

## Contrato entre modulos (NO cambiar sin avisar)
`minisoc/evento.py` define `Evento` y `Alerta`. Todo detector hereda de `DetectorBase` y
devuelve una lista de `Evento` en `leer_eventos(t)`.

## Estado de cada pieza (honesto)
| Pieza | Estado |
|---|---|
| Flujo simulado, reglas, respuesta, registro, metricas, anotaciones, lote | Probado (simulado y con datos sinteticos) |
| `DetectorAudioArchivo` | Probado con audio sintetico; **falta validar con grabaciones reales** |
| `DetectorVisualVideo`: lectura de video y busqueda de cuadros | Probado con video sintetico |
| **Llamada a YOLO** (`DetectorVisualVideo`, `DetectorVisualYOLO`) | Probada con el modelo `prototipo_vision/yolov8n.pt` sobre fotos de muestra (`python -m pruebas.prueba_yolo_real`: 0, 2 y 4 personas bien contadas, regla R2 disparada). **Falta probarla con grabaciones propias y la camara real** |
| `DetectorAudioReal` (microfono en vivo) | **SIN PROBAR** |
| `notebooks/MiniSOC_Colab.ipynb` | **SIN PROBAR en Colab** (el contenido esta validado, la ejecucion no) |

## Lo que se aprendio al probar (util para el informe)
- **Filtro de persistencia** (`MotorCorrelacion`): un sonido aislado de una sola muestra generaba alertas falsas
  (precision 50 % en el simulado). Exigir 2 repeticiones en 1,5 s eliminó las 3 falsas alarmas a cambio de ~0,2 s mas de MTTD.
- **Audio:** IsolationForest con solo [rms, centroide] y una calibracion corta dejaba pasar un ruido 15 veces mas fuerte
  (detectaba 3 de 12 bloques). Se agrego una **regla de nivel** (volumen vs calibracion, en escala logaritmica), mas
  **caracteristicas por banda** y un **umbral propio** para IsolationForest. Con eso se detectan 12 de 12 bloques sin
  falsos positivos en la prueba sintetica. Con audio real los umbrales hay que **volver a ajustarlos**.

## Entregables de la carpeta PC5-X_PaternoMN
codigo (esta carpeta) / informe .docx / presentacion .pptx / fotos / URL del video / otros documentos
