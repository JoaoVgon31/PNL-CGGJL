"""Testes unitários do módulo project3.src.app.exemplos."""
from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from project1.tools.graph_csv import EDGE_COLUMNS, NODE_COLUMNS
from project3.src.app.exemplos import carregar_exemplo, casos_de_teste
from project3.src.dados.divisoes import COLUNAS as DIVISOES_COLUNAS


def _escrever_divisoes(caminho: Path, linhas: list[dict]) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=DIVISOES_COLUNAS)
        escritor.writeheader()
        escritor.writerows(linhas)


def _escrever_grafo_minimo(pasta: Path, case_id: str) -> None:
    pasta.mkdir(parents=True, exist_ok=True)
    with (pasta / f"{case_id}-nodes.csv").open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=NODE_COLUMNS)
        escritor.writeheader()
        escritor.writerow({"case_id": case_id, "node_id": "P1", "type": "Patient", "label": "paciente",
                            "attributes": "{}"})
    with (pasta / f"{case_id}-edges.csv").open("w", encoding="utf-8", newline="") as arquivo:
        csv.DictWriter(arquivo, fieldnames=EDGE_COLUMNS).writeheader()


def _escrever_corpus(caminho: Path, linhas: list[dict]) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=["case_id", "case_text"])
        escritor.writeheader()
        escritor.writerows(linhas)


class CasosDeTesteTests(unittest.TestCase):
    def test_filtra_pela_particao_teste(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            grafos, grafos_p2 = raiz / "aluno", raiz / "p2"
            _escrever_grafo_minimo(grafos, "CASE1")
            grafos_p2.mkdir()
            divisoes = raiz / "divisoes.csv"
            _escrever_divisoes(divisoes, [
                {"fonte": "multicare", "case_id": "CASE1", "article_id": "A1", "particao": "teste"},
                {"fonte": "multicare", "case_id": "CASE2", "article_id": "A2", "particao": "treino"},
            ])

            self.assertEqual(casos_de_teste(divisoes, grafos=grafos, grafos_p2=grafos_p2), ["CASE1"])

    def test_exclui_caso_de_teste_sem_grafo_em_disco(self):
        """Regressão: a partição 'teste' tem ~10k casos e só ~56 têm grafo em disco."""
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            grafos, grafos_p2 = raiz / "aluno", raiz / "p2"
            _escrever_grafo_minimo(grafos, "COM-GRAFO")
            grafos_p2.mkdir()
            divisoes = raiz / "divisoes.csv"
            _escrever_divisoes(divisoes, [
                {"fonte": "multicare", "case_id": "COM-GRAFO", "article_id": "A1", "particao": "teste"},
                {"fonte": "multicare", "case_id": "SEM-GRAFO", "article_id": "A2", "particao": "teste"},
            ])

            resultado = casos_de_teste(divisoes, grafos=grafos, grafos_p2=grafos_p2)

            self.assertEqual(resultado, ["COM-GRAFO"])
            self.assertNotIn("SEM-GRAFO", resultado)

    def test_aceita_grafo_vindo_do_p2(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            grafos, grafos_p2 = raiz / "aluno", raiz / "p2"
            grafos.mkdir()
            _escrever_grafo_minimo(grafos_p2, "CASE1")
            divisoes = raiz / "divisoes.csv"
            _escrever_divisoes(divisoes, [
                {"fonte": "multicare", "case_id": "CASE1", "article_id": "A1", "particao": "teste"},
            ])

            self.assertEqual(casos_de_teste(divisoes, grafos=grafos, grafos_p2=grafos_p2), ["CASE1"])

    def test_pasta_de_grafos_ausente_nao_quebra(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            divisoes = raiz / "divisoes.csv"
            _escrever_divisoes(divisoes, [
                {"fonte": "multicare", "case_id": "CASE1", "article_id": "A1", "particao": "teste"},
            ])

            resultado = casos_de_teste(
                divisoes, grafos=raiz / "nao-existe-aluno", grafos_p2=raiz / "nao-existe-p2",
            )

            self.assertEqual(resultado, [])

    def test_arquivo_ausente_devolve_lista_vazia(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            grafos, grafos_p2 = raiz / "aluno", raiz / "p2"
            grafos.mkdir()
            grafos_p2.mkdir()

            self.assertEqual(
                casos_de_teste(raiz / "nao-existe.csv", grafos=grafos, grafos_p2=grafos_p2), [],
            )


class CarregarExemploTests(unittest.TestCase):
    def test_monta_payload_com_article_id_e_case_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            grafos, grafos_p2 = raiz / "grafo" / "aluno", raiz / "grafo" / "p2"
            grafos_p2.mkdir(parents=True)
            _escrever_grafo_minimo(grafos, "CASE1")
            divisoes = raiz / "divisoes.csv"
            _escrever_divisoes(divisoes, [
                {"fonte": "multicare", "case_id": "CASE1", "article_id": "A1", "particao": "teste"},
            ])
            corpus = raiz / "corpus.csv"
            _escrever_corpus(corpus, [{"case_id": "CASE1", "case_text": "texto do caso"}])

            exemplo = carregar_exemplo(
                "CASE1", divisoes=divisoes, corpus=corpus, grafos=grafos, grafos_p2=grafos_p2,
            )

            self.assertEqual(exemplo["article_id"], "A1")
            self.assertEqual(exemplo["case_text"], "texto do caso")
            self.assertEqual(exemplo["nodes"][0]["label"], "paciente")

    def test_none_quando_grafo_nao_existe(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            grafos, grafos_p2 = raiz / "aluno", raiz / "p2"
            grafos.mkdir()
            grafos_p2.mkdir()

            self.assertIsNone(carregar_exemplo("CASE1", grafos=grafos, grafos_p2=grafos_p2))

    def test_sem_divisoes_ou_corpus_devolve_article_id_none_e_texto_vazio(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            grafos, grafos_p2 = raiz / "aluno", raiz / "p2"
            _escrever_grafo_minimo(grafos, "CASE1")
            grafos_p2.mkdir()

            exemplo = carregar_exemplo(
                "CASE1", divisoes=raiz / "sem-divisoes.csv", corpus=raiz / "sem-corpus.csv",
                grafos=grafos, grafos_p2=grafos_p2,
            )

            self.assertIsNone(exemplo["article_id"])
            self.assertEqual(exemplo["case_text"], "")


if __name__ == "__main__":
    unittest.main()
