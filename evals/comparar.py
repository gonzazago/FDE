"""A/B: compara dos corridas guardadas sobre el mismo set.

    python evals/run_evals.py --guardar a
    python evals/run_evals.py --prompt evals/variantes/prompt_b.md --guardar b
    python evals/comparar.py a b

Muestra calidad (casos aprobados y nota del juez), costo (tokens) y latencia de cada variante,
y los casos que cambiaron de resultado. La decisión final la tomás vos con un criterio de negocio.
"""
import json
import sys
from pathlib import Path

RESULTADOS = Path(__file__).resolve().parent / "resultados"


def cargar(nombre: str) -> dict:
    ruta = Path(nombre) if nombre.endswith(".json") else RESULTADOS / f"{nombre}.json"
    return json.loads(ruta.read_text(encoding="utf-8"))


def resumen(r: dict) -> dict:
    filas = r["filas"]
    notas = [f["juez"]["promedio"] for f in filas if f.get("juez")]
    return {
        "aprobados": f"{sum(f['aprobado'] for f in filas)}/{len(filas)}",
        "nota juez": round(sum(notas) / len(notas), 2) if notas else "-",
        "tokens entrada": sum(f["tokens_entrada"] for f in filas),
        "tokens salida": sum(f["tokens_salida"] for f in filas),
        "latencia prom (s)": round(sum(f["latencia_s"] for f in filas) / max(len(filas), 1), 2),
    }


def main(a: str, b: str):
    ra, rb = cargar(a), cargar(b)
    sa, sb = resumen(ra), resumen(rb)
    print(f"{'':<20}{'A: ' + a:<26}{'B: ' + b:<26}")
    print(f"{'modelo':<20}{ra['modelo']:<26}{rb['modelo']:<26}")
    print(f"{'prompt':<20}{Path(ra['prompt']).name:<26}{Path(rb['prompt']).name:<26}")
    for k in sa:
        print(f"{k:<20}{str(sa[k]):<26}{str(sb[k]):<26}")
    fb = {f["id"]: f for f in rb["filas"]}
    cambios = [(f["id"], f["aprobado"], fb[f["id"]]["aprobado"]) for f in ra["filas"]
               if f["id"] in fb and f["aprobado"] != fb[f["id"]]["aprobado"]]
    print("\nCasos que cambiaron:" if cambios else "\nNingún caso cambió de resultado.")
    for i, va, vb in cambios:
        print(f"  {i:<32} A {'✅' if va else '❌'}  →  B {'✅' if vb else '❌'}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Uso: python evals/comparar.py <resultado_a> <resultado_b>")
    main(sys.argv[1], sys.argv[2])
