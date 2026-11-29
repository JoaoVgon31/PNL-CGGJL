"""Teste de fumaça do app.py via streamlit.testing.v1.AppTest (sem navegador)."""
from __future__ import annotations

import csv
import json
import logging
import tempfile
import unittest
from dataclasses import dataclass
from pathlib import Path
from unittest.mock import patch

import streamlit as st
from streamlit.testing.v1 import AppTest

from project1.tools.graph_csv import EDGE_COLUMNS, NODE_COLUMNS
from project3.src.app import adaptadores, evidencias, exemplos
from project3.src.dados.divisoes import COLUNAS as DIVISOES_COLUNAS

CAMINHO_APP = Path(__file__).resolve().parents[1] / "app.py"


def _limpar_cache_sem_log() -> None:
    """st.cache_data.clear() fora de um runtime loga um WARNING inofensivo — silencia só ele."""
    logger = logging.getLogger("streamlit.runtime.caching.cache_data_api")
    nivel = logger.level
    logger.setLevel(logging.ERROR)
    try:
        st.cache_data.clear()
    finally:
        logger.setLevel(nivel)


def _nenhum_texto_contem(at: AppTest, trecho: str) -> bool:
    """Varre os tipos de elemento de texto mais comuns à procura de `trecho`."""
    fontes = list(at.warning) + list(at.error) + list(at.info) + list(at.markdown) + list(at.caption)
    return not any(trecho in getattr(elemento, "value", "") for elemento in fontes)


@dataclass(frozen=True)
class _SugestaoFalsa:
    """Mesma forma do Sugestao da Frente D (ver project3/docs/tarefas.md)."""

    rotulo: str
    mesh: str
    score: float
    casos_fonte: tuple[str, ...]


def _escrever_fixtures(raiz: Path) -> tuple[Path, Path, Path, Path]:
    """divisoes.csv + corpus.csv + <CASE1>-{nodes,edges}.csv em pastas de tmp."""
    grafos, grafos_p2 = raiz / "aluno", raiz / "p2"
    grafos.mkdir(parents=True)
    grafos_p2.mkdir(parents=True)
    with (grafos / "CASE1-nodes.csv").open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=NODE_COLUMNS)
        escritor.writeheader()
        escritor.writerow({"case_id": "CASE1", "node_id": "P1", "type": "Patient",
                           "label": "paciente", "attributes": "{}"})
        escritor.writerow({"case_id": "CASE1", "node_id": "S1", "type": "Symptom",
                           "label": "febre", "attributes": "{}"})
    with (grafos / "CASE1-edges.csv").open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=EDGE_COLUMNS)
        escritor.writeheader()
        escritor.writerow({"case_id": "CASE1", "edge_id": "E1", "source_id": "P1", "target_id": "S1",
                           "relation": "has_symptom",
                           "attributes": '{"evidence_text": "paciente com febre alta"}'})
    divisoes = raiz / "divisoes.csv"
    with divisoes.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=DIVISOES_COLUNAS)
        escritor.writeheader()
        escritor.writerow({"fonte": "multicare", "case_id": "CASE1", "article_id": "PMC1",
                           "particao": "teste"})
        escritor.writerow({"fonte": "multicare", "case_id": "SEM-GRAFO", "article_id": "PMC2",
                           "particao": "teste"})
    corpus = raiz / "corpus.csv"
    with corpus.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=["case_id", "case_text"])
        escritor.writeheader()
        escritor.writerow({"case_id": "CASE1", "case_text": "Relato completo do caso CASE1."})
    return grafos, grafos_p2, divisoes, corpus


class AppSmokeTests(unittest.TestCase):
    def test_roda_sem_excecao_e_mostra_aviso_quando_motor_indisponivel(self):
        at = AppTest.from_file(str(CAMINHO_APP))
        with patch("project3.src.app.adaptadores._importar", return_value=None):
            at.run(timeout=15)

        self.assertEqual(len(at.exception), 0)
        self.assertTrue(any("sistema de busca" in w.value for w in at.warning))
        self.assertTrue(_nenhum_texto_contem(at, "Frente D"))

    def test_botao_sugerir_mostra_sugestao_de_exemplo_quando_motor_indisponivel(self):
        at = AppTest.from_file(str(CAMINHO_APP))
        with patch("project3.src.app.adaptadores._importar", return_value=None):
            at.run(timeout=15)
            at.text_area(key="texto_livre").set_value("febre").run(timeout=15)
            at.button(key="botao_adicionar").click().run(timeout=15)
            at.button(key="botao_sugerir").click().run(timeout=15)

        self.assertEqual(len(at.exception), 0)
        self.assertTrue(any("sistema de busca" in e.label for e in at.expander))
        self.assertTrue(_nenhum_texto_contem(at, "Frente D"))


