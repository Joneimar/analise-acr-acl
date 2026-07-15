from pathlib import Path

import pandas as pd
import streamlit as st

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


@st.cache_data(ttl=3600)
def load_tarifas() -> pd.DataFrame:
    df = pd.read_csv(DATA_DIR / "historico_tarifas.csv")
    df["DatInicioVigencia"] = pd.to_datetime(df["DatInicioVigencia"], errors="coerce")
    df["DatFimVigencia"] = pd.to_datetime(df["DatFimVigencia"], errors="coerce")
    df = df[(df["VlrTE"] > 0)].copy()
    return df


@st.cache_data(ttl=3600)
def load_pld() -> pd.DataFrame:
    df = pd.read_csv(DATA_DIR / "pld_media_mensal_2001_2026.csv", sep=";")
    df["MES_REFERENCIA"] = pd.to_datetime(df["MES_REFERENCIA"], errors="coerce")
    df = df.dropna(subset=["MES_REFERENCIA"])
    df = df.sort_values(["SUBMERCADO", "MES_REFERENCIA"]).reset_index(drop=True)
    return df


@st.cache_data(ttl=3600)
def load_bandeiras() -> pd.DataFrame:
    df = pd.read_csv(DATA_DIR / "bandeiras_tarifarias.csv")
    df["DatCompetencia"] = pd.to_datetime(df["DatCompetencia"], errors="coerce")
    df = df.sort_values("DatCompetencia").reset_index(drop=True)
    return df


@st.cache_data(ttl=3600)
def load_consumo_ambientes() -> pd.DataFrame:
    df = pd.read_csv(DATA_DIR / "consumo_mensal_ambientes_2025-2004.csv")
    df["data"] = pd.to_datetime(df["data"], format="%Y-%m", errors="coerce")
    df = df.sort_values("data").reset_index(drop=True)
    return df


def preparar_serie_tarifa(df_tarifas: pd.DataFrame, agente: str, subgrupo: str, posto: str) -> pd.DataFrame:
    """Prepara série temporal mensal de TE para um agente/subgrupo/posto."""
    mask = (
        (df_tarifas["SigAgente"] == agente)
        & (df_tarifas["DscSubGrupo"] == subgrupo)
        & (df_tarifas["NomPostoTarifario"] == posto)
    )
    df = df_tarifas[mask].sort_values("DatInicioVigencia").copy()
    if df.empty:
        return pd.DataFrame(columns=["ds", "y"])

    df = df[["DatInicioVigencia", "VlrTE"]].set_index("DatInicioVigencia")
    df_mensal = df.resample("MS").ffill().reset_index()
    df_mensal = df_mensal.rename(columns={"DatInicioVigencia": "ds", "VlrTE": "y"})
    df_mensal["y"] = df_mensal["y"].bfill()
    df_mensal = df_mensal.dropna(subset=["y"])
    return df_mensal


def preparar_serie_pld(df_pld: pd.DataFrame, submercado: str) -> pd.DataFrame:
    """Prepara série temporal mensal de PLD para um submercado."""
    df = df_pld[df_pld["SUBMERCADO"] == submercado].copy()
    df = df.rename(columns={"MES_REFERENCIA": "ds", "PLD_MEDIA_MES": "y"})
    df = df[["ds", "y"]].sort_values("ds").reset_index(drop=True)
    return df
