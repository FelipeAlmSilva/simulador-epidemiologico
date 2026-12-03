"""Catálogo: de onde vem cada parâmetro e cada referência bibliográfica.

Responde à pergunta da banca "de onde veio este número?". Estes dados alimentam o banco
(tabelas FONTE, PARAMETRO e PARAMETRO_FONTE). O texto completo está em docs/FONTES.md.

Status de cada parâmetro:
    fonte     valor retirado de estudo ou dado oficial
    derivado  calculado a partir de valores que têm fonte (a conta está na descrição)
    calibrar  sem estimativa direta na literatura consultada: hipótese a ajustar a dados reais
    cenario   escolha do usuário (não é uma grandeza a ser estimada)

Regra do projeto (conferida em tests/test_catalogo.py): todo parâmetro "fonte" ou
"derivado" precisa ter pelo menos uma referência.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Fonte:
    codigo: str            # identificador curto
    referencia: str        # citação
    doi_url: str | None
    tipo: str              # artigo | dado_oficial | relatorio


@dataclass(frozen=True)
class InfoParametro:
    caminho: str           # "grupo.campo", como em ParametrosSimulacao.obter()
    rotulo: str            # nome mostrado ao usuário
    status: str            # fonte | derivado | calibrar | cenario
    origem: str            # resumo de onde veio o valor padrão
    descricao: str
    unidade: str = ""
    modulo: str | None = None          # módulo opcional a que pertence, se houver
    fontes: tuple[str, ...] = ()       # códigos de FONTES


FONTES: tuple[Fonte, ...] = (
    Fonte("lauer2020", "Lauer SA et al. The incubation period of COVID-19 from publicly reported confirmed cases. "
          "Ann Intern Med 2020;172(9):577-582.", "https://doi.org/10.7326/M20-0504", "artigo"),
    Fonte("he2020", "He X et al. Temporal dynamics in viral shedding and transmissibility of COVID-19. "
          "Nat Med 2020;26:672-675.", "https://doi.org/10.1038/s41591-020-0869-5", "artigo"),
    Fonte("ashcroft2020", "Ashcroft P et al. COVID-19 infectivity profile correction (correção do perfil de "
          "infectividade de He et al.). arXiv:2007.06602.", "https://arxiv.org/abs/2007.06602", "artigo"),
    Fonte("r0_meta2022", "Reliability of early estimates of the basic reproduction number of COVID-19: systematic "
          "review and meta-analysis. Int J Environ Res Public Health 2022;19(18):11613.",
          "https://doi.org/10.3390/ijerph191811613", "artigo"),
    Fonte("alimohamadi2020", "Alimohamadi Y et al. Estimate of the basic reproduction number for COVID-19: systematic "
          "review and meta-analysis. J Prev Med Public Health 2020;53:151-157.",
          "https://doi.org/10.3961/jpmph.20.076", "artigo"),
    Fonte("marra2021", "Marra V, Quartin M. A Bayesian estimate of the early COVID-19 infection fatality ratio in "
          "Brazil based on a random seroprevalence survey. Int J Infect Dis 2021;111.",
          "https://pubmed.ncbi.nlm.nih.gov/34390858/", "artigo"),
    Fonte("levin2020", "Levin AT et al. Assessing the age specificity of infection fatality rates for COVID-19. "
          "Eur J Epidemiol 2020;35:1123-1138.", None, "artigo"),
    Fonte("fgv_neri2020", "FGV Social (Neri M). Pesquisa sobre pobreza e auxílio emergencial (2020), divulgada via "
          "Agência Brasil.", None, "relatorio"),
    Fonte("oxford_bsg2020", "Kira B et al. Brazil's fight against COVID-19: risk, policies and behaviours. "
          "Blavatnik School of Government, WP 2020-036.", None, "relatorio"),
    Fonte("demoraes2022", "de Moraes RF et al. Effects of non-pharmaceutical interventions on social distancing during "
          "the COVID-19 pandemic: evidence from the 27 Brazilian states. PLoS ONE 2022;17(3):e0265346.",
          "https://doi.org/10.1371/journal.pone.0265346", "artigo"),
)

_P = InfoParametro   # abreviação, só para a tabela abaixo ficar legível

PARAMETROS: tuple[InfoParametro, ...] = (
    # ---- vírus ----
    _P("virus.R0", "R0", "fonte", "Meta-análise 2022: 2,66 (IC95% 2,41–2,94); outra meta-análise: 3,32",
       "Número médio de pessoas que um infectado contamina em uma população totalmente suscetível.",
       fontes=("r0_meta2022", "alimohamadi2020")),
    _P("virus.periodo_latente_dias", "Período latente", "derivado", "Lauer 2020 e He 2020",
       "Incubação mediana de 5,1 dias menos cerca de 2,3 dias de infectividade antes dos sintomas.", "dias",
       fontes=("lauer2020", "he2020")),
    _P("virus.periodo_infeccioso_dias", "Período infeccioso efetivo", "derivado", "He 2020 e Ashcroft 2020",
       "Intervalo serial de 5,8 dias menos o período latente.", "dias",
       fontes=("he2020", "ashcroft2020")),
    _P("virus.letalidade", "Letalidade (IFR)", "fonte", "Marra e Quartin 2021: 1,05% (IC95% 0,96–1,17)",
       "Fração dos infectados que morre (estimativa para o Brasil).", "fração",
       fontes=("marra2021", "levin2020")),
    # ---- política ----
    _P("politica.modo", "Tipo de política", "cenario", "Escolha do usuário",
       "Fixa: quarentena sempre ativa. Reativa: liga e desliga conforme os infectados."),
    _P("politica.rigor", "Rigor da quarentena", "cenario", "Escolha do usuário",
       "0 = nenhuma medida; 1 = máximo rigor."),
    _P("politica.gatilho_liga", "Gatilho para ligar (reativa)", "calibrar", "Sem fonte",
       "Fração de infectados na região que liga a quarentena.", "fração"),
    _P("politica.gatilho_desliga", "Gatilho para desligar (reativa)", "calibrar", "Sem fonte",
       "Fração de infectados abaixo da qual a quarentena é desligada.", "fração"),
    # ---- comportamento ----
    _P("comportamento.adesao_base", "Adesão máxima à quarentena", "calibrar",
       "FGV: só 27,8% dos pobres cumpriram à risca (0,9 é otimista)",
       "Fração da população que cumpre a quarentena quando nada atrapalha.", fontes=("fgv_neri2020",)),
    _P("comportamento.peso_fadiga", "Peso da fadiga", "calibrar",
       "de Moraes 2022 descreve efeito pequeno; faixa plausível 0,1–0,3",
       "Perda de adesão quando a fadiga está no máximo.", modulo="fadiga", fontes=("demoraes2022",)),
    _P("comportamento.fadiga_subida_dias", "Tempo de subida da fadiga", "derivado",
       "Oxford BSG WP 2020-036: cresce por cerca de 4 meses e estabiliza",
       "Constante de tempo da fadiga (o platô vem em cerca de 3 constantes).", "dias",
       modulo="fadiga", fontes=("oxford_bsg2020",)),
    _P("comportamento.fadiga_descida_dias", "Tempo de recuperação da fadiga", "calibrar", "Sem fonte",
       "Quão rápido a fadiga some quando a quarentena termina.", "dias", modulo="fadiga"),
    _P("comportamento.desinformacao", "Intensidade da desinformação", "cenario", "Escolha do usuário",
       "0 = nenhuma; 1 = máxima.", modulo="desinformacao"),
    _P("comportamento.peso_desinformacao", "Efeito da desinformação", "calibrar", "Sem estimativa quantitativa",
       "Quanto a desinformação reduz a adesão à quarentena.", modulo="desinformacao"),
    # ---- mobilidade ----
    _P("mobilidade.fluxo", "Fluxo de deslocamento", "calibrar", "Trocar por dados de deslocamento do IBGE",
       "Fração da população que se desloca entre municípios.", "fração"),
    _P("mobilidade.expoente_distancia", "Expoente da distância", "calibrar", "Sem fonte",
       "Quanto maior, menos as pessoas viajam para longe."),
    # ---- módulos ----
    _P("modulos.fadiga", "Módulo: fadiga", "cenario", "Escolha do usuário",
       "Liga o cansaço de seguir a quarentena ao longo do tempo."),
    _P("modulos.desinformacao", "Módulo: desinformação", "cenario", "Escolha do usuário",
       "Liga o efeito da desinformação sobre a adesão."),
    # ---- execução ----
    _P("execucao.dias", "Duração", "cenario", "Escolha do usuário", "Quantos dias simular.", "dias"),
    _P("execucao.casos_iniciais", "Casos iniciais", "cenario", "Escolha do usuário",
       "Infectados no município de origem no dia 0.", "pessoas"),
    _P("execucao.passo_dt", "Passo de cálculo", "cenario", "Método numérico (Runge-Kutta 4)",
       "Menor = mais preciso e mais lento.", "dias"),
)

# Parâmetros que NÃO são guardados em valor_parametro porque têm lugar próprio no banco:
#   execucao.origem          -> simulacao.municipio_origem_id
#   execucao.populacao_total -> a população do município do conjunto de dados
FORA_DO_CATALOGO = ("execucao.origem", "execucao.populacao_total")
