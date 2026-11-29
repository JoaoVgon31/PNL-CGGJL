# Linguagem clínica e evidência legível na aplicação de diagnóstico Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace internal project jargon ("Frente D") and raw schema vocabulary (`Symptom`/`Finding`/`ExamResult`, `present`/`absent`, raw system codenames) with clinical Portuguese throughout `project3/src/app/`, and reorganize per-source-case evidence so a readable finding+excerpt list is the primary view and the technical Graphviz subgraph becomes an optional detail — without changing any contract consumed from Frentes B/C/D.

**Architecture:** One small pure addition to `evidencias.py` (`evidencias_legiveis`, joining an edge's `evidence_text` to its target node's type/label — no CSV/file I/O, same style as the existing `montar_dot`/`trechos_de_evidencia`). Everything else is contained in `app.py` (two translation dictionaries + two small conversion functions at the two existing "build a consulta" / "display a consulta" seams) and one string constant in `adaptadores.py`. No new files, no new module.

**Tech Stack:** Same as the existing app — Python standard library + `streamlit`/`pandas` already declared in `project3/src/app/requirements.txt`. No new dependency.

## Global Constraints

- **No contract change.** The value passed as `sistema=` to `sugerir_seguro()` and the `type`/`polarity` values inside the `consulta` list sent to it must stay in English exactly as Frente D's real `sugerir()`/`montar_consulta()` expect (`Symptom`, `Finding`, `ExamResult`, `present`, `absent`, `grafo`, `llm`, `rag_texto`, `rag_grafo_p2`) — only what's *displayed* changes.
- **`mesh` must survive untouched** through every new conversion function (it was deliberately added to the consulta in the previous fix round; do not reintroduce the bug of dropping it).
- **Do not remove or rename `trechos_de_evidencia`** in `evidencias.py` — `project3/pipelines/notebooks/pipeline_projeto3_app.ipynb` calls it directly and is out of scope for this plan.
- **Do not touch** `project3/src/diagnostico`, `project3/src/normalizacao`, `project3/src/llm`, `project2/`, `project1/`, `project3/src/app/exemplos.py`, or the notebook.
- **No new third-party dependency.**
- Nomes de função/variável/teste em português, como no resto do módulo.
- `adaptadores.ultimo_erro()`'s raw exception-string message shown in `_avisar_se_o_motor_falhou()` is explicitly out of scope — do not translate or reword it.
- The score format (`score {valor:.2f}`) and the position/visibility of the "Comparar outros sistemas" section are explicitly out of scope — only the per-system label text changes there, nothing structural.

---

## Task 1: `evidencias_legiveis()` — junta tipo, rótulo e trecho do nó-alvo de cada aresta com evidência

**Files:**
- Modify: `project3/src/app/evidencias.py` (append one function)
- Modify: `project3/src/app/tests/test_evidencias.py` (new test class + import)

**Interfaces:**
- Produces: `evidencias_legiveis(nodes: list[dict], edges: list[dict]) -> list[dict]`, each item `{"tipo": str, "rotulo": str, "trecho": str}` — Task 2 imports and consumes this directly in `app.py`.
- Consumes: nothing new — same `nodes`/`edges` shapes every other function in this module already works with (as returned by `project1.tools.graph_csv.read_nodes_csv`/`read_edges_csv`).

- [ ] **Step 1: Write the failing tests**

Open `project3/src/app/tests/test_evidencias.py`. Change the import block (currently lines 11-13) to add the new name:

```python
from project3.src.app.evidencias import (
    case_text_do_caso, evidencias_legiveis, grafo_do_caso, montar_dot, trechos_de_evidencia,
)
```

