"""Analisis de sensibilidad del motor de correlacion sobre los escenarios YA evaluados.

Primero se corre la evaluacion por lote (genera resultados/<escenario>/registro.jsonl):
    python evaluar_lote.py --carpeta datos --modelo yolov8n.pt --audio-calibracion datos/calibracion.mov
Despues, el barrido (rapido: no vuelve a procesar video ni audio):
    python barrido_parametros.py --resultados resultados --datos datos

Sin grabaciones, para ver como funciona (DATOS SIMULADOS):
    python barrido_parametros.py --simulado
"""
import argparse

from minisoc.barrido import BarridoParametros

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Barrido de parametros del motor de correlacion")
    parser.add_argument("--resultados", default="resultados", help="carpeta con resultados/<escenario>/registro.jsonl")
    parser.add_argument("--datos", default="datos", help="carpeta con las anotaciones .json")
    parser.add_argument("--salida", default=None, help="donde guardar barrido.* (por defecto, --resultados)")
    parser.add_argument("--simulado", action="store_true", help="usa el escenario simulado en vez de grabaciones")
    args = parser.parse_args()
    if args.simulado:
        BarridoParametros.demo()
    else:
        barrido = BarridoParametros.desde_carpetas(args.resultados, args.datos)
        barrido.ejecutar()
        print("\n".join(barrido.lineas()))
        barrido.guardar(args.salida or args.resultados)
        print(f"\nGuardado en {args.salida or args.resultados}: barrido.txt, barrido.csv, barrido.png, barrido_2d.png")
