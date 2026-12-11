#!/usr/bin/env bash
# =============================================================================
#  subir_resultados.sh  -  Sube a GitHub los RESULTADOS medidos en la Jetson
#
#  Uso (desde la carpeta del repo, con la Jetson conectada a internet):
#       bash jetson/subir_resultados.sh
#
#  Que hace:
#    1. Toma solo lo que es seguro publicar de resultados_jetson/:
#       textos, csv, jsonl, logs y graficos de medicion/evaluacion.
#    2. NUNCA sube: videos, audios, fotos ni capturas de pantalla (tienen caras
#       y voces, y el repositorio es publico). Tampoco archivos de mas de 5 MB.
#    3. Te muestra la lista y espera tu confirmacion.
#    4. Crea (o reutiliza) la rama  resultados-jetson, hace el commit con TU
#       nombre y hace push. No toca main y no hace force push.
#
#  Modo "todo": MEDIOS=1 bash jetson/subir_resultados.sh
#       Sube TAMBIEN videos, fotos, capturas y audios (hasta 50 MB c/u).
#       OJO: el repo es publico y lo subido queda en el historial de GitHub.
#
#  Variables opcionales:   SI=1  (no pregunta)    RAMA=otro-nombre    MEDIOS=1
# =============================================================================
set -u

CARPETA="resultados_jetson"
RAMA="${RAMA:-resultados-jetson}"
MEDIOS="${MEDIOS:-0}"
if [ "$MEDIOS" = "1" ]; then LIMITE_KB=51200; else LIMITE_KB=5120; fi
NOMBRE_GIT="Brenda Mendoza"
CORREO_GIT="BrendaMendozaJ@users.noreply.github.com"

cd "$(dirname "$0")/.." || { echo "No pude entrar a la carpeta del repo"; exit 1; }

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    echo "ERROR: esto no es un repositorio git."; exit 1
fi
if [ ! -d "$CARPETA" ]; then
    echo "ERROR: no existe $CARPETA/ (corre primero las pruebas)."; exit 1
fi

