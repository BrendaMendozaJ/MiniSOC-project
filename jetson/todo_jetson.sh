#!/usr/bin/env bash
# TODO EN UN SOLO COMANDO en la Jetson: pruebas, evaluacion con las grabaciones, medicion de rendimiento
# y prueba EN VIVO con la camara y el microfono USB (los detecta solos).
#
#     source ~/minisoc-env/bin/activate
#     bash jetson/todo_jetson.sh
#
# Variables opcionales:
#     SOLO_VIVO=1   salta las pruebas y la medicion (jetson/probar_jetson.sh) y hace solo la prueba en vivo
#     SIN_VIVO=1    hace solo las pruebas y la medicion
#     CAM=0 MIC=2   fuerza la camara y el microfono (si la deteccion automatica se equivoca)
#
# Todo queda en resultados_jetson/ (registro completo: resultados_jetson/todo_jetson.log).
# No instala nada. La prueba en vivo se corre en una carpeta aparte para no pisar los resultados del repositorio.
# Lo que se observe en vivo NO tiene verdad-terreno: se reporta como observacion, no como metrica.

cd "$(dirname "$0")/.." || exit 1
RAIZ="$(pwd)"
SAL="resultados_jetson"
MODELO="prototipo_vision/yolov8n.pt"
SEG_VIVO=45                       # segundos de la escena en vivo (despues de los 20 s de calibracion)
AV_ESPERA="${AV_ESPERA:-21}"      # segundos entre el inicio de la calibracion y el primer aviso
AV_PASO="${AV_PASO:-10}"          # segundos entre avisos
ENTORNO="$HOME/minisoc-env/bin/activate"
if [ -z "${VIRTUAL_ENV:-}" ] && [ -f "$ENTORNO" ]; then source "$ENTORNO"; fi
PY="$(command -v python || command -v python3)"
RESUMEN=()
registrar() { RESUMEN+=("$1: $2"); }

# Avisos de la escena en vivo: arrancan cuando empieza la calibracion de audio (20 s).
avisos() {
  sleep "$AV_ESPERA"
  echo; echo ">>> CALIBRACION TERMINADA. Ahora 10 s de LINEA BASE: nadie en cuadro y silencio."
  sleep "$AV_PASO"; echo; echo ">>> AHORA: que entre UNA persona al cuadro, sin hacer ruido."
  sleep "$AV_PASO"; echo; echo ">>> AHORA: APLAUDAN 3 veces con la persona todavia en cuadro."
  sleep "$AV_PASO"; echo; echo ">>> AHORA: la persona SALE del cuadro y alguien aplaude (sonido sin persona)."
  sleep "$AV_PASO"; echo; echo ">>> FIN de la escena: quietos hasta que termine el programa."
}

# correr_con_avisos COMANDO...: corre el comando, lo muestra y lo guarda, y lanza los avisos al ver "Calibrando".
correr_con_avisos() {
  local archivo="$1"; shift
  : > "$archivo"
  "$@" 2>&1 | while IFS= read -r linea; do
    printf '%s\n' "$linea" | tee -a "$archivo"
    case "$linea" in *Calibrando*) avisos & ;; esac
  done
  return "${PIPESTATUS[0]}"
}

# Para pruebas del propio script: al cargarlo con TODO_JETSON_PRUEBA=1 solo se definen las funciones.
[ -n "${TODO_JETSON_PRUEBA:-}" ] && return 0 2>/dev/null

mkdir -p "$SAL"
exec > >(tee "$SAL/todo_jetson.log") 2>&1

echo "=== Mini-SOC en la Jetson: prueba completa ==="
date
echo "Python: $($PY --version 2>&1) | entorno: ${VIRTUAL_ENV:-NINGUNO (activen: source ~/minisoc-env/bin/activate)}"
df -h / | tail -1 | awk '{print "Disco: libre " $4 " (" $5 " usado)"}'

# ---------------------------------------------------------------- A) pruebas, evaluacion y medicion
if [ -z "${SOLO_VIVO:-}" ]; then
  echo; echo "################ A) Pruebas, evaluacion de grabaciones y medicion ################"
  if [ -f jetson/probar_jetson.sh ]; then
    bash jetson/probar_jetson.sh
    registrar "A Pruebas/evaluacion/medicion (probar_jetson.sh)" "terminado (ver su resumen arriba)"
  else
    echo "No esta jetson/probar_jetson.sh (bajenlo del repositorio)."
    registrar "A Pruebas/evaluacion/medicion" "NO SE CORRIO (falta probar_jetson.sh)"
  fi
fi

# ---------------------------------------------------------------- B) prueba en vivo
if [ -z "${SIN_VIVO:-}" ]; then
  echo; echo "################ B) Prueba EN VIVO con camara y microfono ################"
  mkdir -p "$SAL/vivo"

  # B1) detectar camara y microfono
  eval "$($PY - <<'PY'
import sys
cam = mic = None
try:
    import cv2
    for i in range(4):
        cap = cv2.VideoCapture(i)
        ok = False
        for _ in range(5):                      # los primeros cuadros pueden salir negros
            ok, frame = cap.read()
        cap.release()
        if ok:
            print(f"  Camara {i}: {frame.shape[1]}x{frame.shape[0]}, brillo medio {frame.mean():.0f}/255", file=sys.stderr)
            cam = i
            break
    if cam is None:
        print("  No pude leer ninguna camara (indices 0 a 3).", file=sys.stderr)
