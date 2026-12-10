# Checklist: de las grabaciones a los números del informe

Orden exacto para el día de grabación (la entrega y exposición son el viernes). Marquen cada casilla. Si algo falla,
sigan la tabla de problemas al final. Tiempo total estimado: **3 a 4 horas** (1 h grabar, 30 min anotar, 1 h Colab,
1 h para copiar resultados al informe).

> Todo lo que salga de aquí son los **resultados reales** del proyecto. Los números de `--simulado`, de
> `pruebas.prueba_modo_archivo` y de `pruebas.ensayo_yolo_lote` **no** se usan en el informe.

## 0. Antes de grabar (15 min)

- [ ] `git fetch` y `git checkout main` (o la rama que el equipo acordó) y `git pull`.
- [ ] `python -m unittest pruebas.test_reglas` → debe decir `OK` (24 pruebas).
- [ ] `python main.py --simulado` corre sin errores (solo para ver que el entorno está bien).
- [ ] Mac: `pip install opencv-python imageio-ffmpeg` (una vez; trae su propio ffmpeg, **no uses `brew install ffmpeg`**: en macOS 12 compila durante horas). Comprobar con `python -m unittest pruebas.test_video -v` (debe decir `OK`, sin `skipped`).
- [ ] Elegir **un cuarto y un lugar fijo** para la laptop. Cámara quieta, misma luz, sin música ni TV.
- [ ] Una persona más (integrante del equipo, adulta y que consienta) para el escenario E5. Si no hay nadie
  disponible, E5 se omite y se declara en el informe.
- [ ] Un cronómetro (celular fuera del encuadre).

## 1. Grabar (≈ 1 h)

Guion completo en `docs/GUIA_ESCENARIOS.md`. Resumen:

| Orden | Archivo | Duración | Qué hacer |
|---|---|---|---|
| 1 | `calibracion` | 30 s | cuarto en silencio normal, nadie en el encuadre |
| 2 | `E1_sin_eventos` | 60 s | cuarto vacío y silencioso |
| 3 | `E2_persona_sola` | 60 s | entra una persona a los 10 s, sale a los 45 s, en silencio |
| 4 | `E3_aplauso_sin_persona` | 60 s | aplauso desde fuera del encuadre de 20 a 26 s |
| 5 | `E4_persona_y_aplauso` | 60 s | entra a los 10 s, aplaude visible de 25 a 31 s, sale a los 50 s |
| 6 | `E5_dos_personas` | 60 s | entra A a los 10 s, entra B a los 20 s, salen a los 45 s (necesita 2 personas) |
| 7 | `E6_ruido_cotidiano` | 60 s | sin persona: teclear de 15 a 25 s, mover una silla con suavidad de 35 a 40 s |

- [ ] QuickTime Player → Archivo → Nueva grabación de película (cámara y micrófono de la laptop), `.mov`.
- [ ] Nombrar cada archivo **exactamente** como en la tabla (por ejemplo `E4_persona_y_aplauso.mov`).
- [ ] Reproducir cada video una vez para confirmar que **hay imagen y hay audio**.
- [ ] Graben solo a integrantes del equipo con su consentimiento.

## 2. Ajustar las anotaciones (≈ 30 min)

- [ ] Abrir cada video y anotar con el reproductor **cuándo empieza y termina el evento real** (no cuándo debía pasar).
- [ ] Editar `datos/E?_*.json` con esos tiempos (formato en `docs/GUIA_ESCENARIOS.md`, sección 3).
- [ ] Si un escenario salió mal, regrábenlo; no lo "arreglen" cambiando la anotación.
- [ ] Copiar los `.mov` a la carpeta `datos/` junto a sus `.json`. **No** se suben a GitHub (el `.gitignore` los bloquea).

## 3. Subir a Google Drive (10 min)

- [ ] En Drive: carpeta `MiniSOC/` con dos cosas:
  - `MiniSOC-project.zip`: en GitHub, botón verde **Code → Download ZIP** del repo (de la rama con la última versión).
  - carpeta `datos/` con los `.mov` y los `.json` y `calibracion.mov`.
- [ ] Si la calibración quedó como `.mp4`, `.m4a` o `.wav`, cambiar la extensión en la celda 1 del notebook.

## 4. Colab (≈ 1 h)

- [ ] Abrir `notebooks/MiniSOC_Colab.ipynb` en Colab (Archivo → Subir cuaderno).
- [ ] Ejecutar las celdas **en orden**, una por una:
  1. conectar Drive (aceptar permisos),
  2. descomprimir e instalar dependencias (unos minutos),
  3. pruebas rápidas: deben terminar en OK (si fallan, no sigan; ver tabla de problemas),
  4. evaluar todos los escenarios (`evaluar_lote.py`),
  5. barrido de parámetros,
  6. ver resultados,
  7. guardar resultados en `Drive/MiniSOC/resultados_colab`.
- [ ] Anotar en qué equipo se procesó (Colab, CPU/GPU) para el informe.

