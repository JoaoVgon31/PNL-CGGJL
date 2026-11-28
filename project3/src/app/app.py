"""Aplicação Streamlit de diagnóstico diferencial — Etapa 7 (Frente E, João)."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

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
