"""Teste de fumaça do app.py via streamlit.testing.v1.AppTest (sem navegador)."""
from __future__ import annotations

import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

CAMINHO_APP = Path(__file__).resolve().parents[1] / "app.py"


class AppSmokeTests(unittest.TestCase):
    def test_roda_sem_excecao_e_mostra_aviso_quando_motor_indisponivel(self):
        at = AppTest.from_file(str(CAMINHO_APP))
        with patch("project3.src.app.adaptadores._importar", return_value=None):
            at.run(timeout=15)

        self.assertEqual(len(at.exception), 0)
        self.assertTrue(any("Frente D" in w.value for w in at.warning))

    def test_botao_sugerir_mostra_sugestao_de_exemplo_quando_motor_indisponivel(self):
        at = AppTest.from_file(str(CAMINHO_APP))
        with patch("project3.src.app.adaptadores._importar", return_value=None):
            at.run(timeout=15)
            at.button(key="botao_sugerir").click().run(timeout=15)

        self.assertEqual(len(at.exception), 0)
        self.assertTrue(any("Frente D" in e.label for e in at.expander))


if __name__ == "__main__":
    unittest.main()
