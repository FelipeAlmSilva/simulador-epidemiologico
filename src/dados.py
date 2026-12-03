"""Leitura dos dados de entrada: a lista de municípios.

ATENÇÃO: data/municipios_rj_exemplo.csv é só um EXEMPLO com 10 municípios do RJ
(valores aproximados). Para o resultado final do TCC, troque pelos dados oficiais
do IBGE (Censo 2022) e cite a fonte.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

COLUNAS_OBRIGATORIAS = ("municipio", "populacao")
COLUNAS_COORDENADAS = ("lat", "lon")


def _conferir(municipios: pd.DataFrame) -> pd.DataFrame:
    """Confere a tabela de municípios e garante as colunas lat/lon (vazias, se não vierem)."""
    faltando = set(COLUNAS_OBRIGATORIAS) - set(municipios.columns)
    if faltando:
        raise ValueError(f"Colunas faltando no CSV de municípios: {sorted(faltando)}")
    if municipios["municipio"].duplicated().any():
        raise ValueError("Há municípios repetidos no CSV.")
    if (municipios["populacao"] <= 0).any():
        raise ValueError("Todas as populações devem ser maiores que zero.")
    for coluna in COLUNAS_COORDENADAS:
        if coluna not in municipios.columns:
            municipios[coluna] = np.nan
    return municipios[["municipio", "populacao", *COLUNAS_COORDENADAS]].reset_index(drop=True)


def carregar_municipios(caminho) -> pd.DataFrame:
    """Lê um CSV de municípios.

    Colunas obrigatórias: municipio, populacao.
    Colunas opcionais: lat, lon. Sem coordenadas, as pessoas não se deslocam entre municípios.
    """
    return _conferir(pd.read_csv(caminho))


def regiao_unica(populacao: int, nome: str = "Região") -> pd.DataFrame:
    """Uma única região (cidade, estado ou país) com a população informada."""
    return _conferir(pd.DataFrame({"municipio": [nome], "populacao": [int(populacao)]}))