class AppCabecalhosDaTabelaTests(unittest.TestCase):
    """A tabela de achados mostra rótulos em português no lugar dos nomes de coluna do esquema."""

    def test_colunas_do_editor_tem_rotulos_em_portugues(self):
        at = AppTest.from_file(str(CAMINHO_APP))
        with patch("project3.src.app.adaptadores._importar", return_value=None):
            at.run(timeout=15)

        self.assertEqual(len(at.exception), 0, at.exception)
        editores = at.get("data_editor")
        self.assertEqual(len(editores), 1)
        # O proto guarda o column_config como JSON: {"<coluna>": {"label": ..., ...}, ...}.
        colunas = json.loads(editores[0].proto.columns)
        self.assertEqual(colunas["type"]["label"], "Tipo", colunas)
        self.assertEqual(colunas["label"]["label"], "Achado", colunas)
        self.assertEqual(colunas["polarity"]["label"], "Status", colunas)
        self.assertTrue(colunas["mesh"]["hidden"], colunas)


class AppComFrenteDPresenteTests(unittest.TestCase):
    """Integração: exemplos.py -> adaptadores.py -> renderização do app.py com a Frente D presente."""

    def setUp(self):
        adaptadores._ULTIMO_ERRO = None
        _limpar_cache_sem_log()

    def tearDown(self):
        adaptadores._ULTIMO_ERRO = None
        _limpar_cache_sem_log()

    def test_pipeline_completo_com_frente_d_presente(self):
        consultas_recebidas: list[list[dict]] = []

        def montar_consulta_falso(nodes, edges):
            return [
                {"type": "Symptom", "label": "febre", "mesh": "D005334", "polarity": "present"},
                {"type": "Finding", "label": "tosse", "mesh": "D003371", "polarity": "absent"},
            ]

        def sugerir_falso(consulta, k, sistema, excluir_artigos):
            consultas_recebidas.append(consulta)
            return [_SugestaoFalsa("Gripe falsa", "D007251", 0.87, ("CASE1",))]

        with tempfile.TemporaryDirectory() as tmp:
            grafos, grafos_p2, divisoes, corpus = _escrever_fixtures(Path(tmp))

            # Lógica real de exemplos.py rodando sobre as fixtures (Fix 1: só casos com grafo).
            casos = exemplos.casos_de_teste(divisoes, grafos=grafos, grafos_p2=grafos_p2)
            self.assertEqual(casos, ["CASE1"])
            exemplo = exemplos.carregar_exemplo(
                "CASE1", divisoes=divisoes, corpus=corpus, grafos=grafos, grafos_p2=grafos_p2,
            )
            self.assertIsNotNone(exemplo)

            grafo_real, texto_real = evidencias.grafo_do_caso, evidencias.case_text_do_caso

            with patch.object(exemplos, "casos_de_teste", return_value=list(casos)), \
                    patch.object(exemplos, "carregar_exemplo", return_value=exemplo), \
                    patch.object(
                        evidencias, "grafo_do_caso",
                        lambda case_id: grafo_real(case_id, grafos=grafos, grafos_p2=grafos_p2),
                    ), \
                    patch.object(
                        evidencias, "case_text_do_caso",
                        lambda case_id: texto_real(case_id, corpus=corpus),
                    ), \
                    patch(
                        "project3.src.app.adaptadores._importar",
                        return_value=(sugerir_falso, montar_consulta_falso),
                    ):
                at = AppTest.from_file(str(CAMINHO_APP))
                at.run(timeout=15)
                self.assertEqual(len(at.exception), 0, at.exception)
                self.assertTrue(_nenhum_texto_contem(at, "Frente D"))
                self.assertFalse(at.button(key="botao_exemplo").proto.disabled)

                at.button(key="botao_exemplo").click().run(timeout=15)
                self.assertEqual(len(at.exception), 0, at.exception)
                self.assertEqual(len(at.error), 0, at.error)

                # (d) a tabela exibida mostra os valores traduzidos para português.
                tabela = at.session_state["achados"]
                self.assertIn("Sintoma", list(tabela["type"]))
                self.assertIn("Presente", list(tabela["polarity"]))
                self.assertIn("Achado clínico", list(tabela["type"]))
                self.assertIn("Ausente", list(tabela["polarity"]))

                at.button(key="botao_sugerir").click().run(timeout=15)
                self.assertEqual(len(at.exception), 0, at.exception)

                # (e) com a tabela preenchida, a comparação entre sistemas mostra os nomes amigáveis
                # (SISTEMA_PT) em vez dos codinomes crus de SISTEMAS_EXTRA.
                at.checkbox(key="checkbox_comparar").set_value(True).run(timeout=15)
                self.assertEqual(len(at.exception), 0, at.exception)
                subtitulos = [s.value for s in at.subheader]
                self.assertIn("Votação por casos parecidos (sem IA generativa)", subtitulos, subtitulos)
                for codinome in ("grafo", "llm", "rag_texto", "rag_grafo_p2"):
                    self.assertNotIn(codinome, subtitulos, subtitulos)

        # (b) a consulta chegou ao sugerir() real com o campo mesh preenchido (regressão da Fix 4)
        # e com type/polarity de volta em inglês (regressão desta mudança).
        self.assertTrue(consultas_recebidas, "sugerir() nunca foi chamado")
        consulta = consultas_recebidas[-1]
        self.assertTrue(any(item.get("mesh") for item in consulta), consulta)
        self.assertIn("febre", [item["label"] for item in consulta])
        self.assertIn("Symptom", [item["type"] for item in consulta], consulta)
        self.assertIn("present", [item["polarity"] for item in consulta], consulta)

        # (c) a sugestão falsa foi renderizada, junto da evidência legível e do grafo técnico opcional.
        self.assertTrue(any("Gripe falsa" in e.label for e in at.expander), [e.label for e in at.expander])
        self.assertTrue(any("Texto completo do caso" in e.label for e in at.expander))
        self.assertTrue(any("Ver estrutura técnica" in e.label for e in at.expander))
        self.assertTrue(any("Sintoma:" in m.value for m in at.markdown), [m.value for m in at.markdown])
        self.assertTrue(any("paciente com febre alta" in c.value for c in at.caption), [c.value for c in at.caption])
        self.assertFalse(any("motor de diagnóstico falhou" in aviso.value for aviso in at.warning))
        self.assertEqual(len(at.get("graphviz_chart")), 1)
        self.assertTrue(_nenhum_texto_contem(at, "Frente D"))


