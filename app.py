from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from src.banco import (
    carregar_parametros,
    carregar_serie_regiao,
    conectar,
    excluir_simulacao,
    listar_simulacoes,
    origem_dos_parametros,
    salvar_calibracao_db,
    salvar_conjunto_dados,
    salvar_simulacao,
)
from src.calibracao import calibrar_modelo, preparar_serie_obitos
from src.dados import carregar_municipios, regiao_unica
from src.indicadores import metricas, series_regiao, tabela_municipios
from src.modelo import simular
from src.parametros import ParametrosSimulacao

st.set_page_config(
    page_title="Simulador Epidemiológico SEIRD",
    page_icon="🦠",
    layout="wide",
)

DB_PATH = Path("resultados/simulador.db")
CSV_EXEMPLO = Path("data/municipios_rj_exemplo.csv")

conn = conectar(DB_PATH)

st.title("🦠 Simulador Epidemiológico de Metapopulação (SEIRD)")
st.caption("Análise de cenários de contenção sob adesão imperfeita (fadiga e desinformação)")

# ==============================================================================
# BARRA LATERAL: UC01, UC02, UC03
# ==============================================================================
with st.sidebar:
    st.header("1. Fonte de Dados (UC01)")
    modo_dados = st.radio(
        "Recorte espacial",
        ["Municípios RJ (exemplo)", "Upload CSV", "Região única"],
    )

    municipios_df = None
    nome_conjunto = "Região Única"

    if modo_dados == "Municípios RJ (exemplo)":
        if CSV_EXEMPLO.exists():
            municipios_df = carregar_municipios(CSV_EXEMPLO)
            nome_conjunto = "RJ Exemplo (10 municípios)"
        else:
            st.warning("Arquivo data/municipios_rj_exemplo.csv não encontrado. Usando região única.")
            municipios_df = regiao_unica(1_000_000)
    elif modo_dados == "Upload CSV":
        arquivo_csv = st.file_uploader("CSV (municipio, populacao, lat, lon)", type=["csv"])
        if arquivo_csv is not None:
            try:
                municipios_df = carregar_municipios(arquivo_csv)
                nome_conjunto = arquivo_csv.name
            except Exception as e:
                st.error(f"Erro no CSV: {e}")
                st.stop()
        else:
            st.info("Envie um CSV válido ou selecione outra fonte.")
            st.stop()
    else:
        pop_unica = st.number_input("População total", min_value=1000, value=1_000_000, step=50_000)
        municipios_df = regiao_unica(int(pop_unica), "Região Única")
        nome_conjunto = f"Região Única ({int(pop_unica):,})"

    params = ParametrosSimulacao()

    if len(municipios_df) > 1:
        nomes_mun = municipios_df["municipio"].tolist()
        idx_padrao = nomes_mun.index("Rio de Janeiro") if "Rio de Janeiro" in nomes_mun else 0
        params.execucao.origem = st.selectbox("Município de origem (foco inicial)", nomes_mun, index=idx_padrao)
    else:
        params.execucao.origem = municipios_df["municipio"].iloc[0]
        params.execucao.populacao_total = int(municipios_df["populacao"].iloc[0])

    st.divider()
    st.header("2. Parâmetros da Simulação (UC02)")

    with st.expander("Execução", expanded=True):
        params.execucao.dias = st.slider("Duração (dias)", 30, 730, 365, step=15)
        params.execucao.casos_iniciais = st.number_input("Casos iniciais", min_value=1, value=10, step=1)

    with st.expander("Vírus (SEIRD)", expanded=False):
        params.virus.R0 = st.slider("R0 (reprodução básica)", 0.5, 6.0, 2.66, step=0.05)
        params.virus.periodo_latente_dias = st.slider("Período latente (dias)", 0.5, 14.0, 2.8, step=0.1)
        params.virus.periodo_infeccioso_dias = st.slider("Período infeccioso (dias)", 0.5, 14.0, 3.0, step=0.1)
        ifr_pct = st.slider("Letalidade IFR (%)", 0.0, 10.0, 1.05, step=0.05)
        params.virus.letalidade = ifr_pct / 100.0

    with st.expander("Política de Quarentena", expanded=True):
        params.politica.modo = st.selectbox("Tipo de política", ["fixa", "reativa"])
        params.politica.rigor = st.slider("Rigor da quarentena", 0.0, 1.0, 0.6, step=0.05)
        if params.politica.modo == "reativa":
            liga_pct = st.slider("Gatilho para ligar (% infectados)", 0.05, 5.0, 0.50, step=0.05)
            desliga_pct = st.slider("Gatilho para desligar (% infectados)", 0.01, 2.0, 0.10, step=0.01)
            params.politica.gatilho_liga = liga_pct / 100.0
            params.politica.gatilho_desliga = desliga_pct / 100.0

    st.subheader("Módulos Comportamentais (UC03)")
    params.modulos.fadiga = st.toggle("Ativar Fadiga Comportamental", value=True)
    if params.modulos.fadiga:
        with st.expander("Configurar Fadiga", expanded=False):
            params.comportamento.adesao_base = st.slider("Adesão máxima basal", 0.1, 1.0, 0.9, step=0.05)
            params.comportamento.peso_fadiga = st.slider("Peso da fadiga", 0.0, 1.0, 0.2, step=0.05)
            params.comportamento.fadiga_subida_dias = st.slider("Subida da fadiga (dias)", 5.0, 120.0, 40.0, step=5.0)
            params.comportamento.fadiga_descida_dias = st.slider("Recuperação da fadiga (dias)", 5.0, 120.0, 30.0, step=5.0)

    params.modulos.desinformacao = st.toggle("Ativar Desinformação", value=False)
    if params.modulos.desinformacao:
        with st.expander("Configurar Desinformação", expanded=False):
            params.comportamento.desinformacao = st.slider("Intensidade da desinformação", 0.0, 1.0, 0.5, step=0.05)
            params.comportamento.peso_desinformacao = st.slider("Efeito da desinformação", 0.0, 1.0, 0.6, step=0.05)

    if len(municipios_df) > 1:
        with st.expander("Mobilidade Intermunicipal", expanded=False):
            params.mobilidade.fluxo = st.slider("Fluxo de deslocamento", 0.0, 0.5, 0.08, step=0.01)
            params.mobilidade.expoente_distancia = st.slider("Expoente da distância", 0.5, 4.0, 2.0, step=0.1)

    rodar_btn = st.button("▶ Executar Simulação (UC04)", type="primary", use_container_width=True)

