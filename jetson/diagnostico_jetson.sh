#!/usr/bin/env bash
# Recoge los datos de la Jetson que van en el informe. Solo LEE: no instala ni cambia nada.
# Uso:  bash jetson/diagnostico_jetson.sh      (crea info_jetson.txt)
SALIDA="info_jetson.txt"
{
  echo "=== Fecha ==="; date
  echo; echo "=== Modelo de la placa ==="; cat /proc/device-tree/model 2>/dev/null | tr -d '\0'; echo
  echo; echo "=== Jetson Linux (L4T) ==="; cat /etc/nv_tegra_release 2>/dev/null || echo "no disponible"
  echo; echo "=== JetPack (paquete nvidia-jetpack) ==="; apt-cache policy nvidia-jetpack 2>/dev/null | head -3 || true
  echo; echo "=== Sistema ==="; lsb_release -d 2>/dev/null; uname -a
  echo; echo "=== CUDA ==="; (nvcc --version 2>/dev/null || ls /usr/local | grep -i cuda || echo "no encontrado")
  echo; echo "=== Python ==="; python3 --version; which python3
  echo; echo "=== Paquetes de Python relevantes ==="; python3 -m pip list 2>/dev/null | grep -i -E "torch|opencv|ultralytics|numpy|scikit|scipy|matplotlib|sounddevice|psutil|jetson" || echo "ninguno"
  echo; echo "=== PyTorch y CUDA ==="; python3 - <<'PY'
try:
    import torch
    print("torch", torch.__version__, "| CUDA disponible:", torch.cuda.is_available())
    if torch.cuda.is_available():
        print("GPU:", torch.cuda.get_device_name(0))
except ImportError:
    print("torch no instalado")
PY
  echo; echo "=== Modo de energia ==="; (nvpmodel -q 2>/dev/null || echo "nvpmodel no disponible (probar con sudo)")
  echo; echo "=== Memoria y disco ==="; free -h; df -h / | tail -2
  echo; echo "=== Camaras (v4l2) ==="; (v4l2-ctl --list-devices 2>/dev/null || ls /dev/video* 2>/dev/null || echo "ninguna detectada")
  echo; echo "=== Microfonos (ALSA) ==="; (arecord -l 2>/dev/null || echo "arecord no disponible")
  echo; echo "=== ffmpeg ==="; (ffmpeg -version 2>/dev/null | head -1 || echo "no instalado")
  echo; echo "=== Internet ==="; (ping -c 1 -W 3 pypi.org >/dev/null 2>&1 && echo "hay conexion" || echo "sin conexion")
} 2>&1 | tee "$SALIDA"
echo; echo "Guardado en $SALIDA"
