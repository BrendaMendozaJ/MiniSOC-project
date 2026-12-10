# Ensayo base (dos partes: ensayo técnico del sistema y ensayo de la exposición)

Este archivo sirve para dos ensayos distintos. Hagan los dos antes de la entrega:

- **Parte A – Ensayo técnico:** una sola orden que corre toda la cadena (video + audio → YOLO real → detector de
  audio → motor de correlación → métricas → reportes HTML → barrido de parámetros) con grabaciones **sintéticas
  armadas al momento**. Sirve para comprobar que la cadena funciona antes de usar las grabaciones reales.
- **Parte B – Ensayo de la exposición (20 min):** guion base con tiempos para ensayar en voz alta.

> **Regla de honestidad:** los números que salen de la Parte A **NO son resultados del proyecto**. Son una
> validación de que el código funciona. Los resultados del informe y de la exposición salen únicamente de las
> grabaciones reales (ver `docs/CHECKLIST_JUEVES.md`). El script lo imprime en un `AVISO` al inicio.

---

## Parte A – Ensayo técnico de la cadena completa

### A.1 Qué hace

`pruebas/ensayo_yolo_lote.py` construye una carpeta `datos_ensayo/` con:

| Archivo | Contenido |
|---|---|
| `calibracion.mov` | audio de "ambiente normal" (silencio con ruido de fondo bajo) |
| `E1_sin_eventos` | sin persona y sin sonido raro (no debe haber incidentes) |
| `E2_persona_sola` | una persona en escena, sin sonido (BAJA, no es incidente) |
| `E3_aplauso_sin_persona` | un aplauso sintético sin persona, de 15 a 21 s (debe dar MEDIA, regla R3) |
| `E4_persona_y_aplauso` | persona + aplauso, de 15 a 21 s (debe dar ALTA, regla R1) |
| `E5_dos_personas` | dos personas de 10 a 30 s (debe dar MEDIA, regla R2) |

Cada escenario dura 40 s a 10 cuadros por segundo. El video sale de imágenes de ejemplo que trae `ultralytics`
(una pared vacía, una foto con dos personas, etc.) y el audio es sintético; se unen con `ffmpeg` en un `.mov`,
igual que una grabación de QuickTime. Después corre `EvaluadorLote` con **YOLO real**, verifica que cada
escenario dé el resultado esperado, verifica que existan los archivos de salida y ejecuta el barrido de parámetros.

### A.2 Cómo correrlo

Necesita `ultralytics`, `opencv-python` y `ffmpeg` (en la Mac basta `pip install imageio-ffmpeg`). Dos opciones:

**En Google Colab (lo más seguro, ya trae ffmpeg):** abran `notebooks/MiniSOC_Colab.ipynb`, ejecuten las
celdas 1 y 2 (conectar Drive, descomprimir el proyecto e instalar dependencias) y en una celda nueva escriban:

```
!python -m pruebas.ensayo_yolo_lote
```

**En tu Mac** (solo si `pip install ultralytics` te funciona con tu Python 3.14; si no instala, usa Colab):

```
pip install ultralytics opencv-python imageio-ffmpeg
python -m pruebas.ensayo_yolo_lote      # usa prototipo_vision/yolov8n.pt (viene en el repo)
```

Tarda alrededor de 1 minuto en una CPU de 2 núcleos (en Colab con GPU, menos).

### A.3 Qué debe salir

La última línea debe ser `RESULTADO: OK`. Referencia de lo que salió en la validación hecha al preparar este
archivo (CPU de 2 núcleos, sin GPU):

```
E1_sin_eventos:         detectados 0/0, falsas alarmas 0  -> OK
E2_persona_sola:        detectados 0/0, falsas alarmas 0  -> OK
E3_aplauso_sin_persona: detectados 1/1, falsas alarmas 0  -> OK
E4_persona_y_aplauso:   detectados 1/1, falsas alarmas 0  -> OK
E5_dos_personas:        detectados 1/1, falsas alarmas 0  -> OK
MTTD global: 0.67 s     Latencia visual media: ~107 ms por cuadro
RESULTADO: OK
```

