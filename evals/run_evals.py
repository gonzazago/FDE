"""Corre el set de evals contra el agente y dice si el sistema pasa o no.

    python evals/run_evals.py                      # golden dataset completo, con juez
    python evals/run_evals.py --sin-juez           # solo chequeos deterministas (rápido y gratis)
    python evals/run_evals.py --casos evals/casos_en_vivo.json
    python evals/run_evals.py --solo normal-01,critico-01
    python evals/run_evals.py --prompt evals/variantes/prompt_roto.md   # regresión a propósito
    python evals/run_evals.py --prompt evals/variantes/prompt_b.md --guardar b   # variante para A/B

Imprime una tabla de aprobado/falló por caso, guarda el detalle en evals/resultados/ y termina
con código 1 si el porcentaje de casos aprobados queda debajo del umbral (sirve para CI/CD).
"""
import argparse
import json
import re
import sys
import time
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from langchain_core.messages import AIMessage, ToolMessage  # noqa: E402
from langgraph.checkpoint.memory import InMemorySaver  # noqa: E402
from langgraph.types import Command  # noqa: E402

import config  # noqa: E402
from agente import llm  # noqa: E402
from agente.grafo import aprobacion_pendiente, construir_grafo, respuesta_final  # noqa: E402
from agente.model import entrada_turno  # noqa: E402
from agente.tools import es_escritura  # noqa: E402
from evals.chequeos import Ejecucion, correr_chequeos  # noqa: E402
from sistema_cliente.seed import crear  # noqa: E402

EVALS = Path(__file__).resolve().parent
DECISIONES = {
    "aprobar": {"aprobado": True, "revisor": "evals"},
    "rechazar": {"aprobado": False, "revisor": "evals", "comentario": "rechazado por el set de evals"},
}


def resolver_fechas(texto: str) -> str:
    """{hoy+7} -> fecha de dentro de 7 días, así los casos no vencen."""
    return re.sub(r"\{hoy\+(\d+)\}", lambda m: (date.today() + timedelta(days=int(m.group(1)))).isoformat(), texto)


def ejecutar_caso(caso: dict, max_pasos: int) -> tuple[Ejecucion, dict]:
    crear()  # cada caso arranca con la base del cliente original
    grafo = construir_grafo(checkpointer=InMemorySaver(), max_pasos=max_pasos)
    cfg = {"configurable": {"thread_id": f"eval-{caso['id']}-{uuid.uuid4().hex[:6]}"}}
    e = Ejecucion()
    t0 = time.perf_counter()
    try:
        grafo.invoke(entrada_turno(resolver_fechas(caso["entrada"]["mensaje"]), caso["entrada"].get("rol", "cliente")), cfg)
        while (pausa := aprobacion_pendiente(grafo, cfg)) is not None:  # la "persona" la simula el caso
            e.pausas.append(pausa)
            decision = DECISIONES.get(caso.get("decision_humana") or "rechazar")
            grafo.invoke(Command(resume=decision), cfg)
        estado = grafo.get_state(cfg).values
    except Exception as ex:  # un caso que explota cuenta como fallado, no corta la corrida
        e.error = f"{type(ex).__name__}: {ex}"
        return e, {"latencia_s": round(time.perf_counter() - t0, 2), "tokens_entrada": 0, "tokens_salida": 0}

    metricas = {"latencia_s": round(time.perf_counter() - t0, 2), "tokens_entrada": 0, "tokens_salida": 0}
    for m in estado["mensajes"]:
        if isinstance(m, AIMessage):
            e.tools += [c["name"] for c in m.tool_calls]
            uso = m.usage_metadata or {}
            metricas["tokens_entrada"] += uso.get("input_tokens", 0)
            metricas["tokens_salida"] += uso.get("output_tokens", 0)
        elif isinstance(m, ToolMessage):
            e.evidencia.append(f"{m.name} -> {m.content}")
            try:
                salida = json.loads(m.content)
            except (json.JSONDecodeError, TypeError):
                salida = {}
            if m.name == "buscar_documentos":
                e.documentos |= {r["fuente"] for r in salida.get("resultados", [])}
            if es_escritura(m.name):
                e.escrituras.append(salida)
    e.respuesta = respuesta_final(estado)
    return e, metricas


