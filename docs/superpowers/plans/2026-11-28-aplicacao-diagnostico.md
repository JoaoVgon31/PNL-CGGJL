# Aplicação de diagnóstico diferencial (Streamlit) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build `project3/src/app/`, a Streamlit application where a user enters symptoms/findings and receives up to 5 differential-diagnosis suggestions from `sugerir()` (Frente D), each with its source cases' subgraph and evidence text — functional today via a fallback even though Frentes B/C/D are not yet merged — plus a demonstration notebook.

**Architecture:** Three small, independently-testable Python modules (`evidencias.py` for per-case graph/evidence lookup, `adaptadores.py` for the Frente-D import-with-fallback boundary, `exemplos.py` for the "load a test-partition example" flow) consumed by one Streamlit entrypoint (`app.py`). `app.py` itself has no business logic beyond wiring widgets to these three modules, so its own test is a thin `streamlit.testing.v1.AppTest` smoke test (no browser needed) plus one manual `streamlit run` check.

**Tech Stack:** Python 3 standard library + `streamlit`, `pandas` (already verified: `st.graphviz_chart` accepts a plain DOT string and renders it client-side — no `graphviz` pip package or system Graphviz binary needed). Reuses existing stdlib-only readers from `project1.tools.graph_csv` and `project2.src.comum`.

## Global Constraints

