"""Testes do modelo: propriedades que uma epidemia simulada precisa respeitar."""
import numpy as np
import pandas as pd
import pytest

from src.dados import regiao_unica
from src.indicadores import metricas, rt_efetivo, series_regiao, tabela_municipios
from src.mobilidade import matriz_mobilidade
from src.modelo import SimuladorEpidemiologico, simular


def _todos_os_modulos(p):
    p.modulos.fadiga = p.modulos.desinformacao = True
    p.politica.rigor = 0.5
    return p


def test_populacao_e_conservada(params_rapidos, municipios):
    """Ninguém aparece nem desaparece: S+E+I+R+D = 1 em todos os dias e municípios."""
    res = simular(_todos_os_modulos(params_rapidos), municipios)
    soma = res.suscetiveis + res.expostos + res.infectados + res.recuperados + res.mortos
    assert np.allclose(soma, 1.0, atol=1e-9)


def test_nenhuma_fracao_fica_negativa(params_rapidos, municipios):
    res = simular(_todos_os_modulos(params_rapidos), municipios)
    for grupo in (res.suscetiveis, res.expostos, res.infectados, res.recuperados, res.mortos):
        assert grupo.min() > -1e-9


def test_mortos_nunca_diminuem_e_suscetiveis_nunca_aumentam(params_rapidos, municipios):
    res = simular(params_rapidos, municipios)
    assert np.all(np.diff(res.mortos, axis=0) >= -1e-12)
    assert np.all(np.diff(res.suscetiveis, axis=0) <= 1e-12)


def test_tamanho_final_bate_com_a_teoria(params_rapidos):
    """Sem intervenção, a fração final de atingidos z satisfaz 1 - z = exp(-R0 z) (resultado clássico)."""
    p = params_rapidos
    p.execucao.dias, p.execucao.populacao_total, p.execucao.passo_dt = 500, 1_000_000, 0.1
    res = SimuladorEpidemiologico(p).executar()
    z = 0.5
    for _ in range(200):                  # resolve a equação por aproximações sucessivas
        z = 1 - np.exp(-p.virus.R0 * z)
    atacados = 1 - res.regiao(res.suscetiveis)[-1]
    assert atacados == pytest.approx(z, abs=2e-3)


def test_sem_crescimento_quando_r0_menor_que_1(params_rapidos):
    p = params_rapidos
    p.virus.R0, p.execucao.dias = 0.8, 120
    res = SimuladorEpidemiologico(p).executar()
    infectados = res.regiao(res.infectados)
    assert infectados.max() <= infectados[:5].max() * 1.05      # só diminui
    assert metricas(res)["atacados_pct"] < 0.1


def test_rt_inicial_e_proximo_do_r0(params_rapidos):
    params_rapidos.execucao.populacao_total = 5_000_000
    res = SimuladorEpidemiologico(params_rapidos).executar()
    assert rt_efetivo(res)[0] == pytest.approx(params_rapidos.virus.R0, rel=0.01)


def test_quarentena_reduz_o_pico_e_as_mortes(params_rapidos, municipios):
    sem = metricas(simular(params_rapidos, municipios))
    com_params = params_rapidos.copia()
    com_params.politica.rigor = 0.6
    com = metricas(simular(com_params, municipios))
    assert com["pico_infectados_pct"] < sem["pico_infectados_pct"]
    assert com["mortes_pessoas"] < sem["mortes_pessoas"]


# ---- módulos: fadiga e desinformação ----
def test_fadiga_cresce_com_a_quarentena_e_reduz_a_adesao(params_rapidos):
    p = params_rapidos
    p.politica.rigor = 0.6
    res = SimuladorEpidemiologico(p).executar()
    fadiga = res.regiao(res.fadiga)
    adesao = res.regiao(res.adesao)
    assert fadiga[0] == 0 and fadiga[-1] > fadiga[10] > 0      # o cansaço aumenta com o tempo
    assert adesao[-1] < adesao[0]                              # e a adesão cai por causa dele


