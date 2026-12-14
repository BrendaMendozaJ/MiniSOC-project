#!/usr/bin/env bash
# Junta los TEXTOS de resultados_jetson/ en un solo zip y lo sirve para descargarlo
# desde el celular o la laptop (misma red). No incluye videos, audios ni fotos.
#   Uso:  bash jetson/empaquetar.sh      (Ctrl+C para cerrar el servidor)
cd "$(dirname "$0")/.." || exit 1
[ -d resultados_jetson ] || { echo "No existe resultados_jetson/"; exit 1; }
ENVIO="$HOME/envio_minisoc"
mkdir -p "$ENVIO"
python3 - "$ENVIO" <<'PY'
import sys, zipfile, pathlib
dest = pathlib.Path(sys.argv[1]) / "resultados_jetson_texto.zip"
ok = {".txt", ".csv", ".jsonl", ".json", ".log", ".md"}
n = 0
with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
    for p in sorted(pathlib.Path("resultados_jetson").rglob("*")):
        if p.is_file() and p.suffix.lower() in ok and p.stat().st_size <= 5 * 1024 * 1024:
            z.write(p); n += 1; print("  +", p)
print(f"\n{n} archivos en {dest} ({dest.stat().st_size // 1024} KB)")
PY
IP="$(hostname -I | awk '{print $1}')"
echo
echo "Abre en tu celular/laptop (misma red):  http://${IP}:8000/resultados_jetson_texto.zip"
echo "Solo se sirve ESA carpeta con el zip. Cuando lo bajes, Ctrl+C aqui."
cd "$ENVIO" && python3 -m http.server 8000