Add this test class at the end of the file, right before the `if __name__ == "__main__":` block:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m unittest project3.src.app.tests.test_evidencias -v`
Expected: `ImportError: cannot import name 'evidencias_legiveis' from 'project3.src.app.evidencias'`.

- [ ] **Step 3: Write minimal implementation**

In `project3/src/app/evidencias.py`, append this function after `trechos_de_evidencia` (currently ending at line 40) and before `case_text_do_caso`:

```python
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m unittest project3.src.app.tests.test_evidencias -v`
Expected: PASS for all tests in the file (the 4 new ones plus every pre-existing one, confirming `trechos_de_evidencia`/`grafo_do_caso`/`montar_dot`/`case_text_do_caso` are untouched).

- [ ] **Step 5: Commit**

```bash
git add project3/src/app/evidencias.py project3/src/app/tests/test_evidencias.py
git commit -m "feat(p3-app): evidencias_legiveis junta tipo, rotulo e trecho do no-alvo"
```

---

## Task 2: Linguagem clínica em `app.py` + remover "Frente D" de `adaptadores.py`

**Files:**
- Modify: `project3/src/app/adaptadores.py:19` (one string)
- Modify: `project3/src/app/app.py` (full rewrite — see below)
- Modify: `project3/src/app/tests/test_app.py` (full rewrite — see below)

**Interfaces:**
- Consumes: `evidencias_legiveis` from Task 1 (already committed).
- Produces: nothing further tasks depend on — this is the final user-facing piece of this plan.

- [ ] **Step 1: Remove "Frente D" from the fallback suggestion text**

In `project3/src/app/adaptadores.py`, change line 19 from:
```python
    "rotulo": "Exemplo (motor de diagnóstico ainda não disponível — Frente D)",
```
to:
```python
    "rotulo": "Exemplo — sistema de busca ainda não configurado neste ambiente",
```
(Everything else in `adaptadores.py` — `_ULTIMO_ERRO`, `_importar`, `motor_disponivel`, `sugerir_seguro`, `montar_consulta_segura` — stays exactly as it is.)

- [ ] **Step 2: Replace `app.py` in full**

Replace the entire contents of `project3/src/app/app.py` with:

```python
"""Aplicação Streamlit de diagnóstico diferencial — Etapa 7 (Frente E, João)."""
from __future__ import annotations

import sys
from pathlib import Path

_RAIZ = str(Path(__file__).resolve().parents[3])
if _RAIZ not in sys.path:
    sys.path.insert(0, _RAIZ)

import random

import pandas as pd
import streamlit as st

from project3.src.app.adaptadores import (
    montar_consulta_segura,
    motor_disponivel,
    sugerir_seguro,
    ultimo_erro,
)
from project3.src.app.evidencias import case_text_do_caso, evidencias_legiveis, grafo_do_caso, montar_dot
from project3.src.app.exemplos import carregar_exemplo, casos_de_teste

SISTEMAS_EXTRA = ("grafo", "llm", "rag_texto", "rag_grafo_p2")
SISTEMA_PT = {
    "grafo": "Votação por casos parecidos (sem IA generativa)",
    "llm": "Resposta só de memória (sem busca)",
    "rag_texto": "Busca por texto dos casos",
    "rag_grafo_p2": "Busca no grafo do Projeto 2",
}
COLUNAS_ACHADO = ["type", "label", "mesh", "polarity"]
TIPO_PT = {"Symptom": "Sintoma", "Finding": "Achado clínico", "ExamResult": "Resultado de exame"}
TIPO_EN = {v: k for k, v in TIPO_PT.items()}
POLARIDADE_PT = {"present": "Presente", "absent": "Ausente"}
POLARIDADE_EN = {v: k for k, v in POLARIDADE_PT.items()}


def _para_consulta_em_ingles(achados: pd.DataFrame) -> list[dict]:
    """Traduz os valores exibidos (português) de volta para o esquema (inglês) antes de enviar."""
    registros = achados.to_dict("records")
    return [
        {**r, "type": TIPO_EN.get(r.get("type"), r.get("type")),
         "polarity": POLARIDADE_EN.get(r.get("polarity"), r.get("polarity"))}
        for r in registros
    ]


