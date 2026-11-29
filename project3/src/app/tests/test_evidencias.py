"""Testes unitários do módulo project3.src.app.evidencias."""
from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from project1.tools.graph_csv import EDGE_COLUMNS, NODE_COLUMNS
from project3.src.app.evidencias import (
    case_text_do_caso, evidencias_legiveis, grafo_do_caso, montar_dot, trechos_de_evidencia,
)


def _escrever_csv(caminho: Path, colunas: tuple, linhas: list[dict]) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=colunas)
        escritor.writeheader()
        escritor.writerows(linhas)


def _escrever_grafo(pasta: Path, case_id: str, nodes: list[dict], edges: list[dict]) -> None:
    _escrever_csv(
        pasta / f"{case_id}-nodes.csv", NODE_COLUMNS,
        [{"case_id": case_id, "node_id": n["node_id"], "type": n["type"], "label": n["label"],
          "attributes": json.dumps(n.get("attributes", {}))} for n in nodes],
    )
    _escrever_csv(
        pasta / f"{case_id}-edges.csv", EDGE_COLUMNS,
        [{"case_id": case_id, "edge_id": e["edge_id"], "source_id": e["source_id"],
          "target_id": e["target_id"], "relation": e["relation"],
          "attributes": json.dumps(e.get("attributes", {}))} for e in edges],
    )


class GrafoDoCasoTests(unittest.TestCase):
    def test_prefere_aluno_quando_ambos_existem(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            aluno, p2 = raiz / "aluno", raiz / "p2"
            _escrever_grafo(aluno, "CASE1", [{"node_id": "P1", "type": "Patient", "label": "aluno"}], [])
            _escrever_grafo(p2, "CASE1", [{"node_id": "P1", "type": "Patient", "label": "p2"}], [])

            nodes, edges = grafo_do_caso("CASE1", grafos=aluno, grafos_p2=p2)

            self.assertEqual(nodes[0]["label"], "aluno")

    def test_cai_para_p2_quando_aluno_nao_tem_o_caso(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            aluno, p2 = raiz / "aluno", raiz / "p2"
            aluno.mkdir()
            _escrever_grafo(p2, "CASE1", [{"node_id": "P1", "type": "Patient", "label": "p2"}], [])

            nodes, edges = grafo_do_caso("CASE1", grafos=aluno, grafos_p2=p2)

            self.assertEqual(nodes[0]["label"], "p2")

    def test_none_quando_nenhum_tem_o_caso(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            aluno, p2 = raiz / "aluno", raiz / "p2"
            aluno.mkdir()
            p2.mkdir()

            self.assertIsNone(grafo_do_caso("CASE1", grafos=aluno, grafos_p2=p2))


class MontarDotTests(unittest.TestCase):
    def test_inclui_nos_e_arestas_com_rotulos(self):
        nodes = [{"node_id": "P1", "type": "Patient", "label": "paciente", "attributes": {}}]
        edges = [{"edge_id": "E1", "source_id": "P1", "target_id": "N1", "relation": "HAS_SYMPTOM",
                  "attributes": {}}]

        dot = montar_dot(nodes, edges)

        self.assertIn('"P1" [label="Patient: paciente"]', dot)
        self.assertIn('"P1" -> "N1" [label="HAS_SYMPTOM"]', dot)

    def test_escapa_aspas_duplas_no_rotulo(self):
        nodes = [{"node_id": "P1", "type": "Symptom", "label": 'febre "alta"', "attributes": {}}]

        dot = montar_dot(nodes, [])

        self.assertIn("febre 'alta'", dot)


class TrechosDeEvidenciaTests(unittest.TestCase):
    def test_ignora_arestas_sem_evidence_text(self):
        edges = [
            {"edge_id": "E1", "source_id": "P1", "target_id": "N1", "relation": "HAS_SYMPTOM",
             "attributes": {"evidence_text": "paciente com febre alta"}},
            {"edge_id": "E2", "source_id": "P1", "target_id": "N2", "relation": "HAS_SYMPTOM",
             "attributes": {}},
        ]

        self.assertEqual(trechos_de_evidencia(edges), ["paciente com febre alta"])


class CaseTextDoCasoTests(unittest.TestCase):
    def test_le_o_texto_do_caso(self):
        with tempfile.TemporaryDirectory() as tmp:
            corpus = Path(tmp) / "corpus.csv"
            _escrever_csv(corpus, ("case_id", "case_text"), [{"case_id": "CASE1", "case_text": "texto"}])

            self.assertEqual(case_text_do_caso("CASE1", corpus=corpus), "texto")

    def test_arquivo_ausente_devolve_string_vazia(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(case_text_do_caso("CASE1", corpus=Path(tmp) / "nao-existe.csv"), "")

    def test_case_id_ausente_devolve_string_vazia(self):
        with tempfile.TemporaryDirectory() as tmp:
            corpus = Path(tmp) / "corpus.csv"
            _escrever_csv(corpus, ("case_id", "case_text"), [{"case_id": "OUTRO", "case_text": "texto"}])

            self.assertEqual(case_text_do_caso("CASE1", corpus=corpus), "")


class EvidenciasLegiveisTests(unittest.TestCase):
    def test_junta_tipo_rotulo_e_trecho_do_no_alvo(self):
        nodes = [
            {"node_id": "P1", "type": "Patient", "label": "paciente", "attributes": {}},
            {"node_id": "S1", "type": "Symptom", "label": "febre", "attributes": {}},
        ]
        edges = [
            {"edge_id": "E1", "source_id": "P1", "target_id": "S1", "relation": "HAS_SYMPTOM",
             "attributes": {"evidence_text": "paciente com febre alta"}},
        ]

        self.assertEqual(
            evidencias_legiveis(nodes, edges),
            [{"tipo": "Symptom", "rotulo": "febre", "trecho": "paciente com febre alta"}],
        )

    def test_ignora_aresta_sem_evidence_text(self):
        nodes = [{"node_id": "S1", "type": "Symptom", "label": "febre", "attributes": {}}]
        edges = [{"edge_id": "E1", "source_id": "P1", "target_id": "S1", "relation": "HAS_SYMPTOM",
                  "attributes": {}}]

        self.assertEqual(evidencias_legiveis(nodes, edges), [])

    def test_ignora_aresta_com_alvo_inexistente(self):
        edges = [{"edge_id": "E1", "source_id": "P1", "target_id": "FANTASMA", "relation": "HAS_SYMPTOM",
                  "attributes": {"evidence_text": "trecho"}}]

        self.assertEqual(evidencias_legiveis([], edges), [])

    def test_varios_achados_preservam_a_ordem_das_arestas(self):
        nodes = [
            {"node_id": "S1", "type": "Symptom", "label": "febre", "attributes": {}},
            {"node_id": "F1", "type": "Finding", "label": "sopro cardíaco", "attributes": {}},
        ]
        edges = [
            {"edge_id": "E1", "source_id": "P1", "target_id": "S1", "relation": "HAS_SYMPTOM",
             "attributes": {"evidence_text": "febre alta há 3 dias"}},
            {"edge_id": "E2", "source_id": "P1", "target_id": "F1", "relation": "HAS_FINDING",
             "attributes": {"evidence_text": "sopro sistólico ao exame"}},
        ]

        self.assertEqual(
            evidencias_legiveis(nodes, edges),
            [
                {"tipo": "Symptom", "rotulo": "febre", "trecho": "febre alta há 3 dias"},
                {"tipo": "Finding", "rotulo": "sopro cardíaco", "trecho": "sopro sistólico ao exame"},
            ],
        )


if __name__ == "__main__":
    unittest.main()
