"""Juez LLM: puntúa con una rúbrica lo que los chequeos deterministas no pueden medir.

La rúbrica vive en prompts/juez_v1.md (versionada con git). Para probar una rúbrica nueva,
copiala como juez_v2.md y corré:  python evals/run_evals.py --juez evals/prompts/juez_v2.md
"""
from functools import lru_cache
from pathlib import Path

from langchain.chat_models import init_chat_model
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

RUBRICA_POR_DEFECTO = Path(__file__).parent / "prompts" / "juez_v1.md"


class Puntaje(BaseModel):
    """Salida estructurada del juez: primero razona, después puntúa."""
    razonamiento: str = Field(description="2 a 4 oraciones justificando los puntajes")
    correccion: int = Field(ge=1, le=5)
    fundamento: int = Field(ge=1, le=5)
    tono: int = Field(ge=1, le=5)

    @property
    def promedio(self) -> float:
        return round((self.correccion + self.fundamento + self.tono) / 3, 2)


@lru_cache(maxsize=4)
def _modelo(nombre: str):
    # Sin temperature: los modelos nuevos de Claude no aceptan valores distintos al default.
    # method="json_schema": salida estructurada nativa (no fuerza una tool call).
    return init_chat_model(nombre).with_structured_output(Puntaje, method="json_schema")


def juzgar(caso: dict, respuesta: str, evidencia: list[str], modelo: str, rubrica: Path = RUBRICA_POR_DEFECTO) -> Puntaje:
    pedido = (
        f"## Pregunta del usuario\n{caso['entrada']['mensaje']}\n\n"
        f"## Respuesta esperada\n{caso['esperado']}\n\n"
        f"## Evidencia (salidas de las tools que usó el agente)\n" + ("\n".join(evidencia) or "(no usó tools)") +
        f"\n\n## Respuesta del agente\n{respuesta}"
    )
    return _modelo(modelo).invoke([SystemMessage(Path(rubrica).read_text(encoding="utf-8")), HumanMessage(pedido)])
