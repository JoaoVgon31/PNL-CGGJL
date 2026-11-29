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
# Só para exibir as evidências dos casos de origem: cobre todos os tipos de nó do esquema P2.
# Separado do TIPO_PT de propósito — os valores do TIPO_PT alimentam o seletor da tabela, onde o
# médico só deve poder escolher os tipos que fazem sentido como achado de consulta.
TIPO_NO_PT = {
    "Symptom": "Sintoma", "Finding": "Achado clínico", "ExamResult": "Resultado de exame",
    "Diagnosis": "Diagnóstico", "Exam": "Exame", "Outcome": "Desfecho",
    "Treatment": "Tratamento", "Medication": "Medicamento", "History": "História",
    "AnatomicalSite": "Local anatômico", "Site": "Local anatômico",
    "Concept": "Conceito", "Patient": "Paciente",
}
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
        "type": st.column_config.SelectboxColumn(label="Tipo", options=list(TIPO_PT.values())),
        "label": st.column_config.TextColumn(label="Achado"),
        "mesh": None,
        "polarity": st.column_config.SelectboxColumn(label="Status", options=list(POLARIDADE_PT.values())),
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
                tipo_pt = TIPO_NO_PT.get(item["tipo"], item["tipo"])
                st.write(f"**{tipo_pt}:** {item['rotulo']}")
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
