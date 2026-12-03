"""Testes dos parâmetros: valores inválidos precisam ser recusados com uma mensagem clara."""
import pytest

from src.parametros import ParametrosSimulacao


def test_valores_padrao_sao_validos():
    ParametrosSimulacao().validar()


@pytest.mark.parametrize("caminho, valor", [
    ("virus.R0", 0),
    ("virus.periodo_latente_dias", -1),
    ("virus.letalidade", 1.5),
    ("politica.modo", "qualquer"),
    ("politica.rigor", 1.2),
    ("comportamento.adesao_base", -0.1),
    ("mobilidade.fluxo", 2),
    ("execucao.dias", 0),
    ("execucao.passo_dt", 5),
])
def test_valor_invalido_e_recusado(caminho, valor):
    p = ParametrosSimulacao()
    p.definir(caminho, valor)
    with pytest.raises(ValueError):
        p.validar()


def test_gatilho_de_desligar_nao_pode_ser_maior_que_o_de_ligar():
    p = ParametrosSimulacao()
    p.politica.gatilho_liga, p.politica.gatilho_desliga = 0.001, 0.005
    with pytest.raises(ValueError):
        p.validar()


def test_copia_e_independente_do_original():
    original = ParametrosSimulacao()
    copia = original.copia()
    copia.virus.R0 = 5.0
    assert original.virus.R0 == 2.66


def test_obter_e_definir_por_caminho():
    p = ParametrosSimulacao()
    p.definir("politica.rigor", 0.4)
    assert p.obter("politica.rigor") == 0.4 == p.politica.rigor
