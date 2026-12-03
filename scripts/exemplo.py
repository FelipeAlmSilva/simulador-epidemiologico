"""Exemplo completo: roda um cenário, mostra o resumo e salva no banco.

Como rodar (na pasta do projeto):    python -m scripts.exemplo
"""
from pathlib import Path

from src.banco import conectar, listar_simulacoes, salvar_conjunto_dados, salvar_simulacao
from src.dados import carregar_municipios
from src.indicadores import metricas
from src.modelo import simular
from src.parametros import ParametrosSimulacao

RAIZ = Path(__file__).resolve().parent.parent

municipios = carregar_municipios(RAIZ / "data" / "municipios_rj_exemplo.csv")

# Cenário: quarentena com 60% de rigor, com cansaço da população (fadiga)
parametros = ParametrosSimulacao()
parametros.politica.rigor = 0.6
parametros.modulos.fadiga = True

resultado = simular(parametros, municipios)
for nome, valor in metricas(resultado).items():
    print(f"{nome:>22}: {valor:10.2f}")

# Salva no banco (resultados/simulador.db) e lista o que há salvo
conn = conectar(RAIZ / "resultados" / "simulador.db")
conjunto = salvar_conjunto_dados(conn, "RJ exemplo (10 municípios)", municipios)
salvar_simulacao(conn, "Quarentena 60% com fadiga", resultado, conjunto)
print(listar_simulacoes(conn).to_string(index=False))
