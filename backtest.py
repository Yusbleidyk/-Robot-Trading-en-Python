"""
Backtest historico de la estrategia de decision del Robot Trading.

El notebook original (Robot_Trading.ipynb) solo toma UNA decision en vivo
(Comprar / Vender / Esperar) comparando el precio actual contra un precio
promedio y una tendencia obtenida por web scraping. Nunca mide si esa
estrategia habria sido rentable en el pasado.

Este script traduce la MISMA regla de decision a una simulacion historica,
reemplazando el scraping en vivo (que solo sirve para "ahora mismo") por:
  - precio_promedio -> media movil de N periodos
  - tendencia       -> si el precio subio o bajo respecto al periodo anterior

Y evalua que hubiera pasado si se hubiera seguido esa regla durante los
ultimos N dias, comparandolo contra una estrategia simple de "comprar y
mantener" (buy & hold).

Importante: es una simulacion simplificada (sin comisiones, sin slippage,
sin impuestos, asumiendo que se puede comprar/vender instantaneamente al
precio de cierre). Sirve para evaluar la LOGICA de la regla de decision,
no como recomendacion de inversion real.
"""

import pandas as pd
import yfinance as yf

VENTANA_MEDIA = 20  # periodos para calcular el precio promedio movil
CAPITAL_INICIAL = 1000.0


def descargar_precios(periodo: str = "730d", intervalo: str = "1d") -> pd.DataFrame:
    """Descarga precios historicos de BTC-USD desde Yahoo Finance."""
    btc = yf.Ticker("BTC-USD")
    df = btc.history(period=periodo, interval=intervalo)
    df = df.dropna(subset=["Close"])
    return df


def generar_senales(df: pd.DataFrame, ventana: int = VENTANA_MEDIA) -> pd.DataFrame:
    """Replica la regla de decision del notebook original con datos historicos."""
    df = df.copy()
    df["media_movil"] = df["Close"].rolling(ventana).mean()
    df["tendencia_alcista"] = df["Close"] > df["Close"].shift(1)

    def decidir(row):
        if pd.isna(row["media_movil"]):
            return "Esperar"
        if row["Close"] >= row["media_movil"] and not row["tendencia_alcista"]:
            return "Vender"
        if row["Close"] < row["media_movil"] and row["tendencia_alcista"]:
            return "Comprar"
        return "Esperar"

    df["decision"] = df.apply(decidir, axis=1)
    return df.dropna(subset=["media_movil"])


def simular_estrategia(df: pd.DataFrame, capital_inicial: float = CAPITAL_INICIAL) -> dict:
    """Simula seguir las señales Comprar/Vender/Esperar, sin comisiones ni slippage."""
    efectivo = capital_inicial
    btc_en_cartera = 0.0
    operaciones = []

    for fecha, row in df.iterrows():
        precio = row["Close"]
        if row["decision"] == "Comprar" and efectivo > 0:
            btc_en_cartera = efectivo / precio
            efectivo = 0.0
            operaciones.append(("Comprar", fecha, precio))
        elif row["decision"] == "Vender" and btc_en_cartera > 0:
            efectivo = btc_en_cartera * precio
            btc_en_cartera = 0.0
            operaciones.append(("Vender", fecha, precio))

    valor_final = efectivo + btc_en_cartera * df["Close"].iloc[-1]
    retorno_estrategia = (valor_final / capital_inicial - 1) * 100

    precio_inicial = df["Close"].iloc[0]
    precio_final = df["Close"].iloc[-1]
    retorno_buy_hold = (precio_final / precio_inicial - 1) * 100

    pares_completos = len(operaciones) // 2
    ganadoras = 0
    for i in range(0, len(operaciones) - 1, 2):
        if operaciones[i][0] == "Comprar" and operaciones[i + 1][0] == "Vender":
            if operaciones[i + 1][2] > operaciones[i][2]:
                ganadoras += 1

    return {
        "periodo_inicio": df.index[0].date(),
        "periodo_fin": df.index[-1].date(),
        "num_operaciones": len(operaciones),
        "pares_completos": pares_completos,
        "operaciones_ganadoras": ganadoras,
        "win_rate_pct": round((ganadoras / pares_completos * 100), 2) if pares_completos else 0.0,
        "retorno_estrategia_pct": round(retorno_estrategia, 2),
        "retorno_buy_hold_pct": round(retorno_buy_hold, 2),
        "capital_inicial": capital_inicial,
        "valor_final_estrategia": round(valor_final, 2),
    }


if __name__ == "__main__":
    precios = descargar_precios()
    señales = generar_senales(precios)
    resultados = simular_estrategia(señales)

    print("=" * 60)
    print("BACKTEST - Estrategia de media movil + tendencia (BTC-USD)")
    print("=" * 60)
    for clave, valor in resultados.items():
        print(f"{clave}: {valor}")