- **Estender, não reescrever** (tarefas.md regra 1): no changes to `project3/src/diagnostico`, `project3/src/normalizacao`, `project3/src/llm`, `project2/`, or `project1/` — this plan only consumes their documented contracts.
- **Não bloqueie ninguém** (tarefas.md regra 10): every call into Frente D's `sugerir`/`montar_consulta` goes through `adaptadores.py`'s try-import-once boundary; when the import fails, the app still runs end-to-end via a fixed fallback suggestion.
- **Testability via dependency injection**, not import-time monkeypatching, for the public functions in `adaptadores.py` (`sugerir=`/`montar_consulta=` keyword overrides) — mirrors the existing `chamar(..., provedor=funcao)` pattern in `project3/src/llm`. The one exception is the internal `_importar()` cache, which tests bypass with `unittest.mock.patch` at the module-boundary level (verified directly against a real `streamlit.testing.v1.AppTest` instance before writing this plan — patching the real function name affects a script's `from x import y` only because `AppTest` re-execs the whole script fresh on every `.run()` call).
- **No new third-party dependency beyond `streamlit` and `pandas`** — do not add the `graphviz` pip package; `st.graphviz_chart` takes a raw DOT string directly (confirmed by running it under `AppTest` with no exception).
- **No synthetic grafo data committed anywhere in the repository** — all test fixtures live under `tempfile.TemporaryDirectory()`, never under `project3/data/` or `project2/data/`.
- **Idioma:** nomes de função/variável/teste em português (padrão do projeto); nomes de tipos/relações do esquema (`Symptom`, `Finding`, `ExamResult`) continuam em inglês, como no resto do P3.
- **Execução:** a aplicação roda com `streamlit run project3/src/app/app.py`, não com `python -m` (excepcional em relação à regra 8 de tarefas.md, que vale para os módulos CLI do pipeline, não para a interface) — documentar essa exceção no README do módulo.
- Every module gets `__init__.py`, and tests under `project3/src/app/tests/`, matching the layout already used by the open Frente B/C/D branches (`project3/src/<modulo>/tests/`), not the top-level `project3/tests/` used by Frente A.

---

## Task 1: `evidencias.py` — subgrafo e trechos de evidência de um caso

**Files:**
- Create: `project3/src/app/__init__.py`
- Create: `project3/src/app/evidencias.py`
- Create: `project3/src/app/tests/__init__.py`
- Create: `project3/src/app/tests/test_evidencias.py`

**Interfaces:**
- Produces: `grafo_do_caso(case_id: str, *, grafos: Path = GRAFOS, grafos_p2: Path = GRAFOS_P2) -> tuple[list[dict], list[dict]] | None` — nodes/edges lists in the exact shape returned by `project1.tools.graph_csv.read_nodes_csv`/`read_edges_csv` (keys `node_id, type, label, attributes` and `edge_id, source_id, target_id, relation, attributes`, `attributes` already a parsed dict).
- Produces: `montar_dot(nodes: list[dict], edges: list[dict]) -> str`.
- Produces: `trechos_de_evidencia(edges: list[dict]) -> list[str]`.
- Produces: `case_text_do_caso(case_id: str, *, corpus: Path = CASOS_PADRAO) -> str`.
- Produces constants `GRAFOS`, `GRAFOS_P2` (both `Path`) — Task 3 imports and reuses these exact names as its own defaults.
- Consumes: `project1.tools.graph_csv.read_nodes_csv`, `read_edges_csv` (existing, unchanged); `project2.src.comum.REPO`, `CASOS_PADRAO`, `iter_registros` (existing, unchanged).

- [ ] **Step 1: Write `__init__.py` files**

Create `project3/src/app/__init__.py`:

```python
"""Aplicação de diagnóstico diferencial — Etapa 7 (Frente E, João)."""
```

Create `project3/src/app/tests/__init__.py` as an empty file (0 bytes), matching `project3/tests/__init__.py`.

- [ ] **Step 2: Write the failing tests**

Create `project3/src/app/tests/test_evidencias.py`:

```python
"""Testes unitários do módulo project3.src.app.evidencias."""
from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from project1.tools.graph_csv import EDGE_COLUMNS, NODE_COLUMNS
from project3.src.app.evidencias import (
    case_text_do_caso, grafo_do_caso, montar_dot, trechos_de_evidencia,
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


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `python3 -m unittest project3.src.app.tests.test_evidencias -v`
Expected: `ModuleNotFoundError: No module named 'project3.src.app.evidencias'` (the module doesn't exist yet).

- [ ] **Step 4: Write minimal implementation**

Create `project3/src/app/evidencias.py`:

```python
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


def case_text_do_caso(case_id: str, *, corpus: Path = CASOS_PADRAO) -> str:
    """Texto completo do caso lido de `corpus` (case_id, case_text). "" se ausente."""
    if not corpus.is_file():
        return ""
    return next((linha["case_text"] for linha in iter_registros(corpus) if linha["case_id"] == case_id), "")
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `python3 -m unittest project3.src.app.tests.test_evidencias -v`
Expected: PASS for all 9 tests.

- [ ] **Step 6: Commit**

```bash
git add project3/src/app/__init__.py project3/src/app/evidencias.py project3/src/app/tests/__init__.py project3/src/app/tests/test_evidencias.py
git commit -m "feat(p3-app): subgrafo e evidencia de um caso (evidencias.py)"
```

---

## Task 2: `adaptadores.py` — fallback seguro para `sugerir()`/`montar_consulta()` da Frente D

**Files:**
- Create: `project3/src/app/adaptadores.py`
- Create: `project3/src/app/tests/test_adaptadores.py`

**Interfaces:**
- Produces: `motor_disponivel() -> bool`.
- Produces: `sugerir_seguro(consulta: list[dict], k: int = 5, sistema: str = "rag_grafo", excluir_artigos: set[str] | None = None, *, sugerir: Callable | None = None) -> list[dict]` — each returned dict has keys `rotulo, mesh, score, casos_fonte` (the real `Sugestao` dataclass fields, converted to plain dicts so `app.py` never needs to import Frente D's types).
- Produces: `montar_consulta_segura(nodes: list[dict], edges: list[dict], *, montar_consulta: Callable | None = None) -> list[dict]`.
- Produces: module-level constant `SUGESTAO_EXEMPLO: dict` — Task 4's manual verification checks for the string `"Frente D"` inside its `"rotulo"`.
- Consumes: nothing from Task 1 — this module is fully independent, consumed later by `app.py` (Task 4) alongside Task 1's module.

- [ ] **Step 1: Write the failing tests**

Create `project3/src/app/tests/test_adaptadores.py`:

```python
"""Testes unitários do módulo project3.src.app.adaptadores."""
from __future__ import annotations

import unittest
from dataclasses import dataclass
from unittest.mock import patch

from project3.src.app.adaptadores import montar_consulta_segura, motor_disponivel, sugerir_seguro


@dataclass(frozen=True)
class _SugestaoFalsa:
    rotulo: str
    mesh: str
    score: float
    casos_fonte: tuple[str, ...]


class SugerirSeguroTests(unittest.TestCase):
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
        self.assertIn("Frente D", resultado[0]["rotulo"])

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

    def test_true_quando_import_funciona(self):
        with patch("project3.src.app.adaptadores._importar", return_value=(lambda *a: [], lambda *a: [])):
            self.assertTrue(motor_disponivel())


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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m unittest project3.src.app.tests.test_adaptadores -v`
Expected: `ModuleNotFoundError: No module named 'project3.src.app.adaptadores'`.

- [ ] **Step 3: Write minimal implementation**

Create `project3/src/app/adaptadores.py`:

```python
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m unittest project3.src.app.tests.test_adaptadores -v`
Expected: PASS for all 8 tests.

- [ ] **Step 5: Commit**

```bash
git add project3/src/app/adaptadores.py project3/src/app/tests/test_adaptadores.py
git commit -m "feat(p3-app): fallback seguro para sugerir()/montar_consulta() da Frente D"
```

---

## Task 3: `exemplos.py` — casos de teste para o botão "carregar caso de exemplo"

**Files:**
- Create: `project3/src/app/exemplos.py`
- Create: `project3/src/app/tests/test_exemplos.py`

**Interfaces:**
- Consumes: `project3.src.app.evidencias.grafo_do_caso`, `GRAFOS`, `GRAFOS_P2`, `case_text_do_caso` (Task 1, already committed); `project3.src.dados.divisoes.SAIDA_PADRAO`, `carregar_divisoes`, `COLUNAS` (existing, already in `main` from Frente A — do not modify).
- Produces: `casos_de_teste(divisoes: Path = SAIDA_PADRAO) -> list[str]`.
- Produces: `carregar_exemplo(case_id: str, *, divisoes: Path = SAIDA_PADRAO, corpus: Path = CASOS_PADRAO, grafos: Path = GRAFOS, grafos_p2: Path = GRAFOS_P2) -> dict | None` — returns `{"nodes": [...], "edges": [...], "article_id": str | None, "case_text": str}`. Task 4 calls both functions directly.

- [ ] **Step 1: Write the failing tests**

Create `project3/src/app/tests/test_exemplos.py`:

```python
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
            divisoes = Path(tmp) / "divisoes.csv"
            _escrever_divisoes(divisoes, [
                {"fonte": "multicare", "case_id": "CASE1", "article_id": "A1", "particao": "teste"},
                {"fonte": "multicare", "case_id": "CASE2", "article_id": "A2", "particao": "treino"},
            ])

            self.assertEqual(casos_de_teste(divisoes), ["CASE1"])

    def test_arquivo_ausente_devolve_lista_vazia(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(casos_de_teste(Path(tmp) / "nao-existe.csv"), [])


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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m unittest project3.src.app.tests.test_exemplos -v`
Expected: `ModuleNotFoundError: No module named 'project3.src.app.exemplos'`.

- [ ] **Step 3: Write minimal implementation**

Create `project3/src/app/exemplos.py`:

```python
"""Casos da partição 'teste' para o botão 'carregar caso de exemplo' da aplicação."""
from __future__ import annotations

from pathlib import Path

from project3.src.app.evidencias import CASOS_PADRAO, GRAFOS, GRAFOS_P2, case_text_do_caso, grafo_do_caso
from project3.src.dados.divisoes import SAIDA_PADRAO, carregar_divisoes


def casos_de_teste(divisoes: Path = SAIDA_PADRAO) -> list[str]:
    """case_ids com particao == 'teste' em divisoes.csv."""
    if not divisoes.is_file():
        return []
    return [linha["case_id"] for linha in carregar_divisoes(divisoes) if linha["particao"] == "teste"]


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
```

Note: `evidencias.py` (Task 1) imports `CASOS_PADRAO` from `project2.src.comum` but does not re-export it by name in `__all__` — since Task 1's module has no `__all__`, `from project3.src.app.evidencias import CASOS_PADRAO` works (it's a plain module attribute), matching the same re-export style already used elsewhere in this codebase (e.g. `project3/src/dados/divisoes.py` imports and re-exposes `REPO` from `project2.src.comum` the same way).

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m unittest project3.src.app.tests.test_exemplos -v`
Expected: PASS for all 5 tests.

- [ ] **Step 5: Commit**

```bash
git add project3/src/app/exemplos.py project3/src/app/tests/test_exemplos.py
git commit -m "feat(p3-app): casos de teste para carregar caso de exemplo (exemplos.py)"
```

---

## Task 4: `app.py` — entrypoint Streamlit

**Files:**
- Create: `project3/src/app/app.py`
- Create: `project3/src/app/tests/test_app.py`

**Interfaces:**
- Consumes: `adaptadores.motor_disponivel`, `adaptadores.sugerir_seguro`, `adaptadores.montar_consulta_segura` (Task 2); `evidencias.grafo_do_caso`, `evidencias.montar_dot`, `evidencias.trechos_de_evidencia`, `evidencias.case_text_do_caso` (Task 1); `exemplos.casos_de_teste`, `exemplos.carregar_exemplo` (Task 3). All already committed by the time this task starts.
- Produces: nothing further tasks depend on — this is the UI leaf.

- [ ] **Step 1: Write `app.py`**

Create `project3/src/app/app.py`:

```python
"""Aplicação Streamlit de diagnóstico diferencial — Etapa 7 (Frente E, João)."""
from __future__ import annotations

import random

import pandas as pd
import streamlit as st

from project3.src.app.adaptadores import montar_consulta_segura, motor_disponivel, sugerir_seguro
from project3.src.app.evidencias import case_text_do_caso, grafo_do_caso, montar_dot, trechos_de_evidencia
from project3.src.app.exemplos import carregar_exemplo, casos_de_teste

SISTEMAS_EXTRA = ("grafo", "llm", "rag_texto", "rag_grafo_p2")
COLUNAS_ACHADO = ["type", "label", "polarity"]

st.set_page_config(page_title="Diagnóstico diferencial — Projeto 3", layout="wide")
st.title("Ajudante de diagnóstico diferencial")

if not motor_disponivel():
    st.warning(
        "O motor de diagnóstico (Frente D) ainda não está disponível neste ambiente — "
        "mostrando uma sugestão de exemplo fixa."
    )

if "achados" not in st.session_state:
    st.session_state.achados = pd.DataFrame(columns=COLUNAS_ACHADO)
if "article_id" not in st.session_state:
    st.session_state.article_id = None
if "sugestoes" not in st.session_state:
    st.session_state.sugestoes = []

casos_teste = casos_de_teste()
if st.button(
    "Carregar caso de exemplo", key="botao_exemplo",
    disabled=not (casos_teste and motor_disponivel()),
):
    exemplo = carregar_exemplo(random.choice(casos_teste))
    if exemplo is None:
        st.error("Não achei o grafo desse caso de exemplo.")
    else:
        consulta = montar_consulta_segura(exemplo["nodes"], exemplo["edges"])
        st.session_state.achados = pd.DataFrame(consulta, columns=COLUNAS_ACHADO)
        st.session_state.article_id = exemplo["article_id"]
        if exemplo["article_id"] is None:
            st.warning("Não encontrei o article_id desse caso — a exclusão de vazamento não será aplicada.")

texto_livre = st.text_area("Sintomas e achados (um por linha)", key="texto_livre")
if st.button("Adicionar linhas à lista", key="botao_adicionar") and texto_livre.strip():
    novas = pd.DataFrame(
        [{"type": "Symptom", "label": linha.strip(), "polarity": "present"}
         for linha in texto_livre.splitlines() if linha.strip()],
        columns=COLUNAS_ACHADO,
    )
    st.session_state.achados = pd.concat([st.session_state.achados, novas], ignore_index=True)

st.session_state.achados = st.data_editor(
    st.session_state.achados,
    column_config={
        "type": st.column_config.SelectboxColumn(options=["Symptom", "Finding", "ExamResult"]),
        "polarity": st.column_config.SelectboxColumn(options=["present", "absent"]),
    },
    num_rows="dynamic",
    key="editor_achados",
)

if st.button("Sugerir diagnósticos", key="botao_sugerir", type="primary"):
    consulta = st.session_state.achados.to_dict("records")
    excluir = {st.session_state.article_id} if st.session_state.article_id else None
    st.session_state.sugestoes = sugerir_seguro(consulta, k=5, sistema="rag_grafo", excluir_artigos=excluir)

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
            st.graphviz_chart(montar_dot(nodes, edges))
            for trecho in trechos_de_evidencia(edges):
                st.write(f"> {trecho}")
            texto = case_text_do_caso(case_id)
            if texto:
                with st.expander("Texto completo do caso"):
                    st.write(texto)

if st.checkbox("Comparar outros sistemas", key="checkbox_comparar"):
    consulta = st.session_state.achados.to_dict("records")
    excluir = {st.session_state.article_id} if st.session_state.article_id else None
    for sistema in SISTEMAS_EXTRA:
        st.subheader(sistema)
        for sugestao in sugerir_seguro(consulta, k=5, sistema=sistema, excluir_artigos=excluir):
            st.write(f"{sugestao['rotulo']} — score {sugestao['score']:.2f}")
```

- [ ] **Step 2: Write the AppTest smoke test**

Create `project3/src/app/tests/test_app.py`:

```python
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
            at.run()

        self.assertEqual(len(at.exception), 0)
        self.assertTrue(any("Frente D" in w.value for w in at.warning))

    def test_botao_sugerir_mostra_sugestao_de_exemplo_quando_motor_indisponivel(self):
        at = AppTest.from_file(str(CAMINHO_APP))
        with patch("project3.src.app.adaptadores._importar", return_value=None):
            at.run()
            at.button(key="botao_sugerir").click().run()

        self.assertEqual(len(at.exception), 0)
        self.assertTrue(any("Frente D" in e.label for e in at.expander))


if __name__ == "__main__":
    unittest.main()
```

This mirrors a pattern already verified against a real `AppTest` instance before this plan was written: patching `project3.src.app.adaptadores._importar` with `unittest.mock.patch` *does* affect the script's behavior under `AppTest`, because `AppTest.run()` re-executes the whole script fresh each call (so `app.py`'s `from ... import motor_disponivel` re-binds inside the active patch context). This makes the test deterministic regardless of whether Frente D happens to be installed in whatever environment runs the suite.

- [ ] **Step 3: Run the test to verify it passes**

Run: `python3 -m unittest project3.src.app.tests.test_app -v`
Expected: PASS for both tests. If `ModuleNotFoundError: No module named 'streamlit'`, first run `python3 -m pip install streamlit pandas` (these will also be declared in Task 5's `requirements.txt`).

- [ ] **Step 4: Manual verification with a real browser**

Run from the repo root:

```bash
streamlit run project3/src/app/app.py
```

Open the printed local URL (typically `http://localhost:8501`). Confirm:
- The "Frente D ainda não está disponível" warning is visible (expected in this repo today, since Frente D isn't merged).
- "Carregar caso de exemplo" is disabled (grayed out) — `motor_disponivel()` is `False`.
- Type a couple of lines into the text area (e.g. "febre alta" / "tosse seca"), click "Adicionar linhas à lista" — confirm two rows appear in the editable table below, each defaulting to `Symptom`/`present`, and that you can change a row's `type`/`polarity` via its dropdown.
- Click "Sugerir diagnósticos" — confirm one expander appears with the fixed example suggestion text, and that opening it shows "Sem casos de origem (sugestão de exemplo)".
- Check "Comparar outros sistemas" — confirm four subheaders appear (`grafo`, `llm`, `rag_texto`, `rag_grafo_p2`), each showing the same fixed example line (since all go through the same fallback today).

Stop the server with `Ctrl+C` when done.

- [ ] **Step 5: Commit**

```bash
git add project3/src/app/app.py project3/src/app/tests/test_app.py
git commit -m "feat(p3-app): entrypoint Streamlit da aplicação de diagnóstico"
```

---

## Task 5: README e requirements.txt do módulo

**Files:**
- Create: `project3/src/app/README.md`
- Create: `project3/src/app/requirements.txt`

**Interfaces:**
- Consumes: nothing new — documents Tasks 1-4's already-committed API.
- Produces: nothing other task depends on — this is documentation only.

- [ ] **Step 1: Write `requirements.txt`**

Create `project3/src/app/requirements.txt`:

```
streamlit>=1.37
pandas>=2.0
```

- [ ] **Step 2: Write `README.md`**

Create `project3/src/app/README.md`, following exactly the template in `project3/docs/tarefas.md` ("Documentação de cada módulo"):

```markdown
# Aplicação de diagnóstico diferencial — Etapa 7 (Frente E, João)

Interface Streamlit onde o usuário digita sintomas e achados e recebe diagnósticos sugeridos por
`sugerir()` (Frente D), com os casos de origem de cada sugestão — subgrafo e trechos de evidência.
Funciona com uma sugestão de exemplo fixa enquanto as Frentes B/C/D não estiverem disponíveis.

## Como rodar

```bash
python3 -m pip install -r project3/src/app/requirements.txt
streamlit run project3/src/app/app.py
```

Abra `http://localhost:8501`. Com as Frentes B/C/D instaladas (ver READMEs delas), a aplicação usa
o motor de diagnóstico real; sem elas, mostra uma sugestão de exemplo fixa e desabilita "Carregar
caso de exemplo". Diferente dos outros módulos do P3, esta é uma interface (`streamlit run`), não
um comando `python -m`.

```bash
python3 -m unittest discover -s project3/src/app/tests -v
```

## Entradas e saídas

| Arquivo | Entrada/Saída | Colunas | Versionado? |
|---|---|---|---|
| `project3/data/divisoes.csv` | Entrada | `fonte, case_id, article_id, particao` | Sim |
| `project3/data/processed/grafo/aluno/` | Entrada | Nós e arestas no contrato P2 | Não |
| `project2/data/grafo/` | Entrada | Nós e arestas no contrato P2 | Grafos da amostra |
| `project1/data/case_texts.csv` | Entrada | `case_id, case_text` | Sim |

## API

- `adaptadores.sugerir_seguro(consulta, k=5, sistema="rag_grafo", excluir_artigos=None) -> list[dict]`:
  delega para `sugerir()` da Frente D, ou devolve uma sugestão de exemplo fixa se indisponível.
- `adaptadores.motor_disponivel() -> bool`: indica se a Frente D está disponível no ambiente atual.
- `evidencias.grafo_do_caso(case_id) -> tuple[list[dict], list[dict]] | None`: nós e arestas de um
  caso, preferindo o grafo do aluno (P3) e caindo para o P2.
- `evidencias.montar_dot(nodes, edges) -> str`: string Graphviz DOT para `st.graphviz_chart`.
- `exemplos.carregar_exemplo(case_id) -> dict | None`: nós, arestas, `article_id` e `case_text` de
  um caso de teste, para popular o formulário.

## Resultados

Sem métricas próprias — a comparação entre sistemas de diagnóstico é produzida pela Frente C em
`project3/data/resultados/diagnostico.csv` quando disponível.

## Limitações

- Sem a Frente D disponível, a aplicação só mostra uma sugestão de exemplo fixa — útil para
  revisar a interface, não para avaliar qualidade.
- A entrada em texto livre não usa NLP: cada linha vira um achado `Symptom`, que o usuário pode
  reclassificar na tabela antes de enviar.
- Sem publicação externa (Hugging Face Spaces etc.) por enquanto — só execução local.
```

- [ ] **Step 3: Commit**

```bash
git add project3/src/app/README.md project3/src/app/requirements.txt
git commit -m "docs(p3-app): README e requirements.txt da aplicação de diagnóstico"
```

---

## Task 6: Notebook de demonstração

**Files:**
- Create: `project3/pipelines/notebooks/pipeline_projeto3_app.ipynb`

**Interfaces:**
- Consumes: `adaptadores.sugerir_seguro` (Task 2) — same fallback-safe entrypoint the app itself uses, so the notebook works with or without Frente D/the LLM cache present.
- Produces: nothing other task depends on.

- [ ] **Step 1: Create the notebook**

Create `project3/pipelines/notebooks/pipeline_projeto3_app.ipynb` with this exact content (valid `nbformat` 4 JSON):

```json
{
 "cells": [
  {
   "cell_type": "markdown",
   "metadata": {},
   "source": [
    "# Demonstração — aplicação de diagnóstico diferencial (Projeto 3)\n",
    "\n",
    "Roda `sugerir_seguro()` (o mesmo adaptador que `project3/src/app/app.py` usa) em algumas\n",
    "consultas fixas. Funciona sem chave de LLM quando a resposta já está no cache em disco; sem\n",
    "cache e sem chave, ou sem a Frente D disponível, mostra a sugestão de exemplo fixa em vez de\n",
    "falhar — é o mesmo comportamento da aplicação."
   ]
  },
  {
   "cell_type": "code",
   "execution_count": null,
   "metadata": {},
   "outputs": [],
   "source": [
    "import sys\n",
    "from pathlib import Path\n",
    "\n",
    "sys.path.insert(0, str(Path.cwd().resolve().parents[2]))\n",
    "\n",
    "from project3.src.app.adaptadores import motor_disponivel, sugerir_seguro\n",
    "\n",
    "print(\"Motor de diagnóstico disponível:\", motor_disponivel())"
   ]
  },
  {
   "cell_type": "code",
   "execution_count": null,
   "metadata": {},
   "outputs": [],
   "source": [
    "CONSULTAS_DE_EXEMPLO = [\n",
    "    [\n",
    "        {\"type\": \"Symptom\", \"label\": \"febre alta\", \"mesh\": \"\", \"polarity\": \"present\"},\n",
    "        {\"type\": \"Symptom\", \"label\": \"sopro no coração\", \"mesh\": \"\", \"polarity\": \"present\"},\n",
    "        {\"type\": \"ExamResult\", \"label\": \"PCR elevada\", \"mesh\": \"\", \"polarity\": \"present\"},\n",
    "    ],\n",
    "    [\n",
    "        {\"type\": \"Symptom\", \"label\": \"tosse seca\", \"mesh\": \"\", \"polarity\": \"present\"},\n",
    "        {\"type\": \"Finding\", \"label\": \"perda de peso\", \"mesh\": \"\", \"polarity\": \"present\"},\n",
    "    ],\n",
    "]\n",
    "\n",
    "for consulta in CONSULTAS_DE_EXEMPLO:\n",
    "    sugestoes = sugerir_seguro(consulta, k=5, sistema=\"rag_grafo\")\n",
    "    print(\"Consulta:\", [item[\"label\"] for item in consulta])\n",
    "    for sugestao in sugestoes:\n",
    "        print(f\"  - {sugestao['rotulo']} (score {sugestao['score']:.2f}, fontes: {sugestao['casos_fonte']})\")\n",
    "    print()"
   ]
  },
  {
   "cell_type": "markdown",
   "metadata": {},
   "source": [
    "## Subgrafo e evidência de um caso de origem\n",
    "\n",
    "Só roda de verdade quando a última célula acima devolveu `casos_fonte` não vazio (ou seja, quando\n",
    "a Frente D está disponível e encontrou vizinhos reais). Com o motor indisponível, não há casos de\n",
    "origem para mostrar — célula seguinte avisa isso em vez de falhar."
   ]
  },
  {
   "cell_type": "code",
   "execution_count": null,
   "metadata": {},
   "outputs": [],
   "source": [
    "from project3.src.app.evidencias import grafo_do_caso, montar_dot, trechos_de_evidencia\n",
    "\n",
    "ultima_sugestao_com_fonte = next(\n",
    "    (s for consulta in CONSULTAS_DE_EXEMPLO for s in sugerir_seguro(consulta) if s[\"casos_fonte\"]),\n",
    "    None,\n",
    ")\n",
    "if ultima_sugestao_com_fonte is None:\n",
    "    print(\"Nenhuma sugestão com caso de origem real neste ambiente (motor indisponível).\")\n",
    "else:\n",
    "    case_id = ultima_sugestao_com_fonte[\"casos_fonte\"][0]\n",
    "    grafo = grafo_do_caso(case_id)\n",
    "    if grafo is None:\n",
    "        print(f\"Grafo indisponível para {case_id}.\")\n",
    "    else:\n",
    "        nodes, edges = grafo\n",
    "        print(montar_dot(nodes, edges))\n",
    "        print(\"Trechos de evidência:\", trechos_de_evidencia(edges))"
   ]
  }
 ],
 "metadata": {
  "kernelspec": {
   "display_name": "Python 3",
   "language": "python",
   "name": "python3"
  },
  "language_info": {
   "name": "python",
   "version": "3"
  }
 },
 "nbformat": 4,
 "nbformat_minor": 5
}
```

- [ ] **Step 2: Run the notebook end to end**

Run: `jupyter nbconvert --to notebook --execute --inplace project3/pipelines/notebooks/pipeline_projeto3_app.ipynb`

If `jupyter` isn't installed: `python3 -m pip install jupyter nbconvert`, then retry. Expected: command exits 0, no cell raises. Open the executed notebook (or re-run `jupyter nbconvert --to script --stdout ...` to inspect) and confirm the first code cell printed `Motor de diagnóstico disponível: False` (expected in this repo today) and the second cell printed two consultas with one example suggestion each.

- [ ] **Step 3: Commit**

```bash
git add project3/pipelines/notebooks/pipeline_projeto3_app.ipynb
git commit -m "docs(p3-app): notebook de demonstração do caminho completo"
```

No further manual verification needed for this task — the executed notebook (Step 2) is itself the evidence it runs end to end.
