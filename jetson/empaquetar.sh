#!/usr/bin/env bash
# Junta los RESULTADOS de resultados_jetson/ en un solo zip y lo sirve para bajarlo desde tu Mac/celular
# (misma red). Incluye textos, csv, logs, html y los graficos de medicion/evaluacion.
# NO incluye videos, audios ni fotos/capturas (tienen caras y voces).
#   Uso:  bash jetson/empaquetar.sh      (Ctrl+C para cerrar el servidor cuando termine la descarga)
cd "$(dirname "$0")/.." || exit 1
[ -d resultados_jetson ] || { echo "No existe resultados_jetson/"; exit 1; }
ENVIO="${ENVIO:-$HOME/envio_minisoc}"
mkdir -p "$ENVIO"
python3 - "$ENVIO" <<'PY'
import sys, zipfile, pathlib, time
dest = pathlib.Path(sys.argv[1]) / "resultados_jetson.zip"
texto = {".txt", ".csv", ".jsonl", ".json", ".log", ".md", ".html"}
prohibidas = ("captura", "frame", "foto", "snapshot", "pantalla", "rostro", "cara")
n = 0
with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
    for p in sorted(pathlib.Path("resultados_jetson").rglob("*")):
        if not p.is_file() or p.stat().st_size > 5 * 1024 * 1024:
            continue
        s, ext = str(p).lower(), p.suffix.lower()
        ok = ext in texto
        if ext == ".png":      # solo graficos de medicion / evaluacion / resultados del modo en vivo
            ok = any(k in s for k in ("/medicion", "/evaluacion", "/resultados/")) and \
                 not any(w in p.name.lower() for w in prohibidas)
        if ok:
            z.write(p); n += 1; print("  +", p)
print(f"\n{n} archivos en {dest} ({dest.stat().st_size // 1024} KB)")
PY
[ "${NO_SERVIR:-0}" = "1" ] && exit 0
IP="$(hostname -I | awk '{print $1}')"
echo
echo "=========================================================================="
echo " En tu Mac, abre en el navegador (misma red):"
echo "     http://${IP}:8000/resultados_jetson.zip"
echo " Se descarga solo a Descargas. Cuando termine, vuelve aqui y presiona Ctrl+C."
echo " (Si no abre: copia ~/envio_minisoc/resultados_jetson.zip a la pendrive.)"
echo "=========================================================================="
cd "$ENVIO" && python3 -m http.server 8000
