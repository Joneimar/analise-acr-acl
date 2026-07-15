import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.data_loader import load_bandeiras, load_tarifas

st.title("📊 ACR — Análise de Tarifas de Energia (TE)")
st.caption("Dados: ANEEL · Tarifas homologadas de distribuidoras brasileiras")

df_tarifas = load_tarifas()
df_bandeiras = load_bandeiras()

POSTOS = ["Ponta", "Fora ponta"]
CORES = {"Ponta": "#d62728", "Fora ponta": "#1f77b4"}

# --- Filtros ---
with st.sidebar:
    st.header("⚙️ Filtros ACR")
    agentes = sorted(df_tarifas["SigAgente"].dropna().unique())
    idx_default = agentes.index("CELESC") if "CELESC" in agentes else 0
    agente = st.selectbox("Distribuidora", agentes, index=idx_default)

    subgrupos = sorted(df_tarifas[df_tarifas["SigAgente"] == agente]["DscSubGrupo"].dropna().unique())
    idx_sg = subgrupos.index("A4") if "A4" in subgrupos else 0
    subgrupo = st.selectbox("Subgrupo Tarifário", subgrupos, index=idx_sg)

df_sub = df_tarifas[df_tarifas["DscSubGrupo"] == subgrupo]
df_sel = df_sub[df_sub["SigAgente"] == agente].sort_values("DatInicioVigencia")
df_outras = df_sub[df_sub["SigAgente"] != agente]

if df_sel.empty:
    st.warning("Sem dados para esta combinação.")
    st.stop()

# --- KPIs ---
st.subheader(f"Tarifa Vigente — {agente} ({subgrupo})")
cols = st.columns(4)

for i, posto in enumerate(POSTOS):
    serie = df_sel[df_sel["NomPostoTarifario"] == posto].sort_values("DatInicioVigencia")
    if serie.empty:
        continue
    atual = serie["VlrTE"].iloc[-1]
    anterior = serie["VlrTE"].iloc[-2] if len(serie) > 1 else None
    delta = f"{(atual / anterior - 1) * 100:+.1f}% vs anterior" if anterior else None

    atuais_mercado = (
        df_sub[df_sub["NomPostoTarifario"] == posto]
        .sort_values("DatInicioVigencia")
        .groupby("SigAgente")["VlrTE"].last()
    )
    pct = stats.percentileofscore(atuais_mercado, atual)

    cols[i * 2].metric(f"TE {posto} (R$/MWh)", f"{atual:,.2f}", delta, delta_color="inverse")
    cols[i * 2 + 1].metric(
        f"Percentil {posto}",
        f"P{pct:.0f}",
        help=f"Posição entre {len(atuais_mercado)} distribuidoras. P0=mais barata, P100=mais cara.",
    )

st.divider()

# --- Evolução ---
st.subheader("Evolução Histórica da TE")
col_evo, col_var = st.columns(2)

with col_evo:
    fig_evo = go.Figure()
    for posto in POSTOS:
        s = df_sel[df_sel["NomPostoTarifario"] == posto].sort_values("DatInicioVigencia")
        fig_evo.add_trace(go.Scatter(
            x=s["DatInicioVigencia"], y=s["VlrTE"], mode="lines+markers",
            name=posto, line=dict(color=CORES[posto], shape="hv"),
            hovertemplate="%{x|%d/%m/%Y}<br>R$ %{y:,.2f}/MWh<extra></extra>",
        ))
    fig_evo.update_layout(
        title="TE por vigência", template="plotly_white", height=400,
        yaxis_title="TE (R$/MWh)", hovermode="x unified",
        legend=dict(orientation="h", y=1.1), margin=dict(t=60, b=10),
    )
    st.plotly_chart(fig_evo, use_container_width=True)

with col_var:
    fig_var = go.Figure()
    resumo = {}
    for posto in POSTOS:
        s = df_sel[df_sel["NomPostoTarifario"] == posto].sort_values("DatInicioVigencia")
        s_unique = s.drop_duplicates(subset=["VlrTE"], keep="first")
        var_pct = s_unique["VlrTE"].pct_change() * 100
        fig_var.add_trace(go.Bar(
            x=s_unique["DatInicioVigencia"], y=var_pct, name=posto,
            marker_color=CORES[posto],
            hovertemplate="%{x|%d/%m/%Y}<br>%{y:+.2f}%<extra></extra>",
        ))
        if len(s_unique) > 1:
            anos = (s_unique["DatInicioVigencia"].iloc[-1] - s_unique["DatInicioVigencia"].iloc[0]).days / 365.25
            cagr = ((s_unique["VlrTE"].iloc[-1] / s_unique["VlrTE"].iloc[0]) ** (1 / anos) - 1) * 100 if anos > 0 else 0
            resumo[posto] = cagr
    fig_var.update_layout(
        title="Variação % entre reajustes", template="plotly_white", height=400,
        yaxis_title="Variação (%)", barmode="group",
        legend=dict(orientation="h", y=1.1), margin=dict(t=60, b=10),
    )
    fig_var.add_hline(y=0, line_color="gray", line_width=1)
    st.plotly_chart(fig_var, use_container_width=True)