(Tus valores de latencia dependerán del equipo; lo importante es `OK` en los 5 escenarios.)

### A.4 Qué valida y qué NO valida

| Sí valida | NO valida (sigue pendiente) |
|---|---|
| Lectura de video con OpenCV y extracción de audio con ffmpeg | La **cámara en vivo** (`--real`) |
| YOLO real contando 0 / 1 / 2 personas por cuadro | El **micrófono en vivo** |
| Motor de correlación R1–R4, persistencia y enfriamiento | Que los umbrales de audio sirvan con **sonidos reales** (voz, aplausos, golpes, puerta) |
| Métricas (recall, precisión, falsas alarmas, MTTD) | Que el sistema funcione en tu cuarto, con tu micrófono |
| Reportes HTML y barrido de parámetros | La **Jetson Orin Nano** (no la tenemos: se declara en "Alcance y limitaciones") |
| Normalización de videos de velocidad de cuadros variable | El rendimiento en tiempo real (la evaluación es **sin conexión**, sobre archivos) |

### A.5 Si algo falla

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| `Falta ffmpeg` / `ffmpeg: command not found` | falta ffmpeg | `pip install imageio-ffmpeg` (en Colab ya viene) |
| `No module named ultralytics` | falta instalar | `pip install ultralytics` (si falla en tu Mac, usa Colab) |
| `No se encontro el modelo` | no estás en la carpeta raíz del proyecto, o falta `prototipo_vision/yolov8n.pt` | `cd` a la raíz del repo, o pasa `--modelo ruta/al/yolov8n.pt` |
| Algún escenario dice `FALLA` | cambió alguna regla o parámetro | correr `python -m unittest pruebas.test_reglas -v` para ver qué regla se rompió |

Al terminar, borren lo generado (no se sube a Git; ya está en `.gitignore`): `rm -rf datos_ensayo resultados`.

---

## Parte B – Ensayo de la exposición (20 minutos)

### B.1 Cómo ensayar

1. **Ensayo 1 (leyendo):** lean el guion completo en voz alta con cronómetro. Anoten dónde se pasan de tiempo.
2. **Ensayo 2 (sin leer):** solo con la diapositiva delante. Si olvidan algo, eso va en una nota corta, no en más texto.
3. **Ensayo 3 (con demo):** ejecuten la demo real con el proyector o compartiendo pantalla, **con el plan B listo**
   (ver B.3).
4. Graben el ensayo 3 con el celular y revisen: ¿se escucha?, ¿se ve el texto de la consola?, ¿se pasaron de 20 min?
5. Cada integrante ensaya **su parte** y las transiciones (quién habla después de quién).

### B.2 Guion base con tiempos (adaptar a la presentación de 12 puntos)

Total: **20 min** de exposición + preguntas. Los 12 puntos del índice del `.pptx` se agrupan así
(ajusten los nombres al índice exacto del PDF del curso):

| Bloque | Tiempo | Qué se dice | Quién |
|---|---|---|---|
| 1. Problema y objetivo | 2:00 | Qué es un SOC; por qué un Mini-SOC con cámara + micrófono; objetivo general y específicos | _por definir_ |
| 2. Alcance y limitaciones | 2:00 | Qué sí hace, qué no; **declarar que no se usó Jetson Orin Nano y por qué**; evaluación sin conexión sobre grabaciones | _por definir_ |
| 3. Arquitectura | 3:00 | Diagrama: detectores → eventos → motor de correlación → severidad → respuesta → registro → métricas. Una sola diapositiva, recorrerla de izquierda a derecha | Núcleo (Brenda) |
| 4. Detectores (visión y audio) | 2:00 | YOLO cuenta personas; IsolationForest + regla de volumen sobre calibración para audio | _por definir_ |
| 5. Reglas de correlación y respuesta | 2:00 | R1–R4, filtro de persistencia, enfriamiento, playbooks por severidad | Núcleo (Brenda) |
| 6. Demostración | 4:00 | Correr el sistema (en vivo o video): persona sola → BAJA; persona + aplauso → ALTA; mostrar `reporte.html` | todos |
| 7. Resultados | 3:00 | Tabla de escenarios; recall, precisión, falsas alarmas, MTTD; línea de tiempo; barrido de parámetros | Núcleo (Brenda) |
| 8. Limitaciones, trabajo futuro y conclusiones | 2:00 | Qué falló o no se probó; Jetson, tiempo real, más sensores; qué aprendimos | _por definir_ |
| Preguntas | 3:00 | ver B.4 | todos |

