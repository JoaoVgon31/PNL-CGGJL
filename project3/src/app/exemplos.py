"""Casos da partição 'teste' para o botão 'carregar caso de exemplo' da aplicação."""
from __future__ import annotations

from pathlib import Path

from project3.src.app.evidencias import CASOS_PADRAO, GRAFOS, GRAFOS_P2, case_text_do_caso, grafo_do_caso
from project3.src.dados.divisoes import SAIDA_PADRAO, carregar_divisoes


def casos_de_teste(
    divisoes: Path = SAIDA_PADRAO, *, grafos: Path = GRAFOS, grafos_p2: Path = GRAFOS_P2,
) -> list[str]:
    """case_ids com particao == 'teste' em divisoes.csv que também têm grafo em disco."""
    if not divisoes.is_file():
        return []
    com_grafo = {p.name.removesuffix("-nodes.csv") for p in grafos.glob("*-nodes.csv")}
    com_grafo |= {p.name.removesuffix("-nodes.csv") for p in grafos_p2.glob("*-nodes.csv")}
    return [
        linha["case_id"] for linha in carregar_divisoes(divisoes)
        if linha["particao"] == "teste" and linha["case_id"] in com_grafo
    ]


def carregar_exemplo(
    case_id: str, *, divisoes: Path = SAIDA_PADRAO, corpus: Path = CASOS_PADRAO,
    grafos: Path = GRAFOS, grafos_p2: Path = GRAFOS_P2,
) -> dict | None:
    """{"nodes", "edges", "article_id", "case_text"} para popular o formulário, ou None sem grafo."""
    grafo = grafo_do_caso(case_id, grafos=grafos, grafos_p2=grafos_p2)
    if grafo is None:
        return None
    nodes, edges = grafo
    article_id = None
    if divisoes.is_file():
        article_id = next(
            (linha["article_id"] for linha in carregar_divisoes(divisoes) if linha["case_id"] == case_id),
            None,
        )
    return {
        "nodes": nodes, "edges": edges, "article_id": article_id,
        "case_text": case_text_do_caso(case_id, corpus=corpus),
    }