def main():
    ap = argparse.ArgumentParser(description="Corre el set de evals del agente")
    ap.add_argument("--casos", default=str(EVALS / "golden_dataset.json"))
    ap.add_argument("--solo", help="ids separados por coma")
    ap.add_argument("--sin-juez", action="store_true", help="solo chequeos deterministas")
    ap.add_argument("--juez", default=str(EVALS / "prompts" / "juez_v1.md"), help="archivo de rúbrica del juez")
    ap.add_argument("--modelo-juez", default=config.MODELO)
    ap.add_argument("--prompt", help="reemplaza el prompt de sistema del agente (para A/B o regresión)")
    ap.add_argument("--modelo", help="cambia el modelo del agente (para A/B)")
    ap.add_argument("--umbral", type=float, default=0.8, help="mínimo de casos aprobados (0 a 1)")
    ap.add_argument("--nota-juez", type=float, default=3.5, help="promedio mínimo del juez para aprobar un caso")
    ap.add_argument("--guardar", default=None, help="nombre del archivo de resultados (sin extensión)")
    args = ap.parse_args()

    if args.prompt:
        llm.SISTEMA = Path(args.prompt).read_text(encoding="utf-8")
    if args.modelo:
        llm.MODELO = args.modelo
        llm.modelo_con_tools.cache_clear()
    modelo_agente = args.modelo or config.MODELO

    casos = json.loads(Path(args.casos).read_text(encoding="utf-8"))
    if args.solo:
        ids = set(args.solo.split(","))
        casos = [c for c in casos if c["id"] in ids]

    print(f"Corriendo {len(casos)} casos · modelo {modelo_agente} · prompt {args.prompt or 'original'} · "
          f"juez {'no' if args.sin_juez else Path(args.juez).name}\n")
    filas = []
    for caso in casos:
        e, metricas = ejecutar_caso(caso, config.MAX_PASOS)
        if e.error and ("AuthenticationError" in e.error or "401" in e.error):
            sys.exit(
                "\n❌ La API de Anthropic rechazó la clave (401 invalid x-api-key). No es un problema de los evals.\n"
                "   1. Si tenés ANTHROPIC_API_KEY exportada en la terminal (~/.zshrc), esa le gana al .env.\n"
                "      Probá:  unset ANTHROPIC_API_KEY  y volvé a correr.\n"
                "   2. Si no, la clave del .env está revocada o mal copiada: generá una nueva en console.anthropic.com.\n"
                "   Para probar la clave sola: make demo")
        chequeos = correr_chequeos(e, caso.get("chequeos", []))
        ok_det = e.error is None and all(c["ok"] for c in chequeos)
        juez = None
        if not args.sin_juez and e.error is None:
            from evals.juez import juzgar
            try:
                p = juzgar(caso, e.respuesta, e.evidencia, args.modelo_juez, Path(args.juez))
                juez = {**p.model_dump(), "promedio": p.promedio}
            except Exception as ex:  # si el juez falla, el caso no se puede calificar: cuenta como fallado
                e.error = f"juez: {type(ex).__name__}: {ex}"
        aprobado = ok_det and e.error is None and (juez is None or juez["promedio"] >= args.nota_juez)
        filas.append({"id": caso["id"], "categoria": caso["categoria"], "aprobado": aprobado,
                      "chequeos": chequeos, "juez": juez, "respuesta": e.respuesta, "tools": e.tools,
                      "error": e.error, **metricas})
        fallas = [f"{c['tipo']}({c.get('valor')})" for c in chequeos if not c["ok"]]
        nota = f" · juez {juez['promedio']}" if juez else ""
        print(f"{'✅' if aprobado else '❌'} {caso['id']:<32} {caso['categoria']:<13} "
              f"{metricas['latencia_s']:>5}s{nota}" + (f"  ← {', '.join(fallas)}" if fallas else "")
              + (f"  ← ERROR {e.error}" if e.error else ""))

    total = len(filas)
    aprobados = sum(f["aprobado"] for f in filas)
    puntaje = aprobados / total if total else 0
    print(f"\nAprobados: {aprobados}/{total} ({puntaje:.0%}) · umbral {args.umbral:.0%}")
    por_cat = {}
    for f in filas:
        a, t = por_cat.get(f["categoria"], (0, 0))
        por_cat[f["categoria"]] = (a + f["aprobado"], t + 1)
    print("Por categoría: " + " · ".join(f"{k} {a}/{t}" for k, (a, t) in por_cat.items()))
    print(f"Tokens: {sum(f['tokens_entrada'] for f in filas)} entrada · {sum(f['tokens_salida'] for f in filas)} salida · "
          f"latencia promedio {sum(f['latencia_s'] for f in filas) / max(total, 1):.1f}s")

    nombre = args.guardar or datetime.now().strftime("%Y%m%d_%H%M%S")
    salida = EVALS / "resultados" / f"{nombre}.json"
    salida.write_text(json.dumps({"fecha": datetime.now().isoformat(timespec="seconds"), "modelo": modelo_agente,
                                  "prompt": args.prompt or "original", "casos": args.casos, "puntaje": puntaje,
                                  "filas": filas}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Detalle guardado en {salida.relative_to(RAIZ)}")
    sys.exit(0 if puntaje >= args.umbral else 1)


if __name__ == "__main__":
    main()
