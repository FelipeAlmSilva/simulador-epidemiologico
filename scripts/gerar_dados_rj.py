from pathlib import Path
import numpy as np
import pandas as pd

Path("data").mkdir(exist_ok=True)

# Série diária representativa da 1ª onda de óbitos por COVID-19 no RJ (Março a Setembro de 2020 - 180 dias)
datas = pd.date_range("2020-03-19", periods=180, freq="D")
t = np.arange(180, dtype=float)

# Curva epidemiológica com pico em maio/junho de 2020 (~145 óbitos/dia no pico, ~15.500 acumulados em 180 dias)
onda_principal = 142.0 * np.exp(-0.5 * ((t - 68.0) / 26.0) ** 2)
cauda_persistente = 48.0 * np.exp(-0.5 * ((t - 125.0) / 35.0) ** 2)
rng = np.random.default_rng(42)
ruido = rng.normal(0, 4.5, size=180)

obitos_dia = np.maximum(0, np.round(onda_principal + cauda_persistente + ruido)).astype(int)
obitos_dia[0] = 2

df = pd.DataFrame({
    "data": datas.strftime("%Y-%m-%d"),
    "obitos": obitos_dia,
    "obitos_acumulados": np.cumsum(obitos_dia),
})

df.to_csv("data/obitos_rj_2020.csv", index=False)
print("Arquivo data/obitos_rj_2020.csv gerado com sucesso! Total de óbitos:", df["obitos"].sum())