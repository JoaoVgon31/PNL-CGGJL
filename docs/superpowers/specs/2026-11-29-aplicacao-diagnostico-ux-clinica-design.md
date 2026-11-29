# Design — Linguagem clínica e evidência legível na aplicação de diagnóstico

> Depende da aplicação já implementada em `docs/superpowers/plans/2026-11-28-aplicacao-diagnostico.md`
> (e do fix wave da revisão final, já mergeado nesta branch). Não muda nenhum contrato consumido das
> Frentes B/C/D — é só uma reformulação de conteúdo/apresentação em `project3/src/app/app.py` e uma
> adição pequena em `project3/src/app/evidencias.py`.

## Objetivo

Hoje a interface fala a língua do esquema de dados e do projeto, não a língua de quem a usaria de
verdade: um médico ou profissional de saúde. Esta mudança troca jargão interno ("Frente D") e
vocabulário bruto do esquema (`Symptom`, `present`/`absent`, nomes de sistema como `rag_grafo_p2`)
por linguagem clínica em português, e reorganiza a evidência de cada caso de origem para que uma
explicação legível venha antes do detalhe técnico (grafo), não no lugar dele.

## Estado atual (o que existe e o que muda)

- `project3/src/app/adaptadores.py`: `SUGESTAO_EXEMPLO["rotulo"]` cita "Frente D" — nome de equipe
  do projeto acadêmico, sem significado para o usuário final. **Muda.**
- `project3/src/app/app.py`: o aviso de fallback (`st.warning` quando `not motor_disponivel()`)
  também cita "Frente D". **Muda.**
- `project3/src/app/app.py`: a tabela editável (`st.data_editor`) usa `Symptom`/`Finding`/
  `ExamResult` e `present`/`absent` diretamente nos dropdowns — são os valores literais do esquema
  de dados (`project1/docs/02-esquema-grafo.md`), em inglês. **Muda: mostrados e editados em
  português, convertidos de volta ao esquema só na hora de montar a consulta.**
- `project3/src/app/app.py`: por caso de origem, a primeira coisa mostrada é o `st.graphviz_chart`
  técnico (rótulos como `Symptom: febre`, arestas `HAS_SYMPTOM`), com os trechos de
  `evidence_text` listados soltos depois, sem dizer a qual achado cada trecho pertence. **Muda:
  uma lista legível (achado + trecho) vira a visão principal; o grafo vira detalhe opcional.**
- `project3/src/app/evidencias.py`: `trechos_de_evidencia(edges) -> list[str]` devolve só os
  textos, sem o nó relacionado — **não muda** (o notebook de demonstração a usa diretamente); uma
  nova função é adicionada ao lado dela.
- `project3/src/app/app.py`: a seção "Comparar outros sistemas" mostra os nomes internos
  (`grafo`, `llm`, `rag_texto`, `rag_grafo_p2`) como subtítulo de cada bloco. **Muda: só o rótulo
  exibido** — o valor passado em `sistema=` para `sugerir_seguro()` continua em inglês, é o
  contrato real da Frente D.
- O score numérico (`score {valor:.2f}`) e a posição/visibilidade da seção "Comparar outros
  sistemas" **não mudam** — decisão already tomada no brainstorming: o público real (médico) e o
  uso acadêmico do projeto justificam manter os dois como estão.

## Mudanças propostas

### 1. Remover "Frente D" de todo texto visível

`project3/src/app/adaptadores.py`:
```python
SUGESTAO_EXEMPLO: dict = {
    "rotulo": "Exemplo — sistema de busca ainda não configurado neste ambiente",
    "mesh": "", "score": 1.0, "casos_fonte": (),
}
```

`project3/src/app/app.py`, o aviso de fallback:
```python
if not motor_disponivel():
    st.warning(
        "O sistema de busca de diagnósticos ainda não está configurado neste ambiente — "
        "mostrando um exemplo."
    )
```

A mensagem de `_avisar_se_o_motor_falhou()` (que expõe `adaptadores.ultimo_erro()`, uma string de
exceção Python crua) não muda — é mensagem de erro técnico de fallback, não vocabulário de
produto; ver "Fora de escopo".

### 2. Vocabulário clínico — tradução bidirecional em `app.py`

```python
TIPO_PT = {"Symptom": "Sintoma", "Finding": "Achado clínico", "ExamResult": "Resultado de exame"}
TIPO_EN = {v: k for k, v in TIPO_PT.items()}
POLARIDADE_PT = {"present": "Presente", "absent": "Ausente"}
POLARIDADE_EN = {v: k for k, v in POLARIDADE_PT.items()}
```

Os dropdowns do `st.data_editor` passam a usar `list(TIPO_PT.values())` /
`list(POLARIDADE_PT.values())`. O `st.session_state.achados` passa a **armazenar os valores em
português** — é o que o médico vê e edita diretamente, sem uma coluna "técnica" escondida. Dois
pontos de conversão ficam necessários:

- Ao montar a consulta para `sugerir_seguro()` (ambos os call sites — "Sugerir diagnósticos" e
  "Comparar outros sistemas"), os registros da tabela passam por uma função que traduz de volta
  para os valores do esquema antes de sair de `app.py`:
  ```python
  def _para_consulta_em_ingles(achados: pd.DataFrame) -> list[dict]:
      registros = achados.to_dict("records")
      return [
          {**r, "type": TIPO_EN.get(r.get("type"), r.get("type")),
           "polarity": POLARIDADE_EN.get(r.get("polarity"), r.get("polarity"))}
          for r in registros
      ]
  ```
  (`**r` preserva `mesh` sem alteração — não reabre o Fix 4 do fix wave anterior.)
