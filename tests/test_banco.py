"""Testes do banco: o próprio banco precisa recusar dados inconsistentes (regras do MER)."""
import sqlite3

import pytest

from src.banco import (carregar_parametros, carregar_serie_regiao, conectar, excluir_simulacao, listar_simulacoes,
                       origem_dos_parametros, salvar_conjunto_dados, salvar_simulacao)
from src.dados import regiao_unica
from src.indicadores import series_regiao
from src.modelo import simular


@pytest.fixture
def conn():
    c = conectar()
    yield c
    c.close()


@pytest.fixture
def simulacao_salva(conn, municipios, params_rapidos):
    params_rapidos.politica.rigor = 0.6
    resultado = simular(params_rapidos, municipios)
    conjunto = salvar_conjunto_dados(conn, "RJ exemplo", municipios)
    return resultado, conjunto, salvar_simulacao(conn, "teste", resultado, conjunto)


def test_catalogo_e_carregado_ao_conectar(conn):
    assert conn.execute("SELECT COUNT(*) FROM parametro").fetchone()[0] > 0
    assert conn.execute("SELECT COUNT(*) FROM parametro_fonte").fetchone()[0] > 0


def test_conectar_duas_vezes_nao_duplica_o_catalogo(conn):
    antes = conn.execute("SELECT COUNT(*) FROM parametro").fetchone()[0]
    from src.banco import carregar_catalogo
    carregar_catalogo(conn)
    assert conn.execute("SELECT COUNT(*) FROM parametro").fetchone()[0] == antes


def test_mesmo_conjunto_de_dados_nao_e_gravado_duas_vezes(conn, municipios):
    assert salvar_conjunto_dados(conn, "A", municipios) == salvar_conjunto_dados(conn, "B", municipios)


def test_salvar_e_reabrir_devolve_os_mesmos_parametros(conn, simulacao_salva):
    resultado, _, sim_id = simulacao_salva
    recuperados = carregar_parametros(conn, sim_id)
    original = resultado.parametros
    for grupo in ("virus", "politica", "comportamento", "mobilidade", "modulos"):
        assert getattr(recuperados, grupo) == getattr(original, grupo)
    assert recuperados.execucao.origem == original.execucao.origem
    assert recuperados.execucao.dias == original.execucao.dias


def test_reabrir_e_rodar_de_novo_reproduz_o_resultado(conn, simulacao_salva, municipios):
    resultado, _, sim_id = simulacao_salva
    novo = simular(carregar_parametros(conn, sim_id), municipios)
    assert (novo.estado == resultado.estado).all()


def test_serie_da_regiao_gravada_confere(conn, simulacao_salva):
    resultado, _, sim_id = simulacao_salva
    gravada = carregar_serie_regiao(conn, sim_id)
    esperada = series_regiao(resultado)
    assert len(gravada) == len(esperada)
    assert gravada["mortos"].iloc[-1] == pytest.approx(esperada["mortos"].iloc[-1])


def test_origem_dos_parametros_mostra_as_fontes(conn, simulacao_salva):
    _, _, sim_id = simulacao_salva
    tabela = origem_dos_parametros(conn, sim_id).set_index("parametro")
    assert "marra2021" in tabela.loc["Letalidade (IFR)", "fontes"]
    assert tabela.loc["R0", "status"] == "fonte"


def test_listar_e_excluir(conn, simulacao_salva):
    _, _, sim_id = simulacao_salva
    assert len(listar_simulacoes(conn)) == 1
    excluir_simulacao(conn, sim_id)
    assert len(listar_simulacoes(conn)) == 0
    assert conn.execute("SELECT COUNT(*) FROM resultado_municipio_dia").fetchone()[0] == 0   # apagou em cascata


def test_regiao_unica_tambem_e_gravada(conn, params_rapidos):
    resultado = simular(params_rapidos)
    conjunto = salvar_conjunto_dados(conn, "Região única", regiao_unica(params_rapidos.execucao.populacao_total))
    sim_id = salvar_simulacao(conn, "região única", resultado, conjunto)
    assert carregar_parametros(conn, sim_id).execucao.populacao_total == params_rapidos.execucao.populacao_total


# ---- regras que o BANCO precisa impor (e não só o código) ----
def _simulacao_minima(conn, conjunto_id, municipio_id):
    return conn.execute(
        "INSERT INTO simulacao (nome, versao_simulador, conjunto_dados_id, municipio_origem_id) VALUES ('s', '1', ?, ?)",
        (conjunto_id, municipio_id))


def test_municipio_de_origem_precisa_ser_do_mesmo_conjunto(conn, municipios):
    a = salvar_conjunto_dados(conn, "A", municipios)
    b = salvar_conjunto_dados(conn, "B", regiao_unica(1000, "Outra"))
    municipio_de_b = conn.execute("SELECT id FROM municipio WHERE conjunto_dados_id = ?", (b,)).fetchone()[0]
    with pytest.raises(sqlite3.IntegrityError):
        _simulacao_minima(conn, a, municipio_de_b)


def test_valor_de_parametro_exige_exatamente_um_valor(conn, simulacao_salva):
    _, _, sim_id = simulacao_salva
    pid = conn.execute("SELECT id FROM parametro WHERE caminho = 'virus.R0'").fetchone()[0]
    conn.execute("DELETE FROM valor_parametro WHERE simulacao_id = ? AND parametro_id = ?", (sim_id, pid))
    for numerico, texto in ((1.0, "x"), (None, None)):
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO valor_parametro VALUES (?, ?, ?, ?)", (sim_id, pid, numerico, texto))


def test_resultado_de_municipio_de_outro_conjunto_e_recusado(conn, municipios, simulacao_salva):
    _, conjunto_a, sim_id = simulacao_salva
    b = salvar_conjunto_dados(conn, "B", regiao_unica(1000, "Outra"))
    municipio_de_b = conn.execute("SELECT id FROM municipio WHERE conjunto_dados_id = ?", (b,)).fetchone()[0]
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO resultado_municipio_dia VALUES (?, ?, 999, ?, 1, 0, 0, 0, 0, 0, 0, 0)",
            (sim_id, municipio_de_b, conjunto_a))


def test_coordenadas_so_juntas_e_populacao_positiva(conn):
    conjunto = salvar_conjunto_dados(conn, "X", regiao_unica(1000, "X"))
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO municipio (conjunto_dados_id, nome, populacao, latitude) VALUES (?, 'Y', 10, -22.9)",
                     (conjunto,))
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO municipio (conjunto_dados_id, nome, populacao) VALUES (?, 'Z', 0)", (conjunto,))


def test_nivel_de_quarentena_fica_entre_0_e_1(conn, simulacao_salva):
    _, _, sim_id = simulacao_salva
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO resultado_regiao_dia VALUES (?, 9999, 1, 1, 1, 1, 1, 1, 1.5)", (sim_id,))
