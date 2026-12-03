# Escopo do trabalho

Regra deste projeto: **o que está escrito no texto tem que existir no código, e o que está no código
tem que estar explicado no texto.** Por isso o escopo foi dividido em núcleo e futuro.

## Núcleo (implementado, testado e explicável)
1. SEIRD de metapopulação com mobilidade gravitacional.
2. Quarentena fixa ou reativa.
3. Adesão à quarentena com dois módulos opcionais: **fadiga** e **desinformação**.
4. Catálogo de parâmetros com status e fontes.
5. Banco de dados SQLite com integridade garantida pelo próprio banco.
6. Calibração com óbitos reais (**em andamento**: depende de baixar os dados do TABNET/DATASUS).

## Trabalhos futuros (visão do projeto, não implementados)
* **Economia:** renda que cai com o isolamento e com os doentes afastados, gerando pressão para sair de casa.
* **Medo populacional:** isolamento voluntário que cresce com infectados e mortes.
* **Mutação:** variante com transmissibilidade, letalidade e escape imune próprios.
* Estrutura etária (letalidade por faixa), vacinação, mobilidade com dados do IBGE.

## Por que esse corte?
* O núcleo responde à pergunta central do trabalho: *quanto uma medida de contenção ajuda, considerando
  que as pessoas não a cumprem integralmente?*
* Fadiga e desinformação agem sobre **uma única grandeza** (a adesão), então formam uma explicação só.
* Os módulos adiados dependem de hipóteses sem fonte (medo, mutação) ou de calibração própria (economia).
  Entregar poucos módulos bem explicados é mais defensável do que muitos sem domínio.
* O código anterior (v3.2) já tem esses módulos funcionando. Eles podem voltar depois, um de cada vez,
  com testes e explicação.

## Consequências para os outros documentos
* **Casos de uso:** UC16 (variante) fica como futuro; UC03 liga/desliga apenas fadiga e desinformação.
* **MER:** sem tabelas e colunas de economia, medo e variante.
* **Título e descrição:** manter como visão geral, deixando claro no texto o que foi implementado.