def _para_exibicao_em_portugues(consulta: list[dict]) -> list[dict]:
    """Traduz uma consulta no esquema (inglês) para os valores exibidos (português)."""
    return [
        {**item, "type": TIPO_PT.get(item.get("type"), item.get("type")),
         "polarity": POLARIDADE_PT.get(item.get("polarity"), item.get("polarity"))}
        for item in consulta
    ]


st.set_page_config(page_title="Diagnóstico diferencial — Projeto 3", layout="wide")
st.title("Ajudante de diagnóstico diferencial")

if not motor_disponivel():
    st.warning(
        "O sistema de busca de diagnósticos ainda não está configurado neste ambiente — "
        "mostrando um exemplo."
    )


def _avisar_se_o_motor_falhou() -> None:
    """Mostra a mensagem de erro quando o motor real existe mas a chamada falhou."""
    erro = ultimo_erro()
    if erro is not None:
        st.warning(f"O sistema de busca falhou ({erro}) — mostrando um exemplo.")


@st.cache_data
def _casos_de_teste_cacheados() -> list[str]:
    """Cache do divisoes.csv: o Streamlit reexecuta o script a cada interação do usuário."""
    return casos_de_teste()


if "achados" not in st.session_state:
    st.session_state.achados = pd.DataFrame(columns=COLUNAS_ACHADO)
if "article_id" not in st.session_state:
    st.session_state.article_id = None
if "sugestoes" not in st.session_state:
    st.session_state.sugestoes = []

casos_teste = _casos_de_teste_cacheados() if motor_disponivel() else []
if st.button(
    "Carregar caso de exemplo", key="botao_exemplo",
    disabled=not (casos_teste and motor_disponivel()),
):
    exemplo = carregar_exemplo(random.choice(casos_teste))
    if exemplo is None:
        st.error("Não achei o grafo desse caso de exemplo.")
    else:
        consulta = montar_consulta_segura(exemplo["nodes"], exemplo["edges"])
        st.session_state.achados = pd.DataFrame(
            _para_exibicao_em_portugues(consulta), columns=COLUNAS_ACHADO,
        )
        st.session_state.article_id = exemplo["article_id"]
        if exemplo["article_id"] is None:
            st.warning("Não encontrei o article_id desse caso — a exclusão de vazamento não será aplicada.")

texto_livre = st.text_area("Sintomas e achados (um por linha)", key="texto_livre")
if st.button("Adicionar linhas à lista", key="botao_adicionar") and texto_livre.strip():
    novas = pd.DataFrame(
        [{"type": "Sintoma", "label": linha.strip(), "mesh": "", "polarity": "Presente"}
         for linha in texto_livre.splitlines() if linha.strip()],
        columns=COLUNAS_ACHADO,
    )
    st.session_state.achados = pd.concat([st.session_state.achados, novas], ignore_index=True)

st.session_state.achados = st.data_editor(
    st.session_state.achados,
    column_config={
        "type": st.column_config.SelectboxColumn(options=list(TIPO_PT.values())),
        "mesh": None,
        "polarity": st.column_config.SelectboxColumn(options=list(POLARIDADE_PT.values())),
    },
    num_rows="dynamic",
    key="editor_achados",
)

if st.button("Sugerir diagnósticos", key="botao_sugerir", type="primary"):
    consulta = _para_consulta_em_ingles(st.session_state.achados)
    if not consulta:
        st.info("Adicione ao menos um achado antes de pedir sugestões.")
    else:
        excluir = {st.session_state.article_id} if st.session_state.article_id else None
        st.session_state.sugestoes = sugerir_seguro(consulta, k=5, sistema="rag_grafo", excluir_artigos=excluir)
        _avisar_se_o_motor_falhou()

