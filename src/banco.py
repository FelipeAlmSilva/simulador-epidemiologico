"""Banco de dados (SQLite): salvar, reabrir e consultar simulações.

O esquema das tabelas está em src/schema.sql (e no MER em docs/). Este arquivo só faz
a ponte entre o Python e o banco; nenhuma conta do modelo é feita aqui.

Fluxo típico:
    conn = conectar("resultados/simulador.db")        # cria o arquivo e as tabelas, se preciso
    id_conjunto = salvar_conjunto_dados(conn, "RJ exemplo", municipios)
    id_simulacao = salvar_simulacao(conn, "Quarentena 60%", resultado, id_conjunto)
    params = carregar_parametros(conn, id_simulacao)
"""
from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

import pandas as pd

from . import VERSAO
from .catalogo import FONTES, PARAMETROS
from .indicadores import series_regiao
from .modelo import Resultado
from .parametros import ParametrosSimulacao

CAMINHO_SCHEMA = Path(__file__).with_name("schema.sql")


# --------------------------------------------------------------------------- #
# Conexão e preparação
# --------------------------------------------------------------------------- #
def conectar(caminho: str | Path = ":memory:") -> sqlite3.Connection:
    """Abre o banco, cria as tabelas se não existirem e carrega o catálogo de parâmetros e fontes."""
    if str(caminho) != ":memory:":
        Path(caminho).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(caminho))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")      # o SQLite não confere chaves estrangeiras sem isto
    conn.executescript(CAMINHO_SCHEMA.read_text(encoding="utf-8"))
    carregar_catalogo(conn)
    return conn


