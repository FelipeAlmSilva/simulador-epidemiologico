"""Parâmetros da simulação.

Aqui ficam TODOS os números que o usuário pode mudar. Eles são organizados em
grupos (vírus, política, comportamento...), cada grupo é uma "dataclass":
uma classe simples que só guarda valores. Exemplo de uso:

    p = ParametrosSimulacao()
    p.virus.R0 = 3.0                 # muda o R0
    p.politica.rigor = 0.6           # quarentena com 60% de rigor
    p.validar()                      # confere se os valores fazem sentido

De onde veio cada valor padrão? Veja src/catalogo.py e docs/FONTES.md.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field


@dataclass
class Virus:
    """Características biológicas do vírus."""

    R0: float = 2.66                       # quantas pessoas um infectado contamina (população 100% suscetível)
    periodo_latente_dias: float = 2.8      # tempo entre ser infectado e começar a transmitir
    periodo_infeccioso_dias: float = 3.0   # tempo transmitindo antes de se recuperar (ou morrer)
    letalidade: float = 0.0105             # fração dos infectados que morre (IFR)

    @property
    def sigma(self) -> float:
        """Taxa de saída de "Exposto": quanto maior, mais rápido o exposto vira infectado."""
        return 1.0 / self.periodo_latente_dias

    @property
    def gamma(self) -> float:
        """Taxa de saída de "Infectado": quanto maior, mais rápido ele se recupera ou morre."""
        return 1.0 / self.periodo_infeccioso_dias

    @property
    def beta0(self) -> float:
        """Taxa de transmissão SEM nenhuma medida de contenção. Vem de R0 = beta0 / gamma."""
        return self.R0 * self.gamma


@dataclass
class Politica:
    """Quarentena decretada pelo poder público."""

    modo: str = "fixa"              # "fixa": sempre ativa | "reativa": liga e desliga conforme os infectados
    rigor: float = 0.0              # intensidade da quarentena quando ativa (0 = nada, 1 = máxima)
    gatilho_liga: float = 0.005     # fração de infectados que LIGA a quarentena reativa
    gatilho_desliga: float = 0.001  # fração de infectados que DESLIGA a quarentena reativa


@dataclass
class Comportamento:
    """Como a população reage à quarentena."""

    adesao_base: float = 0.9             # fração que cumpre a quarentena quando nada atrapalha
    peso_fadiga: float = 0.2             # quanto a adesão cai quando o cansaço está no máximo
    fadiga_subida_dias: float = 40.0     # tempo para o cansaço crescer enquanto há quarentena
    fadiga_descida_dias: float = 30.0    # tempo para o cansaço sumir quando não há quarentena
    desinformacao: float = 0.5           # intensidade da desinformação (0 = nenhuma, 1 = máxima)
    peso_desinformacao: float = 0.6      # quanto a desinformação reduz a adesão


@dataclass
class Mobilidade:
    """Deslocamento de pessoas entre municípios."""

    fluxo: float = 0.08               # fração da população que se desloca para outros municípios
    expoente_distancia: float = 2.0   # quanto maior, menos as pessoas viajam para longe


@dataclass
class Modulos:
    """Liga ou desliga cada módulo opcional do modelo."""

    fadiga: bool = True           # cansaço de seguir a quarentena ao longo do tempo
    desinformacao: bool = False   # desinformação reduz a adesão à quarentena


@dataclass
class Execucao:
    """Configuração da rodada (não faz parte da biologia do vírus)."""

    origem: str = "Rio de Janeiro"   # município onde está o primeiro caso (ignorado se houver só uma região)
    populacao_total: int = 1_000_000  # população, quando se simula uma região única
    dias: int = 365                  # quantos dias simular
    casos_iniciais: int = 10         # infectados no dia 0, no município de origem
    passo_dt: float = 0.1            # passo do cálculo numérico, em dias (menor = mais preciso e mais lento)


@dataclass
class ParametrosSimulacao:
    """Todos os parâmetros de uma simulação, juntos."""

    virus: Virus = field(default_factory=Virus)
    politica: Politica = field(default_factory=Politica)
    comportamento: Comportamento = field(default_factory=Comportamento)
    mobilidade: Mobilidade = field(default_factory=Mobilidade)
    modulos: Modulos = field(default_factory=Modulos)
    execucao: Execucao = field(default_factory=Execucao)

    def validar(self) -> None:
        """Confere se os valores são plausíveis. Se não forem, levanta ValueError explicando o motivo."""
        v, pol, c, mob, ex = self.virus, self.politica, self.comportamento, self.mobilidade, self.execucao

        def exigir(condicao: bool, mensagem: str) -> None:
            if not condicao:
                raise ValueError(mensagem)

        exigir(v.R0 > 0, "R0 deve ser maior que zero.")
        exigir(v.periodo_latente_dias > 0, "O período latente deve ser maior que zero.")
        exigir(v.periodo_infeccioso_dias > 0, "O período infeccioso deve ser maior que zero.")
        exigir(0 <= v.letalidade <= 1, "A letalidade deve estar entre 0 e 1 (0% a 100%).")
        exigir(pol.modo in ("fixa", "reativa"), "O tipo de política deve ser 'fixa' ou 'reativa'.")
        # Estes valores são proporções: precisam estar entre 0 e 1.
        proporcoes = (("rigor da quarentena", pol.rigor), ("adesão máxima", c.adesao_base),
                      ("peso da fadiga", c.peso_fadiga), ("desinformação", c.desinformacao),
                      ("efeito da desinformação", c.peso_desinformacao), ("fluxo de deslocamento", mob.fluxo))
        for nome, valor in proporcoes:
            exigir(0 <= valor <= 1, f"{nome.capitalize()} deve estar entre 0 e 1.")
        exigir(0 < pol.gatilho_desliga <= pol.gatilho_liga <= 1,
               "Os gatilhos da política reativa devem satisfazer 0 < desliga <= liga <= 1.")
        exigir(c.fadiga_subida_dias > 0 and c.fadiga_descida_dias > 0, "Os tempos da fadiga devem ser positivos.")
        exigir(ex.dias > 0, "Os dias de simulação devem ser um número positivo.")
        exigir(ex.casos_iniciais > 0, "Deve haver pelo menos um caso inicial.")
        exigir(ex.populacao_total > 0, "A população total deve ser positiva.")
        exigir(0 < ex.passo_dt <= 1, "O passo de cálculo deve estar entre 0 e 1 dia.")

    def copia(self) -> "ParametrosSimulacao":
        """Cópia independente: mudar a cópia não altera o original (útil para comparar cenários)."""
        return copy.deepcopy(self)

    def obter(self, caminho: str):
        """Lê um valor pelo caminho "grupo.campo". Exemplo: obter("virus.R0")."""
        grupo, campo = caminho.split(".")
        return getattr(getattr(self, grupo), campo)

    def definir(self, caminho: str, valor) -> None:
        """Grava um valor pelo caminho "grupo.campo". Exemplo: definir("virus.R0", 3.0)."""
        grupo, campo = caminho.split(".")
        setattr(getattr(self, grupo), campo, valor)
