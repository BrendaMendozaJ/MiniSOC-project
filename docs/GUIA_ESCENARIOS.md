# Guia: escenarios a grabar y como evaluarlos

Objetivo: tener **datos reales y repetibles** para medir el Mini-SOC (precision, recall, tiempo de
deteccion, falsas alarmas) y poder usarlos en el capitulo de Resultados. Se graban una vez y se
procesan tantas veces como haga falta, en la laptop o en la nube (Colab).

## 1. Que grabar (≈ 1 hora en total)

Un **video con audio** por escenario (la camara y el microfono de la misma laptop, de una sola vez,
asi quedan sincronizados) + una **calibracion** de silencio. Duracion de cada escenario: ~60 s.

| Archivo | Que pasa (tiempos aproximados) | Incidente esperado |
|---|---|---|
| `calibracion` | 30 s de silencio normal del cuarto, nadie en el encuadre | (sirve para que el detector de audio aprenda lo "normal") |
| `E1_sin_eventos` | 60 s: cuarto vacio y en silencio | ninguno (prueba de falsas alarmas) |
| `E2_persona_sola` | 0-10 s vacio · 10 s entra una persona y se queda moviendose en silencio · 45 s sale | ninguno (solo alerta BAJA) |
| `E3_aplauso_sin_persona` | 60 s sin nadie en el encuadre · 20-26 s alguien aplaude **desde fuera del encuadre** | MEDIA 20-26 s |
| `E4_persona_y_aplauso` | 10 s entra una persona · 25-31 s aplaude (visible) · 50 s sale | ALTA 25-31 s |
| `E5_dos_personas` | 10 s entra A · 20 s entra B · ambas en silencio · 45 s salen | MEDIA 20-45 s |
| `E6_ruido_cotidiano` | Sin persona visible · 15-25 s teclear · 35-40 s mover una silla con suavidad | ninguno (prueba dificil: sonidos de todos los dias) |

Estos escenarios ya tienen su archivo de anotaciones en `datos/` (`E1_...json` a `E6_...json`).

## 2. Como grabar

- **Mismo cuarto, misma laptop, misma posicion, misma luz** en todas las grabaciones, incluida la calibracion.
  La camara no se mueve. No cambien el volumen ni el microfono entre grabaciones.
- **Mac:** QuickTime Player → Archivo → Nueva grabacion de pelicula (video + audio, formato `.mov`).
  **Windows:** app "Camara" (video con audio) o OBS.
- Una persona sigue el guion con un cronometro (puede ser el celular, fuera del encuadre). No hablen durante la
  grabacion, salvo que el escenario lo pida.
- **Privacidad:** graben solo a integrantes del equipo (con su consentimiento), nunca a terceros. Si suben los videos a
  Drive/Colab, borrenlos de ahi cuando terminen el trabajo.
- Nombren los archivos **exactamente** como el escenario: `E4_persona_y_aplauso.mov` (o `.mp4`) junto a
  `E4_persona_y_aplauso.json`. Pongan todo en una carpeta `datos/`.

## 3. Ajustar las anotaciones con lo que realmente paso (importante)

Nadie sigue el guion al segundo. Despues de grabar, abran cada video en el reproductor, anoten
**cuando empieza y termina cada evento real** y corrijan los tiempos del `.json`:

```json
{"nombre": "E4_persona_y_aplauso", "duracion": 60,
 "incidentes": [{"inicio": 26.5, "fin": 32, "severidad": "ALTA", "descripcion": "Persona visible + aplausos"}]}
```
- `severidad` es la **minima esperada**: `"MEDIA"` o `"ALTA"`. Persona sola (BAJA) no es incidente.
- Escenario sin incidentes: `"incidentes": []`.
- Un error de anotacion de ±1 s afecta el tiempo medio de deteccion: anoten con cuidado y digan en el informe
  que la verdad-terreno se anoto a mano.

## 4. Como correrlo

**En la nube (recomendado si YOLO no instala en tu laptop):** abran `notebooks/MiniSOC_Colab.ipynb` en Google Colab.
En Drive, dentro de una carpeta `MiniSOC/`, pongan `MiniSOC-project.zip` (GitHub → Code → Download ZIP) y la carpeta
`datos/` (videos + `.json`), y ejecuten las celdas en orden. Paso a paso: `docs/CHECKLIST_JUEVES.md`.

**En una laptop con YOLO instalado** (`pip install ultralytics opencv-python`), todos los escenarios a la vez:
```
python evaluar_lote.py --carpeta datos --audio-calibracion datos/calibracion.mov \
    --modelo prototipo_vision/yolov8n.pt
python barrido_parametros.py --resultados resultados --datos datos     # sensibilidad a los parametros
```
(`--modelo prototipo_vision/yolov8n.pt` usa el modelo que ya viene en el repo; sin esa opcion se descarga `yolo11n.pt`.)

Un solo escenario:
```
python main.py --archivos --nombre E4 --video datos/E4_persona_y_aplauso.mov \
    --audio datos/E4_persona_y_aplauso.mov --anotaciones datos/E4_persona_y_aplauso.json \
    --audio-calibracion datos/calibracion.mov --modelo prototipo_vision/yolov8n.pt
```
El audio se extrae solo con `ffmpeg` (Mac: `pip install imageio-ffmpeg`; en Colab ya viene). Si no hay archivo de
calibracion, se usan los primeros 20 s de cada audio (entonces no empiecen a hacer ruido antes).
Si el video tiene velocidad de cuadros variable (pasa con webcams), el evaluador crea una copia `*.cfr.mp4` a
cuadros constantes junto al original para que los tiempos coincidan con las anotaciones (necesita `ffmpeg`).

Probar que todo el flujo funciona **sin grabaciones** (datos sinteticos, sin YOLO):
```
python -m pruebas.prueba_modo_archivo
```
Ensayo con YOLO real sobre grabaciones sinteticas: `docs/ENSAYO_BASE.md` (Parte A).

## 5. Que sale y como usarlo en el informe

En `resultados/<escenario>/`: `registro.txt`, `registro.jsonl`, `resumen.txt`, `linea_tiempo.png` y `reporte.html`.
En `resultados/`: `evaluacion_global.txt`, `evaluacion_global.png` y `reporte_global.html` (indice con enlaces; se abre
con doble clic). Del barrido: `barrido.txt`, `barrido.csv`, `barrido.png` y `barrido_2d.png`.

- **Recall** = incidentes detectados / incidentes reales. **Precision (por incidente)** = detectados / (detectados + falsas alarmas).
- **MTTD** (tiempo medio de deteccion) = promedio de (primera alerta valida − inicio real del incidente).
- **Falsas alarmas** = alertas MEDIA/ALTA fuera de un incidente (E1, E2 y E6 son las que mas ayudan a medirlas).
- **Latencia visual** = tiempo que tarda YOLO por cuadro (solo en modo video con YOLO real).
- Si los resultados no son buenos, **no los escondan**: expliquen que ajustaron (por ejemplo `min_persistencia` en
  `MotorCorrelacion` o el umbral de volumen en `ModeloAnomaliaAudio`) y muestren el antes y el despues.
- Digan en el informe que el procesamiento fue **sin conexion sobre grabaciones** (no en tiempo real) y en que equipo
  se hizo (laptop o Colab).
- Los resultados de `--simulado` y de la prueba sintetica **no** son resultados del proyecto.
