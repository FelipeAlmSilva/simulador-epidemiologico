# Modelo matemático

## 1. Visão geral
Modelo **SEIRD de metapopulação**: cada município *i* tem os compartimentos Suscetível (S), Exposto (E),
Infectado (I), Recuperado (R) e Morto (D), expressos como **frações da população do próprio município**
(S+E+I+R+D = 1). Os municípios se influenciam pelo deslocamento de pessoas. Dois módulos opcionais
(fadiga e desinformação) alteram a adesão à quarentena. Com os dois desligados, é um SEIRD simples.

## 2. Equações (município *i*)
Sejam `σ = 1 / período latente`, `γ = 1 / período infeccioso`, `β0 = R0 · γ`, `IFR` a letalidade e
`red_i(t)` a fração dos contatos eliminada (seção 4).

```
β_i      = β0 · (1 − red_i)
λ_i      = β_i · [ (1 − m_i) · I_i + Σ_j W_ij · I_j ]      força de infecção
dS_i/dt  = − λ_i · S_i
dE_i/dt  =   λ_i · S_i − σ · E_i
dI_i/dt  =   σ · E_i − γ · I_i
dR_i/dt  =   γ · (1 − IFR) · I_i
dD_i/dt  =   γ · IFR · I_i
```
`W` é a matriz de mobilidade (seção 3), **já multiplicada por (1 − red_i)**, e `m_i = Σ_j W_ij`: a fração
dos contatos que ocorre fora do município. O restante `(1 − m_i)` ocorre no próprio município.

## 3. Mobilidade (modelo gravitacional)
A fração de moradores de *i* exposta ao município *j* é proporcional a `pop_j / d_ij^α`, onde `d_ij` é a
distância de Haversine (mínimo de 5 km) e `α` o expoente da distância. Um fator de escala faz a média
ponderada pela população dessa fração ser igual ao parâmetro **fluxo**, e nenhum município envia mais de
100% dos moradores. Com um só município, ou sem coordenadas, não há deslocamento (`W = 0`).

## 4. Comportamento (reduz os contatos)
```
desconto_desinformação = peso_desinformação · intensidade_desinformação       (0 se o módulo estiver desligado)
adesão  = adesão_base · (1 − desconto_desinformação) · (1 − peso_fadiga · F)  (peso_fadiga = 0 se desligado)
red     = rigor · adesão
dF/dt   = (1 − F) · rigor / τ_subida  −  F · (1 − rigor) / τ_descida          (F = 0 sempre, se desligado)
```
`F` é a **fadiga** (0 a 1). O **rigor** é o nível da quarentena (0 a 1), fixo ou ligado/desligado por gatilho.

## 5. Política pública
* **Fixa:** a quarentena fica sempre ativa com o rigor escolhido.
* **Reativa:** liga quando a fração de infectados da região passa de `gatilho_liga` e desliga quando cai
  abaixo de `gatilho_desliga` (histerese). A decisão é tomada uma vez por dia.

## 6. Método numérico
Integração por **Runge-Kutta de 4ª ordem** com passo `passo_dt` (padrão 0,1 dia). A política é atualizada
uma vez por dia; o comportamento é recalculado a cada avaliação das derivadas.

## 7. Indicadores
* **Rt aproximado:** `Rt = R0 · (1 − red) · S`, médias ponderadas pela população (ignora a mobilidade).
* **Novas infecções por dia:** queda diária de S.
* **Óbitos por dia:** variação diária de D, em pessoas.

## 8. Hipóteses e limitações
1. Mistura homogênea dentro de cada município (sem idade, contatos ou estrutura espacial interna).
2. Tempos de permanência exponenciais; os períodos reproduzem o intervalo serial observado, mas o formato
   real da infectividade é outro.
3. Letalidade constante (na realidade cresce com a sobrecarga hospitalar).
4. Sem vacinação, sem perda de imunidade, sem sazonalidade.
5. Mobilidade parametrizada, não medida (trocar por dados de deslocamento do IBGE).
6. Desinformação é hipótese de modelagem, sem estimativa quantitativa.
7. **Com rigor 0 a quarentena não age:** fadiga e desinformação só têm efeito se houver quarentena.

## 9. O que ficou fora desta versão
Economia (renda e pressão econômica), medo populacional e variante/mutação estavam na versão anterior
(v3.2). Ficam como trabalhos futuros; veja `docs/ESCOPO.md`.
