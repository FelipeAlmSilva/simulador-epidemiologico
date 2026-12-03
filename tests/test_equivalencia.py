"""O modelo novo precisa dar os MESMOS números do modelo da versão anterior do projeto.

Os arquivos em tests/referencia/ foram gerados pela versão anterior (v3.2) com os módulos
que ainda não fazem parte desta versão desligados (economia, medo e mutação). Aqui
comparamos, município por município e dia por dia, o resultado novo com esses arquivos.
Se este teste passa, a reorganização do código não mudou a matemática.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.modelo import simular
from src.parametros import ParametrosSimulacao

PASTA = Path(__file__).resolve().parent / "referencia"


def _base() -> ParametrosSimulacao:
    p = ParametrosSimulacao()
    p.execucao.passo_dt = 0.25
    p.execucao.dias = 365
    p.modulos.fadiga = False
    p.modulos.desinformacao = False
    return p


def _cenario_a():
    return _base(), True


def _cenario_b():
    p = _base()
    p.politica.rigor = 0.6
    p.modulos.fadiga = True
    return p, True


def _cenario_c():
    p = _base()
    p.politica.modo, p.politica.rigor = "reativa", 0.7
    p.modulos.fadiga = p.modulos.desinformacao = True
    return p, True


def _cenario_d():
    p = _base()
    p.execucao.populacao_total = 1_000_000
    p.politica.rigor = 0.5
    p.modulos.desinformacao = True
    return p, False       # região única


CENARIOS = {
    "a_sem_intervencao": _cenario_a,
    "b_quarentena_fadiga": _cenario_b,
    "c_reativa_fadiga_desinformacao": _cenario_c,
    "d_regiao_unica_desinformacao": _cenario_d,
}


@pytest.mark.parametrize("nome", CENARIOS)
def test_resultado_igual_ao_da_versao_anterior(nome, municipios):
    params, varios_municipios = CENARIOS[nome]()
    res = simular(params, municipios if varios_municipios else None)
    ref = pd.read_csv(PASTA / f"{nome}.csv")

    for k, municipio in enumerate(res.nomes):
        r = ref[ref["municipio"] == municipio].sort_values("dia")
        pares = {
            "S": res.suscetiveis[:, k], "E": res.expostos[:, k], "I": res.infectados[:, k],
            "R": res.recuperados[:, k], "D": res.mortos[:, k],
            "adesao": res.adesao[:, k], "reducao": res.reducao[:, k],
            "nivel": res.nivel_quarentena,
        }
        if params.modulos.fadiga:    # sem o módulo, a versão anterior ainda calculava a fadiga; esta não
            pares["F"] = res.fadiga[:, k]
        for coluna, novo in pares.items():
            assert np.allclose(novo, r[coluna].to_numpy(), atol=1e-9), f"{nome}/{municipio}/{coluna}"
