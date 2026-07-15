"""Modelos de previsão de séries temporais para tarifas e PLD."""

from abc import ABC, abstractmethod

import numpy as np
import pandas as pd
from prophet import Prophet
from sklearn.metrics import mean_absolute_error, mean_absolute_percentage_error
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.statespace.sarimax import SARIMAX


class ModeloBase(ABC):
    nome: str = "Base"

    @abstractmethod
    def treinar(self, df_treino: pd.DataFrame) -> None:
        ...

    @abstractmethod
    def prever(self, periodos: int, freq: str = "MS") -> pd.DataFrame:
        ...


class ModeloProphet(ModeloBase):
    nome = "Prophet"

    def __init__(self, interval_width: float = 0.95):
        self.interval_width = interval_width
        self._modelo = None

    def treinar(self, df_treino: pd.DataFrame) -> None:
        self._modelo = Prophet(
            interval_width=self.interval_width,
            yearly_seasonality=True,
            weekly_seasonality=False,
            daily_seasonality=False,
        )
        self._modelo.fit(df_treino[["ds", "y"]])

    def prever(self, periodos: int, freq: str = "MS") -> pd.DataFrame:
        futuro = self._modelo.make_future_dataframe(periods=periodos, freq=freq)
        prev = self._modelo.predict(futuro)
        return prev[["ds", "yhat", "yhat_lower", "yhat_upper"]].tail(periodos).reset_index(drop=True)


class ModeloSARIMAX(ModeloBase):
    nome = "SARIMAX"

    def __init__(self, order=(1, 1, 1), seasonal_order=(1, 1, 0, 12), alpha: float = 0.05):
        self.order = order
        self.seasonal_order = seasonal_order
        self.alpha = alpha
        self._fit = None
        self._ultima_data = None

    def treinar(self, df_treino: pd.DataFrame) -> None:
        y = df_treino["y"].values
        self._ultima_data = df_treino["ds"].iloc[-1]
        modelo = SARIMAX(y, order=self.order, seasonal_order=self.seasonal_order, enforce_stationarity=False)
        self._fit = modelo.fit(disp=False, maxiter=200)

    def prever(self, periodos: int, freq: str = "MS") -> pd.DataFrame:
        forecast = self._fit.get_forecast(steps=periodos)
        yhat = forecast.predicted_mean
        conf = forecast.conf_int(alpha=self.alpha)
        datas = pd.date_range(start=self._ultima_data, periods=periodos + 1, freq=freq)[1:]
        return pd.DataFrame({"ds": datas, "yhat": yhat, "yhat_lower": conf[:, 0], "yhat_upper": conf[:, 1]})


class ModeloHoltWinters(ModeloBase):
    nome = "Holt-Winters"

    def __init__(self, seasonal_periods: int = 12):
        self.seasonal_periods = seasonal_periods
        self._fit = None
        self._ultima_data = None
        self._std_erro = 0.0

    def treinar(self, df_treino: pd.DataFrame) -> None:
        self._ultima_data = df_treino["ds"].iloc[-1]
        n = len(df_treino)
        seasonal = "add" if n >= 2 * self.seasonal_periods else None
        sp = self.seasonal_periods if seasonal else None

        modelo = ExponentialSmoothing(
            df_treino["y"].values,
            trend="add",
            seasonal=seasonal,
            seasonal_periods=sp,
            initialization_method="estimated",
        )
        self._fit = modelo.fit()
        residuos = df_treino["y"].values - self._fit.fittedvalues
        self._std_erro = float(np.std(residuos))

    def prever(self, periodos: int, freq: str = "MS") -> pd.DataFrame:
        forecast = self._fit.forecast(periodos)
        datas = pd.date_range(start=self._ultima_data, periods=periodos + 1, freq=freq)[1:]
        margem = 1.96 * self._std_erro
        return pd.DataFrame({
            "ds": datas,
            "yhat": forecast,
            "yhat_lower": forecast - margem,
            "yhat_upper": forecast + margem,
        })


MODELOS_DISPONIVEIS = {
    "Prophet": ModeloProphet,
    "SARIMAX": ModeloSARIMAX,
    "Holt-Winters": ModeloHoltWinters,
}


def backtesting(df_serie: pd.DataFrame, periodos_teste: int = 12) -> pd.DataFrame:
    """Testa todos os modelos com backtesting e retorna métricas comparativas."""
    if len(df_serie) <= periodos_teste + 12:
        return pd.DataFrame()

    treino = df_serie.iloc[:-periodos_teste].copy()
    teste = df_serie.iloc[-periodos_teste:].copy()
    y_true = teste["y"].values

    resultados = []
    for nome, Classe in MODELOS_DISPONIVEIS.items():
        try:
            modelo = Classe()
            modelo.treinar(treino)
            prev = modelo.prever(periodos_teste)
            y_pred = prev["yhat"].values[: len(y_true)]

            mae = mean_absolute_error(y_true, y_pred)
            mape = mean_absolute_percentage_error(y_true, y_pred) * 100

            resultados.append({
                "Modelo": nome,
                "MAE (R$/MWh)": round(mae, 2),
                "MAPE (%)": round(mape, 2),
                "Previsão Média": round(y_pred.mean(), 2),
                "Real Médio": round(y_true.mean(), 2),
            })
        except Exception:
            pass

    df_res = pd.DataFrame(resultados)
    if not df_res.empty:
        df_res = df_res.sort_values("MAE (R$/MWh)").reset_index(drop=True)
    return df_res


def selecionar_melhor_modelo(df_serie: pd.DataFrame, periodos_teste: int = 12) -> str:
    """Retorna nome do melhor modelo baseado no backtesting."""
    df_bt = backtesting(df_serie, periodos_teste)
    if df_bt.empty:
        return "Prophet"
    return df_bt.iloc[0]["Modelo"]


def projetar(df_serie: pd.DataFrame, periodos: int, modelo_nome: str | None = None) -> tuple[pd.DataFrame, str]:
    """Treina o modelo selecionado (ou o melhor) na série completa e projeta N períodos.
    Retorna (previsão, nome_modelo_usado)."""
    if modelo_nome is None:
        modelo_nome = selecionar_melhor_modelo(df_serie)

    Classe = MODELOS_DISPONIVEIS[modelo_nome]
    modelo = Classe()
    modelo.treinar(df_serie)
    prev = modelo.prever(periodos)
    return prev, modelo_nome