## 5. Revisar lo que salió (30 min) — antes de escribir nada

Abran `reporte_global.html` y cada `reporte.html` (doble clic, se ven sin internet).

- [ ] **E1 y E6** (sin incidentes): ¿hay falsas alarmas? Cada una anótenla con su instante y su causa probable.
- [ ] **E3** (aplauso sin persona): ¿salió MEDIA con la regla R3? Si no, el umbral de audio es muy alto.
- [ ] **E4** (persona + aplauso): ¿salió ALTA con R1?
- [ ] **E5**: ¿salió MEDIA con R2?
- [ ] Mirar la línea de tiempo de cada escenario: ¿las bandas de incidente coinciden con las alertas?
- [ ] Si el audio da muchas falsas alarmas o no detecta nada, ajustar `umbral_z`, `piso_sigma_log` o `margen_iso`
  (`minisoc/detector_audio.py`) **y volver a correr**. En el informe se muestra el antes y el después; no se
  esconde el primer intento.

## 6. Números que hay que copiar al informe

De `evaluacion_global.txt` y `barrido.txt`:

| Dato | Dónde sale | Capítulo |
|---|---|---|
| Incidentes totales y detectados, recall | `evaluacion_global.txt` | 6 Resultados |
| Falsas alarmas totales y precisión por incidente | `evaluacion_global.txt` | 6 Resultados |
| MTTD global y por escenario | `evaluacion_global.txt` | 6 Resultados |
| Latencia visual media por cuadro | `evaluacion_global.txt` / `resumen.txt` | 6 Resultados |
| Línea de tiempo de E4 (la más ilustrativa) | `resultados/E4.../linea_tiempo.png` o `reporte.html` | 6 y presentación |
| Gráfico global | `evaluacion_global.png` | 6 y presentación |
| Sensibilidad a parámetros | `barrido.txt`, `barrido.png` | 6 (análisis) y 7 (limitaciones) |
| Equipo y entorno donde se procesó | anotarlo a mano | 4 Metodología |
| Fecha, cuarto, laptop, quién grabó | anotarlo a mano | 4 Metodología |

Frases que **tienen** que aparecer en el informe (limitaciones):

- La evaluación fue **sin conexión sobre grabaciones**, no en tiempo real.
- Pocos escenarios, un solo cuarto, anotación manual (posible error ±1 s en el MTTD).
- El ajuste de parámetros se hizo sobre los mismos escenarios, por lo que el barrido es optimista.
- No se usó la Jetson Orin Nano (declararlo en "Alcance y limitaciones" y decir cuál fue el hardware usado).

## 7. Demo en vivo (opcional, para la exposición)

Solo con `--real`, que **no ha sido probado con cámara ni micrófono reales**. Probarlo **antes** del viernes:

```
python main.py --real --segundos 60 --modelo prototipo_vision/yolov8n.pt
```

- [ ] Prueba con una persona y un aplauso: ¿aparece BAJA y luego ALTA?
- [ ] Si falla, el plan B de la exposición son el video de la demo y los `reporte.html` (ver `docs/ENSAYO_BASE.md`).
- [ ] Grabar este ensayo en video: sirve para el video de YouTube.

## 8. Al terminar

- [ ] Borrar los videos y audios de Colab y de Drive si ya no se necesitan (privacidad de los compañeros).
- [ ] El repo debe estar **privado** mientras tenga fotos de personas en `prototipo_vision/evidencias/`.
- [ ] No subir `.mov`, `.mp4`, `.wav` a GitHub. Las evidencias van en Drive y en el `.rar` de entrega.

## Problemas frecuentes

| Problema | Causa probable | Solución |
|---|---|---|
| `Falta ffmpeg` / `ffmpeg: command not found` | falta ffmpeg | `pip install imageio-ffmpeg` (en Colab ya viene) |
| `FileNotFoundError` con la calibración | extensión distinta | cambiar `CALIBRACION` en la celda 1 |
| Un escenario no aparece en la evaluación | el lote parte de los `.json`: si el `.json` no se llama igual que el video, o falta, se omite (con un AVISO si hay `.json` sin video) | mismo nombre exacto, distinta extensión |
| Todo el audio sale anómalo | calibración con ruido distinto al de los escenarios | regrabar la calibración en el mismo cuarto y con el mismo volumen |
| Nada de audio detectado | umbral muy alto o micrófono muy bajo | bajar `umbral_z` (por ejemplo de 4 a 3) y volver a correr |
| Detección visual corrida en el tiempo | video de velocidad variable | el evaluador lo normaliza solo (crea `*.cfr.mp4` junto al video); necesita ffmpeg |
| YOLO no instala en la Mac | Python 3.14 muy nuevo para torch | usar Colab para YOLO; la Mac queda para el resto |
| El notebook no encuentra el zip | nombre o carpeta distinta | debe ser `MyDrive/MiniSOC/MiniSOC-project.zip` |
