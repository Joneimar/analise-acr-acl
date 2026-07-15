import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.data_loader import load_pld, load_tarifas, preparar_serie_pld, preparar_serie_tarifa
from src.models import MODELOS_DISPONIVEIS, backtesting, projetar

st.title("🔮 Modelos de Previsão")
st.caption("Prophet · SARIMAX · Holt-Winters — Backtesting automático e projeção")

df_tarifas = load_tarifas()
df_pld = load_pld()

# --- Configuração ---
with st.sidebar:
    st.header("⚙️ Configuração")
    tipo_serie = st.radio("Série a prever", ["Tarifa TE (ACR)", "PLD (ACL)"])

    if tipo_serie == "Tarifa TE (ACR)":
        agentes = sorted(df_tarifas["SigAgente"].dropna().unique())
        idx_default = agentes.index("CELESC") if "CELESC" in agentes else 0
        agente = st.selectbox("Distribuidora", agentes, index=idx_default, key="prev_agente")

        subgrupos = sorted(df_tarifas[df_tarifas["SigAgente"] == agente]["DscSubGrupo"].dropna().unique())
        idx_sg = subgrupos.index("A4") if "A4" in subgrupos else 0
        subgrupo = st.selectbox("Subgrupo", subgrupos, index=idx_sg, key="prev_subgrupo")

        posto = st.selectbox("Posto Tarifário", ["Ponta", "Fora ponta"], key="prev_posto")
    else:
        submercados = sorted(df_pld["SUBMERCADO"].unique())
        idx_sub = submercados.index("SUDESTE") if "SUDESTE" in submercados else 0
        submercado = st.selectbox("Submercado", submercados, index=idx_sub, key="prev_sub")

    st.divider()
    periodos_prev = st.slider("Meses de projeção", 3, 36, 12)
    modelo_forcar = st.selectbox(
        "Modelo",
        ["Auto (melhor backtesting)"] + list(MODELOS_DISPONIVEIS.keys()),
    )
    periodos_teste = st.slider("Meses de backtesting", 6, 24, 12, help="Janela usada para avaliar modelos")

# --- Preparar série ---
if tipo_serie == "Tarifa TE (ACR)":
    df_serie = preparar_serie_tarifa(df_tarifas, agente, subgrupo, posto)
    titulo_serie = f"TE {posto} — {agente} ({subgrupo})"
    unidade = "R$/MWh"
else:
    df_serie = preparar_serie_pld(df_pld, submercado)
    titulo_serie = f"PLD — {submercado}"
    unidade = "R$/MWh"

if df_serie.empty or len(df_serie) < 24:
    st.warning("Dados insuficientes para modelagem (mínimo 24 meses).")
    st.stop()

st.subheader(f"Série: {titulo_serie}")
st.caption(f"{len(df_serie)} observações · {df_serie['ds'].min():%b/%Y} a {df_serie['ds'].max():%b/%Y}")

# --- Backtesting ---
st.subheader("🏆 Backtesting — Comparação de Modelos")
st.markdown(f"O último **{periodos_teste} meses** são ocultados e cada modelo tenta prever às cegas.")

with st.spinner("Executando backtesting..."):
    df_bt = backtesting(df_serie, periodos_teste)

if df_bt.empty:
    st.info("Série muito curta para backtesting confiável. Usando Prophet como padrão.")
    melhor_modelo = "Prophet"
else:
    st.dataframe(
        df_bt.style.highlight_min(subset=["MAE (R$/MWh)"], color="#d4edda")
            .format({"MAE (R$/MWh)": "{:.2f}", "MAPE (%)": "{:.2f}", "Previsão Média": "{:.2f}", "Real Médio": "{:.2f}"}),
        hide_index=True, use_container_width=True,
    )
    melhor_modelo = df_bt.iloc[0]["Modelo"]
    st.success(f"Melhor modelo: **{melhor_modelo}** (MAE = R$ {df_bt.iloc[0]['MAE (R$/MWh)']:.2f}/MWh)")

st.divider()

# --- Projeção ---
st.subheader(f"📈 Projeção — {periodos_prev} meses")

modelo_usar = melhor_modelo if modelo_forcar == "Auto (melhor backtesting)" else modelo_forcar

with st.spinner(f"Treinando {modelo_usar} na série completa..."):
    df_prev, modelo_usado = projetar(df_serie, periodos_prev, modelo_usar)

st.caption(f"Modelo utilizado: **{modelo_usado}**")

# Gráfico: histórico + projeção
fig = go.Figure()

fig.add_trace(go.Scatter(
    x=df_serie["ds"], y=df_serie["y"],
    mode="lines", name="Histórico", line=dict(color="#333", width=2),
    hovertemplate="%{x|%b/%Y}: R$ %{y:.2f}<extra></extra>",
))

fig.add_trace(go.Scatter(
    x=pd.concat([df_prev["ds"], df_prev["ds"][::-1]]),
    y=pd.concat([df_prev["yhat_upper"], df_prev["yhat_lower"][::-1]]),
    fill="toself", fillcolor="rgba(31,119,180,0.15)",
    line=dict(color="rgba(255,255,255,0)"),
    name="Intervalo de Confiança (95%)",
    hoverinfo="skip",
))

fig.add_trace(go.Scatter(
    x=df_prev["ds"], y=df_prev["yhat"],
    mode="lines+markers", name="Previsão",
    line=dict(color="#1f77b4", width=2, dash="dash"),
    hovertemplate="%{x|%b/%Y}: R$ %{y:.2f}<extra></extra>",
))

fig.update_layout(
    template="plotly_white", height=450,
    yaxis_title=unidade, xaxis_title="",
    hovermode="x unified",
    legend=dict(orientation="h", yanchor="bottom", y=1.02),
    margin=dict(t=30, b=10),
)
st.plotly_chart(fig, use_container_width=True)

# --- Tabela da previsão ---
col_tab, col_stats = st.columns([3, 2])

with col_tab:
    df_display = df_prev.copy()
    df_display["ds"] = df_display["ds"].dt.strftime("%b/%Y")
    df_display.columns = ["Mês", "Previsão", "Limite Inferior", "Limite Superior"]
    st.dataframe(
        df_display.style.format({"Previsão": "R$ {:.2f}", "Limite Inferior": "R$ {:.2f}", "Limite Superior": "R$ {:.2f}"}),
        hide_index=True, use_container_width=True,
    )

with col_stats:
    st.markdown("**Resumo da Projeção**")
    st.metric("Média Projetada", f"R$ {df_prev['yhat'].mean():.2f}/{unidade.split('/')[1]}")
    st.metric("Mínimo Projetado", f"R$ {df_prev['yhat'].min():.2f}")
    st.metric("Máximo Projetado", f"R$ {df_prev['yhat'].max():.2f}")

    tendencia = "alta" if df_prev["yhat"].iloc[-1] > df_prev["yhat"].iloc[0] else "baixa"
    var_pct = (df_prev["yhat"].iloc[-1] / df_prev["yhat"].iloc[0] - 1) * 100
    st.metric("Tendência", f"{'📈' if tendencia == 'alta' else '📉'} {var_pct:+.1f}%")

# Export
csv = df_prev.to_csv(index=False).encode("utf-8")
st.download_button("⬇️ Exportar Projeção (CSV)", data=csv, file_name=f"previsao_{modelo_usado.lower()}.csv", mime="text/csv")