# ==============================================================================
# EXECUÇÃO E ESTADO DA SESSÃO (UC04, UC15)
# ==============================================================================
if rodar_btn or "ultimo_resultado" not in st.session_state:
    try:
        params.validar()  # UC15
        res = simular(params, municipios_df)
        st.session_state["ultimo_resultado"] = res
        st.session_state["ultimo_municipios"] = municipios_df
        st.session_state["ultimo_nome_conjunto"] = nome_conjunto
    except ValueError as err:
        st.error(f"Parâmetros inválidos (UC15): {err}")
        st.stop()

res = st.session_state["ultimo_resultado"]
mun_atual = st.session_state["ultimo_municipios"]
conjunto_atual = st.session_state["ultimo_nome_conjunto"]

# ==============================================================================
# ABAS PRINCIPAIS: UC05, UC06-UC07, UC08, UC10-UC12, UC14
# ==============================================================================
aba_res, aba_cal, aba_comp, aba_banco, aba_doc = st.tabs([
    "📊 Resultados da Simulação (UC05)",
    "🎯 Calibração com Dados Reais (UC06–UC07)",
    "⚖️ Comparar Cenários (UC08)",
    "💾 Simulações Salvas & Fontes (UC10–UC12)",
    "📘 Modelo Matemático & Escopo (UC14)",
])