def carregar_catalogo(conn: sqlite3.Connection) -> None:
    """Grava as fontes, os parâmetros e o vínculo parâmetro-fonte (pode ser repetido sem duplicar)."""
    with conn:
        for f in FONTES:
            conn.execute("INSERT OR IGNORE INTO fonte (codigo, referencia, doi_url, tipo) VALUES (?, ?, ?, ?)",
                         (f.codigo, f.referencia, f.doi_url, f.tipo))
        for p in PARAMETROS:
            conn.execute(
                "INSERT OR IGNORE INTO parametro (caminho, grupo, rotulo, unidade, status, origem_texto, descricao, modulo) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (p.caminho, p.caminho.split(".")[0], p.rotulo, p.unidade, p.status, p.origem, p.descricao, p.modulo))
            for codigo in p.fontes:
                conn.execute(
                    "INSERT OR IGNORE INTO parametro_fonte (parametro_id, fonte_id) "
                    "SELECT p.id, f.id FROM parametro p, fonte f WHERE p.caminho = ? AND f.codigo = ?",
                    (p.caminho, codigo))


# --------------------------------------------------------------------------- #
# Dados de entrada
# --------------------------------------------------------------------------- #
def salvar_conjunto_dados(conn: sqlite3.Connection, nome: str, municipios: pd.DataFrame,
                          descricao: str = "", ano: int | None = None, fonte_codigo: str | None = None) -> int:
    """Grava uma lista de municípios e devolve o id do conjunto.

    Se exatamente os mesmos dados já foram gravados antes, devolve o id existente.
    """
    conteudo = municipios[["municipio", "populacao", "lat", "lon"]].to_csv(index=False)
    hash_conteudo = hashlib.sha256(conteudo.encode("utf-8")).hexdigest()

    existente = conn.execute("SELECT id FROM conjunto_dados WHERE hash_conteudo = ?", (hash_conteudo,)).fetchone()
    if existente:
        return existente["id"]

    with conn:
        fonte_id = None
        if fonte_codigo:
            linha = conn.execute("SELECT id FROM fonte WHERE codigo = ?", (fonte_codigo,)).fetchone()
            fonte_id = linha["id"] if linha else None
        conjunto_id = conn.execute(
            "INSERT INTO conjunto_dados (nome, descricao, ano, fonte_id, hash_conteudo) VALUES (?, ?, ?, ?, ?)",
            (nome, descricao, ano, fonte_id, hash_conteudo)).lastrowid
        for m in municipios.itertuples(index=False):
            latitude = None if pd.isna(m.lat) else float(m.lat)
            longitude = None if pd.isna(m.lon) else float(m.lon)
            conn.execute(
                "INSERT INTO municipio (conjunto_dados_id, nome, populacao, latitude, longitude) VALUES (?, ?, ?, ?, ?)",
                (conjunto_id, m.municipio, int(m.populacao), latitude, longitude))
    return conjunto_id


def _ids_dos_municipios(conn: sqlite3.Connection, conjunto_id: int) -> dict[str, int]:
    linhas = conn.execute("SELECT id, nome FROM municipio WHERE conjunto_dados_id = ? ORDER BY id", (conjunto_id,))
    return {linha["nome"]: linha["id"] for linha in linhas}


# --------------------------------------------------------------------------- #
# Simulações
# --------------------------------------------------------------------------- #
def _como_valor_do_banco(valor) -> tuple[float | None, str | None]:
    """Converte um parâmetro para (valor_numerico, valor_texto): texto fica como texto, o resto vira número."""
    if isinstance(valor, str):
        return None, valor
    return float(valor), None        # inclui booleanos: True -> 1.0, False -> 0.0


def salvar_simulacao(conn: sqlite3.Connection, nome: str, resultado: Resultado, conjunto_id: int,
                     observacao: str = "", data_inicio: str | None = None) -> int:
    """Grava uma simulação completa (parâmetros e resultados) e devolve o id dela."""
    ids = _ids_dos_municipios(conn, conjunto_id)
    ids_na_ordem = [ids[n] for n in resultado.nomes]       # KeyError se o município não for do conjunto
    origem_id = ids_na_ordem[resultado.indice_origem]
    p = resultado.parametros

    with conn:
        simulacao_id = conn.execute(
            "INSERT INTO simulacao (nome, versao_simulador, data_inicio, conjunto_dados_id, municipio_origem_id, observacao) "
            "VALUES (?, ?, ?, ?, ?, ?)", (nome, VERSAO, data_inicio, conjunto_id, origem_id, observacao)).lastrowid

        # 1) o valor de cada parâmetro usado
        for info in PARAMETROS:
            numerico, texto = _como_valor_do_banco(p.obter(info.caminho))
            conn.execute(
                "INSERT INTO valor_parametro (simulacao_id, parametro_id, valor_numerico, valor_texto) "
                "SELECT ?, id, ?, ? FROM parametro WHERE caminho = ?", (simulacao_id, numerico, texto, info.caminho))

        # 2) a série diária da região
        s = series_regiao(resultado)
        conn.executemany(
            "INSERT INTO resultado_regiao_dia (simulacao_id, dia, suscetiveis, expostos, infectados, recuperados, "
            "mortos, rt, nivel_quarentena) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [(simulacao_id, int(r.dia), r.suscetiveis, r.expostos, r.infectados, r.recuperados, r.mortos, r.rt,
              r.quarentena_ativa) for r in s.itertuples(index=False)])

        # 3) o estado de cada município em cada dia
        conn.executemany(
            "INSERT INTO resultado_municipio_dia (simulacao_id, municipio_id, dia, conjunto_dados_id, suscetivel, "
            "exposto, infectado, recuperado, morto, fadiga, adesao, reducao) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ((simulacao_id, ids_na_ordem[k], int(dia), conjunto_id,
              float(resultado.suscetiveis[dia, k]), float(resultado.expostos[dia, k]),
              float(resultado.infectados[dia, k]), float(resultado.recuperados[dia, k]),
              float(resultado.mortos[dia, k]), float(resultado.fadiga[dia, k]),
              float(resultado.adesao[dia, k]), float(resultado.reducao[dia, k]))
             for k in range(len(resultado.nomes)) for dia in resultado.dias))
    return simulacao_id


def listar_simulacoes(conn: sqlite3.Connection) -> pd.DataFrame:
    """Uma linha por simulação salva, da mais recente para a mais antiga."""
    return pd.read_sql_query(
        "SELECT s.id, s.nome, s.criada_em, c.nome AS conjunto_dados, "
        "       (SELECT COUNT(*) FROM municipio m WHERE m.conjunto_dados_id = c.id) AS municipios, "
        "       (SELECT MAX(dia) FROM resultado_regiao_dia r WHERE r.simulacao_id = s.id) AS dias, "
        "       (SELECT mortos FROM resultado_regiao_dia r WHERE r.simulacao_id = s.id ORDER BY dia DESC LIMIT 1) AS mortos "
        "FROM simulacao s JOIN conjunto_dados c ON c.id = s.conjunto_dados_id ORDER BY s.id DESC", conn)