for sugestao in st.session_state.sugestoes:
    with st.expander(f"{sugestao['rotulo']} (score {sugestao['score']:.2f})"):
        if sugestao["mesh"]:
            st.caption(f"MeSH: {sugestao['mesh']}")
        if not sugestao["casos_fonte"]:
            st.write("Sem casos de origem (sugestão de exemplo).")
        for case_id in sugestao["casos_fonte"]:
            st.subheader(f"Caso de origem: {case_id}")
            grafo = grafo_do_caso(case_id)
            if grafo is None:
                st.write("Grafo indisponível para este caso.")
                continue
            nodes, edges = grafo
            legiveis = evidencias_legiveis(nodes, edges)
            if not legiveis:
                st.write("Sem evidências textuais para este caso.")
            for item in legiveis:
                tipo_pt = TIPO_PT.get(item["tipo"], item["tipo"])
                st.write(f"**{tipo_pt} relatado:** {item['rotulo']}")
                st.caption(f"Trecho: “{item['trecho']}”")
            with st.expander("Ver estrutura técnica"):
                st.graphviz_chart(montar_dot(nodes, edges))
            texto = case_text_do_caso(case_id)
            if texto:
                with st.expander("Texto completo do caso"):
                    st.write(texto)

if st.checkbox("Comparar outros sistemas", key="checkbox_comparar"):
    consulta = _para_consulta_em_ingles(st.session_state.achados)
    if not consulta:
        st.info("Adicione ao menos um achado antes de pedir sugestões.")
    else:
        excluir = {st.session_state.article_id} if st.session_state.article_id else None
        for sistema in SISTEMAS_EXTRA:
            st.subheader(SISTEMA_PT.get(sistema, sistema))
            for sugestao in sugerir_seguro(consulta, k=5, sistema=sistema, excluir_artigos=excluir):
                st.write(f"{sugestao['rotulo']} — score {sugestao['score']:.2f}")
        _avisar_se_o_motor_falhou()
```

Notes on what changed vs. the previous version, to help you spot-check the diff:
- Import line: dropped `trechos_de_evidencia`, added `evidencias_legiveis`.
- Two new module-level dicts (`TIPO_PT`/`TIPO_EN`/`POLARIDADE_PT`/`POLARIDADE_EN`) and one new dict (`SISTEMA_PT`), plus two new functions (`_para_consulta_em_ingles`, `_para_exibicao_em_portugues`), defined before first use (Python needs them defined before the `st.set_page_config(...)` line only because nothing calls them until later in the script — order here doesn't actually matter since this is a flat script, but keeping translation helpers grouped right after the constants matches the existing file's top-to-bottom readability).
- Fallback warning text and `_avisar_se_o_motor_falhou()`'s message text both drop "Frente D" and "motor de diagnóstico" in favor of "sistema de busca" — plain language, no team/internal references.
- "Carregar caso de exemplo": wraps `montar_consulta_segura(...)`'s result in `_para_exibicao_em_portugues(...)` before building the displayed `DataFrame`.
- "Adicionar linhas à lista": builds rows with `"type": "Sintoma"`, `"polarity": "Presente"` directly (already the displayed language, no translation needed at this entry point since it is itself the source of truth here).
- `st.data_editor`'s `column_config` now offers `list(TIPO_PT.values())`/`list(POLARIDADE_PT.values())` (Portuguese) as the dropdown options instead of the raw English schema values.
- Both "Sugerir diagnósticos" and "Comparar outros sistemas" now call `_para_consulta_em_ingles(st.session_state.achados)` instead of a bare `.to_dict("records")`, so what reaches `sugerir_seguro()` is back in English.
- Per-source-case rendering: the direct `st.graphviz_chart(...)` + `for trecho in trechos_de_evidencia(edges): st.write(...)` pair is replaced by a readable `evidencias_legiveis(...)` loop (`st.write`/`st.caption` per finding) shown first, with the graph demoted into a new `st.expander("Ver estrutura técnica")`.
- "Comparar outros sistemas": `st.subheader(sistema)` becomes `st.subheader(SISTEMA_PT.get(sistema, sistema))` — the loop variable `sistema` (English) is still what gets passed to `sugerir_seguro(sistema=sistema, ...)` two lines below, unchanged.

- [ ] **Step 3: Replace `test_app.py` in full**

Replace the entire contents of `project3/src/app/tests/test_app.py` with:

```python
"""Teste de fumaça do app.py via streamlit.testing.v1.AppTest (sem navegador)."""
from __future__ import annotations

