# Design — Aplicação de diagnóstico diferencial (Frente E, João)

> Depende dos contratos documentados em `project3/docs/tarefas.md` (seção "Frente D") e
> `project3/docs/vazamento-de-dados.md`. Não é uma mudança de pipeline de extração, normalização
> ou diagnóstico — só da interface que um humano usa para consultar `sugerir()`, e do notebook que
> demonstra o caminho completo.

## Objetivo

Uma aplicação Streamlit (`project3/src/app/`) onde o usuário digita sintomas e achados, marca os
negados, e recebe até 5 diagnósticos sugeridos por `sugerir()` (Frente D), com os casos de origem
de cada sugestão — subgrafo e trecho de evidência — e um botão para carregar um caso de teste já
pronto. Mais um notebook de demonstração em `project3/pipelines/notebooks/`.

## Estado atual (contratos reais, lidos nas branches abertas)

Nenhuma das três frentes que a aplicação consome está mergeada em `main` ainda (PRs #52, #53, #56
abertas). Os contratos abaixo foram lidos diretamente dessas branches, não inferidos do
`tarefas.md`:

**Frente D** (`project3/src/diagnostico`, branch `feat/issue-50-diagnostico`):

```python
@dataclass(frozen=True)
class Sugestao:
    rotulo: str
    mesh: str
    score: float
    casos_fonte: tuple[str, ...]   # case_ids que justificam a sugestão

def montar_consulta(nodes: list[dict], edges: list[dict]) -> list[dict]:
    """Devolve itens {type, label, mesh, polarity}, só Symptom/Finding/ExamResult,
    descartando o que vazaria o diagnóstico (ver vazamento-de-dados.md)."""

def sugerir(
    consulta: list[dict], k: int = 5, sistema: str = "rag_grafo",
    excluir_artigos: set[str] | None = None,
) -> list[Sugestao]: ...

SISTEMAS = ("grafo", "llm", "rag_texto", "rag_grafo", "rag_grafo_p2")
```

- `GRAFOS = project3/data/processed/grafo/aluno`, `GRAFOS_P2 = project2/data/grafo` — o `Motor`
  usa `aluno` quando existe, senão cai para o P2. A aplicação reusa a mesma precedência para achar
  o grafo de um `case_id` fonte (não precisa importar `diagnostico` para isso — é só resolver qual
  dos dois diretórios tem `<case_id>-nodes.csv`).
- `DIVISOES = project3/data/divisoes.csv` (já commitado pela Frente A, `fonte, case_id,
  article_id, particao`).

**Contrato de grafo (P1/P2, já estável em `main`):** toda aresta carrega `evidence_text` como
atributo (`project1/docs/02-esquema-grafo.md`), lido por `project1.tools.graph_csv.read_edges_csv`
— já existe, não depende de nenhuma frente do P3.

**Frente B** (`project3/src/llm`, branch `feat/p3-frente-b-professor-aluno`): cliente `chamar()`
usado internamente por `sugerir()` nos sistemas que chamam LLM — a aplicação nunca chama `chamar()`
diretamente, só via `sugerir()`.

**Frente C** (`project3/src/normalizacao`, branch `feat/p3-normalizacao`): `normalizar()` usado
internamente por `sugerir()` para os códigos MeSH das sugestões — idem, consumido indiretamente.

## Bloqueio de dados encontrado

