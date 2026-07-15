import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.data_loader import load_pld

st.title("📈 ACL — Preço de Liquidação das Diferenças (PLD)")
st.caption("Dados: CCEE · Média mensal por submercado (2001–2026)")

df_pld = load_pld()

SUBMERCADOS = sorted(df_pld["SUBMERCADO"].unique())
CORES_SUB = {"SUDESTE": "#1f77b4", "SUL": "#2ca02c", "NORDESTE": "#ff7f0e", "NORTE": "#d62728"}

# --- Filtros ---
with st.sidebar:
    st.header("⚙️ Filtros PLD")
    subs_sel = st.multiselect("Submercados", SUBMERCADOS, default=SUBMERCADOS)
    ano_min = int(df_pld["MES_REFERENCIA"].dt.year.min())
    ano_max = int(df_pld["MES_REFERENCIA"].dt.year.max())
    periodo = st.slider("Período", ano_min, ano_max, (2015, ano_max))

df_filtrado = df_pld[
    (df_pld["SUBMERCADO"].isin(subs_sel))
    & (df_pld["MES_REFERENCIA"].dt.year >= periodo[0])
    & (df_pld["MES_REFERENCIA"].dt.year <= periodo[1])
]

if df_filtrado.empty:
    st.warning("Sem dados para os filtros selecionados.")
    st.stop()

# --- KPIs ---
st.subheader("Resumo do Período Selecionado")
cols = st.columns(len(subs_sel))
for i, sub in enumerate(subs_sel):
    df_s = df_filtrado[df_filtrado["SUBMERCADO"] == sub]
    if df_s.empty:
        continue
    media = df_s["PLD_MEDIA_MES"].mean()
    ultimo = df_s["PLD_MEDIA_MES"].iloc[-1]
    cols[i].metric(
        f"PLD {sub}",
        f"R$ {ultimo:.2f}",
        f"Média: R$ {media:.0f}",
    )

st.divider()

# --- Série Temporal ---
st.subheader("Evolução do PLD")

fig_ts = go.Figure()
for sub in subs_sel:
    df_s = df_filtrado[df_filtrado["SUBMERCADO"] == sub]
    fig_ts.add_trace(go.Scatter(
        x=df_s["MES_REFERENCIA"], y=df_s["PLD_MEDIA_MES"],
        mode="lines", name=sub, line=dict(color=CORES_SUB.get(sub, None)),
        hovertemplate="%{x|%b/%Y}: R$ %{y:.2f}/MWh<extra></extra>",
    ))
fig_ts.update_layout(
    template="plotly_white", height=420,
    yaxis_title="PLD Médio (R$/MWh)", xaxis_title="",
    hovermode="x unified",
    legend=dict(orientation="h", yanchor="bottom", y=1.02),
    margin=dict(t=30, b=10),
)
st.plotly_chart(fig_ts, use_container_width=True)

# --- Sazonalidade ---
st.subheader("Sazonalidade")
col_saz, col_box = st.columns(2)

df_filtrado_copy = df_filtrado.copy()
df_filtrado_copy["mes"] = df_filtrado_copy["MES_REFERENCIA"].dt.month
meses_nomes = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]
df_filtrado_copy["mes_nome"] = df_filtrado_copy["mes"].apply(lambda m: meses_nomes[m - 1])

with col_saz:
    media_mensal = df_filtrado_copy.groupby(["mes", "mes_nome", "SUBMERCADO"])["PLD_MEDIA_MES"].mean().reset_index()
    fig_saz = px.line(
        media_mensal, x="mes", y="PLD_MEDIA_MES", color="SUBMERCADO",
        markers=True, color_discrete_map=CORES_SUB,
    )
    fig_saz.update_layout(
        title="PLD Médio por Mês (Sazonalidade)",
        template="plotly_white", height=380,
        xaxis=dict(tickmode="array", tickvals=list(range(1, 13)), ticktext=meses_nomes),
        yaxis_title="R$/MWh", xaxis_title="",
        legend=dict(orientation="h", y=1.1), margin=dict(t=60, b=10),
    )
    st.plotly_chart(fig_saz, use_container_width=True)