def carregar_parametros(conn: sqlite3.Connection, simulacao_id: int) -> ParametrosSimulacao:
    """Reconstrói os parâmetros de uma simulação salva (permite rodá-la de novo)."""
    sim = conn.execute(
        "SELECT s.conjunto_dados_id, m.nome AS origem FROM simulacao s "
        "JOIN municipio m ON m.id = s.municipio_origem_id WHERE s.id = ?", (simulacao_id,)).fetchone()
    if sim is None:
        raise KeyError(f"Simulação {simulacao_id} não existe.")

    params = ParametrosSimulacao()
    linhas = conn.execute(
        "SELECT p.caminho, v.valor_numerico, v.valor_texto FROM valor_parametro v "
        "JOIN parametro p ON p.id = v.parametro_id WHERE v.simulacao_id = ?", (simulacao_id,))
    for linha in linhas:
        tipo = type(params.obter(linha["caminho"]))      # bool, int, float ou str
        valor = linha["valor_texto"] if tipo is str else linha["valor_numerico"]
        params.definir(linha["caminho"], tipo(round(valor)) if tipo is int else tipo(valor))

    params.execucao.origem = sim["origem"]
    populacao = conn.execute("SELECT SUM(populacao) AS total FROM municipio WHERE conjunto_dados_id = ?",
                             (sim["conjunto_dados_id"],)).fetchone()["total"]
    params.execucao.populacao_total = int(populacao)
    return params


def carregar_serie_regiao(conn: sqlite3.Connection, simulacao_id: int) -> pd.DataFrame:
    """Série diária da região (em pessoas) de uma simulação salva."""
    return pd.read_sql_query(
        "SELECT dia, suscetiveis, expostos, infectados, recuperados, mortos, rt, nivel_quarentena "
        "FROM resultado_regiao_dia WHERE simulacao_id = ? ORDER BY dia", conn, params=(simulacao_id,))


def origem_dos_parametros(conn: sqlite3.Connection, simulacao_id: int) -> pd.DataFrame:
    """Para cada parâmetro da simulação: valor usado, status e fontes (responde "de onde veio este número?")."""
    return pd.read_sql_query(
        "SELECT p.rotulo AS parametro, COALESCE(v.valor_texto, CAST(v.valor_numerico AS TEXT)) AS valor, "
        "       p.unidade, p.status, p.origem_texto AS origem, "
        "       COALESCE(GROUP_CONCAT(f.codigo, ', '), '') AS fontes "
        "FROM valor_parametro v JOIN parametro p ON p.id = v.parametro_id "
        "LEFT JOIN parametro_fonte pf ON pf.parametro_id = p.id LEFT JOIN fonte f ON f.id = pf.fonte_id "
        "WHERE v.simulacao_id = ? GROUP BY p.id ORDER BY p.id", conn, params=(simulacao_id,))


def excluir_simulacao(conn: sqlite3.Connection, simulacao_id: int) -> None:
    """Apaga a simulação e, em cascata, seus valores e resultados."""
    with conn:
        conn.execute("DELETE FROM simulacao WHERE id = ?", (simulacao_id,))

def salvar_calibracao_db(
    conn: sqlite3.Connection,
    simulacao_id: int,
    metodo: str,
    metrica: str,
    erro: float,
    periodo_inicio: str,
    periodo_fim: str,
    referencia_fonte: str = "Painel COVID-19 / SES-RJ & DATASUS (SIVEP-Gripe / SIM)",
) -> int:
    """Registra a fonte observacional e o resultado da calibração no banco SQLite."""
    with conn:
        conn.execute(
            "INSERT OR IGNORE INTO fonte (codigo, referencia, tipo, data_acesso) VALUES (?, ?, 'dado_oficial', date('now'))",
            ("datasus_rj", referencia_fonte),
        )
        fonte_id = conn.execute("SELECT id FROM fonte WHERE codigo = 'datasus_rj'").fetchone()["id"]
        cal_id = conn.execute(
            "INSERT INTO calibracao (simulacao_id, fonte_id, metodo, metrica, erro, periodo_inicio, periodo_fim) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (simulacao_id, fonte_id, metodo, metrica, float(erro), periodo_inicio, periodo_fim),
        ).lastrowid
    return cal_id

def salvar_calibracao_db(
    conn: sqlite3.Connection,
    simulacao_id: int,
    metodo: str,
    metrica: str,
    erro: float,
    periodo_inicio: str,
    periodo_fim: str,
    referencia_fonte: str = "Painel COVID-19 / SES-RJ & DATASUS (SIVEP-Gripe / SIM)",
) -> int:
    """Registra a fonte observacional e o resultado da calibração no banco SQLite."""
    with conn:
        conn.execute(
            "INSERT OR IGNORE INTO fonte (codigo, referencia, tipo, data_acesso) VALUES (?, ?, 'dado_oficial', date('now'))",
            ("datasus_rj", referencia_fonte),
        )
        fonte_id = conn.execute("SELECT id FROM fonte WHERE codigo = 'datasus_rj'").fetchone()["id"]
        cal_id = conn.execute(
            "INSERT INTO calibracao (simulacao_id, fonte_id, metodo, metrica, erro, periodo_inicio, periodo_fim) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (simulacao_id, fonte_id, metodo, metrica, float(erro), periodo_inicio, periodo_fim),
        ).lastrowid
    return cal_id