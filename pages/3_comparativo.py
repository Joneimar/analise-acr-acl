import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.data_loader import load_bandeiras, load_consumo_ambientes, load_pld, load_tarifas

st.title("⚖️ Comparativo ACR × ACL")
st.caption("Simulação de custos mensais para avaliar a viabilidade de migração")

df_tarifas = load_tarifas()
df_pld = load_pld()
df_bandeiras = load_bandeiras()
df_consumo = load_consumo_ambientes()

# --- Configuração ---
with st.sidebar:
    st.header("⚙️ Configuração")
    agentes = sorted(df_tarifas["SigAgente"].dropna().unique())
    idx_default = agentes.index("CELESC") if "CELESC" in agentes else 0
    agente = st.selectbox("Distribuidora (ACR)", agentes, index=idx_default, key="comp_agente")

    subgrupos = sorted(df_tarifas[df_tarifas["SigAgente"] == agente]["DscSubGrupo"].dropna().unique())
    idx_sg = subgrupos.index("A4") if "A4" in subgrupos else 0
    subgrupo = st.selectbox("Subgrupo", subgrupos, index=idx_sg, key="comp_subgrupo")

    submercados = sorted(df_pld["SUBMERCADO"].unique())
    idx_sub = submercados.index("SUDESTE") if "SUDESTE" in submercados else 0
    submercado = st.selectbox("Submercado (ACL)", submercados, index=idx_sub, key="comp_sub")

    st.divider()
    st.subheader("Consumo Mensal (MWh)")
    consumo_fp = st.number_input("Fora Ponta", value=100.0, min_value=0.0, step=10.0)
    consumo_p = st.number_input("Ponta", value=20.0, min_value=0.0, step=5.0)
    consumo_total = consumo_fp + consumo_p

    st.divider()
    st.subheader("Tributos e Encargos")
    icms = st.slider("ICMS (%)", 0, 30, 17, key="comp_icms") / 100
    pis_cofins = st.slider("PIS+COFINS (%)", 0, 15, 9, key="comp_pis") / 100
    desconto_acl = st.slider("Desconto TUSD (ACL) %", 0, 100, 50, key="comp_desc") / 100

# --- Construir série de custos ACR ---
mask_acr = (
    (df_tarifas["SigAgente"] == agente)
    & (df_tarifas["DscSubGrupo"] == subgrupo)
)
df_acr = df_tarifas[mask_acr].sort_values("DatInicioVigencia").copy()

if df_acr.empty:
    st.warning("Sem dados tarifários para esta combinação.")
    st.stop()

# Série mensal de TE
te_ponta = df_acr[df_acr["NomPostoTarifario"] == "Ponta"][["DatInicioVigencia", "VlrTE"]].set_index("DatInicioVigencia").resample("MS").ffill()
te_fp = df_acr[df_acr["NomPostoTarifario"] == "Fora ponta"][["DatInicioVigencia", "VlrTE"]].set_index("DatInicioVigencia").resample("MS").ffill()

# Alinhar temporalmente com PLD
df_pld_sub = df_pld[df_pld["SUBMERCADO"] == submercado][["MES_REFERENCIA", "PLD_MEDIA_MES"]].set_index("MES_REFERENCIA")

# Período comum
idx_comum = te_ponta.index.intersection(te_fp.index).intersection(df_pld_sub.index)
if idx_comum.empty:
    st.warning("Sem período comum entre tarifas e PLD.")
    st.stop()

idx_comum = idx_comum.sort_values()

# Bandeiras mensais
df_band_idx = df_bandeiras.set_index("DatCompetencia")["VlrAdicionalBandeira"]

# Calcular custos
resultados = []
for dt in idx_comum:
    tp = te_ponta.loc[dt, "VlrTE"] if dt in te_ponta.index else 0
    tfp = te_fp.loc[dt, "VlrTE"] if dt in te_fp.index else 0
    pld = df_pld_sub.loc[dt, "PLD_MEDIA_MES"] if dt in df_pld_sub.index else 0
    band = df_band_idx.get(dt, 0) if dt in df_band_idx.index else 0

    if isinstance(tp, pd.Series):
        tp = tp.iloc[0]
    if isinstance(tfp, pd.Series):
        tfp = tfp.iloc[0]
    if isinstance(pld, pd.Series):
        pld = pld.iloc[0]
    if isinstance(band, pd.Series):
        band = band.iloc[0]

    fator_tributos = 1 / ((1 - icms) * (1 - pis_cofins))

    custo_acr = (consumo_p * tp + consumo_fp * tfp + consumo_total * band) * fator_tributos / 1000
    custo_acl = (consumo_total * pld) / 1000  # simplificado: preço spot + desconto TUSD

    resultados.append({
        "Data": dt,
        "Custo ACR (R$)": custo_acr,
        "Custo ACL (R$)": custo_acl,
        "Economia ACL (R$)": custo_acr - custo_acl,
        "Economia (%)": ((custo_acr - custo_acl) / custo_acr * 100) if custo_acr > 0 else 0,
        "TE Ponta": tp,
        "TE FP": tfp,
        "PLD": pld,
        "Bandeira": band,
    })

