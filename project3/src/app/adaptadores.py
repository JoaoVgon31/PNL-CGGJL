"""Isola a aplicação da dependência em project3.src.diagnostico (Frente D), com fallback.

Enquanto a Frente D não estiver mergeada (ou instalada), motor_disponivel() é False e
sugerir_seguro()/montar_consulta_segura() usam um resultado fixo — a aplicação continua
funcionando para quem desenvolve a interface sem bloquear em nenhuma outra frente
(regra 10 de project3/docs/tarefas.md).
"""
from __future__ import annotations

from dataclasses import asdict, is_dataclass
from functools import lru_cache
from typing import Callable

SUGESTAO_EXEMPLO: dict = {
    "rotulo": "Exemplo (motor de diagnóstico ainda não disponível — Frente D)",
    "mesh": "", "score": 1.0, "casos_fonte": (),
}


@lru_cache(maxsize=1)
def _importar() -> tuple[Callable, Callable] | None:
    """Tenta importar sugerir/montar_consulta uma única vez; None se a Frente D não estiver disponível."""
    try:
        from project3.src.diagnostico import montar_consulta, sugerir
    except ImportError:
        return None
    return sugerir, montar_consulta


def motor_disponivel() -> bool:
    return _importar() is not None


def _como_dict(sugestao) -> dict:
    return asdict(sugestao) if is_dataclass(sugestao) else dict(sugestao)


def sugerir_seguro(
    consulta: list[dict], k: int = 5, sistema: str = "rag_grafo",
    excluir_artigos: set[str] | None = None, *, sugerir: Callable | None = None,
) -> list[dict]:
    """sugerir= é só para teste: injeta uma função falsa sem precisar da Frente D."""
    fn = sugerir if sugerir is not None else (_importar() or (None, None))[0]
    if fn is None:
        return [dict(SUGESTAO_EXEMPLO)]
    return [_como_dict(s) for s in fn(consulta, k, sistema, excluir_artigos)]


def montar_consulta_segura(
    nodes: list[dict], edges: list[dict], *, montar_consulta: Callable | None = None,
) -> list[dict]:
    """montar_consulta= é só para teste."""
    fn = montar_consulta if montar_consulta is not None else (_importar() or (None, None))[1]
    if fn is None:
        return []
    return fn(nodes, edges)
