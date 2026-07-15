import sys
from pathlib import Path

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.data_loader import load_bandeiras, load_consumo_ambientes, load_pld, load_tarifas

st.title("⚡ Análise dos Ambientes de Contratação de Energia")
st.markdown(
    """
    Dashboard analítico para estudo comparativo entre o **Ambiente de Contratação Regulada (ACR)**
    e o **Ambiente de Contratação Livre (ACL)** do setor elétrico brasileiro, com dados históricos
    e modelos de previsão.
    """
)

st.divider()

df_consumo = load_consumo_ambientes()
df_pld = load_pld()
df_bandeiras = load_bandeiras()
df_tarifas = load_tarifas()

# --- KPIs ---
col1, col2, col3, col4 = st.columns(4)

ultimo_consumo = df_consumo.iloc[-1]
col1.metric("Participação ACL", f"{ultimo_consumo['percentual_livre(%)']:.1f}%", help="Último mês disponível")
col2.metric("Participação ACR", f"{ultimo_consumo['percentual_cativo(%)']:.1f}%", help="Último mês disponível")

pld_se = df_pld[df_pld["SUBMERCADO"] == "SUDESTE"].iloc[-1]["PLD_MEDIA_MES"]
col3.metric("PLD Sudeste (último)", f"R$ {pld_se:.2f}/MWh")

bandeira_atual = df_bandeiras.iloc[-1]
col4.metric("Bandeira Atual", bandeira_atual["NomBandeiraAcionada"])

st.divider()

# --- Evolução ACR vs ACL ---
st.subheader("Evolução da Participação ACR × ACL")

fig_part = go.Figure()
fig_part.add_trace(go.Scatter(
    x=df_consumo["data"], y=df_consumo["percentual_cativo(%)"],
    mode="lines", name="ACR (Cativo)", fill="tozeroy",
    line=dict(color="#d62728"),
))
fig_part.add_trace(go.Scatter(
    x=df_consumo["data"], y=df_consumo["percentual_livre(%)"],
    mode="lines", name="ACL (Livre)", fill="tozeroy",
    line=dict(color="#1f77b4"),
))
fig_part.update_layout(
    template="plotly_white", height=400,
    yaxis_title="Participação (%)", xaxis_title="",
    hovermode="x unified",
    legend=dict(orientation="h", yanchor="bottom", y=1.02),
    margin=dict(t=30, b=10),
)
st.plotly_chart(fig_part, use_container_width=True)

# --- Consumo absoluto ---
st.subheader("Consumo Mensal por Ambiente (MWh)")

fig_abs = go.Figure()
fig_abs.add_trace(go.Bar(
    x=df_consumo["data"], y=df_consumo["cativo(MWh)"],
    name="ACR (Cativo)", marker_color="#d62728", opacity=0.8,
))
fig_abs.add_trace(go.Bar(
    x=df_consumo["data"], y=df_consumo["livre(MWh)"],
    name="ACL (Livre)", marker_color="#1f77b4", opacity=0.8,
))
fig_abs.update_layout(
    barmode="stack", template="plotly_white", height=400,
    yaxis_title="Consumo (MWh)", xaxis_title="",
    hovermode="x unified",
    legend=dict(orientation="h", yanchor="bottom", y=1.02),
    margin=dict(t=30, b=10),
)
st.plotly_chart(fig_abs, use_container_width=True)

# --- Contexto regulatório ---
with st.expander("ℹ️ Sobre os Ambientes de Contratação"):
    st.markdown("""
    **ACR (Ambiente de Contratação Regulada)**
    - Consumidores cativos, atendidos por distribuidoras
    - Tarifas definidas pela ANEEL (homologadas via processos de revisão/reajuste)
    - Componentes: TE (Tarifa de Energia) + TUSD (Tarifa de Uso do Sistema de Distribuição)
    - Custos adicionais: ICMS, PIS/COFINS, Bandeiras Tarifárias

    **ACL (Ambiente de Contratação Livre)**
    - Consumidores livres (≥ 500 kW) negociam energia diretamente
    - Preço de referência: PLD (Preço de Liquidação das Diferenças), calculado pela CCEE
    - Maior previsibilidade de custos via contratos bilaterais
    - Desde 2024: abertura para consumidores de alta tensão (Grupo A) com qualquer demanda
    """)
