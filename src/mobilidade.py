"""Deslocamento de pessoas entre municípios (modelo gravitacional).

Ideia, como na física: um município atrai mais visitantes quanto MAIOR ele é
e quanto MAIS PERTO está. Por isso, quem mora longe de tudo viaja menos, e a
epidemia chega mais tarde a esses lugares.
"""
from __future__ import annotations

import numpy as np

RAIO_TERRA_KM = 6371.0
DISTANCIA_MINIMA_KM = 5.0   # evita divisão por distâncias minúsculas entre cidades vizinhas


def distancias_km(lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    """Distância em km entre todos os pares de municípios (fórmula de Haversine, que considera a curvatura da Terra)."""
    lat, lon = np.radians(lat), np.radians(lon)
    dif_lat = lat[:, None] - lat[None, :]
    dif_lon = lon[:, None] - lon[None, :]
    a = np.sin(dif_lat / 2) ** 2 + np.cos(lat)[:, None] * np.cos(lat)[None, :] * np.sin(dif_lon / 2) ** 2
    return 2 * RAIO_TERRA_KM * np.arcsin(np.sqrt(a))


def matriz_mobilidade(populacao: np.ndarray, lat: np.ndarray, lon: np.ndarray,
                      fluxo: float, expoente: float) -> np.ndarray:
    """Monta a matriz W: W[i, j] é a fração dos moradores de i que se expõe ao município j.

    Passos:
      1. atração de j sobre i = população de j / distância(i, j) elevada ao expoente;
      2. escala tudo para que, na média, a fração de pessoas que se desloca seja igual a `fluxo`;
      3. garante que nenhum município "envie" mais de 100% dos seus moradores.

    Com um único município, ou sem coordenadas, não há deslocamento (W é só zeros).
    """
    n = len(populacao)
    sem_coordenadas = np.isnan(lat).any() or np.isnan(lon).any()
    if n == 1 or sem_coordenadas:
        return np.zeros((n, n))

    distancia = np.maximum(distancias_km(lat, lon), DISTANCIA_MINIMA_KM)
    atracao = populacao[None, :] / distancia ** expoente
    np.fill_diagonal(atracao, 0.0)                      # ninguém "viaja" para o próprio município

    soma_por_linha = atracao.sum(axis=1)
    media_ponderada = (soma_por_linha * populacao).sum() / populacao.sum()
    W = fluxo * atracao / media_ponderada
    return W / np.maximum(W.sum(axis=1, keepdims=True), 1.0)