def test_desinformacao_reduz_a_adesao_e_aumenta_as_mortes(params_rapidos):
    sem = params_rapidos.copia()
    sem.politica.rigor = 0.6
    com = sem.copia()
    com.modulos.desinformacao = True
    res_sem, res_com = simular(sem), simular(com)
    assert res_com.adesao.max() < res_sem.adesao.max()
    assert metricas(res_com)["mortes_pessoas"] > metricas(res_sem)["mortes_pessoas"]


def test_modulo_desligado_nao_altera_o_resultado(params_rapidos):
    """Os valores de um módulo desligado não podem influenciar a simulação."""
    a = params_rapidos.copia()
    a.politica.rigor = 0.5
    a.modulos.desinformacao = False
    b = a.copia()
    b.comportamento.desinformacao = 1.0
    b.comportamento.peso_desinformacao = 1.0
    assert np.array_equal(simular(a).estado, simular(b).estado)

    a.modulos.fadiga = False
    b = a.copia()
    b.comportamento.peso_fadiga = 1.0
    assert np.array_equal(simular(a).estado, simular(b).estado)


def test_quarentena_reativa_liga_e_desliga(params_rapidos):
    """A política reativa liga quando os infectados passam do gatilho e desliga quando caem abaixo do outro.

    Isso produz "ondas": a quarentena liga, os casos caem, ela desliga, os casos sobem de novo.
    """
    p = params_rapidos
    p.politica.modo, p.politica.rigor = "reativa", 0.7
    res = SimuladorEpidemiologico(p).executar()
    ativa = (res.nivel_quarentena > 0).astype(int)
    mudancas = np.diff(ativa)
    assert ativa[0] == 0                       # começa desligada (ainda quase não há infectados)
    assert (mudancas == 1).sum() >= 1          # liga pelo menos uma vez
    assert (mudancas == -1).sum() >= 1         # e também desliga pelo menos uma vez


def test_quarentena_fixa_fica_sempre_ligada(params_rapidos):
    params_rapidos.politica.modo, params_rapidos.politica.rigor = "fixa", 0.5
    res = SimuladorEpidemiologico(params_rapidos).executar()
    assert (res.nivel_quarentena == 0.5).all()


# ---- vários municípios ----
def test_sem_mobilidade_municipio_sem_casos_nunca_e_infectado(params_rapidos):
    p = params_rapidos
    p.mobilidade.fluxo, p.execucao.origem = 0.0, "A"
    juntos = pd.concat([regiao_unica(1_000_000, "A"), regiao_unica(1_000_000, "B")], ignore_index=True)
    juntos["lat"], juntos["lon"] = [-22.9, -22.8], [-43.2, -43.1]
    res = simular(p, juntos)
    assert res.infectados[:, 1].max() == 0.0


def test_matriz_de_mobilidade_e_bem_comportada(municipios):
    pop, lat, lon = (municipios[c].to_numpy(float) for c in ("populacao", "lat", "lon"))
    W = matriz_mobilidade(pop, lat, lon, fluxo=0.08, expoente=2.0)
    assert np.all(W >= 0) and np.all(np.diag(W) == 0)
    assert W.sum(axis=1).max() <= 1.0 + 1e-12
    assert (W.sum(axis=1) * pop).sum() / pop.sum() == pytest.approx(0.08, rel=0.05)
    nomes = municipios.municipio.tolist()
    assert W[nomes.index("Campos dos Goytacazes")].sum() < W[nomes.index("Rio de Janeiro")].sum()


def test_epidemia_chega_primeiro_aos_municipios_mais_proximos(params_rapidos, municipios):
    chegada = tabela_municipios(simular(params_rapidos, municipios)).set_index("Município")["Dia de chegada"]
    assert chegada["Niterói"] < chegada["Petrópolis"] < chegada["Campos dos Goytacazes"]


def test_origem_desconhecida_e_recusada(params_rapidos, municipios):
    params_rapidos.execucao.origem = "Cidade que não existe"
    with pytest.raises(ValueError):
        SimuladorEpidemiologico(params_rapidos, municipios)


def test_series_regiao_tem_as_colunas_esperadas(params_rapidos, municipios):
    s = series_regiao(simular(params_rapidos, municipios))
    for coluna in ("dia", "suscetiveis", "infectados", "mortos", "rt", "adesao_pct", "fadiga_pct"):
        assert coluna in s.columns
    assert len(s) == params_rapidos.execucao.dias + 1
