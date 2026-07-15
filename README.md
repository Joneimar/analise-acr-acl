# ⚡ Análise ACR × ACL

Dashboard analítico para estudo comparativo entre o **Ambiente de Contratação Regulada (ACR)** e o **Ambiente de Contratação Livre (ACL)** do setor elétrico brasileiro, com dados históricos e modelos de previsão.

## Funcionalidades

- **Visão Geral**: Evolução da participação de mercado ACR vs ACL (2004–2025)
- **ACR — Tarifas**: Análise da Tarifa de Energia (TE), distribuições, reajustes, CAGR, bandeiras tarifárias
- **ACL — PLD**: Série histórica do PLD por submercado, sazonalidade, volatilidade, spread
- **Comparativo**: Simulação de custo mensal ACR vs ACL para um consumidor configurável
- **Previsão**: Modelos de séries temporais (Prophet, SARIMAX, Holt-Winters) com backtesting automático

## Dados

| Fonte | Descrição | Período |
|-------|-----------|---------|
| ANEEL | Tarifas TE homologadas | 2014–2026 |
| CCEE | PLD médio mensal por submercado | 2001–2026 |
| ANEEL | Bandeiras tarifárias | 2015–2026 |
| CCEE | Consumo mensal por ambiente | 2004–2025 |

## Instalação

```bash
# Requer UV (https://docs.astral.sh/uv/)
uv sync

# Executar
uv run streamlit run app.py
```

## Stack

- Python 3.11+
- Streamlit
- Plotly
- Prophet / Statsmodels (SARIMAX, Holt-Winters)
- pandas / NumPy / SciPy / scikit-learn

## Autor

Joneimar Lemos · [energycode.com.br](https://energycode.com.br)
