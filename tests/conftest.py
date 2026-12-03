"""Itens compartilhados pelos testes."""
from pathlib import Path

import pytest

from src.dados import carregar_municipios
from src.parametros import ParametrosSimulacao

RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def municipios():
    """Os 10 municípios de exemplo do RJ."""
    return carregar_municipios(RAIZ / "data" / "municipios_rj_exemplo.csv")


@pytest.fixture
def params_rapidos():
    """Parâmetros padrão com passo maior, para os testes rodarem rápido."""
    p = ParametrosSimulacao()
    p.execucao.passo_dt = 0.25
    return p