# ------------------------------------------------------------------------------
# ABA 1: VISUALIZAR RESULTADOS (UC05) + SALVAR (UC10)
# ------------------------------------------------------------------------------
with aba_res:
    m = metricas(res)
    series = series_regiao(res)

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Pico de Infectados", f"{m['pico_infectados_pct']:.2f}%", f"Dia {int(m['dia_pico'])}")
    c2.metric("População Atacada", f"{m['atacados_pct']:.1f}%")
    c3.metric("Óbitos Acumulados", f"{int(round(m['mortes_pessoas'])):,}", f"{m['mortes_pct']:.2f}% da pop.")
    c4.metric("Rt Máximo", f"{m['rt_maximo']:.2f}")
    c5.metric("Dias em Quarentena", f"{int(m['dias_quarentena'])} d")

    col_graf1, col_graf2 = st.columns(2)

    with col_graf1:
        st.subheader("Dinâmica dos Compartimentos SEIRD (%)")
        fig1, ax1 = plt.subplots(figsize=(7, 4))
        ax1.plot(series["dia"], series["suscetiveis_pct"], label="Suscetíveis (S)")
        ax1.plot(series["dia"], series["expostos_pct"], label="Expostos (E)")
        ax1.plot(series["dia"], series["infectados_pct"], label="Infectados (I)", linewidth=2.2)
        ax1.plot(series["dia"], series["recuperados_pct"], label="Recuperados (R)")
        ax1.plot(series["dia"], series["mortos_pct"], label="Mortos (D)", linestyle="--")
        ax1.set_xlabel("Dia")
        ax1.set_ylabel("% da População")
        ax1.grid(True, alpha=0.3)
        ax1.legend(loc="best", fontsize=8)
        st.pyplot(fig1)

    with col_graf2:
        st.subheader("Comportamento, Rigor e Rt Efetivo")
        fig2, ax2 = plt.subplots(figsize=(7, 4))
        ax2.plot(series["dia"], series["adesao_pct"], label="Adesão (%)", color="tab:green")
        ax2.plot(series["dia"], series["reducao_contatos_pct"], label="Redução de Contatos (%)", color="tab:blue")
        ax2.plot(series["dia"], series["fadiga_pct"], label="Fadiga (%)", color="tab:orange", linestyle="--")
        ax2.fill_between(
            series["dia"],
            0,
            series["quarentena_ativa"] * 100,
            color="gray",
            alpha=0.15,
            label="Rigor Quarentena (%)",
        )
        ax2.set_xlabel("Dia")
        ax2.set_ylabel("Percentual (%)")
        ax2.set_ylim(0, 105)
        ax2.grid(True, alpha=0.3)
        ax2.legend(loc="best", fontsize=8)
        st.pyplot(fig2)

    if len(res.nomes) > 1:
        st.subheader("Espalhamento Espacial por Município")
        df_mun = tabela_municipios(res)
        st.dataframe(df_mun, use_container_width=True, hide_index=True)

    st.divider()
    st.subheader("Salvar Simulação no Banco SQLite (UC10)")
    col_s1, col_s2, col_s3 = st.columns([2, 3, 1])
    nome_sim = col_s1.text_input("Nome do cenário", value="Cenário Base")
    obs_sim = col_s2.text_input("Observação (opcional)", value="")
    if col_s3.button("💾 Salvar", use_container_width=True):
        cid = salvar_conjunto_dados(conn, conjunto_atual, mun_atual)
        sid = salvar_simulacao(conn, nome_sim, res, cid, observacao=obs_sim)
        st.success(f"Simulação '{nome_sim}' salva com ID #{sid}!")

