# Arquitectura del Mini-SOC multimodal

Documento de referencia para el informe (capítulos 4 "Metodología" y 5 "Desarrollo"), la presentación (bloques de
arquitectura, detectores y reglas) y para responder preguntas. Todo lo que dice aquí fue verificado contra el código
del repositorio; si cambian el código, actualicen este archivo.

## 1. Idea en una frase

Un SOC real recibe eventos de muchas fuentes (SIEM), los correlaciona, decide qué tan grave es lo que pasa y
dispara una respuesta (SOAR). El Mini-SOC hace lo mismo a escala pequeña, con **dos sensores** (cámara y micrófono)
en vez de miles de logs.

| SOC real | Mini-SOC |
|---|---|
| Fuentes de log (firewall, endpoints…) | Cámara y micrófono |
| SIEM (correlación) | `MotorCorrelacion` (`minisoc/fusion.py`) |
| Severidad del incidente | `Severidad`: INFO, BAJA, MEDIA, ALTA |
| SOAR (playbooks) | `Respuesta` (`minisoc/respuesta.py`) |
| Ticket / bitácora | `Registro` (`minisoc/registro.py`: `.txt` + `.jsonl`) |
| KPI del SOC (MTTD, falsos positivos) | `Metricas` (`minisoc/metricas.py`) |

## 2. Flujo de datos

```
 Cámara ──► DetectorVisual (YOLO) ──┐
                                    ├─► Evento ─► MotorCorrelacion ─► Alerta ─► Respuesta (playbook)
 Micrófono ► DetectorAudio ─────────┘   (t, fuente,   (reglas R1–R4,     (t, severidad,   │
            (IsolationForest + nivel)    tipo,         persistencia,       regla, desc)    ▼
                                         confianza,    enfriamiento)                  Registro (.txt/.jsonl)
                                         datos)                                            │
                                                                                           ▼
                                                    Anotaciones (verdad-terreno) ─► Metricas ─► Reporte HTML / gráficos
```

El orquestador es `MiniSOC` (`minisoc/nucleo.py`): en cada paso de tiempo `t` (0,5 s por defecto) pide eventos a cada
detector, los registra, los pasa al motor, y por cada alerta ejecuta la respuesta y la registra. El reloj puede ser
simulado (avanza solo) o real (`tiempo_real=True`).

### Contrato entre módulos (`minisoc/evento.py`)

- `Evento`: `t` (segundos), `fuente` (`camara`/`microfono`), `tipo` (`persona`/`sonido_anomalo`), `confianza` (0–1),
  `datos` (por ejemplo `{"n_personas": 2}`).
- `Alerta`: `t`, `severidad`, `regla` (`R1`…), `descripcion`.
- `DetectorBase` (`minisoc/detector_base.py`): `iniciar()`, `leer_eventos(t)`, `cerrar()`. Cualquier sensor nuevo
  hereda de aquí; el motor no necesita cambiar.

Decisión de diseño: los detectores **no** deciden severidad; solo reportan hechos. Quien correlaciona es el motor.
Por eso se puede reemplazar un detector (simulado → archivo → real) sin tocar las reglas.

## 3. Detectores

Tres variantes del detector visual y tres del de audio, todas con la misma interfaz:

| Fuente | Simulado | Archivo grabado | En vivo |
|---|---|---|---|
| Visión | `DetectorVisualSimulado` | `DetectorVisualVideo` (YOLO sobre un video) | `DetectorVisualYOLO` (cámara) |
| Audio | `DetectorAudioSimulado` | `DetectorAudioArchivo` (.wav, o audio extraído con ffmpeg) | `DetectorAudioReal` (micrófono) |

**Visión (YOLO).** Cuenta personas (clase 0 de COCO) con confianza mínima 0,4. Emite un evento `persona` con
`n_personas`. Se hace una inferencia de calentamiento al iniciar: sin ella, el primer cuadro tardaba ~5,5 s y
distorsionaba la latencia medida (después: ~0,1 s por cuadro en CPU de 2 núcleos).

**Video de velocidad variable.** Las webcams graban a menudo con cuadros por segundo variables. Como el detector
busca el cuadro `t × fps`, en un video variable la detección se corre en el tiempo (en una prueba extrema, 2,5 s) y
se desalinea de las anotaciones. Por eso el evaluador crea una copia `*.cfr.mp4` a 10 fps constantes con
`ffmpeg` (`normalizar_video` en `minisoc/evaluacion.py`; hay una prueba automática en `pruebas/test_video.py`). El
original no se modifica.

**Audio.** Se calibra con sonido "normal" del mismo cuarto y micrófono. Un bloque (0,5 s) se marca como anómalo si
se cumple **cualquiera** de dos condiciones:

1. *Timbre:* un `IsolationForest` entrenado con la calibración da un puntaje peor que el peor visto en la
   calibración más un margen (`margen_iso`).
2. *Volumen:* el RMS sube más de `umbral_z = 4` desviaciones (en escala logarítmica) respecto a la calibración; un
   piso `piso_sigma_log = 0,2` evita que una calibración muy "limpia" haga disparar el detector por cualquier ruido.

Limitación honesta: el audio **solo** detecta "algo raro sonó"; no distingue aplauso de grito ni cuenta personas.
Los umbrales se probaron con audio sintético; **hay que reajustarlos con las grabaciones reales** (parámetros
`umbral_z`, `piso_sigma_log`, `margen_iso`).

## 4. Motor de correlación (`MotorCorrelacion`, `minisoc/fusion.py`)

En cada instante `t` decide qué está vigente:

