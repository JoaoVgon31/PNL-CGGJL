# Visualizador de Grafos — `project1`

Site estático (HTML/JS puro + [Cytoscape.js](https://js.cytoscape.org/), vendorizado
em `vendor/cytoscape.min.js`, sem CDN nem bundler) que mostra o grafo de conhecimento
de cada caso da amostra: o grafo combinado final e o grafo de cada estratégia isolada
(tokenização, stopwords, dicionários, sintagmas, normalização).

## Rodar localmente

Precisa dos dados gerados em `data/` primeiro (não são commitados — ver `.gitignore`):

```bash
python3 ../tools/export_graph_data.py   # a partir de project1/visualizer/
cd .. && python3 -m http.server 8000 --directory visualizer
```

Abra `http://localhost:8000/`.

## Como os dados chegam aqui

`tools/export_graph_data.py` lê `data/processed/` (grafo combinado) e cada
`src/<estrategia>/output/` (grafo por estratégia), casando pelo `case_id`, e escreve
um JSON por caso + `manifest.json` em `visualizer/data/`. Roda sozinho a cada push
relevante via `.github/workflows/deploy-visualizer.yml`; localmente, rode manualmente
como acima sempre que quiser ver dados atualizados.

Também lê `project2/data/grafo/` (saída de `project2/src/montagem/montagem.py`), caso exista,
expondo-a como a aba "Projeto 2". Quando um caso tem tanto esse grafo quanto o grafo combinado do
Projeto 1, o combinado passa a aparecer com o rótulo "Projeto 1" no lugar de "Combinado" (mesmo
grafo, renomeado, não duplicado) para facilitar a comparação lado a lado — casos sem grafo do
Projeto 2 continuam mostrando "Combinado" normalmente. Todos os casos gerados pela montagem do Projeto 2 estão versionados em `project2/data/grafo/`, permitindo a alternância e comparação direta entre "Projeto 1" e "Projeto 2" para cada caso clínico no site publicado.

Também lê `project3/data/processed/grafo/aluno/` (saída do modelo aluno do Projeto 3, gerada por
`project3/src/dados/grafo_corpus.py` no mesmo contrato), caso exista, expondo-a como a aba
"Projeto 3" — sem nenhum alias ou substituição: ela aparece ao lado de "Projeto 1"/"Projeto 2"
quando presente (ou só ao lado de "Combinado", se um caso tiver Projeto 3 sem Projeto 2), e
sozinha nos casos fora da amostra original de 56. Diferente de `project2/data/grafo/`, esse
diretório está dentro de `project3/data/processed/`, que o `.gitignore` da raiz ignora por
inteiro — então, além de gerar o grafo, commitá-lo exige que a Frente A do Projeto 3 (dona de
`project3/src/dados/`) adicione antes uma exceção no `.gitignore` para `grafo/aluno/`. Até isso
acontecer, nenhuma aba "Projeto 3" aparece em nenhum caso.

O leitor compartilhado `tools/graph_csv.py` aceita tanto os atributos legados `chave=valor`
quanto objetos JSON com valores string. O serializador da tokenização e da montagem P2 usa
JSON quando texto como `CT; p=0.05` tornaria o formato legado ambíguo.

## `case_texts.csv`

A gaveta de detalhes mostra o `case_text` completo com o trecho de evidência
destacado. Como `sample/` não é versionado, esse texto vem de
`project1/data/case_texts.csv` (`case_id`, `case_text`), um recorte comitado
especificamente para isso. Se a amostra local mudar (novos casos, texto corrigido),
regenere e recommite:

```bash
python3 ../tools/generate_case_texts.py   # a partir de project1/visualizer/, precisa de sample/cases.csv local
```

## Habilitar o GitHub Pages (uma vez, manual)

Em Settings → Pages do repositório, em "Build and deployment", escolha
**Source: GitHub Actions**. Depois disso, todo push em `main` que toque
`project1/data/**`, `project1/src/*/output/**`, `project1/visualizer/**` ou
`project1/tools/**` publica o site automaticamente (ver o workflow
`deploy-visualizer.yml`).
