"""Subgrafo e trechos de evidência de um caso de origem, para a aplicação de diagnóstico."""
from __future__ import annotations

from pathlib import Path

from project1.tools.graph_csv import read_edges_csv, read_nodes_csv
from project2.src.comum import CASOS_PADRAO, REPO, iter_registros

GRAFOS = REPO / "project3/data/processed/grafo/aluno"
GRAFOS_P2 = REPO / "project2/data/grafo"


def grafo_do_caso(
    case_id: str, *, grafos: Path = GRAFOS, grafos_p2: Path = GRAFOS_P2,
) -> tuple[list[dict], list[dict]] | None:
    """Lê <case_id>-{nodes,edges}.csv de `grafos` (aluno), senão de `grafos_p2`. None se não achar."""
    for pasta in (grafos, grafos_p2):
        nodes_path = pasta / f"{case_id}-nodes.csv"
        edges_path = pasta / f"{case_id}-edges.csv"
        if nodes_path.is_file() and edges_path.is_file():
            return read_nodes_csv(nodes_path), read_edges_csv(edges_path)
    return None


def montar_dot(nodes: list[dict], edges: list[dict]) -> str:
    """String Graphviz DOT para st.graphviz_chart: um nó por node_id, uma aresta por edge_id."""
    linhas = ["digraph {"]
    for no in nodes:
        rotulo = f'{no["type"]}: {no["label"]}'.replace('"', "'")
        linhas.append(f'  "{no["node_id"]}" [label="{rotulo}"];')
    for aresta in edges:
        rotulo = aresta["relation"].replace('"', "'")
        linhas.append(f'  "{aresta["source_id"]}" -> "{aresta["target_id"]}" [label="{rotulo}"];')
    linhas.append("}")
    return "\n".join(linhas)


def trechos_de_evidencia(edges: list[dict]) -> list[str]:
    """evidence_text de cada aresta que tiver esse atributo não vazio, na ordem do CSV."""
    return [texto for aresta in edges if (texto := aresta["attributes"].get("evidence_text"))]


def evidencias_legiveis(nodes: list[dict], edges: list[dict]) -> list[dict]:
    """Para cada aresta com evidence_text, {tipo, rotulo, trecho} do nó-alvo relacionado."""
    por_id = {no["node_id"]: no for no in nodes}
    resultado = []
    for aresta in edges:
        trecho = aresta["attributes"].get("evidence_text")
        if not trecho:
            continue
        alvo = por_id.get(aresta["target_id"])
        if alvo is None:
            continue
        resultado.append({"tipo": alvo["type"], "rotulo": alvo["label"], "trecho": trecho})
    return resultado


def case_text_do_caso(case_id: str, *, corpus: Path = CASOS_PADRAO) -> str:
    """Texto completo do caso lido de `corpus` (case_id, case_text). "" se ausente."""
    if not corpus.is_file():
        return ""
    return next((linha["case_text"] for linha in iter_registros(corpus) if linha["case_id"] == case_id), "")
