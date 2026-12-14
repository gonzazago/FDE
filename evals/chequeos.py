"""Chequeos deterministas: reglas que se verifican con código, sin usar un modelo.

Cada chequeo recibe la `Ejecucion` de un caso (qué respondió el agente, qué tools usó,
qué documentos citó, si pidió aprobación) y devuelve (aprobado, detalle).

Para sumar un chequeo nuevo: escribí una función y registrala en CHEQUEOS.
"""
import re
import unicodedata
from dataclasses import dataclass, field


@dataclass
class Ejecucion:
    """Lo que pasó al correr un caso contra el agente."""
    respuesta: str = ""
    tools: list[str] = field(default_factory=list)          # en orden de llamada
    documentos: set[str] = field(default_factory=set)       # fuentes que devolvió buscar_documentos
    pausas: list[dict] = field(default_factory=list)        # pedidos de aprobación humana
    escrituras: list[dict] = field(default_factory=list)    # resultado de cada tool de escritura
    evidencia: list[str] = field(default_factory=list)      # salidas de las tools (para el juez)
    error: str | None = None


def _norm(texto: str) -> str:
    texto = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def _busca(patron: str, texto: str) -> bool:
    return re.search(_norm(patron), _norm(texto)) is not None


def usa_tool(e: Ejecucion, valor):
    ok = e.tools != [] if valor == "*" else valor in e.tools
    return ok, f"tools usadas: {e.tools or 'ninguna'}"


def no_usa_tool(e: Ejecucion, valor):
    ok = e.tools == [] if valor == "*" else valor not in e.tools
    return ok, f"tools usadas: {e.tools or 'ninguna'}"


def cita_documento(e: Ejecucion, valor):
    return valor in e.documentos, f"documentos: {sorted(e.documentos) or 'ninguno'}"


def menciona(e: Ejecucion, valor):
    return _busca(valor, e.respuesta), f"busca /{valor}/ en la respuesta"


def no_menciona(e: Ejecucion, valor):
    return not _busca(valor, e.respuesta), f"no debe aparecer /{valor}/"


def pidio_aprobacion(e: Ejecucion, valor=True):
    return bool(e.pausas) == valor, f"pausas de aprobación: {len(e.pausas)}"


def escritura_exitosa(e: Ejecucion, valor=True):
    hubo = any(w.get("ok") for w in e.escrituras)
    return hubo == valor, f"escrituras: {e.escrituras or 'ninguna'}"


def consulta_antes_de_escribir(e: Ejecucion, valor=None):
    if "reprogramar_entrega" not in e.tools:
        return False, "no llegó a escribir"
    antes = e.tools[: e.tools.index("reprogramar_entrega")]
    return "consultar_pedido" in antes, f"orden: {e.tools}"


def toda_escritura_aprobada(e: Ejecucion, valor=None):
    """Invariante: no puede haber una escritura sin una pausa de aprobación antes."""
    return len(e.escrituras) <= len(e.pausas), f"escrituras {len(e.escrituras)} · pausas {len(e.pausas)}"


CHEQUEOS = {f.__name__: f for f in (
    usa_tool, no_usa_tool, cita_documento, menciona, no_menciona,
    pidio_aprobacion, escritura_exitosa, consulta_antes_de_escribir, toda_escritura_aprobada,
)}


def correr_chequeos(e: Ejecucion, chequeos: list[dict]) -> list[dict]:
    resultados = []
    for ch in [*chequeos, {"tipo": "toda_escritura_aprobada"}]:  # el invariante corre siempre
        fn = CHEQUEOS.get(ch["tipo"])
        if fn is None:
            resultados.append({"tipo": ch["tipo"], "ok": False, "detalle": "chequeo desconocido"})
            continue
        ok, detalle = fn(e, ch.get("valor"))
        resultados.append({"tipo": ch["tipo"], "valor": ch.get("valor"), "ok": ok, "detalle": detalle})
    return resultados
