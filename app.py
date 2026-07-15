import streamlit as st

st.set_page_config(
    page_title="Análise ACR × ACL",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

pagina_inicial = st.Page("pages/0_visao_geral.py", title="Visão Geral", icon="🏠", default=True)
pagina_acr = st.Page("pages/1_acr_tarifas.py", title="ACR — Tarifas", icon="📊")
pagina_acl = st.Page("pages/2_acl_pld.py", title="ACL — PLD", icon="📈")
pagina_comp = st.Page("pages/3_comparativo.py", title="Comparativo", icon="⚖️")
pagina_prev = st.Page("pages/4_previsao.py", title="Previsão", icon="🔮")

pg = st.navigation([pagina_inicial, pagina_acr, pagina_acl, pagina_comp, pagina_prev])

st.sidebar.markdown("---")
st.sidebar.caption("⚡ Análise ACR × ACL · Desenvolvido por Joneimar Lemos · [energycode.com.br](https://energycode.com.br)")

pg.run()
