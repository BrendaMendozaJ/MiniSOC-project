#!/usr/bin/env bash
# =============================================================================
#  lab.sh  -  TODO EL LABORATORIO EN UN COMANDO
#
#      cd ~/PC5_grupo/MiniSOC-project
#      wget --output-document=jetson/lab.sh https://raw.githubusercontent.com/BrendaMendozaJ/MiniSOC-project/jetson/jetson/lab.sh
#      bash jetson/lab.sh
#
#  Hace, en orden (antes de cada parte: Enter = hacerla | s = saltarla):
#    0  actualiza los scripts desde GitHub
#    1  medicion CPU / GPU / GPU-FP16 con el video E4           (~4 min, NO usar la Jetson)
#    2  prueba en vivo con marcas + analisis                    (~5 min, con las 3 personas)
#    3  junta los resultados en un zip para bajarlo a la Mac
#    4  (opcional) borra de la Jetson los videos copiados en datos/
# =============================================================================
set -u
cd "$(dirname "$0")/.." || exit 1
RAW="https://raw.githubusercontent.com/BrendaMendozaJ/MiniSOC-project/jetson/jetson"

if [ "${SIN_ACTUALIZAR:-0}" != "1" ]; then
    echo "== 0  Actualizando scripts desde GitHub =="
    for f in medir_jetson.py medir_e4.sh prueba_vista.sh analizar_vista.py vista_en_vivo.py empaquetar.sh; do
        T="$(mktemp)"
        if wget -q --output-document="$T" "$RAW/$f" && [ -s "$T" ]; then
            mv "$T" "jetson/$f" && chmod +x "jetson/$f" && echo "  ok  $f"
        else
            echo "  (no pude bajar $f; se usa la version que ya hay)"
        fi
    done
fi

fase() {
    local titulo="$1"; shift
    echo; echo "=================== $titulo ==================="
    read -r -p "Enter = hacerla | s = saltarla: " r
    if [ "$r" = "s" ]; then echo "(saltada)"; return 0; fi
    "$@"
}

limpiar() {
    local f lista=()
    for f in datos/E[0-9]*.mp4 datos/E[0-9]*.mov datos/E[0-9]*.wav datos/E[0-9]*.m4a datos/calibracion.*; do
        [ -f "$f" ] && lista+=("$f")
    done
    if [ "${#lista[@]}" -eq 0 ]; then echo "No hay videos copiados en datos/."; return 0; fi
    echo "Se borrarian estas COPIAS (los originales siguen en la pendrive / con Dulce):"
    printf '  %s\n' "${lista[@]}"
    read -r -p "Escribe 'borrar' para borrarlos (Enter = dejarlos): " r
    if [ "$r" = "borrar" ]; then rm -f -- "${lista[@]}" && echo "Borrados."; else echo "No se borro nada."; fi
}

fase "1/4  MEDICION CPU / GPU / FP16 (~4 min, no usen la Jetson)" bash jetson/medir_e4.sh
fase "2/4  PRUEBA EN VIVO CON MARCAS (~5 min)"                    bash jetson/prueba_vista.sh
fase "3/4  PASAR LOS RESULTADOS A LA MAC (zip)"                   bash jetson/empaquetar.sh
fase "4/4  LIMPIEZA: borrar videos copiados en datos/"            limpiar

cat <<'MSG'

=========================== LISTO ===========================
 Falta (a mano):  fotos del hardware y video corto de la prueba (celular).
 Al irse:         borrar la carpeta clonada de la Jetson (si ya tienen todo)
                  y revocar el token de GitHub si crearon uno.
=============================================================
MSG