except Exception as e:
    print(f"  Error con la camara: {e}", file=sys.stderr)
try:
    import numpy as np
    import sounddevice as sd
    cand = []
    for i, d in enumerate(sd.query_devices()):
        if d["max_input_channels"] > 0 and "tegra" not in d["name"].lower():
            n = d["name"].lower()
            prio = 0 if any(k in n for k in ("usb", "camera", "webcam")) else (1 if n in ("pulse", "default") else 2)
            cand.append((prio, i, d["name"]))
    for prio, i, nombre in sorted(cand):
        try:
            sd.check_input_settings(device=i, samplerate=16000, channels=1, dtype="float32")
            x = sd.rec(16000, samplerate=16000, channels=1, dtype="float32", device=i)
            sd.wait()
            rms = float(np.sqrt(np.mean(x ** 2)))
            print(f"  Microfono {i}: {nombre} (nivel de 1 s: {rms:.5f})", file=sys.stderr)
            if rms < 1e-6:
                print("  AVISO: nivel casi cero; revisen que el microfono no este silenciado.", file=sys.stderr)
            mic = i
            break
        except Exception as e:
            print(f"  Microfono {i} ({nombre}) descartado: {str(e)[:90]}", file=sys.stderr)
    if mic is None:
        print("  No encontre un microfono que abra a 16 kHz. Dispositivos de entrada:", file=sys.stderr)
        print(sd.query_devices(), file=sys.stderr)
except Exception as e:
    print(f"  Error con el microfono: {e}", file=sys.stderr)
print(f"DET_CAM={'' if cam is None else cam}")
print(f"DET_MIC={'' if mic is None else mic}")
PY
)"
  CAM="${CAM:-$DET_CAM}"
  MIC="${MIC:-$DET_MIC}"
  echo "  -> Se usara camara: ${CAM:-NINGUNA} | microfono: ${MIC:-NINGUNO}"

  if [ -z "$CAM" ] || [ -z "$MIC" ]; then
    echo "  No se puede hacer la prueba en vivo sin camara y microfono. Revisen las conexiones y vuelvan a correr."
    registrar "B Prueba en vivo" "NO SE CORRIO (falta camara o microfono)"
  else
    echo
    echo "  PREPARENSE (hay una persona frente a la camara y otra al lado para aplaudir)."
    echo "  Primero: 20 s de CALIBRACION -> nadie en cuadro y SILENCIO ABSOLUTO. Luego siguen los avisos >>>"
    echo "  Empieza en 5 s..."; sleep 5

    command -v tegrastats >/dev/null && { tegrastats --interval 1000 > "$SAL/vivo/tegrastats_vivo.log" 2>/dev/null & TPID=$!; }
    ( cd "$SAL/vivo" && correr_con_avisos consola_vivo.txt \
        $PY -u ../../main.py --real --segundos "$SEG_VIVO" --modelo "../../$MODELO" \
            --dispositivo 0 --camara "$CAM" --microfono "$MIC" )
    rc=$?
    [ -n "${TPID:-}" ] && kill "$TPID" 2>/dev/null

    if [ $rc -eq 0 ]; then
      N_ALERTAS=$(grep -c "ALERTA" "$SAL/vivo/resultados/registro_ejecucion.txt" 2>/dev/null); N_ALERTAS=${N_ALERTAS:-0}
      echo; echo "  Alertas emitidas en vivo: $N_ALERTAS"
      grep "ALERTA" "$SAL/vivo/resultados/registro_ejecucion.txt" 2>/dev/null | head -12
      registrar "B Prueba en vivo" "OK ($N_ALERTAS alertas; ver $SAL/vivo/)"
    else
      registrar "B Prueba en vivo" "FALLO (ver $SAL/vivo/consola_vivo.txt)"
    fi

    if [ -s "$SAL/vivo/tegrastats_vivo.log" ]; then
      echo; echo "  Uso de recursos durante la prueba en vivo (tegrastats):"
      $PY - "$SAL/vivo/tegrastats_vivo.log" <<'PY' | tee "$SAL/vivo/recursos_vivo.txt"
import sys
sys.path.insert(0, ".")
from jetson.medir_jetson import parsear_tegrastats
m = [parsear_tegrastats(l) for l in open(sys.argv[1], encoding="utf-8", errors="replace")]
for campo, nombre, u in (("cpu_pct", "CPU", " %"), ("gpu_pct", "GPU", " %"), ("ram_usada_mb", "RAM usada", " MB"),
                         ("temp_max_c", "Temperatura", " C"), ("potencia_mw", "Potencia total", " mW")):
    v = [x[campo] for x in m if x[campo] is not None]
    print(f"    {nombre}: " + (f"media {sum(v)/len(v):.1f}{u}, maxima {max(v):.1f}{u}" if v else "no disponible"))
print(f"    ({len(m)} muestras; verifiquen contra {sys.argv[1]})")
PY
    else
      echo "  (tegrastats no dio datos; en la Jetson puede requerir: sudo tegrastats)"
    fi
  fi
fi

echo; echo "=================== RESUMEN FINAL ==================="
for linea in "${RESUMEN[@]}"; do echo "$linea"; done
echo "Todo en $RAIZ/$SAL/  |  registro completo: $SAL/todo_jetson.log"
echo "Mandenme: foto de este resumen y el contenido de $SAL/medicion/resumen_jetson.txt (cat ...)."
echo "NO suban las grabaciones ni fotos con caras a GitHub."
