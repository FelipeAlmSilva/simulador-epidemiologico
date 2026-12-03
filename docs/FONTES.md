# Fontes e status dos parâmetros

**Legenda:** 🟢 **fonte** (valor de estudo ou dado oficial) · 🔵 **derivado** (calculado a partir de fontes) ·
🟠 **calibrar** (sem estimativa direta encontrada: hipótese até ser ajustada a dados reais) ·
⚪ **cenário** (escolha do usuário). A fonte de verdade é `src/catalogo.py`; este texto é um resumo.

## Vírus
| Parâmetro | Valor | Status | Base |
|---|---|---|---|
| R0 | 2,66 (IC95% 2,41–2,94; outra meta-análise: 3,32) | 🟢 | [3], [3b] |
| Período latente (1/σ) | 2,8 dias | 🔵 | Incubação mediana de 5,1 d [1] menos cerca de 2,3 d de infectividade antes dos sintomas [2] |
| Período infeccioso efetivo (1/γ) | 3,0 dias | 🔵 | Intervalo serial médio de 5,8 d [2] menos o período latente (correção em [2b]) |
| Letalidade (IFR) | 1,05% (IC95% 0,96–1,17) | 🟢 | [4]; IFR por idade em [5] |

**Limitação:** compartimentos exponenciais não reproduzem o formato real da infectividade. O par (2,8; 3,0)
foi escolhido para reproduzir o intervalo serial.

## Comportamento
| Parâmetro | Valor | Status | Base |
|---|---|---|---|
| Adesão máxima | 0,9 | 🟠 | Só 27,8% dos pobres cumpriram à risca [6]; 0,9 é otimista |
| Peso da fadiga | 0,2 | 🟠 | Efeito descrito como pequeno [8]; faixa plausível 0,1–0,3 |
| Tempo de subida da fadiga | 40 dias | 🔵 | A fadiga de política cresce por cerca de 4 meses e se estabiliza no Brasil [7] |
| Tempo de recuperação da fadiga | 30 dias | 🟠 | Sem fonte |
| Efeito da desinformação | 0,6 | 🟠 | Sem estimativa quantitativa: **hipótese de modelagem** |
| Intensidade da desinformação | 0,5 | ⚪ | Escolha do usuário |

## Política e mobilidade
| Parâmetro | Valor | Status |
|---|---|---|
| Rigor da quarentena, tipo de política | escolha do usuário | ⚪ |
| Gatilhos da política reativa (0,5% liga; 0,1% desliga) | | 🟠 |
| Fluxo de deslocamento (8%), expoente da distância (2,0) | trocar por dados de deslocamento do IBGE | 🟠 |

## Dados a baixar para o TCC
* População dos municípios (Censo 2022, IBGE).
* Óbitos reais por município e período (TABNET/DATASUS e boletins epidemiológicos), para calibrar e validar.
  Ao citar, registre a **data de acesso** (exigência da ABNT para fontes online).

## Referências
1. Lauer SA et al. The incubation period of COVID-19 from publicly reported confirmed cases. *Ann Intern Med* 2020;172(9):577-582. doi:10.7326/M20-0504
2. He X et al. Temporal dynamics in viral shedding and transmissibility of COVID-19. *Nat Med* 2020;26:672-675. doi:10.1038/s41591-020-0869-5
2b. Ashcroft P et al. COVID-19 infectivity profile correction. arXiv:2007.06602.
3. Reliability of early estimates of the basic reproduction number of COVID-19: systematic review and meta-analysis. *Int J Environ Res Public Health* 2022;19(18):11613. doi:10.3390/ijerph191811613
3b. Alimohamadi Y et al. Estimate of the basic reproduction number for COVID-19: systematic review and meta-analysis. *J Prev Med Public Health* 2020;53:151-157. doi:10.3961/jpmph.20.076
4. Marra V, Quartin M. A Bayesian estimate of the early COVID-19 infection fatality ratio in Brazil based on a random seroprevalence survey. *Int J Infect Dis* 2021;111. PMID 34390858
5. Levin AT et al. Assessing the age specificity of infection fatality rates for COVID-19. *Eur J Epidemiol* 2020;35:1123-1138.
6. FGV Social (Neri M). Pesquisa sobre pobreza e auxílio emergencial (2020), divulgada via Agência Brasil.
7. Kira B et al. Brazil's fight against COVID-19: risk, policies and behaviours. Blavatnik School of Government, WP 2020-036.
8. de Moraes RF et al. Effects of non-pharmaceutical interventions on social distancing during the COVID-19 pandemic: evidence from the 27 Brazilian states. *PLoS ONE* 2022;17(3):e0265346. doi:10.1371/journal.pone.0265346
