#!/usr/bin/env bash
# Prueba completa del Mini-SOC en la Jetson, en un solo comando:
#     bash jetson/probar_jetson.sh
# Etapas: 1) pruebas unitarias  2) modo simulado  3) YOLO en la GPU  4) evaluacion E1-E4  5) medicion CPU/GPU
# Cada etapa dice OK o FALLO; si una falla, las demas siguen. Todo queda en resultados_jetson/ y en
# resultados_jetson/log_prueba.txt. No instala nada ni cambia el sistema; solo COPIA las grabaciones del pendrive
# a datos/ si las encuentra (datos/*.mp4 no se sube a GitHub).
#
# Opciones por variable de entorno:  CUADROS=100 (cuadros a medir, por defecto 200)   MODELO=ruta.pt

cd "$(dirname "$0")/.." || exit 1
ENTORNO="$HOME/minisoc-env/bin/activate"
if [ -z "$VIRTUAL_ENV" ] && [ -f "$ENTORNO" ]; then source "$ENTORNO"; fi
mkdir -p resultados_jetson
LOG="resultados_jetson/log_prueba.txt"
MODELO="${MODELO:-prototipo_vision/yolov8n.pt}"
CUADROS="${CUADROS:-200}"
declare -A ESTADO
ORDEN=()

exec > >(tee "$LOG") 2>&1

etapa() {   # etapa "nombre" comando...
  local nombre="$1"; shift
  ORDEN+=("$nombre")
  echo; echo "=================== $nombre ==================="
  if "$@"; then ESTADO["$nombre"]="OK"; else ESTADO["$nombre"]="FALLO"; fi
  echo "--> $nombre: ${ESTADO[$nombre]}"
}

echo "Mini-SOC en la Jetson - $(date)"
echo "Python: $(python --version 2>&1) | entorno: ${VIRTUAL_ENV:-ninguno}"
echo "Modo de energia: $( (nvpmodel -q 2>/dev/null | tr '\n' ' ') || echo no disponible)"
df -h / | tail -1 | awk '{print "Disco: libre " $4 " (" $5 " usado)"}'

# ---------- 1) pruebas unitarias
pruebas() {
  python -m unittest pruebas.test_reglas pruebas.test_video pruebas.test_jetson 2>&1 | tee /tmp/ut.txt | grep -E "^(Ran|OK|FAILED|ERROR|FAIL)"
  grep -q "^OK" /tmp/ut.txt
}
etapa "1 Pruebas unitarias" pruebas

# ---------- 2) modo simulado
simulado() {
  python main.py --simulado --segundos 80 2>&1 | tail -8
  [ "${PIPESTATUS[0]}" -eq 0 ]
}
etapa "2 Modo simulado" simulado

# ---------- 3) YOLO en la GPU con la foto del repositorio
yolo_gpu() {
  python - <<PY
import sys
from ultralytics import YOLO
import torch
print("PyTorch", torch.__version__, "| GPU disponible:", torch.cuda.is_available())
if not torch.cuda.is_available():
    sys.exit("PyTorch no ve la GPU")
m = YOLO("$MODELO")
foto = "prototipo_vision/resultados/captura_20261209_141321.jpg"
m(foto, device=0, classes=[0], verbose=False)                      # calentamiento
r = m(foto, device=0, classes=[0], verbose=False)[0]
print("personas detectadas:", len(r.boxes), "| tiempos (ms):", {k: round(v, 1) for k, v in r.speed.items()})
PY
}
etapa "3 YOLO en la GPU" yolo_gpu

# ---------- 4) grabaciones: usar datos/ o copiarlas del pendrive
hay_video() { ls datos/E[0-9]*.mp4 datos/E[0-9]*.mov 2>/dev/null | head -1 | grep -q .; }
if ! hay_video; then
  for base in "/media/$USER" "/run/media/$USER"; do
    for punto in "$base"/*/; do
      [ -d "$punto" ] || continue
      if ls "$punto"/E[0-9]*.mp4 "$punto"/*/E[0-9]*.mp4 >/dev/null 2>&1; then
        echo; echo "Encontre grabaciones en $punto: copiando a datos/ ..."
        find "$punto" -maxdepth 2 -type f \( -iname 'E[0-9]*.mp4' -o -iname 'E[0-9]*.mov' -o -iname 'E[0-9]*.wav' \
             -o -iname 'E[0-9]*.m4a' -o -iname 'calibracion.*' \) -exec cp -n {} datos/ \;
        break 2
      fi
    done
  done
fi

if hay_video; then
  CAL=""; ls datos/calibracion.* >/dev/null 2>&1 && CAL="--audio-calibracion $(ls datos/calibracion.* | head -1)"
  evaluacion() {
    python evaluar_lote.py --carpeta datos $CAL --modelo "$MODELO" --dispositivo 0 \
           --resultados resultados_jetson/evaluacion 2>&1 | tail -15
    [ "${PIPESTATUS[0]}" -eq 0 ]
  }
  etapa "4 Evaluacion E1-E4 en la Jetson (GPU)" evaluacion

  VIDEO=$(ls datos/E4*.mp4 datos/E[0-9]*.mp4 2>/dev/null | head -1)
  medicion() {
    python jetson/medir_jetson.py --video "$VIDEO" --modelo "$MODELO" --dispositivos cpu,0 --cuadros "$CUADROS" \
           --resultados resultados_jetson/medicion 2>&1 | tail -25
    [ "${PIPESTATUS[0]}" -eq 0 ]
  }
  etapa "5 Medicion de rendimiento CPU y GPU" medicion
else
  echo; echo "=================== 4 y 5 ==================="
  echo "NO HAY GRABACIONES en datos/. Conecten el pendrive con E1..E4 (.mp4 y .json ya estan en el repo) y vuelvan"
  echo "a correr este script: las copia solo. Las etapas 4 y 5 quedan pendientes."
  ORDEN+=("4 Evaluacion E1-E4" "5 Medicion"); ESTADO["4 Evaluacion E1-E4"]="PENDIENTE"; ESTADO["5 Medicion"]="PENDIENTE"
fi

# ---------- sensores (solo informa)
echo; echo "=================== Sensores conectados ==================="
echo "Camaras:"; (ls /dev/video* 2>/dev/null || echo "  ninguna detectada")
echo "Microfonos USB:"; (arecord -l 2>/dev/null | grep -i -E "usb|webcam|camera" || echo "  ninguno detectado")

echo; echo "=================== RESUMEN ==================="
for e in "${ORDEN[@]}"; do printf "  %-45s %s\n" "$e" "${ESTADO[$e]}"; done
df -h / | tail -1 | awk '{print "Disco: libre " $4 " (" $5 " usado)"}'
echo "Resultados en resultados_jetson/  |  registro completo: $LOG"
echo "Foto de esta pantalla y, si pueden, el archivo resultados_jetson/medicion/resumen_jetson.txt (cat ...)."
