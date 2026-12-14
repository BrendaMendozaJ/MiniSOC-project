#!/usr/bin/env bash
# =============================================================================
#  prueba_vista.sh  -  Prueba en pantalla CON marcas y consumo medido, en un comando
#
#      bash jetson/prueba_vista.sh            (duracion por defecto: 150 s = 3 rondas de 50 s)
#      SEG=80 bash jetson/prueba_vista.sh     (otra duracion)
#
#  Hace todo junto: guarda la corrida anterior (no la borra), mide la Jetson con
#  tegrastats, abre la ventana de la camara con la escena guiada y al final compara
#  las MARCAS que pusieron con las ALERTAS (jetson/analizar_vista.py).
#  Resultado: resultados_jetson/vista/analisis_vista.txt
# =============================================================================
set -u
cd "$(dirname "$0")/.." || exit 1
SEG="${SEG:-150}"
CARP="resultados_jetson/vista"
[ -f "$HOME/minisoc-env/bin/activate" ] && source "$HOME/minisoc-env/bin/activate"
export DISPLAY="${DISPLAY:-:0}"

if [ "${SOLO_ANALIZAR:-0}" != "1" ]; then
    # Guardar (mover, no borrar) la corrida anterior para no pisarla
    if [ -d "$CARP" ]; then
        ANT="${CARP}_anterior_$(date +%H%M%S)"
        mv "$CARP" "$ANT" && echo "Corrida anterior guardada en: $ANT"
    fi
    mkdir -p "$CARP"

    cat <<EOF

=========================== ANTES DE EMPEZAR ===========================
 1. Primeros ~20 s: CALIBRA el audio -> NADIE en cuadro y SILENCIO total.
 2. Despues la pantalla indica la escena (RONDA 1, 2, 3...), cada 50 s:
      0-10 s  TODOS FUERA del cuadro, silencio            -> x  (si venian de la ronda anterior)
     10-20 s  ENTRA UNA persona, sin hacer ruido          -> e
     20-30 s  APLAUDAN 3 veces fuerte, con la persona     -> a  (al aplaudir)
     30-40 s  la persona SALE y alguien aplaude           -> x (al salir), a (al aplaudir)
     40-50 s  ENTRAN 2 o 3 personas, sin hacer ruido      -> d  (prueba de R2)
 3. UNA persona maneja el teclado y pulsa la tecla EN EL MOMENTO REAL.
 4. LAS TECLAS: sirven en la ventana del video O en esta terminal (cualquiera con el foco).
    Durante la calibracion (primeros 20 s) PRUEBEN una tecla: debe salir "teclado OK" en
    la pantalla. Si no sale, hagan clic en la ventana (o en la terminal) y prueben otra vez.
    Cada marca real debe mostrarse en pantalla como "marca: ..." (si no, no se registro).
 5. La corrida dura $SEG s tras calibrar. Con  q  se termina antes.
 6. No usen la tecla  s  (captura) con caras si van a subir algo a GitHub.
=========================================================================
EOF
    read -r -p "Enter para empezar... " _

    TPID=""
    if command -v tegrastats >/dev/null 2>&1; then
        tegrastats --interval 1000 > "$CARP/tegrastats_vista.log" 2>/dev/null &
        TPID=$!
    else
        echo "(tegrastats no disponible: no se medira el consumo)"
    fi
    trap '[ -n "$TPID" ] && kill "$TPID" 2>/dev/null' EXIT

    python -u jetson/vista_en_vivo.py --guiada --segundos "$SEG" --carpeta "$CARP" 2>&1 | tee "$CARP/consola_vista.txt"

    [ -n "$TPID" ] && kill "$TPID" 2>/dev/null
    TPID=""
fi

echo
python jetson/analizar_vista.py --carpeta "$CARP"
echo
echo "Si salio  'SIN MARCAS'  repitan:  bash jetson/prueba_vista.sh"
echo "Para pasarme el resultado:  cat $CARP/analisis_vista.txt   (foto o copiar/pegar)"