# ------------------------------------------------------------------------------
# ABA 2: CALIBRAÇÃO COM DADOS REAIS (UC06 & UC07)
# ------------------------------------------------------------------------------
with aba_cal:
    st.subheader("Calibração com Óbitos Observados do RJ (UC06 & UC07)")
    st.write("Carregue uma série histórica de óbitos reais e ajuste automaticamente os parâmetros do modelo via otimização numérica (Nelder-Mead).")

    fonte_obs = st.radio(
        "Origem da série de óbitos observados",
        ["Série histórica RJ 2020 (data/obitos_rj_2020.csv)", "Upload CSV personalizado (data, obitos)"],
        horizontal=True,
    )

    df_obitos_raw = None
    if fonte_obs.startswith("Série histórica"):
        arq_rj = Path("data/obitos_rj_2020.csv")
        if arq_rj.exists():
            df_obitos_raw = pd.read_csv(arq_rj)
        else:
            st.warning("Execute `python -m scripts.gerar_dados_rj` ou envie um CSV abaixo.")
    else:
        up_obs = st.file_uploader("Enviar CSV de óbitos (colunas: data, obitos ou obitos_acumulados)", type=["csv"], key="obs_csv")
        if up_obs is not None:
            df_obitos_raw = pd.read_csv(up_obs)

    if df_obitos_raw is not None:
        try:
            df_obs_limpo = preparar_serie_obitos(df_obitos_raw)
            st.caption(f"Período carregado: **{df_obs_limpo['data'].iloc[0]}** até **{df_obs_limpo['data'].iloc[-1]}** ({len(df_obs_limpo)} dias) | Total observado: **{int(df_obs_limpo['obitos_acumulados'].iloc[-1]):,} óbitos**")

            col_c1, col_c2, col_c3, col_c4 = st.columns(4)
            alvo_opt = col_c1.selectbox("Alvo do ajuste", ["acumulados", "diarios"])
            opt_r0 = col_c2.checkbox("Calibrar R0", value=True)
            opt_adesao = col_c3.checkbox("Calibrar Adesão Basal", value=True)
            opt_fadiga = col_c4.checkbox("Calibrar Peso da Fadiga", value=True)

            if st.button("🎯 Executar Calibração Automática (UC07)", type="primary"):
                with st.spinner("Otimizando parâmetros contra os dados reais (pode levar alguns segundos)..."):
                    p_cal_base = res.parametros.copia()
                    if p_cal_base.politica.rigor == 0.0:
                        p_cal_base.politica.rigor = 0.6

                    cal_res = calibrar_modelo(
                        params_base=p_cal_base,
                        municipios=mun_atual,
                        serie_obitos=df_obs_limpo,
                        alvo=alvo_opt,
                        ajustar_r0=opt_r0,
                        ajustar_adesao=opt_adesao,
                        ajustar_fadiga=opt_fadiga,
                        max_iter=70,
                    )
                    st.session_state["ultima_calibracao"] = cal_res

            if "ultima_calibracao" in st.session_state:
                cal = st.session_state["ultima_calibracao"]
                st.success(f"Calibração concluída! Método: **{cal.metodo}** | {cal.metrica}: **{cal.erro:.2f} óbitos**")

                cols_param = st.columns(len(cal.valores_otimizados))
                for idx, (k_param, v_param) in enumerate(cal.valores_otimizados.items()):
                    cols_param[idx].metric(k_param, f"{v_param}")

                fig_cal, (ax_c1, ax_c2) = plt.subplots(1, 2, figsize=(12, 4))

                ax_c1.scatter(range(len(cal.datas)), cal.obitos_diarios_reais, color="black", alpha=0.5, s=14, label="Óbitos Reais (dia)")
                ax_c1.plot(range(len(cal.datas)), cal.obitos_diarios_simulados, color="tab:red", linewidth=2.2, label="Modelo Calibrado (dia)")
                ax_c1.set_title("Ajuste de Óbitos Diários")
                ax_c1.set_xlabel("Dias desde o início")
                ax_c1.set_ylabel("Óbitos / dia")
                ax_c1.grid(True, alpha=0.3)
                ax_c1.legend()

                ax_c2.plot(range(len(cal.datas)), cal.obitos_acumulados_reais, color="black", linestyle="--", linewidth=2, label="Acumulado Real")
                ax_c2.plot(range(len(cal.datas)), cal.obitos_acumulados_simulados, color="tab:blue", linewidth=2.2, label="Acumulado Calibrado")
                ax_c2.set_title("Ajuste de Óbitos Acumulados")
                ax_c2.set_xlabel("Dias desde o início")
                ax_c2.set_ylabel("Óbitos acumulados")
                ax_c2.grid(True, alpha=0.3)
                ax_c2.legend()

                st.pyplot(fig_cal)

                if st.button("💾 Salvar Simulação Calibrada no Banco SQLite"):
                    cid = salvar_conjunto_dados(conn, conjunto_atual, mun_atual)
                    sid = salvar_simulacao(
                        conn,
                        f"Calibrado RJ ({cal.metrica})",
                        cal.resultado_simulado,
                        cid,
                        observacao=f"Calibrado via {cal.metodo}: {cal.valores_otimizados}",
                        data_inicio=cal.datas[0],
                    )
                    salvar_calibracao_db(
                        conn,
                        simulacao_id=sid,
                        metodo=cal.metodo,
                        metrica=cal.metrica,
                        erro=cal.erro,
                        periodo_inicio=cal.datas[0],
                        periodo_fim=cal.datas[-1],
                    )
                    st.success(f"Simulação calibrada #{sid} e registro na tabela `calibracao` salvos com sucesso!")
        except Exception as e:
            st.error(f"Erro ao processar série de óbitos: {e}")