df_comp = pd.DataFrame(resultados)

# --- Visualizações ---
st.subheader("Comparativo de Custos Mensais")

fig_comp = go.Figure()
fig_comp.add_trace(go.Scatter(
    x=df_comp["Data"], y=df_comp["Custo ACR (R$)"],
    mode="lines", name="Custo ACR", line=dict(color="#d62728", width=2),
    hovertemplate="%{x|%b/%Y}: R$ %{y:,.2f}<extra></extra>",
))
fig_comp.add_trace(go.Scatter(
    x=df_comp["Data"], y=df_comp["Custo ACL (R$)"],
    mode="lines", name="Custo ACL (PLD spot)", line=dict(color="#1f77b4", width=2),
    hovertemplate="%{x|%b/%Y}: R$ %{y:,.2f}<extra></extra>",
))
fig_comp.update_layout(
    template="plotly_white", height=420,
    yaxis_title="Custo Mensal (R$ mil)", xaxis_title="",
    hovermode="x unified",
    legend=dict(orientation="h", yanchor="bottom", y=1.02),
    margin=dict(t=30, b=10),
)
st.plotly_chart(fig_comp, use_container_width=True)

# --- Economia ---
st.subheader("Economia Potencial com Migração ao ACL")
col_eco, col_hist = st.columns(2)

with col_eco:
    fig_eco = go.Figure()
    cores_eco = ["#2ecc71" if v > 0 else "#e74c3c" for v in df_comp["Economia ACL (R$)"]]
    fig_eco.add_trace(go.Bar(
        x=df_comp["Data"], y=df_comp["Economia ACL (R$)"],
        marker_color=cores_eco, name="Economia",
        hovertemplate="%{x|%b/%Y}: R$ %{y:,.2f}<extra></extra>",
    ))
    fig_eco.add_hline(y=0, line_color="gray", line_width=1)
    fig_eco.update_layout(
        title="Economia Mensal (ACR − ACL)",
        template="plotly_white", height=380,
        yaxis_title="R$ mil",
        margin=dict(t=60, b=10),
    )
    st.plotly_chart(fig_eco, use_container_width=True)

with col_hist:
    meses_positivos = (df_comp["Economia ACL (R$)"] > 0).sum()
    meses_total = len(df_comp)
    pct_favoravel = meses_positivos / meses_total * 100

    st.metric("Meses com ACL mais barato", f"{meses_positivos}/{meses_total}", f"{pct_favoravel:.1f}%")
    st.metric("Economia Média Mensal", f"R$ {df_comp['Economia ACL (R$)'].mean():,.2f}")
    st.metric("Economia Acumulada", f"R$ {df_comp['Economia ACL (R$)'].sum():,.2f}")
    st.metric("Economia Mediana", f"R$ {df_comp['Economia ACL (R$)'].median():,.2f}")

    if df_comp["Economia ACL (R$)"].mean() > 0:
        st.success("📊 Na média, o ACL foi mais vantajoso neste período para o perfil configurado.")
    else:
        st.warning("⚠️ Na média, o ACR foi mais vantajoso neste período.")

st.divider()

# --- Tabela ---
with st.expander("📋 Dados Detalhados"):
    st.dataframe(
        df_comp.style.format({
            "Custo ACR (R$)": "R$ {:,.2f}",
            "Custo ACL (R$)": "R$ {:,.2f}",
            "Economia ACL (R$)": "R$ {:,.2f}",
            "Economia (%)": "{:.1f}%",
            "TE Ponta": "{:.2f}",
            "TE FP": "{:.2f}",
            "PLD": "{:.2f}",
            "Bandeira": "{:.2f}",
        }),
        hide_index=True, use_container_width=True,
    )
    csv = df_comp.to_csv(index=False).encode("utf-8")
    st.download_button("⬇️ Exportar CSV", data=csv, file_name="comparativo_acr_acl.csv", mime="text/csv")

# --- Nota metodológica ---
with st.expander("ℹ️ Nota Metodológica"):
    st.markdown("""
    **Premissas da simulação:**
    - **ACR**: Custo = (Consumo_P × TE_P + Consumo_FP × TE_FP + Consumo_Total × Bandeira) ÷ (1 − ICMS)(1 − PIS − COFINS)
    - **ACL**: Custo simplificado = Consumo_Total × PLD (preço spot)
    - O custo ACL real inclui TUSD, encargos setoriais, gestão e garantia financeira
    - Esta simulação usa o PLD spot como proxy do custo de energia no ACL
    - Para uma análise completa, considere contratos de longo prazo (spread sobre PLD)
    """)