Los tiempos suman 20 min de exposición (2+2+3+2+2+4+3+2 = 20) + 3 min de preguntas, así que si el curso fija
exactamente 20 min en total, recorten la demo a 3 min y la arquitectura a 2.

### B.3 Plan B de la demo (obligatorio)

Una demo en vivo con cámara y micrófono puede fallar por cualquier detalle (permisos, ruido del salón, luz).
Lleven siempre:

1. **Video de la demo** ya grabado (el mismo que se sube a YouTube), abierto en una pestaña.
2. **`reporte.html` y `reporte_global.html`** ya generados, abiertos en el navegador (se ven sin internet).
3. Los comandos escritos en un archivo de texto para copiar y pegar, no de memoria.
4. Frase de transición si falla: *"Como puede pasar con hardware en vivo, les muestro la ejecución que grabamos con
   el mismo código"*. Nunca se improvisa una explicación larga del error en medio de la exposición.

### B.4 Preguntas que probablemente harán (preparar respuesta de 1 frase cada una)

1. ¿Por qué no usaron la Jetson? → No la teníamos disponible; lo declaramos en el alcance; el código es Python estándar
   con YOLO y se puede portar. **No decir que "funcionaría igual" si no se probó.**
2. ¿Qué es un falso positivo aquí y cómo lo midieron? → Alerta MEDIA/ALTA fuera de un incidente anotado (tolerancia 2 s).
3. ¿Cómo anotaron la verdad-terreno? → A mano, mirando las grabaciones; hay un posible error de ±1 s que afecta el MTTD.
4. ¿Por qué evaluar sin conexión? → Permite repetir los mismos escenarios con distintos parámetros y compararlos.
5. ¿Ajustaron parámetros con los mismos datos que evaluaron? → Sí; el barrido es optimista porque se afinó sobre los
   mismos escenarios. Decirlo antes de que lo pregunten.
6. ¿Qué haría diferente con más tiempo? → Más grabaciones y de más personas/lugares, un modelo de audio entrenado con
   sonidos etiquetados, hardware embebido, tiempo real.
7. ¿Quién hizo qué? → Roles del `README.md`.

### B.5 Glosario de siglas para la exposición (pronunciación en inglés)

| Sigla | Se pronuncia (inglés) | Significa |
|---|---|---|
| SOC | "sock" | Security Operations Center: centro donde se vigilan y atienden alertas de seguridad |
| SIEM | "seem" | Security Information and Event Management: reúne y correlaciona eventos de muchas fuentes |
| SOAR | "sore" | Security Orchestration, Automation and Response: automatiza la respuesta a incidentes |
| MTTD | "em-tee-tee-dee" (letra por letra) | Mean Time To Detect: tiempo medio entre que empieza un incidente y se genera la alerta válida |
| YOLO | "yo-low" | You Only Look Once: modelo de detección de objetos que procesa la imagen de una sola pasada |
| RMS | "ar-em-ess" | Root Mean Square: medida del volumen (energía) de un bloque de audio |
| POO | (en español) | Programación Orientada a Objetos |
| FPS | "ef-pee-ess" | Frames Per Second: cuadros por segundo |
| CPU / GPU | "see-pee-you" / "jee-pee-you" | Procesador central / procesador gráfico |
| CFR / VFR | "see-ef-ar" / "vee-ef-ar" | Constant / Variable Frame Rate: cuadros por segundo constantes / variables |