- **Persona vigente:** hubo un evento `persona` hace ≤ `ventana_persona` (2,0 s).
- **Sonido vigente:** ver filtro de persistencia abajo; dura `ventana_sonido` (3,0 s) desde la última confirmación.

Reglas (se aplica la primera que cumple, de arriba hacia abajo):

| Regla | Condición | Severidad |
|---|---|---|
| R1 | persona **y** sonido anómalo | **ALTA** |
| R2 | ≥ 2 personas en escena | **MEDIA** |
| R3 | sonido anómalo sin persona visible | **MEDIA** |
| R4 | una persona | **BAJA** |
| – | nada | INFO (no genera alerta) |

Dos mecanismos para evitar alarmas falsas:

- **Filtro de persistencia:** un sonido solo cuenta si hay al menos `min_persistencia` (2) eventos de sonido
  dentro de `ventana_persistencia` (1,5 s). Un pico aislado (un golpe de mesa, un clic del micrófono) no dispara
  nada.
- **Enfriamiento:** solo se emite alerta cuando el nivel **sube** respecto al nivel actual y han pasado al menos
  `enfriamiento` (5,0 s) desde la última alerta de ese nivel. Así una situación sostenida no llena el registro de
  alertas repetidas.

Compromiso que hay que explicar: subir `min_persistencia` reduce falsas alarmas pero aumenta el tiempo de detección
(en simulado: 1 → 1 falsa alarma, MTTD 0,50 s; 2 → 0 falsas, 0,67 s; 3 → 1,00 s; 4 → 1,33 s).

## 5. Respuesta automática (`Respuesta`)

Cada severidad tiene un *playbook*, es decir una lista de acciones:

| Severidad | Acciones |
|---|---|
| BAJA | registrar |
| MEDIA | registrar, notificar |
| ALTA | registrar, notificar, alarma_sonora, guardar_captura |

Estado honesto: hoy las acciones son **simbólicas** (quedan en el registro; la alarma sonora solo emite un beep del
sistema si se activa `sonar=True`). Enviar un mensaje real (Telegram, correo, AWS SNS) es trabajo futuro.

## 6. Evaluación

La verdad-terreno son anotaciones a mano (`datos/*.json`): lista de incidentes con inicio, fin y severidad mínima
esperada. Persona sola (BAJA) **no** es incidente.

- **Detectado:** hay una alerta MEDIA/ALTA con severidad ≥ la esperada entre el inicio del incidente y su fin + 2 s
  (tolerancia).
- **Recall:** incidentes detectados / incidentes reales.
- **Falsa alarma:** alerta MEDIA/ALTA fuera de todo incidente (con la misma tolerancia).
- **Precisión (por incidente):** detectados / (detectados + falsas alarmas).
- **MTTD:** promedio de (primera alerta válida − inicio del incidente).
- **Latencia visual:** tiempo de YOLO por cuadro (solo modo video).

**Barrido de parámetros** (`minisoc/barrido.py`): reejecuta solo el motor sobre los eventos ya guardados
(`registro.jsonl`) con distintas combinaciones de parámetros; no vuelve a correr YOLO ni el audio. Limitación a
declarar: ajustar y evaluar sobre los mismos escenarios es **optimista**.

## 7. Modos de ejecución

| Modo | Comando | Para qué |
|---|---|---|
| Simulado | `python main.py --simulado` | probar el flujo sin hardware (no es resultado del proyecto) |
| Archivos | `python main.py --archivos …` / `python evaluar_lote.py` | evaluar grabaciones (laptop o Colab); **es el modo de la evaluación** |
| Real | `python main.py --real --segundos 60 --modelo prototipo_vision/yolov8n.pt` | demo en vivo con cámara y micrófono |

## 8. Pruebas automáticas

- `pruebas/test_reglas.py`: 24 pruebas (R1–R4, persistencia, enfriamiento, caducidad de presencia, playbooks,
  métricas, validación de anotaciones, regresión del escenario simulado, barrido = ejecución real). Se comprobó que
  las pruebas **fallan** si se rompe una regla a propósito (mutación).
- `pruebas/test_video.py`: la normalización de video variable alinea la detección con el reproductor.
- `pruebas/prueba_modo_archivo.py`: flujo completo con datos sintéticos, sin YOLO.
- `pruebas/prueba_yolo_real.py`: YOLO real sobre imágenes de ejemplo (0 / 2 / 4 personas) y regla R2.
- `pruebas/ensayo_yolo_lote.py`: cadena completa con YOLO real sobre 5 escenarios sintéticos (ver `docs/ENSAYO_BASE.md`).

## 9. Qué NO está probado todavía (declarar en "Alcance y limitaciones")

1. Cámara en vivo y micrófono en vivo con el motor integrado (`--real`).
2. Umbrales de audio con sonidos reales.
3. Hardware objetivo del curso (Jetson Orin Nano): no se usó.
4. Rendimiento en tiempo real: la evaluación es sobre grabaciones, sin conexión.
5. Generalización: pocos escenarios, un solo cuarto, anotación manual.

## 10. Relación con el prototipo del compañero (`prototipo_vision/`)

Ya funciona con cámara y micrófono reales, pero emite como máximo un evento cada 5 s por sensor, no correlaciona
fuentes ni asigna severidad. Con esa limitación, el motor de este repositorio no logra confirmar el sonido
(probado reproduciendo su registro real: solo salían alertas BAJA repetidas). Para la demo en vivo se recomienda
`main.py --real`, que usa los detectores del paquete `minisoc/` con eventos continuos. Su detector de audio
(IsolationForest sobre RMS con `contamination=0,10`) marca por diseño ~10 % de los bloques como anómalos, incluso
valores muy silenciosos; es una limitación documentada, no un error de nadie.