# --- 1. Seleccion de archivos ------------------------------------------------
INCLUIR=()
EXCLUIR=()
while IFS= read -r -d '' f; do
    base="$(basename "$f")"
    minus="$(echo "$f" | tr '[:upper:]' '[:lower:]')"
    ext="${base##*.}"; ext="$(echo "$ext" | tr '[:upper:]' '[:lower:]')"
    kb=$(( ($(stat -c %s "$f") + 1023) / 1024 ))
    motivo=""
    case "$ext" in
        txt|csv|jsonl|json|log|md) ;;
        mp4|mov|avi|mkv|webm|wav|m4a|mp3|jpg|jpeg)
            [ "$MEDIOS" = "1" ] || motivo="tipo .$ext (video/audio/foto): usa MEDIOS=1 si quieres subirlo"
            ;;
        png)
            if [ "$MEDIOS" != "1" ]; then
                # Modo seguro: solo graficos de medicion/evaluacion, nunca capturas
                case "$minus" in
                    */medicion/*|*/evaluacion/*) ;;
                    *) motivo="png fuera de medicion/evaluacion" ;;
                esac
                case "$minus" in
                    *captura*|*frame*|*foto*|*snapshot*|*pantalla*|*rostro*|*cara*)
                        motivo="parece captura/foto" ;;
                esac
            fi
            ;;
        *) motivo="tipo .$ext no permitido" ;;
    esac
    if [ -z "$motivo" ] && [ "$kb" -gt "$LIMITE_KB" ]; then
        motivo="pesa ${kb} KB (limite ${LIMITE_KB} KB)"
    fi
    if [ -n "$motivo" ]; then
        EXCLUIR+=("$f   <-- $motivo")
    else
        INCLUIR+=("$f")
    fi
done < <(find "$CARPETA" -type f -not -path '*/__pycache__/*' -print0 | sort -z)

echo "==================== SE SUBIRAN (${#INCLUIR[@]}) ===================="
for f in "${INCLUIR[@]}"; do echo "  + $f"; done
echo
echo "================= NO SE SUBIRAN (${#EXCLUIR[@]}) ================="
for f in "${EXCLUIR[@]}"; do echo "  - $f"; done
echo

if [ "${#INCLUIR[@]}" -eq 0 ]; then
    echo "No hay nada que subir."; exit 0
fi

if [ "${SI:-0}" != "1" ]; then
    if [ "$MEDIOS" = "1" ]; then
        echo "MODO MEDIOS: incluye videos/fotos/audios. El repo es PUBLICO y queda en el"
        echo "historial de GitHub aunque luego lo borres. Solo si todos los que salen"
        echo "en ellos estan de acuerdo."
        read -r -p "Escribe 'subir' para continuar: " resp
        [ "$resp" = "subir" ] || { echo "Cancelado. No se subio nada."; exit 0; }
    else
        read -r -p "Revisa la lista. Si NO hay nada con caras/voces, escribe 's' para continuar: " resp
        case "$resp" in s|S|si|SI|Si) ;; *) echo "Cancelado. No se subio nada."; exit 0 ;; esac
    fi
fi

# --- 2. Identidad (solo en este repo) -----------------------------------------
git config --local user.name "$NOMBRE_GIT"
git config --local user.email "$CORREO_GIT"

# --- 3. Rama de resultados -----------------------------------------------------
actual="$(git branch --show-current)"
if [ "$actual" != "$RAMA" ]; then
    if git show-ref --verify --quiet "refs/heads/$RAMA"; then
        git checkout "$RAMA" || { echo "No pude cambiar a $RAMA"; exit 1; }
    else
        git checkout -b "$RAMA" || { echo "No pude crear la rama $RAMA"; exit 1; }
    fi
fi
echo "Rama de trabajo: $(git branch --show-current)"

# --- 4. Ficha de la ejecucion (sin nombres de usuario ni de equipo) -----------
{
    echo "Ficha de subida de resultados de la Jetson"
    echo "Fecha de subida : $(date '+%Y-%m-%d %H:%M')"
    echo "Plataforma      : $(tr -d '\0' < /proc/device-tree/model 2>/dev/null || echo desconocida)"
    echo "L4T             : $(head -1 /etc/nv_tegra_release 2>/dev/null | cut -c1-80)"
    echo "Kernel          : $(uname -r)"
    echo "Modo de energia : $(nvpmodel -q 2>/dev/null | head -1)"
    echo "Commit del codigo: $(git rev-parse --short HEAD 2>/dev/null)"
} > "$CARPETA/ficha_subida.txt" 2>/dev/null
INCLUIR+=("$CARPETA/ficha_subida.txt")

# --- 5. Commit -----------------------------------------------------------------
git add -f -- "${INCLUIR[@]}"   # -f: .gitignore tiene mp4/wav/etc.
if git diff --cached --quiet; then
    echo "Nada nuevo respecto a lo que ya estaba commiteado."
else
    git commit -q -m "Resultados medidos en la Jetson Orin Nano ($(date '+%Y-%m-%d %H:%M'))" \
        && echo "Commit creado: $(git log --oneline -1)"
fi

# --- 6. Push (pide usuario y token; no los guarda) -------------------------------
echo
echo "Ahora te pedira credenciales de GitHub:"
echo "   Username : BrendaMendozaJ"
echo "   Password : tu TOKEN (no tu contrasena). Al pegarlo no se ve nada; da Enter."
echo
GIT_TERMINAL_PROMPT=1 git -c credential.helper= push -u origin "$RAMA"
estado=$?

echo
if [ $estado -eq 0 ]; then
    echo "LISTO. Ver en: https://github.com/BrendaMendozaJ/MiniSOC-project/tree/$RAMA/$CARPETA"
    echo "Ahora REVOCA el token en GitHub (Settings > Developer settings > Tokens)."
else
    echo "El push fallo (codigo $estado). Los resultados siguen commiteados en la rama $RAMA."
    echo "Alternativa: copia la carpeta $CARPETA/ a un pendrive y subela desde tu laptop."
fi
exit $estado
