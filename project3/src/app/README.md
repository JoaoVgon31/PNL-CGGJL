# Aplicação de diagnóstico diferencial — Etapa 7 (Frente E, João)

Interface Streamlit onde o usuário digita sintomas e achados e recebe diagnósticos sugeridos por
`sugerir()` (Frente D), com os casos de origem de cada sugestão. Para cada caso de origem, a visão
principal é a lista legível de achados com o trecho do relato que os sustenta; o subgrafo técnico
fica atrás do detalhe opcional "Ver estrutura técnica".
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
- `evidencias.evidencias_legiveis(nodes, edges) -> list[dict]`: para cada aresta com evidência,
  `{tipo, rotulo, trecho}` do nó-alvo relacionado.
- `evidencias.montar_dot(nodes, edges) -> str`: string Graphviz DOT para `st.graphviz_chart`.
- `exemplos.carregar_exemplo(case_id) -> dict | None`: nós, arestas, `article_id` e `case_text` de
  um caso de teste, para popular o formulário.

## Resultados

Sem métricas próprias — a comparação entre sistemas de diagnóstico é produzida pela Frente C em
`project3/data/resultados/diagnostico.csv` quando disponível.

## Limitações

- Sem a Frente D disponível, a aplicação só mostra uma sugestão de exemplo fixa — útil para
  revisar a interface, não para avaliar qualidade.
- A entrada em texto livre não usa NLP: cada linha vira um achado tipo Sintoma (`Symptom` no
  esquema enviado ao motor), que o usuário pode reclassificar na tabela antes de enviar.
- Sem publicação externa (Hugging Face Spaces etc.) por enquanto — só execução local.
