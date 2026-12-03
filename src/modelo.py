"""O modelo: as equações da epidemia e o cálculo dia após dia.

Leia junto com docs/EXPLICACAO_PARA_A_BANCA.md. Resumo da ideia:

* Cada município tem a população dividida em 5 grupos ("compartimentos"):
      S  Suscetível  ainda pode pegar a doença
      E  Exposto     pegou, mas ainda não transmite
      I  Infectado   transmite para os outros
      R  Recuperado  já passou pela doença e está imune
      D  Morto
  Todos são frações da população do município (0 a 1).
* As pessoas passam de um grupo para o próximo: S → E → I → R (ou D).
* Os municípios se influenciam porque as pessoas se deslocam (matriz W).
* A quarentena reduz os contatos. Quem decide quanto é a ADESÃO das pessoas,
  que cai com a FADIGA (cansaço) e com a DESINFORMAÇÃO. Os dois são módulos
  opcionais.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .dados import regiao_unica
from .mobilidade import matriz_mobilidade
from .parametros import ParametrosSimulacao

logger = logging.getLogger(__name__)

# O estado da epidemia é uma tabela "y" com uma linha por grandeza e uma coluna por município.
# Estas constantes dizem qual é a linha de cada grandeza: y[I] são os infectados de todos os municípios.
S, E, I, R, D, F = range(6)      # F = fadiga (cansaço de seguir a quarentena)
N_GRANDEZAS = 6


@dataclass
class Resultado:
    """Tudo o que uma simulação produz.

    `estado` tem formato (dias+1, grandezas, municípios): estado[dia, I, k] é a fração
    de infectados do município k naquele dia.
    """

    parametros: ParametrosSimulacao
    nomes: list[str]               # nome de cada município
    populacao: np.ndarray          # habitantes de cada município
    latitude: np.ndarray
    longitude: np.ndarray
    dias: np.ndarray               # 0, 1, 2, ...
    estado: np.ndarray             # frações de S, E, I, R, D e fadiga: (dias+1, 6, municípios)
    adesao: np.ndarray             # adesão à quarentena em cada dia e município: (dias+1, municípios)
    reducao: np.ndarray            # fração dos contatos eliminada: (dias+1, municípios)
    nivel_quarentena: np.ndarray   # rigor aplicado em cada dia (0 = quarentena desligada): (dias+1,)
    indice_origem: int = 0         # posição, em `nomes`, do município do primeiro caso

    # Atalhos de leitura: cada um devolve (dias+1, municípios)
    @property
    def suscetiveis(self) -> np.ndarray:
        return self.estado[:, S, :]

    @property
    def expostos(self) -> np.ndarray:
        return self.estado[:, E, :]

    @property
    def infectados(self) -> np.ndarray:
        return self.estado[:, I, :]

    @property
    def recuperados(self) -> np.ndarray:
        return self.estado[:, R, :]

    @property
    def mortos(self) -> np.ndarray:
        return self.estado[:, D, :]

    @property
    def fadiga(self) -> np.ndarray:
        return self.estado[:, F, :]

    @property
    def populacao_total(self) -> float:
        return float(self.populacao.sum())

    def regiao(self, serie_por_municipio: np.ndarray) -> np.ndarray:
        """Junta os municípios numa série só (média ponderada pela população): (dias+1,)."""
        return (serie_por_municipio * self.populacao).sum(axis=1) / self.populacao.sum()


class SimuladorEpidemiologico:
    """Simula a epidemia em uma região única ou em vários municípios ligados entre si.

    Uso:
        SimuladorEpidemiologico(params).executar()               # região única
        SimuladorEpidemiologico(params, municipios).executar()   # vários municípios
    """

    def __init__(self, params: ParametrosSimulacao, municipios: pd.DataFrame | None = None):
        params.validar()
        self.p = params
        if municipios is None:
            municipios = regiao_unica(params.execucao.populacao_total)
        self.nomes = municipios["municipio"].tolist()
        self.populacao = municipios["populacao"].to_numpy(dtype=float)
        self.latitude = municipios["lat"].to_numpy(dtype=float)
        self.longitude = municipios["lon"].to_numpy(dtype=float)
        self.n = len(self.nomes)

        # Onde começa a epidemia
        if self.n == 1:
            self.indice_origem = 0
        elif params.execucao.origem in self.nomes:
            self.indice_origem = self.nomes.index(params.execucao.origem)
        else:
            raise ValueError(f"Município de origem desconhecido: {params.execucao.origem!r}")

        # Quem se desloca para onde (não muda durante a simulação)
        self.W = matriz_mobilidade(self.populacao, self.latitude, self.longitude,
                                   params.mobilidade.fluxo, params.mobilidade.expoente_distancia)

    # ------------------------------------------------------------------ #
    # 1) Comportamento: quanto os contatos diminuem
    # ------------------------------------------------------------------ #
    def comportamento(self, fadiga: np.ndarray, nivel_quarentena: float) -> tuple[np.ndarray, np.ndarray]:
        """Devolve (adesao, reducao) de cada município.

        adesao  = fração das pessoas que cumpre a quarentena.
                  Começa em `adesao_base` e é diminuída pela desinformação e pela fadiga.
        reducao = fração dos contatos que deixa de acontecer = rigor da quarentena × adesão.
        """
        c, modulos = self.p.comportamento, self.p.modulos

        # Cada módulo desligado vira um "desconto" zero e não muda nada.
        desconto_desinformacao = c.peso_desinformacao * c.desinformacao if modulos.desinformacao else 0.0
        peso_fadiga = c.peso_fadiga if modulos.fadiga else 0.0

        adesao = c.adesao_base * (1 - desconto_desinformacao) * (1 - peso_fadiga * fadiga)
        reducao = nivel_quarentena * adesao
        return adesao, reducao

    # ------------------------------------------------------------------ #
    # 2) As equações: como o estado muda a cada instante
    # ------------------------------------------------------------------ #
    def derivadas(self, y: np.ndarray, nivel_quarentena: float) -> np.ndarray:
        """Velocidade de mudança de cada grandeza (dy/dt), em "por dia".

        Cada linha abaixo é uma das equações do docs/MODELO.md.
        """
        v = self.p.virus
        suscetiveis, expostos, infectados, fadiga = y[S], y[E], y[I], y[F]

        _, reducao = self.comportamento(fadiga, nivel_quarentena)

        # A redução de contatos diminui tanto a transmissão local quanto as viagens.
        W = self.W * (1 - reducao)[:, None]
        fracao_que_viaja = W.sum(axis=1)
        beta = v.beta0 * (1 - reducao)       # taxa de transmissão com a quarentena

        # Força de infecção: chance de um suscetível ser infectado por dia.
        # Vem dos infectados do próprio município (parte que não viaja) e dos municípios visitados.
        forca_de_infeccao = beta * ((1 - fracao_que_viaja) * infectados + W @ infectados)

        novas_infeccoes = forca_de_infeccao * suscetiveis

        dS = -novas_infeccoes                                  # suscetíveis diminuem
        dE = novas_infeccoes - v.sigma * expostos              # entram infectados novos, saem os que passam a transmitir
        dI = v.sigma * expostos - v.gamma * infectados         # entram os que passam a transmitir, saem os que terminam
        dR = v.gamma * (1 - v.letalidade) * infectados         # quem termina e sobrevive
        dD = v.gamma * v.letalidade * infectados               # quem termina e morre

        # Fadiga: sobe enquanto há quarentena e desce quando ela termina.
        if self.p.modulos.fadiga:
            c = self.p.comportamento
            dF = ((1 - fadiga) * nivel_quarentena / c.fadiga_subida_dias
                  - fadiga * (1 - nivel_quarentena) / c.fadiga_descida_dias)
        else:
            dF = np.zeros_like(fadiga)

        return np.array([dS, dE, dI, dR, dD, dF])

    # ------------------------------------------------------------------ #
    # 3) Política pública: a quarentena está ligada hoje?
    # ------------------------------------------------------------------ #
    def quarentena_esta_ligada(self, y: np.ndarray, estava_ligada: bool) -> bool:
        """Decide uma vez por dia. Na política reativa há dois gatilhos (liga em um valor, desliga em outro menor)."""
        politica = self.p.politica
        if politica.modo == "fixa":
            return True
        prevalencia = (y[I] * self.populacao).sum() / self.populacao.sum()
        if not estava_ligada and prevalencia > politica.gatilho_liga:
            return True
        if estava_ligada and prevalencia < politica.gatilho_desliga:
            return False
        return estava_ligada

    # ------------------------------------------------------------------ #
    # 4) Executar a simulação
    # ------------------------------------------------------------------ #
    def estado_inicial(self, casos_iniciais: int) -> np.ndarray:
        """Todos suscetíveis, exceto os primeiros infectados no município de origem."""
        y = np.zeros((N_GRANDEZAS, self.n))
        y[S] = 1.0
        fracao = casos_iniciais / self.populacao[self.indice_origem]
        y[S, self.indice_origem] -= fracao
        y[I, self.indice_origem] = fracao
        return y

    def avancar_um_dia(self, y: np.ndarray, nivel_quarentena: float) -> np.ndarray:
        """Calcula o estado do dia seguinte pelo método de Runge-Kutta de 4ª ordem.

        A ideia: em vez de dar um passo só de 1 dia usando a velocidade do início, dividimos o
        dia em passos pequenos (`passo_dt`) e, em cada um, usamos uma média de 4 velocidades
        medidas ao longo do passo. Isso é muito mais preciso do que o método de Euler.
        """
        passos = int(round(1 / self.p.execucao.passo_dt))
        dt = 1.0 / passos
        for _ in range(passos):
            k1 = self.derivadas(y, nivel_quarentena)
            k2 = self.derivadas(y + dt / 2 * k1, nivel_quarentena)
            k3 = self.derivadas(y + dt / 2 * k2, nivel_quarentena)
            k4 = self.derivadas(y + dt * k3, nivel_quarentena)
            y = y + dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        return y

    def executar(self, infectados_iniciais: int | None = None) -> Resultado:
        """Roda a simulação inteira e devolve um Resultado."""
        ex = self.p.execucao
        casos = infectados_iniciais if infectados_iniciais is not None else ex.casos_iniciais
        logger.info("Simulação: %d município(s), %d dias, %d caso(s) inicial(is).", self.n, ex.dias, casos)

        y = self.estado_inicial(casos)
        estado = np.zeros((ex.dias + 1, N_GRANDEZAS, self.n))
        adesao = np.zeros((ex.dias + 1, self.n))
        reducao = np.zeros((ex.dias + 1, self.n))
        nivel_por_dia = np.zeros(ex.dias + 1)

        def registrar(dia: int, nivel: float) -> None:
            """Guarda o estado de hoje."""
            estado[dia] = y
            nivel_por_dia[dia] = nivel
            adesao[dia], reducao[dia] = self.comportamento(y[F], nivel)

        ligada = self.quarentena_esta_ligada(y, estava_ligada=False)
        nivel = self.p.politica.rigor if ligada else 0.0
        registrar(0, nivel)

        for dia in range(1, ex.dias + 1):
            ligada = self.quarentena_esta_ligada(y, ligada)
            nivel = self.p.politica.rigor if ligada else 0.0
            y = self.avancar_um_dia(y, nivel)
            registrar(dia, nivel)

        return Resultado(parametros=self.p.copia(), nomes=self.nomes, populacao=self.populacao,
                         latitude=self.latitude, longitude=self.longitude, dias=np.arange(ex.dias + 1),
                         estado=estado, adesao=adesao, reducao=reducao,
                         nivel_quarentena=nivel_por_dia, indice_origem=self.indice_origem)


def simular(params: ParametrosSimulacao, municipios: pd.DataFrame | None = None) -> Resultado:
    """Atalho: cria o simulador e executa."""
    return SimuladorEpidemiologico(params, municipios).executar()
