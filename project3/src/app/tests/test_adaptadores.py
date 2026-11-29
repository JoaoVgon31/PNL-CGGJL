"""Testes unitários do módulo project3.src.app.adaptadores."""
from __future__ import annotations

import unittest
from dataclasses import dataclass
from unittest.mock import patch

from project3.src.app import adaptadores
from project3.src.app.adaptadores import (
    montar_consulta_segura,
    motor_disponivel,
    sugerir_seguro,
    ultimo_erro,
)


@dataclass(frozen=True)
class _SugestaoFalsa:
    rotulo: str
    mesh: str
    score: float
    casos_fonte: tuple[str, ...]


class SugerirSeguroTests(unittest.TestCase):
    def setUp(self):
        adaptadores._ULTIMO_ERRO = None

    def tearDown(self):
        adaptadores._ULTIMO_ERRO = None

    def test_usa_funcao_injetada_e_converte_dataclass_em_dict(self):
        def sugerir_falso(consulta, k, sistema, excluir_artigos):
            return [_SugestaoFalsa("gripe", "D1", 0.9, ("CASE1",))]

        resultado = sugerir_seguro([], sugerir=sugerir_falso)

        self.assertEqual(resultado, [{"rotulo": "gripe", "mesh": "D1", "score": 0.9, "casos_fonte": ("CASE1",)}])

    def test_passa_parametros_adiante(self):
        chamadas = []

        def sugerir_falso(consulta, k, sistema, excluir_artigos):
            chamadas.append((consulta, k, sistema, excluir_artigos))
            return []

        sugerir_seguro([{"type": "Symptom", "label": "febre"}], k=3, sistema="grafo",
                        excluir_artigos={"PMC1"}, sugerir=sugerir_falso)

        self.assertEqual(chamadas, [([{"type": "Symptom", "label": "febre"}], 3, "grafo", {"PMC1"})])

    def test_sem_funcao_disponivel_devolve_exemplo_fixo(self):
        with patch("project3.src.app.adaptadores._importar", return_value=None):
            resultado = sugerir_seguro([])

        self.assertEqual(len(resultado), 1)
        self.assertEqual(resultado[0]["casos_fonte"], ())
        self.assertIn("sistema de busca", resultado[0]["rotulo"])

    def test_funcao_injetada_tem_prioridade_sobre_o_import_real(self):
        def sugerir_falso(consulta, k, sistema, excluir_artigos):
            return [_SugestaoFalsa("injetada", "", 1.0, ())]

        with patch("project3.src.app.adaptadores._importar", return_value=(lambda *a: [], lambda *a: [])):
            resultado = sugerir_seguro([], sugerir=sugerir_falso)

        self.assertEqual(resultado[0]["rotulo"], "injetada")


class MotorDisponivelTests(unittest.TestCase):
    def test_false_quando_import_falha(self):
        with patch("project3.src.app.adaptadores._importar", return_value=None):
            self.assertFalse(motor_disponivel())

    def test_false_quando_o_import_estoura_erro_que_nao_e_importerror(self):
        """A Frente D pode fazer setup de env/índice no escopo do módulo e estourar outro erro."""
        with patch("project3.src.app.adaptadores._importar", side_effect=RuntimeError("sem P3_LLM_API_KEY")):
            self.assertFalse(motor_disponivel())

    def test_true_quando_import_funciona(self):
        with patch("project3.src.app.adaptadores._importar", return_value=(lambda *a: [], lambda *a: [])):
            self.assertTrue(motor_disponivel())


class FalhaDoMotorRealTests(unittest.TestCase):
    """Depois do merge da Frente D o import pode funcionar e a chamada falhar em runtime."""

    def setUp(self):
        adaptadores._ULTIMO_ERRO = None

    def tearDown(self):
        adaptadores._ULTIMO_ERRO = None

    def test_sugerir_que_estoura_cai_no_exemplo_fixo_e_registra_o_erro(self):
        def sugerir_falso(consulta, k, sistema, excluir_artigos):
            raise RuntimeError("P3_LLM_API_KEY ausente")

        resultado = sugerir_seguro([{"type": "Symptom", "label": "febre"}], sugerir=sugerir_falso)

        self.assertEqual(len(resultado), 1)
        self.assertIn("sistema de busca", resultado[0]["rotulo"])
        self.assertEqual(ultimo_erro(), "P3_LLM_API_KEY ausente")

    def test_sugerir_bem_sucedido_limpa_o_ultimo_erro(self):
        def sugerir_quebrado(consulta, k, sistema, excluir_artigos):
            raise RuntimeError("falha de rede")

        def sugerir_ok(consulta, k, sistema, excluir_artigos):
            return [_SugestaoFalsa("gripe", "D1", 0.9, ("CASE1",))]

        sugerir_seguro([], sugerir=sugerir_quebrado)
        self.assertIsNotNone(ultimo_erro())

        sugerir_seguro([], sugerir=sugerir_ok)

        self.assertIsNone(ultimo_erro())

    def test_montar_consulta_que_estoura_devolve_lista_vazia_e_registra_o_erro(self):
        def montar_falso(nodes, edges):
            raise ValueError("índice de embeddings não construído")

        resultado = montar_consulta_segura([], [], montar_consulta=montar_falso)

        self.assertEqual(resultado, [])
        self.assertEqual(ultimo_erro(), "índice de embeddings não construído")

    def test_montar_consulta_bem_sucedida_limpa_o_ultimo_erro(self):
        def montar_quebrado(nodes, edges):
            raise ValueError("boom")

        montar_consulta_segura([], [], montar_consulta=montar_quebrado)
        self.assertIsNotNone(ultimo_erro())

        montar_consulta_segura([], [], montar_consulta=lambda nodes, edges: [])

        self.assertIsNone(ultimo_erro())


class MontarConsultaSeguraTests(unittest.TestCase):
    def test_usa_funcao_injetada(self):
        def montar_falso(nodes, edges):
            return [{"type": "Symptom", "label": "febre", "mesh": "", "polarity": "present"}]

        resultado = montar_consulta_segura([], [], montar_consulta=montar_falso)

        self.assertEqual(resultado, [{"type": "Symptom", "label": "febre", "mesh": "", "polarity": "present"}])

    def test_sem_funcao_disponivel_devolve_lista_vazia(self):
        with patch("project3.src.app.adaptadores._importar", return_value=None):
            self.assertEqual(montar_consulta_segura([], []), [])


if __name__ == "__main__":
    unittest.main()
