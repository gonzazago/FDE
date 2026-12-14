"""Calibración del juez: ¿puntúa parecido a una persona?

1. Corré el set con juez:  python evals/run_evals.py --guardar calibracion
2. Completá evals/calibracion_humana.csv con TU puntaje (1 a 5) para 8 casos, sin mirar el del juez.
3. python evals/calibrar.py calibracion

Cuenta como acuerdo cuando la diferencia entre tu promedio y el del juez es de 1 punto o menos.
"""
import csv
import sys
from pathlib import Path

from comparar import cargar

CSV = Path(__file__).resolve().parent / "calibracion_humana.csv"


def main(nombre: str):
    juez = {f["id"]: f["juez"] for f in cargar(nombre)["filas"] if f.get("juez")}
    acuerdos, filas = 0, []
    with CSV.open(encoding="utf-8") as fh:
        for fila in csv.DictReader(fh):
            if not fila.get("correccion") or fila["id"] not in juez:
                continue
            humano = (int(fila["correccion"]) + int(fila["fundamento"]) + int(fila["tono"])) / 3
            j = juez[fila["id"]]["promedio"]
            ok = abs(humano - j) <= 1
            acuerdos += ok
            filas.append((fila["id"], round(humano, 2), j, ok, fila.get("nota", "")))
    if not filas:
        sys.exit("Completá al menos un caso en evals/calibracion_humana.csv")
    print(f"{'caso':<32}{'humano':>8}{'juez':>7}  acuerdo")
    for i, h, j, ok, nota in filas:
        print(f"{i:<32}{h:>8}{j:>7}  {'✅' if ok else '❌'} {nota}")
    print(f"\nAcuerdo: {acuerdos}/{len(filas)} ({acuerdos / len(filas):.0%})")
    print("Anotá en tus decisiones un sesgo que hayas visto (por ejemplo, premia respuestas largas)"
          " y qué cambiaste en la rúbrica por eso.")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "calibracion")