class AppMotorQueFalhaTests(unittest.TestCase):
    """Frente D presente mas quebrada em runtime: a página avisa em vez de estourar."""

    def setUp(self):
        adaptadores._ULTIMO_ERRO = None
        _limpar_cache_sem_log()

    def tearDown(self):
        adaptadores._ULTIMO_ERRO = None
        _limpar_cache_sem_log()

    def test_avisa_e_cai_no_exemplo_quando_o_motor_estoura(self):
        def sugerir_quebrado(consulta, k, sistema, excluir_artigos):
            raise RuntimeError("P3_LLM_API_KEY ausente")

        at = AppTest.from_file(str(CAMINHO_APP))
        with patch.object(exemplos, "casos_de_teste", return_value=[]), \
                patch(
                    "project3.src.app.adaptadores._importar",
                    return_value=(sugerir_quebrado, lambda nodes, edges: []),
                ):
            at.run(timeout=15)
            at.text_area(key="texto_livre").set_value("febre").run(timeout=15)
            at.button(key="botao_adicionar").click().run(timeout=15)
            at.button(key="botao_sugerir").click().run(timeout=15)

        self.assertEqual(len(at.exception), 0, at.exception)
        self.assertTrue(
            any("P3_LLM_API_KEY ausente" in aviso.value for aviso in at.warning),
            [aviso.value for aviso in at.warning],
        )
        self.assertTrue(any("sistema de busca" in e.label for e in at.expander))
        self.assertTrue(_nenhum_texto_contem(at, "Frente D"))


class AppSemMotorNaoLeDivisoesTests(unittest.TestCase):
    def setUp(self):
        _limpar_cache_sem_log()

    def tearDown(self):
        _limpar_cache_sem_log()

    def test_nao_le_divisoes_csv_quando_o_motor_esta_indisponivel(self):
        """Fix 5: o divisoes.csv (~99k linhas) não deve ser lido a cada rerun do Streamlit."""
        chamadas = []

        def casos_falso(*args, **kwargs):
            chamadas.append(args)
            return ["CASE1"]

        at = AppTest.from_file(str(CAMINHO_APP))
        with patch.object(exemplos, "casos_de_teste", side_effect=casos_falso), \
                patch("project3.src.app.adaptadores._importar", return_value=None):
            at.run(timeout=15)
            at.checkbox(key="checkbox_comparar").set_value(True).run(timeout=15)

        self.assertEqual(len(at.exception), 0, at.exception)
        self.assertEqual(chamadas, [])


class AppConsultaVaziaTests(unittest.TestCase):
    def test_nao_chama_o_motor_sem_nenhum_achado(self):
        chamadas = []

        def sugerir_falso(consulta, k, sistema, excluir_artigos):
            chamadas.append(consulta)
            return []

        at = AppTest.from_file(str(CAMINHO_APP))
        with patch(
            "project3.src.app.adaptadores._importar",
            return_value=(sugerir_falso, lambda nodes, edges: []),
        ):
            at.run(timeout=15)
            at.button(key="botao_sugerir").click().run(timeout=15)

        self.assertEqual(len(at.exception), 0, at.exception)
        self.assertEqual(chamadas, [])
        self.assertTrue(any("ao menos um achado" in i.value for i in at.info))


if __name__ == "__main__":
    unittest.main()