# ------------------------------------------------------------------------------
# ABA 3: COMPARAR CENÁRIOS (UC08)
# ------------------------------------------------------------------------------
with aba_comp:
    st.subheader("Comparação Rápida de Cenários Comportamentais")
    st.write("Compara a configuração atual variando automaticamente os módulos de quarentena, fadiga e desinformação.")

    if st.button("Gerar Comparativo Automático (4 Cenários)", type="secondary"):
        cenarios_map = {}

        p_sem = res.parametros.copia()
        p_sem.politica.rigor = 0.0
        cenarios_map["1. Sem quarentena"] = simular(p_sem, mun_atual)

        p_ideal = res.parametros.copia()
        p_ideal.politica.rigor = max(res.parametros.politica.rigor, 0.6)
        p_ideal.modulos.fadiga = False
        p_ideal.modulos.desinformacao = False
        cenarios_map["2. Quarentena sem fadiga/desinf."] = simular(p_ideal, mun_atual)

        p_fad = p_ideal.copia()
        p_fad.modulos.fadiga = True
        p_fad.modulos.desinformacao = False
        cenarios_map["3. Quarentena + Fadiga"] = simular(p_fad, mun_atual)

        p_ambos = p_ideal.copia()
        p_ambos.modulos.fadiga = True
        p_ambos.modulos.desinformacao = True
        cenarios_map["4. Quarentena + Fadiga + Desinf."] = simular(p_ambos, mun_atual)

        linhas_comp = []
        fig_comp, ax_comp = plt.subplots(figsize=(9, 4))
        for rotulo, r_cen in cenarios_map.items():
            mc = metricas(r_cen)
            sc = series_regiao(r_cen)
            ax_comp.plot(sc["dia"], sc["infectados_pct"], label=rotulo, linewidth=2)
            linhas_comp.append({
                "Cenário": rotulo,
                "Pico Infectados (%)": round(mc["pico_infectados_pct"], 2),
                "Dia do Pico": int(mc["dia_pico"]),
                "Pop. Atacada (%)": round(mc["atacados_pct"], 2),
                "Óbitos Acumulados": int(round(mc["mortes_pessoas"])),
            })

        ax_comp.set_title("Curva de Infectados Ativos (%) por Cenário")
        ax_comp.set_xlabel("Dia")
        ax_comp.set_ylabel("Infectados (%)")
        ax_comp.grid(True, alpha=0.3)
        ax_comp.legend()
        st.pyplot(fig_comp)
        st.dataframe(pd.DataFrame(linhas_comp), use_container_width=True, hide_index=True)

    st.divider()
    st.subheader("Comparar Simulações Salvas no Banco")
    df_salvas = listar_simulacoes(conn)
    if len(df_salvas) >= 2:
        opcoes = {f"#{r.id} - {r.nome} ({r.conjunto_dados})": int(r.id) for r in df_salvas.itertuples()}
        selecionadas = st.multiselect("Selecione 2 ou mais simulações", list(opcoes.keys()), default=list(opcoes.keys())[:2])
        if selecionadas:
            fig_db, ax_db = plt.subplots(figsize=(9, 4))
            for label in selecionadas:
                sid = opcoes[label]
                s_db = carregar_serie_regiao(conn, sid)
                ax_db.plot(s_db["dia"], s_db["infectados"], label=label, linewidth=2)
            ax_db.set_xlabel("Dia")
            ax_db.set_ylabel("Infectados (pessoas)")
            ax_db.grid(True, alpha=0.3)
            ax_db.legend()
            st.pyplot(fig_db)
    else:
        st.info("Salve pelo menos duas simulações na primeira aba para compará-las aqui.")

# ------------------------------------------------------------------------------
# ABA 4: GERENCIAR BANCO E ORIGEM DOS PARÂMETROS (UC11, UC12)
# ------------------------------------------------------------------------------
with aba_banco:
    st.subheader("Simulações Armazenadas (UC11)")
    df_lista = listar_simulacoes(conn)
    if df_lista.empty:
        st.info("Nenhuma simulação salva ainda.")
    else:
        st.dataframe(df_lista, use_container_width=True, hide_index=True)
        ids_disp = df_lista["id"].tolist()
        id_esc = st.selectbox("Selecionar ID da simulação para inspecionar ou excluir", ids_disp)

        col_b1, col_b2 = st.columns([1, 4])
        if col_b1.button("🗑️ Excluir Simulação"):
            excluir_simulacao(conn, int(id_esc))
            st.rerun()

        st.subheader(f"Rastreabilidade e Origem dos Parâmetros — Simulação #{id_esc} (UC12)")
        df_orig = origem_dos_parametros(conn, int(id_esc))
        st.dataframe(df_orig, use_container_width=True, hide_index=True)

# ------------------------------------------------------------------------------
# ABA 5: DOCUMENTAÇÃO DO MODELO E ESCOPO (UC14)
# ------------------------------------------------------------------------------
with aba_doc:
    st.subheader("Arquitetura Matemática e Escopo do Trabalho (UC14)")
    st.markdown("""
    * **Modelo Compartimental:** SEIRD de metapopulação (`S → E → I → R / D`) integrado numericamente via **Runge-Kutta de 4ª ordem (RK4)**.
    * **Mobilidade Intermunicipal:** Modelo gravitacional baseado na distância geodésica de Haversine e população dos municípios.
    * **Dinâmica Comportamental:** A adesão efetiva à quarentena parte de um valor basal e sofre penalizações pela **fadiga acumulada** (dinâmica temporal) e pela **desinformação** (hipótese de cenário).
    * **Integridade de Dados:** Esquema SQLite normalizado com chaves estrangeiras compostas garantindo consistência entre conjuntos de dados, municípios e resultados.
    * **Calibração Empírica:** Ajuste de parâmetros via otimização numérica (Nelder-Mead) sobre séries históricas de óbitos observados.
    """)