Como nenhuma das três frentes está em `main`, `from project3.src.diagnostico import sugerir` falha
com `ModuleNotFoundError` hoje. Seguindo a regra 10 do `tarefas.md` ("não bloqueie ninguém... use
uma função falsa com resposta fixa"), a aplicação não depende de nenhuma delas estar mergeada para
ser desenvolvida e testada: um módulo de adaptação isola o import com fallback (seção
"Arquitetura"). Quando a Frente D mergear, nenhuma mudança de código é necessária — só o import
passa a resolver de verdade.

## Arquitetura

```
project3/
├── src/app/
│   ├── __init__.py
│   ├── adaptadores.py     # sugerir_seguro(), montar_consulta_segura(), motor_disponivel()
│   ├── evidencias.py      # subgrafo (DOT) + evidence_text de um case_id de origem
│   ├── exemplos.py        # casos da partição "teste" para "carregar caso de exemplo"
│   ├── app.py             # entrypoint Streamlit
│   ├── README.md
│   ├── requirements.txt
│   └── tests/
│       ├── __init__.py
│       ├── test_adaptadores.py
│       └── test_evidencias.py
└── pipelines/notebooks/
    └── pipeline_projeto3_app.ipynb
```

### `adaptadores.py`

```python
def motor_disponivel() -> bool: ...
    # tenta "from project3.src.diagnostico import sugerir, montar_consulta" uma vez,
    # guarda o resultado (sucesso ou ImportError) — não tenta de novo a cada rerun do Streamlit.

def sugerir_seguro(consulta, k=5, sistema="rag_grafo", excluir_artigos=None) -> list[dict]:
    # se motor_disponivel(): delega para sugerir() real, devolve [{"rotulo", "mesh", "score",
    #   "casos_fonte"}, ...] (dataclass -> dict, para não vazar o tipo de Frente D para app.py).
    # senão: devolve uma lista fixa de um item de exemplo, com casos_fonte=() (nenhum caso de
    #   origem real para mostrar) e um aviso que app.py exibe.

def montar_consulta_segura(nodes, edges) -> list[dict]:
    # idem: delega para montar_consulta() real, ou [] se indisponível.
```

A troca por uma função falsa em teste segue o mesmo padrão já usado no cliente LLM
(`chamar(..., provedor=funcao)`): os testes de `adaptadores.py` injetam `sugerir`/`montar_consulta`
falsos via parâmetro, não via monkeypatch de import.

### `evidencias.py`

```python
def grafo_do_caso(case_id: str, *, grafos=GRAFOS, grafos_p2=GRAFOS_P2) -> tuple[list[dict], list[dict]] | None:
    """Lê <case_id>-{nodes,edges}.csv de `grafos` (aluno), senão de `grafos_p2`. None se não achar em nenhum."""

def montar_dot(nodes: list[dict], edges: list[dict]) -> str:
    """String Graphviz DOT: um nó por node_id (rótulo = type: label), uma aresta por edge_id
    (rótulo = relation). Entrada direta de st.graphviz_chart — sem dependência de Cytoscape."""

def trechos_de_evidencia(edges: list[dict]) -> list[str]:
    """evidence_text de cada aresta que tiver esse atributo não vazio, na ordem do CSV."""
```

`GRAFOS`/`GRAFOS_P2` são os mesmos caminhos (`project3/data/processed/grafo/aluno`,
`project2/data/grafo`) que a Frente D usa — redeclarados aqui como constantes de módulo, não
importados de `diagnostico.dados`, porque são só dois `Path` e isso evita acoplar a leitura de
grafo (que não depende de nenhuma frente do P3) ao import frágil do motor inteiro.

### `exemplos.py`

```python
def casos_de_teste(divisoes=DIVISOES) -> list[str]:
    """case_ids com particao == "teste" em divisoes.csv (já commitado pela Frente A)."""

def carregar_exemplo(case_id: str) -> dict:
    """{"nodes": [...], "edges": [...], "article_id": "...", "case_text": "..."} para popular
    o formulário e o excluir_artigos da consulta. Lê o grafo via evidencias.grafo_do_caso() e o
    texto via project2.src.comum.iter_registros do corpus padrão."""
```

### `app.py` (fluxo da interface)

1. **Entrada:** `st.text_area` (um achado por linha) alimenta um `st.data_editor` com colunas
   `type` (`Symptom`/`Finding`/`ExamResult`), `label`, `polarity` (`present`/`absent`) — editável
   linha a linha antes de confirmar. Botão **"Carregar caso de exemplo"** (desabilitado com aviso
   se `exemplos.casos_de_teste()` vier vazio ou `motor_disponivel()` for falso) escolhe um
   `case_id` ao acaso da partição `teste`, chama `carregar_exemplo`, popula o editor com
   `montar_consulta_segura(nodes, edges)` e guarda `article_id` em `st.session_state` para a
   exclusão de vazamento.
2. **Sugestão:** botão "Sugerir diagnósticos" monta `consulta` a partir das linhas do editor e
   chama `sugerir_seguro(consulta, k=5, sistema="rag_grafo", excluir_artigos={article_id} if
   article_id else None)`. Um `st.expander("Comparar outros sistemas")` fechado por padrão, só
   quando aberto, roda os 4 sistemas restantes (`grafo`, `llm`, `rag_texto`, `rag_grafo_p2`) e
   mostra as listas lado a lado — isola o custo extra de LLM/busca do caminho padrão.
3. **Resultado:** um `st.expander` por `Sugestao` (rótulo, mesh, score). Dentro, para cada
   `case_id` em `casos_fonte`: `evidencias.grafo_do_caso` + `montar_dot` → `st.graphviz_chart`;
   `trechos_de_evidencia` → lista de citações; e o `case_text` completo do caso (mesma fonte que
   `exemplos.carregar_exemplo` usa) num `st.expander` colapsado, sem grifo inline dos offsets —
   decisão do brainstorming: evita reimplementar o highlighting por `char_start`/`char_end` que o
   visualizador do P1/P2 já faz; aqui a evidência é a lista de `evidence_text`, não o grifo no
   texto corrido.

### Notebook (`pipelines/notebooks/pipeline_projeto3_app.ipynb`)

Roda `sugerir_seguro()` em 2-3 consultas de exemplo fixas (não interativo), usando o cache de LLM
em disco (mesma convenção do cliente LLM) para não exigir `P3_LLM_API_KEY` em quem só quer ler o
notebook — se o cache não tiver a resposta e não houver chave, a célula mostra isso como resultado
esperado, não como erro.

## Erros e casos de borda

- **Nenhuma frente mergeada ainda:** `sugerir_seguro`/`montar_consulta_segura` caem no fallback;
  `app.py` mostra um aviso fixo ("motor de diagnóstico ainda não disponível — Frente D") no lugar
  de travar. O fallback nunca finge ter uma fonte real: `casos_fonte=()`.
- **Caso de exemplo sem `article_id` resolvido:** `excluir_artigos` fica `None`; a interface avisa
  explicitamente que a exclusão de vazamento não pôde ser aplicada — nunca falha silenciosamente a
  regra 2 de `vazamento-de-dados.md`.
- **Caso de origem (`casos_fonte`) sem grafo do aluno:** `grafo_do_caso` cai para `GRAFOS_P2`,
  mesma precedência do `Motor`. Se não achar em nenhum dos dois, a aplicação mostra "grafo
  indisponível para este caso" em vez de quebrar a renderização dos outros resultados.
- **`casos_de_teste()` vazio** (divisões ainda não geradas no ambiente local): botão "Carregar caso
  de exemplo" fica desabilitado com essa explicação, resto da aplicação funciona normalmente com
  entrada manual.

## Testes

- `adaptadores.py` e `evidencias.py` são Python puro, testável com `unittest` e dependências
  injetadas (nenhuma chamada de rede nem de LLM nos testes) — fixtures de CSV temporárias para
  `evidencias.py`, dataclasses/dicts falsos para `adaptadores.py`.
- `app.py` ganha um teste de fumaça automatizado via `streamlit.testing.v1.AppTest` (roda o script
  sem navegador, inspeciona avisos/botões/expanders) — descoberto durante o planejamento como
  viável e sem dependência de rede; verificado diretamente contra uma instância real do `AppTest`
  antes de escrever o plano. Isso não substitui a verificação manual: rodar `streamlit run
  project3/src/app/app.py` localmente antes de considerar a tarefa concluída, incluindo o fallback
  (sem as três frentes disponíveis) e, se possível, com elas presentes.
- Notebook: verificação manual de que roda do início ao fim localmente.

## Fora de escopo

- Publicar em Hugging Face Spaces ou qualquer outro serviço externo — só execução local por
  agora, com o comando documentado no README do módulo.
- Grifo inline de `evidence_text` dentro do `case_text` por offset exato (`char_start`/`char_end`)
  — mostra os trechos como lista, não como highlighting no texto corrido.
- Qualquer mudança em `project3/src/diagnostico`, `project3/src/normalizacao` ou
  `project3/src/llm` — a aplicação só consome os contratos documentados acima.
- Expor seletor de modelo de LLM ou de embeddings na interface — esses parâmetros são
  configuração de ambiente das outras frentes (`P3_LLM_MODELO`, `P3_DIAGNOSTICO_EMBEDDINGS`), não
  algo que o usuário final da aplicação de diagnóstico deva escolher.
