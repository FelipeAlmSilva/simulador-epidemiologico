"""Testes do catálogo: todo parâmetro está descrito e todo número com fonte tem referência."""
from dataclasses import fields

from src.catalogo import FONTES, FORA_DO_CATALOGO, PARAMETROS
from src.parametros import ParametrosSimulacao


def test_todo_parametro_do_catalogo_existe_no_modelo():
    p = ParametrosSimulacao()
    for info in PARAMETROS:
        p.obter(info.caminho)        # levanta erro se o caminho não existir


def test_todo_parametro_do_modelo_esta_no_catalogo():
    """Se alguém criar um parâmetro novo e esquecer de documentá-lo, este teste avisa."""
    p = ParametrosSimulacao()
    no_catalogo = {info.caminho for info in PARAMETROS} | set(FORA_DO_CATALOGO)
    for grupo in fields(p):
        for campo in fields(getattr(p, grupo.name)):
            assert f"{grupo.name}.{campo.name}" in no_catalogo


def test_parametros_com_fonte_ou_derivados_tem_referencia():
    for info in PARAMETROS:
        if info.status in ("fonte", "derivado"):
            assert info.fontes, f"{info.caminho} está marcado como '{info.status}' mas não tem referência"


def test_toda_referencia_citada_existe():
    codigos = {f.codigo for f in FONTES}
    for info in PARAMETROS:
        assert set(info.fontes) <= codigos


def test_caminhos_e_codigos_sao_unicos():
    assert len({i.caminho for i in PARAMETROS}) == len(PARAMETROS)
    assert len({f.codigo for f in FONTES}) == len(FONTES)
