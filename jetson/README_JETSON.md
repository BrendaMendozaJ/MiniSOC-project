# Mini-SOC en la Jetson Orin Nano Developer Kit

Guia para correr y medir el Mini-SOC en la Jetson. Todo lo de abajo se probo en una laptop sin GPU (pruebas
automaticas y una ejecucion con un detector de prueba). **Nada se ha probado todavia en la Jetson**: los
comandos de instalacion hay que confirmarlos con la version de JetPack que tenga la placa.

Regla del proyecto: en el informe solo se reportan numeros que se midieron de verdad en la Jetson, separados
de los de las laptops (Lenovo y ASUS).

## 0. Que llevar

- Jetson Orin Nano Developer Kit con su fuente de 19 V y la microSD con JetPack.
- Monitor con **DisplayPort** (la placa no tiene HDMI) o adaptador DP a HDMI.
- Teclado y mouse. La placa tiene solo **2 puertos USB-A**: llevar un hub USB con alimentacion propia.
- Webcam USB (ideal con microfono) y, si no tiene microfono, un microfono USB.
- Cable Ethernet. El diagrama del manual no muestra Wi-Fi.
- Un pendrive con las **grabaciones** E1 a E4 (video, audio y calibracion) de la laptop que las tenga. Las
  grabaciones **no estan en GitHub** (tienen caras y voces); se copian a `datos/` por pendrive.

## 1. Anotar como esta la placa

```bash
bash jetson/diagnostico_jetson.sh
```

Solo lee: no instala ni cambia nada. Crea `info_jetson.txt` con el modelo, la version de JetPack/L4T, CUDA,
Python, los paquetes ya instalados, el modo de energia, las camaras y microfonos detectados y si hay internet.
Guarden ese archivo y una foto de la placa funcionando: van en el informe.

## 2. Obtener el codigo

El repositorio es privado. Si la Jetson tiene internet:

```bash
git clone https://github.com/BrendaMendozaJ/minisoc-project.git
cd minisoc-project
git checkout jetson
```

(Pide usuario y un token de GitHub, no la contrasena.) Si no hay internet, copien la carpeta del proyecto por
pendrive.

Copien las grabaciones a `datos/`: `E1_...mp4`, `E2_...mp4`, `E3_...mp4`, `E4_...mp4`, sus `.json` (ya estan en
el repositorio) y el audio de calibracion si lo tienen.

## 3. Instalar las dependencias

```bash
sudo apt update
sudo apt install -y python3-venv python3-pip libportaudio2 ffmpeg v4l-utils
python3 -m venv --system-site-packages ~/minisoc-env      # reutiliza lo que trae JetPack
source ~/minisoc-env/bin/activate
pip install numpy scikit-learn scipy matplotlib sounddevice psutil
```

Si `pip` falla por falta de internet, hay que descargar los paquetes antes en otra computadora.

### PyTorch y YOLO (la parte delicada)

YOLO (`ultralytics`) necesita PyTorch compilado para la version de JetPack. **No** conviene instalar solo
`pip install ultralytics`: en foros de NVIDIA hay reportes de que en JetPack 6 eso instala una version de
PyTorch con CUDA 13 que no coincide con la de la placa. Orden recomendado:

1. Mirar en `info_jetson.txt` la version de JetPack y de CUDA.
2. Seguir la guia oficial de Ultralytics para Jetson: https://docs.ultralytics.com/guides/nvidia-jetson
   para instalar PyTorch y torchvision de esa version.
3. Despues, `pip install ultralytics`.
4. Comprobar que PyTorch ve la GPU:

```bash
python3 -c "import torch; print(torch.__version__, torch.cuda.is_available())"
```

Debe imprimir `True`. Si `ultralytics` reemplazo PyTorch por otro, reinstalar el de Jetson (paso 2).
Tambien hay que revisar que `import cv2` funcione; si `pip` instalo otro OpenCV y rompe la camara, avisar
antes de seguir tocando paquetes.

**Plan B** si PyTorch con GPU no funciona al final del martes: correr YOLO en CPU (`--dispositivo cpu`) y
reportarlo asi, con honestidad, o exportar el modelo a ONNX.

El modelo `prototipo_vision/yolov8n.pt` ya esta en el repositorio. Usenlo con `--modelo prototipo_vision/yolov8n.pt`
para que no intente descargar otro (`yolo11n.pt` es el valor por defecto del codigo y se descarga de internet).

## 4. Verificar, de menos a mas riesgo

```bash
# 1) Pruebas unitarias (no usan camara, microfono ni GPU)
python3 -m unittest pruebas.test_reglas pruebas.test_video pruebas.test_jetson -v

# 2) Modo simulado (sin sensores)
python3 main.py --simulado --segundos 20

# 3) Evaluacion de las grabaciones E1-E4 en la Jetson, SIN pisar los resultados de las laptops
python3 evaluar_lote.py --carpeta datos --audio-calibracion datos/calibracion.wav \
        --modelo prototipo_vision/yolov8n.pt --resultados resultados_jetson/evaluacion
```

Los resultados de las laptops (recall 2/2, 0 falsas alarmas, MTTD 1,5 s) son la referencia: la Jetson deberia
dar las mismas detecciones. Si cambian, hay que explicar por que en el informe, no esconderlo.

