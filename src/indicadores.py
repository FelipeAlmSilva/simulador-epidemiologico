"""Indicadores calculados a partir de um Resultado: séries diárias, resumo e tabela por município."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .modelo import Resultado

# Fração de infectados a partir da qual consideramos que a epidemia "chegou" a um município.
LIMIAR_CHEGADA = 1e-4


def obitos_por_dia(res: Resultado) -> np.ndarray:
    """Óbitos ocorridos em cada dia (região inteira), em número de pessoas."""
    mortos = res.regiao(res.mortos) * res.populacao_total
    return np.concatenate([[0.0], np.diff(mortos)])


def novas_infeccoes_por_dia(res: Resultado) -> np.ndarray:
    """Pessoas infectadas em cada dia (região inteira): é quanto os suscetíveis diminuíram."""
    suscetiveis = res.regiao(res.suscetiveis) * res.populacao_total
    return np.concatenate([[0.0], -np.diff(suscetiveis)])


def rt_efetivo(res: Resultado) -> np.ndarray:
    """Número de reprodução efetivo (Rt): quantas pessoas cada infectado contamina HOJE.

    Rt = R0 × (1 − redução dos contatos) × fração ainda suscetível.
    É uma aproximação: trata a região como uma população bem misturada (ignora a mobilidade).
    """
    reducao = res.regiao(res.reducao)
    suscetiveis = res.regiao(res.suscetiveis)
    return res.parametros.virus.R0 * (1 - reducao) * suscetiveis


def series_regiao(res: Resultado) -> pd.DataFrame:
    """Séries diárias da região inteira (uma linha por dia), para gráficos e exportação."""
    def pessoas(serie):       # fração por município -> número de pessoas na região
        return res.regiao(serie) * res.populacao_total

    def percentual(serie):    # fração por município -> % da população da região
        return res.regiao(serie) * 100

    obitos = obitos_por_dia(res)
    return pd.DataFrame({
        "dia": res.dias,
        "suscetiveis": pessoas(res.suscetiveis),
        "expostos": pessoas(res.expostos),
        "infectados": pessoas(res.infectados),
        "recuperados": pessoas(res.recuperados),
        "mortos": pessoas(res.mortos),
        "suscetiveis_pct": percentual(res.suscetiveis),
        "expostos_pct": percentual(res.expostos),
        "infectados_pct": percentual(res.infectados),
        "recuperados_pct": percentual(res.recuperados),
        "mortos_pct": percentual(res.mortos),
        "novas_infeccoes": novas_infeccoes_por_dia(res),
        "obitos_dia": obitos,
        "obitos_acumulados": np.cumsum(obitos),
        "rt": rt_efetivo(res),
        "adesao_pct": percentual(res.adesao),
        "reducao_contatos_pct": percentual(res.reducao),
        "fadiga_pct": percentual(res.fadiga),
        "quarentena_ativa": res.nivel_quarentena,
    })


def metricas(res: Resultado) -> dict[str, float]:
    """Números-resumo de uma simulação (usados para comparar cenários)."""
    s = series_regiao(res)
    return {
        "pico_infectados_pct": float(s["infectados_pct"].max()),
        "dia_pico": float(s["infectados_pct"].idxmax()),
        "atacados_pct": float(100 - s["suscetiveis_pct"].iloc[-1]),
        "mortes_pct": float(s["mortos_pct"].iloc[-1]),
        "mortes_pessoas": float(s["obitos_acumulados"].iloc[-1]),
        "pico_obitos_dia": float(s["obitos_dia"].max()),
        "rt_maximo": float(s["rt"].max()),
        "dias_quarentena": float((s["quarentena_ativa"] > 0).sum()),
    }


def tabela_municipios(res: Resultado) -> pd.DataFrame:
    """Um resumo por município: população, dia de chegada da epidemia, pico e mortes."""
    linhas = []
    for k, nome in enumerate(res.nomes):
        passou = res.infectados[:, k] > LIMIAR_CHEGADA
        linhas.append({
            "Município": nome,
            "População": int(res.populacao[k]),
            "Dia de chegada": int(np.argmax(passou)) if passou.any() else None,
            "Pico de infectados (%)": res.infectados[:, k].max() * 100,
            "Dia do pico": int(res.infectados[:, k].argmax()),
            "Infectados no total (%)": (1 - res.suscetiveis[-1, k]) * 100,
            "Mortes (pessoas)": res.mortos[-1, k] * res.populacao[k],
        })
    return pd.DataFrame(linhas).sort_values("Dia de chegada", na_position="last").reset_index(drop=True)
