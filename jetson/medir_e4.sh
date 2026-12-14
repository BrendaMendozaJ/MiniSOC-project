#!/usr/bin/env bash
# =============================================================================
#  medir_e4.sh  -  Mide el detector visual con el video E4 (persona + aplauso):
#                  CPU, GPU y GPU con media precision (FP16), cada uno en su carpeta.
#      bash jetson/medir_e4.sh          (tarda ~4 min; NO usen la Jetson mientras mide)
#  Resultados:  resultados_jetson/medicion_E4/resumen_jetson.txt  (cpu y GPU)
#               resultados_jetson/medicion_E4_fp16/resumen_jetson.txt  (GPU FP16)
# =============================================================================
set -u
cd "$(dirname "$0")/.." || exit 1
[ -f "$HOME/minisoc-env/bin/activate" ] && source "$HOME/minisoc-env/bin/activate"
VIDEO=$(ls datos/E4*.mp4 2>/dev/null | grep -v '\.cfr\.' | head -1)
[ -n "$VIDEO" ] || VIDEO=$(ls datos/E4*.mp4 2>/dev/null | head -1)
[ -n "$VIDEO" ] || { echo "No encuentro datos/E4*.mp4 (copien los videos a datos/ primero)"; exit 1; }
MODELO="${MODELO:-prototipo_vision/yolov8n.pt}"
CUADROS="${CUADROS:-200}"
echo "Video: $VIDEO | modelo: $MODELO"
echo "== 1/2  CPU y GPU =="
python jetson/medir_jetson.py --video "$VIDEO" --modelo "$MODELO" --dispositivos cpu,0 \
    --cuadros "$CUADROS" --resultados resultados_jetson/medicion_E4 || exit 1
echo "== 2/2  GPU con media precision (FP16) =="
python jetson/medir_jetson.py --video "$VIDEO" --modelo "$MODELO" --dispositivos 0 --fp16 \
    --cuadros "$CUADROS" --resultados resultados_jetson/medicion_E4_fp16 || exit 1
echo; echo "================ RESULTADOS ================"
cat resultados_jetson/medicion_E4/resumen_jetson.txt
cat resultados_jetson/medicion_E4_fp16/resumen_jetson.txt
echo "Foto de esta pantalla o: cat resultados_jetson/medicion_E4*/resumen_jetson.txt"
