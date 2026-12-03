"""Calibração do modelo SEIRD com séries reais de óbitos observados (UC06 e UC07)."""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np
import pandas as pd
from scipy.optimize import minimize

from .indicadores import obitos_por_dia
from .modelo import Resultado, simular
from .parametros import ParametrosSimulacao


@dataclass
class ResultadoCalibracao:
    parametros_ajustados: ParametrosSimulacao
    resultado_simulado: Resultado
    datas: list[str]
    obitos_diarios_reais: np.ndarray
    obitos_acumulados_reais: np.ndarray
    obitos_diarios_simulados: np.ndarray
    obitos_acumulados_simulados: np.ndarray
    metodo: str
    metrica: str
    erro: float
    valores_otimizados: dict[str, float]


def preparar_serie_obitos(df_csv: pd.DataFrame) -> pd.DataFrame:
    """Normaliza um CSV de óbitos observados.

    Aceita colunas:
      - 'data' (AAAA-MM-DD)
      - 'obitos' (óbitos novos no dia) OU 'obitos_acumulados' (calcula a diferença diária)
    Se houver vários municípios no CSV, agrega o total diário da região.
    """
    df = df_csv.copy()
    df.columns = [c.strip().lower() for c in df.columns]

    if "data" not in df.columns:
        raise ValueError("O CSV de óbitos precisa conter a coluna 'data' (AAAA-MM-DD).")

    df["data"] = pd.to_datetime(df["data"]).dt.strftime("%Y-%m-%d")

    if "obitos" in df.columns:
        agrupado = df.groupby("data", as_index=False)["obitos"].sum().sort_values("data")
        agrupado["obitos"] = agrupado["obitos"].clip(lower=0).astype(float)
        agrupado["obitos_acumulados"] = agrupado["obitos"].cumsum()
    elif "obitos_acumulados" in df.columns:
        agrupado = df.groupby("data", as_index=False)["obitos_acumulados"].max().sort_values("data")
        diff = np.diff(agrupado["obitos_acumulados"].to_numpy(dtype=float), prepend=0.0)
        agrupado["obitos"] = np.clip(diff, 0.0, None)
    else:
        raise ValueError("O CSV precisa ter a coluna 'obitos' (diários) ou 'obitos_acumulados'.")

    return agrupado.reset_index(drop=True)


def calibrar_modelo(
    params_base: ParametrosSimulacao,
    municipios: pd.DataFrame,
    serie_obitos: pd.DataFrame,
    alvo: str = "acumulados",
    ajustar_r0: bool = True,
    ajustar_adesao: bool = True,
    ajustar_fadiga: bool = True,
    max_iter: int = 80,
) -> ResultadoCalibracao:
    """Ajusta parâmetros do modelo aos óbitos observados usando Nelder-Mead (SciPy)."""
    df_obs = preparar_serie_obitos(serie_obitos)
    n_dias = len(df_obs) - 1
    if n_dias < 7:
        raise ValueError("A série de óbitos precisa ter pelo menos 8 dias para calibração.")

    obs_diario = df_obs["obitos"].to_numpy(dtype=float)
    obs_acum = df_obs["obitos_acumulados"].to_numpy(dtype=float)

    # Define quais parâmetros entram no vetor de otimização: (caminho, chute_inicial, min, max)
    especificacoes: list[tuple[str, float, float, float]] = []
    if ajustar_r0:
        especificacoes.append(("virus.R0", params_base.virus.R0, 1.1, 5.5))
    if ajustar_adesao:
        especificacoes.append(("comportamento.adesao_base", params_base.comportamento.adesao_base, 0.1, 1.0))
    if ajustar_fadiga and params_base.modulos.fadiga:
        especificacoes.append(("comportamento.peso_fadiga", params_base.comportamento.peso_fadiga, 0.0, 0.9))
    if params_base.modulos.desinformacao:
        especificacoes.append(("comportamento.peso_desinformacao", params_base.comportamento.peso_desinformacao, 0.0, 0.95))

    if not especificacoes:
        especificacoes.append(("politica.rigor", max(params_base.politica.rigor, 0.3), 0.0, 1.0))

    x0 = np.array([e[1] for e in especificacoes], dtype=float)
    limites = [(e[2], e[3]) for e in especificacoes]

    def montar_params(vetor: np.ndarray) -> ParametrosSimulacao:
        p = params_base.copia()
        p.execucao.dias = n_dias
        for (caminho, _, vmin, vmax), val in zip(especificacoes, vetor):
            p.definir(caminho, float(np.clip(val, vmin, vmax)))
        return p

    def funcao_custo(vetor: np.ndarray) -> float:
        # Penaliza suavemente fora dos limites
        penalidade = 0.0
        for val, (vmin, vmax) in zip(vetor, limites):
            if val < vmin:
                penalidade += 1e6 * (vmin - val) ** 2
            elif val > vmax:
                penalidade += 1e6 * (val - vmax) ** 2

        p = montar_params(vetor)
        try:
            res = simular(p, municipios)
        except Exception:
            return 1e12

        sim_diario = obitos_por_dia(res)
        sim_acum = np.cumsum(sim_diario)

        if alvo == "diarios":
            erro = float(np.sqrt(np.mean((sim_diario - obs_diario) ** 2)))
        else:
            erro = float(np.sqrt(np.mean((sim_acum - obs_acum) ** 2)))

        return erro + penalidade

    opt = minimize(
        funcao_custo,
        x0,
        method="Nelder-Mead",
        options={"maxiter": max_iter, "xatol": 1e-3, "fatol": 1.0},
    )

    params_finais = montar_params(opt.x)
    res_final = simular(params_finais, municipios)
    sim_diario_final = obitos_por_dia(res_final)
    sim_acum_final = np.cumsum(sim_diario_final)

    rmse_final = float(
        np.sqrt(np.mean(((sim_diario_final if alvo == "diarios" else sim_acum_final) -
                         (obs_diario if alvo == "diarios" else obs_acum)) ** 2))
    )

    valores_ajustados = {caminho: round(params_finais.obter(caminho), 4) for caminho, *_ in especificacoes}

    return ResultadoCalibracao(
        parametros_ajustados=params_finais,
        resultado_simulado=res_final,
        datas=df_obs["data"].tolist(),
        obitos_diarios_reais=obs_diario,
        obitos_acumulados_reais=obs_acum,
        obitos_diarios_simulados=sim_diario_final,
        obitos_acumulados_simulados=sim_acum_final,
        metodo="Nelder-Mead",
        metrica=f"RMSE ({alvo})",
        erro=rmse_final,
        valores_otimizados=valores_ajustados,
    )