if resumo:
    partes = [f"**{p}**: CAGR {v:+.1f}% a.a." for p, v in resumo.items()]
    st.caption("Taxa de crescimento anual composta · " + " · ".join(partes))

st.divider()

# --- Distribuição vs mercado ---
st.subheader("Distribuição vs Mercado")
col_dist, col_stats = st.columns([3, 2])

with col_dist:
    posto_sel = st.radio("Posto tarifário", POSTOS, horizontal=True, key="dist_posto")
    base_outras = df_outras[df_outras["NomPostoTarifario"] == posto_sel]["VlrTE"]
    base_sel = df_sel[df_sel["NomPostoTarifario"] == posto_sel]["VlrTE"]

    fig_dist = go.Figure()
    fig_dist.add_trace(go.Histogram(
        x=base_outras, name="Demais distribuidoras", histnorm="percent",
        marker_color="#9ecae1", opacity=0.75,
    ))
    fig_dist.add_trace(go.Histogram(
        x=base_sel, name=agente, histnorm="percent",
        marker_color=CORES[posto_sel], opacity=0.75,
    ))
    if not base_sel.empty:
        fig_dist.add_vline(
            x=base_sel.iloc[-1], line_dash="dash", line_color="black",
            annotation_text="Atual", annotation_position="top",
        )
    fig_dist.update_layout(
        barmode="overlay", template="plotly_white", height=380,
        xaxis_title="TE (R$/MWh)", yaxis_title="% das observações",
        legend=dict(orientation="h", y=1.08), margin=dict(t=30, b=10),
    )
    st.plotly_chart(fig_dist, use_container_width=True)

with col_stats:
    st.markdown("**Estatísticas Descritivas**")
    linhas = []
    for posto in POSTOS:
        for nome_grupo, base in [(agente, df_sel), ("Mercado", df_outras)]:
            v = base[base["NomPostoTarifario"] == posto]["VlrTE"]
            if v.empty:
                continue
            linhas.append({
                "Posto": posto, "Grupo": nome_grupo,
                "Média": v.mean(), "Mediana": v.median(),
                "Desv. Pad.": v.std(), "Mín": v.min(), "Máx": v.max(),
            })
    if linhas:
        df_stats = pd.DataFrame(linhas)
        st.dataframe(
            df_stats.style.format({c: "{:.2f}" for c in df_stats.columns[2:]}),
            hide_index=True, use_container_width=True,
        )

st.divider()

# --- Bandeiras Tarifárias ---
st.subheader("Bandeiras Tarifárias — Histórico")

cores_bandeira = {
    "Verde": "#2ecc71", "Amarela": "#f1c40f",
    "Vermelha P1": "#e74c3c", "Vermelha P2": "#c0392b",
    "Escassez Hídrica": "#8e44ad",
}

fig_band = go.Figure()
for bandeira, cor in cores_bandeira.items():
    df_b = df_bandeiras[df_bandeiras["NomBandeiraAcionada"] == bandeira]
    if df_b.empty:
        continue
    fig_band.add_trace(go.Scatter(
        x=df_b["DatCompetencia"], y=df_b["VlrAdicionalBandeira"],
        mode="markers", name=bandeira, marker=dict(color=cor, size=8),
        hovertemplate="%{x|%b/%Y}<br>R$ %{y:.2f}/MWh<extra></extra>",
    ))
fig_band.update_layout(
    template="plotly_white", height=350,
    yaxis_title="Adicional (R$/MWh)", xaxis_title="",
    hovermode="x unified",
    legend=dict(orientation="h", yanchor="bottom", y=1.02),
    margin=dict(t=30, b=10),
)
st.plotly_chart(fig_band, use_container_width=True)

# Heatmap de bandeiras por mês/ano
df_b_heat = df_bandeiras.copy()
df_b_heat["ano"] = df_b_heat["DatCompetencia"].dt.year
df_b_heat["mes"] = df_b_heat["DatCompetencia"].dt.month

mapa_num = {"Verde": 0, "Amarela": 1, "Vermelha P1": 2, "Vermelha P2": 3, "Escassez Hídrica": 4}
df_b_heat["valor_num"] = df_b_heat["NomBandeiraAcionada"].map(mapa_num)

pivot = df_b_heat.pivot_table(index="ano", columns="mes", values="valor_num", aggfunc="first")
meses_nomes = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]

fig_heat = go.Figure(data=go.Heatmap(
    z=pivot.values,
    x=meses_nomes[:pivot.shape[1]],
    y=pivot.index.astype(str),
    colorscale=[[0, "#2ecc71"], [0.25, "#f1c40f"], [0.5, "#e74c3c"], [0.75, "#c0392b"], [1.0, "#8e44ad"]],
    showscale=False,
    hovertemplate="Ano: %{y}<br>Mês: %{x}<extra></extra>",
))
fig_heat.update_layout(
    title="Mapa de Calor — Bandeira por Mês/Ano",
    template="plotly_white", height=300,
    margin=dict(t=50, b=10),
)
st.plotly_chart(fig_heat, use_container_width=True)