- Ao carregar um caso de exemplo, `montar_consulta_segura(...)` devolve registros com `type`/
  `polarity` em inglês (contrato real da Frente D); antes de colocar no `DataFrame` exibido, passam
  pela tradução inversa:
  ```python
  def _para_exibicao_em_portugues(consulta: list[dict]) -> list[dict]:
      return [
          {**item, "type": TIPO_PT.get(item.get("type"), item.get("type")),
           "polarity": POLARIDADE_PT.get(item.get("polarity"), item.get("polarity"))}
          for item in consulta
      ]
  ```
- A linha "Adicionar linhas à lista" (texto livre → achado `Symptom`/`present`) passa a construir
  a linha já em português (`"type": "Sintoma", "polarity": "Presente"`), sem precisar de tradução
  nesse ponto.

Um valor fora dos dois dicionários (não deveria acontecer via dropdown, mas o `.get(valor, valor)`
é defensivo) passa adiante sem quebrar — na pior hipótese, o esquema recebe algo inesperado, que
`sugerir_seguro()` já trata via try/except (fix da revisão final anterior).

### 3. Lista de evidências legível (nova função em `evidencias.py` + consumo em `app.py`)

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

`trechos_de_evidencia` (já existente) não muda nem é removida — o notebook de demonstração
(`pipeline_projeto3_app.ipynb`) a chama diretamente e continua funcionando igual.

Em `app.py`, por caso de origem, a ordem de exibição muda de "grafo primeiro, trechos soltos
depois" para "lista legível primeiro, grafo depois, colapsado":
```python
legiveis = evidencias_legiveis(nodes, edges)
if not legiveis:
    st.write("Sem evidências textuais para este caso.")
for item in legiveis:
    tipo_pt = TIPO_PT.get(item["tipo"], item["tipo"])
    st.write(f"**{tipo_pt} relatado:** {item['rotulo']}")
    st.caption(f"Trecho: “{item['trecho']}”")
with st.expander("Ver estrutura técnica"):
    st.graphviz_chart(montar_dot(nodes, edges))
```

### 4. Nomes de sistema amigáveis na comparação

```python
SISTEMA_PT = {
    "grafo": "Votação por casos parecidos (sem IA generativa)",
    "llm": "Resposta só de memória (sem busca)",
    "rag_texto": "Busca por texto dos casos",
    "rag_grafo_p2": "Busca no grafo do Projeto 2",
}
```
Usado só no `st.subheader(SISTEMA_PT.get(sistema, sistema))` dentro do loop de
`SISTEMAS_EXTRA` — o valor passado em `sistema=` para `sugerir_seguro()` continua sendo a chave em
inglês (`"grafo"`, `"llm"`, etc.), que é o contrato real da Frente D.

## Erros e casos de borda

- Tipo/polaridade fora dos dicionários de tradução: `.get(valor, valor)` passa o valor original
  adiante, nunca quebra a conversão.
- Caso de origem sem nenhuma aresta com `evidence_text`: `evidencias_legiveis` devolve `[]`; a tela
  mostra "Sem evidências textuais para este caso." em vez de nada ou de um grafo vazio.
- Aresta com `evidence_text` cujo `target_id` não existe em `nodes` (dado malformado vindo de uma
  frente upstream): ignorada silenciosamente — mesmo padrão de tolerância que o resto do módulo já
  usa para grafo ausente/caso ausente.

## Testes

- `evidencias_legiveis`: testes unitários com fixtures de nós/arestas (mesmo padrão de
  `test_evidencias.py`): aresta com evidência e nó-alvo existente; aresta sem `evidence_text`
  (ignorada); aresta com `target_id` inexistente (ignorada, não quebra).
- Tradução PT↔EN: testes unitários de `_para_consulta_em_ingles`/`_para_exibicao_em_portugues`
  confirmando que `mesh` sobrevive ao round-trip e que um valor desconhecido passa inalterado.
- `AppComFrenteDPresenteTests` (teste de integração já existente) ganha uma asserção extra:
  nenhuma ocorrência da string "Frente D" aparece em nenhum elemento de texto renderizado
  (varredura simples sobre `at.warning`/`at.markdown`/`at.caption`/etc.), e a consulta que chega
  no `sugerir` fake tem `type`/`polarity` em inglês mesmo com a tabela exibida em português.

## Fora de escopo

- Traduzir ou suavizar a mensagem de `ultimo_erro()` (string de exceção Python crua no aviso de
  falha do motor) — é mensagem de erro técnico de fallback, não vocabulário de produto; fica para
  um spec futuro se vier a importar.
- Mudar o formato do score (`score {valor:.2f}`) — decisão já tomada no brainstorming: mantém como
  está.
- Mudar a posição, visibilidade ou comportamento da seção "Comparar outros sistemas" — decisão já
  tomada no brainstorming: mantém onde está, só traduz os rótulos.
- Qualquer mudança em `project3/src/diagnostico`, `project3/src/normalizacao` ou
  `project3/src/llm` — a aplicação continua consumindo os mesmos contratos documentados.
- Traduzir o rótulo do diagnóstico em si (ex.: "Endocardite") ou o termo preferido do MeSH — isso
  vem de fora (LLM/motor real), a Frente E não controla esse texto.
