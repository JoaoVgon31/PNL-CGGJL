# Avaliação da extração — Etapa 6 (Frente A, George)

Consolida a comparação entre `regras_p1`, `p2`, `professor` e `aluno` sobre o gabarito do P2 (`gold_p2`) e a partição `teste` do MACCROBAT (`maccrobat_teste`), reusando `project2.src.avaliacao.avaliar` e registrando alucinações, tempo e custo por caso.

## Como rodar

```bash
python -m project3.src.avaliacao.extracao avaliar
python -m unittest discover -s project3/tests -v
```

## Entradas e saídas

| Arquivo | Entrada/Saída | Colunas | Versionado? |
|---|---|---|---|
| `project2/data/gold/{mencoes,relacoes}.csv` | Entrada | contrato gold P2 | Sim |
| `project3/data/interim/maccrobat/mencoes.csv` | Entrada | [menções tipadas](../../docs/tarefas.md#menções-tipadas-contrato-de-project2datamencoes_tipadascsv) | Não |
| `project3/data/divisoes.csv` | Entrada | `fonte, case_id, article_id, particao` | Sim |
| `project3/data/interim/{professor,aluno}/mencoes_tipadas.csv` | Entrada | contrato de menções tipadas (Frente B) | Sim |
| `project3/data/resultados/extracao.csv` | Saída | métricas de menções, tipos, polaridade, relações, grafo + `alucinacoes`, `segundos_por_caso`, `custo_usd_por_caso` | Sim |

## API

- `extracao.avaliar_extracao(sistemas=None, ..., saida=...) -> list[dict]`: executa a avaliação completa e grava `extracao.csv`.
- `extracao.sistemas_padrao(raiz=REPO) -> list[SistemaConfig]`: retorna as configurações padrão de `regras_p1`, `p2`, `professor` e `aluno`.

## Resultados

- Comparação em [extracao.csv](../../data/resultados/extracao.csv) (`gold_p2`, 8 casos, 224 menções; exato / sobreposição):
  - `regras_p1`: F1 menções `0.1742` / `0.3345`; F1 relações `0.1032` / `0.3016`; `85` nós, `87` arestas; `0` alucinações.
  - `p2`: F1 menções `0.0952` / `0.2063`; F1 relações `0.0909` / `0.2000`; `44` nós, `35` arestas; `0` alucinações.
  - `professor`: F1 menções `0.6053` / `0.6469`; F1 relações `0.3398` / `0.3785`; `415` nós, `501` arestas; `19.40 s/caso`, `US$ 0.0366/caso`.
  - `aluno`: F1 menções `0.5766` / `0.6456`; F1 relações `0.3417` / `0.3750`; `410` nós, `503` arestas; `0.126 s/caso`, `US$ 0.00/caso`.
- Em `maccrobat_teste` (30 casos): `aluno` atingiu F1 menções `0.5919` (exato) / `0.8528` (sobreposição) e F1 `absent` `0.8718`.

## Limitações

- `grafo_pct_mesh` fica em `0.0000` para `professor` e `aluno` até a normalização MeSH (Frente C) preencher a coluna `mesh` antes da montagem.
- Em `maccrobat_teste`, relações ficam vazias porque o MACCROBAT não possui anotações equivalentes; além disso, o MACCROBAT separa modificadores anatômicos (ex.: `"abdominal pain"`) e não distingue `Finding` de `Symptom`, pelo que convém destacar o F1 por sobreposição nessa base.