## 5. Medir el rendimiento

```bash
python3 jetson/medir_jetson.py --video datos/E4_persona_y_aplauso.mp4 \
        --modelo prototipo_vision/yolov8n.pt --dispositivos cpu,0 --cuadros 200
python3 jetson/medir_jetson.py --video datos/E4_persona_y_aplauso.mp4 \
        --modelo prototipo_vision/yolov8n.pt --dispositivos 0 --fp16 --resultados resultados_jetson/fp16
```

Cada ejecucion guarda en `resultados_jetson/`: `resumen_jetson.txt`, `latencias_jetson.csv`,
`latencia_jetson.png` y la salida cruda de `tegrastats`. La latencia es la misma que se midio en la ASUS
(~50 ms por cuadro), asi que se pueden comparar de forma justa.

El analizador de `tegrastats` se probo con una linea de ejemplo. En la Jetson, **abran el `.log` crudo** y
verifiquen que los porcentajes del resumen coinciden con lo que muestra `tegrastats`.

Para que las mediciones sean comparables:

- Anoten el modo de energia (`sudo nvpmodel -q`). Si cambian de modo o usan `sudo jetson_clocks`, anoten cual.
- Dejen que la placa se enfrie entre mediciones y anoten la temperatura: si se calienta, baja la velocidad.
- Cierren el navegador y otros programas durante la medicion.

## 6. Modo en vivo (camara y microfono reales)

```bash
python3 -m sounddevice                 # lista los microfonos con su numero
v4l2-ctl --list-devices                # lista las camaras
python3 main.py --real --segundos 60 --modelo prototipo_vision/yolov8n.pt \
        --dispositivo 0 --camara 0 --microfono 1
```

Ajusten `--camara` y `--microfono` a los numeros reales. Este modo **no tiene resultados de referencia**: el
informe actual dice que las metricas son de grabaciones. Si lo usan, reporten solo lo que observen (por ejemplo,
que las alertas aparecen y con que retraso), y marquen que no hay verdad-terreno.

### Vista en pantalla (ver la camara con YOLO mientras se prueba)

```bash
python jetson/vista_en_vivo.py --guiada
```

Muestra la camara en la pantalla de la Jetson con las cajas de YOLO, el nivel de sonido, el nivel de severidad y las
alertas. Detecta sola la camara y el microfono. Teclas: `q` salir, `s` captura (se guarda en `~/capturas_minisoc/`,
fuera del repositorio), `e` entra una persona, `x` sale, `a` aplauso (marcas del operador, a modo de verdad-terreno
aproximada). Guarda `resultados_jetson/vista/` con el registro, las marcas y la latencia de YOLO medida. Si no abre la
ventana: ejecutar desde la pantalla de la Jetson (no por SSH), `sudo apt install -y libxcb-xinerama0`, o `export DISPLAY=:0`.

## 7. Que guardar para el informe y la exposicion

- `info_jetson.txt` y fotos del montaje (Jetson, camara, microfono, monitor) con el consentimiento de quien salga.
- `resultados_jetson/` completo (txt, csv, png).
- Una captura de pantalla del dashboard o del terminal corriendo en la Jetson.
- Una tabla ASUS contra Jetson (CPU) contra Jetson (GPU): latencia media, p95 y cuadros por segundo.
- Un video corto (sin subirlo a GitHub) de la demostracion en la Jetson.

## 8. Problemas frecuentes

| Sintoma | Que revisar |
|---|---|
| `torch.cuda.is_available()` da `False` | PyTorch no es el de Jetson o no coincide con JetPack/CUDA (seccion 3). |
| `ImportError: libcudnn...` | Falta instalar los componentes de JetPack (`sudo apt install nvidia-jetpack`) o la version de PyTorch no corresponde. |
| `No se pudo abrir la camara` | `v4l2-ctl --list-devices`, probar otro `--camara`, o permisos (`sudo usermod -aG video $USER` y volver a entrar). |
| `PortAudioError` o sin sonido | `python3 -m sounddevice`, probar otro `--microfono`, y revisar que `libportaudio2` este instalado. |
| Se cuelga o se reinicia al medir | Fuente de poder que no es la original, o sobrecalentamiento. |
| Falta ffmpeg al normalizar el video | `sudo apt install ffmpeg`. |

## Prueba en pantalla con marcas y consumo (un comando)

    bash jetson/prueba_vista.sh            # 150 s = 3 rondas de 50 s de la escena guiada (SEG=80 para otra duracion)

Guarda la corrida anterior (`vista_anterior_*`), mide la Jetson con `tegrastats`, abre la ventana de la camara y al
final `jetson/analizar_vista.py` compara las marcas del operador (e / x / a) con las alertas y resume el consumo.
Salida: `resultados_jetson/vista/analisis_vista.txt`. Las marcas son verdad-terreno aproximada (retraso humano ~0,3 s):
el analisis NO es un MTTD formal y pocos casos no dan un recall generalizable. Antes de pulsar teclas, hacer clic en la
ventana del video. Para bajar los resultados de texto en un zip: `bash jetson/empaquetar.sh`.