with col_box:
    fig_box = px.box(
        df_filtrado_copy, x="mes_nome", y="PLD_MEDIA_MES", color="SUBMERCADO",
        color_discrete_map=CORES_SUB,
        category_orders={"mes_nome": meses_nomes},
    )
    fig_box.update_layout(
        title="Distribuição por Mês",
        template="plotly_white", height=380,
        yaxis_title="R$/MWh", xaxis_title="",
        legend=dict(orientation="h", y=1.1), margin=dict(t=60, b=10),
    )
    st.plotly_chart(fig_box, use_container_width=True)

st.divider()

# --- Volatilidade ---
st.subheader("Volatilidade")

col_vol, col_spread = st.columns(2)

with col_vol:
    df_vol = df_filtrado.copy()
    df_vol["ano"] = df_vol["MES_REFERENCIA"].dt.year
    vol_anual = df_vol.groupby(["ano", "SUBMERCADO"])["PLD_MEDIA_MES"].std().reset_index()
    vol_anual.columns = ["Ano", "Submercado", "Volatilidade (Desv. Pad.)"]

    fig_vol = px.bar(
        vol_anual, x="Ano", y="Volatilidade (Desv. Pad.)", color="Submercado",
        barmode="group", color_discrete_map=CORES_SUB,
    )
    fig_vol.update_layout(
        title="Volatilidade Anual (Desvio Padrão)",
        template="plotly_white", height=380,
        yaxis_title="R$/MWh",
        legend=dict(orientation="h", y=1.1), margin=dict(t=60, b=10),
    )
    st.plotly_chart(fig_vol, use_container_width=True)

with col_spread:
    if "SUDESTE" in subs_sel and "NORDESTE" in subs_sel:
        df_se = df_filtrado[df_filtrado["SUBMERCADO"] == "SUDESTE"][["MES_REFERENCIA", "PLD_MEDIA_MES"]].set_index("MES_REFERENCIA")
        df_ne = df_filtrado[df_filtrado["SUBMERCADO"] == "NORDESTE"][["MES_REFERENCIA", "PLD_MEDIA_MES"]].set_index("MES_REFERENCIA")
        df_spread = (df_se["PLD_MEDIA_MES"] - df_ne["PLD_MEDIA_MES"]).dropna().reset_index()
        df_spread.columns = ["Data", "Spread"]

        fig_spread = go.Figure()
        fig_spread.add_trace(go.Scatter(
            x=df_spread["Data"], y=df_spread["Spread"],
            mode="lines", fill="tozeroy", line=dict(color="#9467bd"),
            hovertemplate="%{x|%b/%Y}: R$ %{y:.2f}<extra></extra>",
        ))
        fig_spread.add_hline(y=0, line_color="gray", line_width=1)
        fig_spread.update_layout(
            title="Spread SE–NE (R$/MWh)",
            template="plotly_white", height=380,
            yaxis_title="Spread (R$/MWh)",
            margin=dict(t=60, b=10),
        )
        st.plotly_chart(fig_spread, use_container_width=True)
    else:
        st.info("Selecione SUDESTE e NORDESTE para visualizar o spread.")

# --- Estatísticas por submercado ---
with st.expander("📋 Estatísticas Descritivas por Submercado"):
    stats_list = []
    for sub in subs_sel:
        df_s = df_filtrado[df_filtrado["SUBMERCADO"] == sub]["PLD_MEDIA_MES"]
        stats_list.append({
            "Submercado": sub,
            "Média": df_s.mean(),
            "Mediana": df_s.median(),
            "Desv. Pad.": df_s.std(),
            "Mín": df_s.min(),
            "Máx": df_s.max(),
            "CV (%)": (df_s.std() / df_s.mean()) * 100 if df_s.mean() > 0 else 0,
        })
    df_pld_stats = pd.DataFrame(stats_list)
    st.dataframe(
        df_pld_stats.style.format({c: "{:.2f}" for c in df_pld_stats.columns[1:]}),
        hide_index=True, use_container_width=True,
    )