import csv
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
        self.assertTrue(any("Sintoma relatado" in m.value for m in at.markdown), [m.value for m in at.markdown])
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
```

Summary of what changed vs. the previous version (to help you review the diff instead of reading both files side by side):
- New helper `_nenhum_texto_contem` added near the top, used in every test class that previously asserted "Frente D" *was* present.
- `AppSmokeTests`: both methods now assert the new neutral text (`"sistema de busca"`) and additionally sweep for the absence of `"Frente D"`.
- `AppComFrenteDPresenteTests`: the old `self.assertFalse(any("Frente D" in aviso.value ...))` line is replaced/supplemented by `_nenhum_texto_contem`; a new block (d) asserts the displayed table (`at.session_state["achados"]`) shows Portuguese values after "Carregar caso de exemplo"; block (b) gains two new assertions that `type`/`polarity` arrived back in English in the consulta `sugerir_falso` actually received; block (c)'s evidence-text assertion moves from `at.markdown` (old `st.write(f"> {trecho}")`) to `at.caption` (new `st.caption(f"Trecho: ...")`), and gains assertions for the new "Sintoma relatado" markdown line and the new "Ver estrutura técnica" expander.
- `AppMotorQueFalhaTests`: assertion changes from `"Frente D" in e.label` to `"sistema de busca" in e.label`, plus the new sweep.
- `AppSemMotorNaoLeDivisoesTests` and `AppConsultaVaziaTests`: unchanged — neither references "Frente D" or the translated vocabulary, and their behavior doesn't change under this plan.

- [ ] **Step 4: Run the full test suite**

Run: `python3 -m unittest discover -s project3/src/app/tests -t . -v`
Expected: PASS for all tests (Task 1's 4 new `evidencias_legiveis` tests plus every test in this step's rewritten `test_app.py` — the same 9 test methods as before, all still present, several with updated assertions).

- [ ] **Step 5: Run the suite 5 times to confirm no flakiness was reintroduced**

Run: `for i in $(seq 5); do python3 -m unittest discover -s project3/src/app/tests -t . 2>&1 | tail -3; done`
Expected: `OK` on all 5 runs (the `AppTest.run(timeout=15)` calls already carry the timeout fix from the previous round — this step exists only to confirm the rewritten test file didn't reintroduce a race).

- [ ] **Step 6: Manual verification with a real browser**

Run from the repo root (this worktree's root):
```bash
streamlit run project3/src/app/app.py
```
Open the printed local URL. Confirm:
- No warning mentions "Frente D" anywhere on the page.
- The "Sintomas e achados" table's `type` and `polarity` dropdowns show Portuguese options (`Sintoma`, `Achado clínico`, `Resultado de exame` / `Presente`, `Ausente`), not the old English ones.
- Clicking "Sugerir diagnósticos" with at least one typed symptom shows the fallback expander with the new neutral label.
- Checking "Comparar outros sistemas" shows the four friendly subheaders (`Votação por casos parecidos...`, `Resposta só de memória...`, `Busca por texto dos casos`, `Busca no grafo do Projeto 2`) instead of the raw codenames.

Stop the server with `Ctrl+C` when done. (There is no real source case with graph data in this repo today, so the "lista de evidências legível" / "Ver estrutura técnica" per-source-case UI cannot be visually confirmed against a real case here — Task 2's `AppComFrenteDPresenteTests` is the test that covers it, with a fake graph fixture standing in for a real one.)

- [ ] **Step 7: Commit**

```bash
git add project3/src/app/adaptadores.py project3/src/app/app.py project3/src/app/tests/test_app.py
git commit -m "feat(p3-app): linguagem clinica em portugues, evidencia legivel antes do grafo tecnico"
```
