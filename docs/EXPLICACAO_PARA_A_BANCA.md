# O projeto em linguagem simples

Este documento é para você **entender e explicar** o projeto sem precisar ler o código linha por linha.
Leia na ordem. Cada seção termina com o arquivo onde aquilo está no código.

## 1. A ideia em duas frases
O programa simula como uma epidemia se espalha entre cidades e quanto uma **quarentena** ajuda a
contê-la, levando em conta que **as pessoas não cumprem a quarentena à risca**: elas se cansam
(fadiga) e podem ser enganadas por boatos (desinformação). Ele **não prevê o futuro**: compara
cenários do tipo "e se?" para mostrar quais medidas funcionam melhor.

## 2. O modelo: um prédio com salas
Imagine que a população de uma cidade passa por 5 salas, sempre na mesma ordem:

| Sala | Nome | Quem está lá |
|---|---|---|
| **S** | Suscetível | Pode pegar a doença |
| **E** | Exposto | Pegou, mas ainda não transmite |
| **I** | Infectado | Está transmitindo |
| **R** | Recuperado | Passou pela doença e está imune |
| **D** | Morto | Não sobreviveu |

O caminho é **S → E → I → R** (ou **I → D**). O programa calcula, dia após dia, **quantas pessoas
estão em cada sala**. Por isso o modelo se chama **SEIRD**.

O que decide a velocidade de cada passagem:
* **S → E (contágio):** depende de quantos infectados existem e de quantos contatos as pessoas têm.
* **E → I:** depende do **período latente** (cerca de 2,8 dias).
* **I → R ou D:** depende do **período infeccioso** (cerca de 3 dias) e da **letalidade** (cerca de 1,05% morrem).

📁 `src/modelo.py`, função `derivadas`. Cada linha ali é uma equação de `docs/MODELO.md`.

## 3. Por que "de metapopulação"?
Uma cidade não vive isolada: pessoas viajam. O programa trata cada **município** como um prédio
com as 5 salas e liga os prédios pelo **deslocamento das pessoas**. Regra simples: um município
atrai mais visitantes se for **grande** e se estiver **perto** (como a gravidade: massa grande e
distância pequena atraem mais). Por isso a epidemia chega primeiro aos vizinhos do foco e depois
aos lugares distantes.

📁 `src/mobilidade.py`

## 4. R0: o número que resume o vírus
**R0** é quantas pessoas, em média, um infectado contamina quando ninguém tem imunidade nem há
medidas. Aqui R0 = 2,66 (meta-análise). Se R0 < 1, a doença desaparece sozinha; se R0 > 1, cresce.
A **quarentena** reduz os contatos e, portanto, reduz o R0 *efetivo* (chamado **Rt**).

## 5. A quarentena e a adesão
Existe a quarentena **decretada** (o rigor, de 0 a 1) e a quarentena **cumprida** (depende da adesão):

> **contatos eliminados = rigor da quarentena × adesão das pessoas**

Se o rigor é 0,6 e a adesão é 0,9, os contatos caem 54%. Se a adesão cai para 0,5, caem só 30%.

Dois tipos de política:
* **Fixa:** a quarentena fica ligada o tempo todo.
* **Reativa:** liga quando os infectados passam de um limite e desliga quando caem abaixo de outro.
  Isso cria **ondas** (liga, os casos caem, desliga, os casos sobem de novo).

📁 `src/modelo.py`, funções `comportamento` e `quarentena_esta_ligada`.

## 6. Os dois módulos opcionais (o que faz a adesão cair)

> **adesão = adesão máxima × (1 − efeito da desinformação) × (1 − peso da fadiga × fadiga)**

**Fadiga.** Quanto mais tempo dura a quarentena, mais as pessoas se cansam e deixam de cumprir. A
fadiga é um número de 0 a 1 que **sobe** enquanto há quarentena e **desce** quando ela acaba. Há
estudos sobre o Brasil que descrevem esse efeito (veja `docs/FONTES.md`); a intensidade exata é um
parâmetro a calibrar.

**Desinformação.** Vídeos falsos, boatos em grupos de mensagens, negacionismo: parte da população
deixa de seguir as medidas. Funciona como um **desconto fixo** na adesão. **Atenção na defesa:** não
existe um número medido para isso. É uma **hipótese de modelagem**, e o usuário escolhe a intensidade
para explorar cenários ("e se a desinformação for forte?"). Diga isso claramente.

**Cada módulo pode ser desligado.** Desligado, ele vira um desconto zero e não muda nada (há um
teste que prova isso).

## 7. Como o computador calcula (Runge-Kutta)
As equações dizem a *velocidade* com que cada sala se enche ou esvazia. Para obter o estado de
amanhã, o programa divide o dia em passos pequenos e, em cada passo, usa uma média de 4 velocidades
medidas ao longo do passo. Esse é o método de **Runge-Kutta de 4ª ordem**, bem mais preciso do que
simplesmente "velocidade de hoje × 1 dia". Você viu métodos assim em Cálculo Numérico.

📁 `src/modelo.py`, função `avancar_um_dia`.

## 8. Como sabemos que o código está certo? (testes)
São 53 testes automáticos. Os mais importantes para a defesa:

| Teste | O que prova |
|---|---|
| População conservada | Ninguém some nem aparece: S+E+I+R+D = 100% sempre |
| Tamanho final da epidemia | O resultado coincide com uma fórmula clássica da teoria (1 − z = e^(−R0·z)) |
| R0 < 1 | A doença não cresce |
| Quarentena reduz pico e mortes | O efeito vai na direção esperada |
| Fadiga e desinformação | Reduzem a adesão e aumentam as mortes |
| Módulo desligado não influencia | Os módulos são realmente independentes |
| Equivalência com a versão anterior | A reorganização do código não mudou a matemática |

📁 `tests/`

## 9. O banco de dados
O SQLite guarda: **as fontes**, **os parâmetros** (com o status de cada um), **os municípios**, **as
simulações** e **os resultados dia a dia**. Isso permite reabrir uma simulação, reproduzi-la exatamente
e responder "de onde veio este número?". O MER foi desenhado para que o **próprio banco recuse dados
inconsistentes** (por exemplo, um município de origem que não pertence ao conjunto de dados).

📁 `src/schema.sql`, `src/banco.py`

## 10. Limitações (diga você mesmo, antes que perguntem)
1. Cada município é tratado como bem misturado (sem idade, sem grupos).
2. Os tempos de permanência nas salas são "exponenciais", uma simplificação.
3. A letalidade é constante (na realidade sobe quando os hospitais lotam).
4. Sem vacinação, sem perda de imunidade, sem sazonalidade.
5. A mobilidade é parametrizada, não medida (futuro: dados de deslocamento do IBGE).
6. Os dados de municípios são um exemplo de 10 cidades do RJ.
7. **Ainda falta calibrar com óbitos reais**, que é o critério de sucesso do trabalho.
8. Economia, medo e mutação ficaram para trabalhos futuros.

## 11. Perguntas que a banca pode fazer
**Por que SEIRD e não SIR?** Porque a COVID tem período de incubação: existe um tempo entre ser
infectado e transmitir. O compartimento E representa isso.

**O modelo prevê o futuro?** Não. Ele compara cenários e mostra tendências. Os parâmetros têm
incerteza, por isso o foco é a diferença entre cenários.

**De onde vêm os números?** Do catálogo (`src/catalogo.py`): cada parâmetro tem um status (fonte,
derivado, a calibrar ou escolha do usuário) e as referências. O banco permite consultar isso.

**Por que a desinformação entra se não tem dado?** Porque foi um fator real em 2020 e o modelo permite
estudar o seu efeito como cenário. O texto declara que é hipótese e que o valor não é estimado.

**Como validam o modelo?** (1) Testes de propriedades matemáticas, (2) comparação com a versão anterior,
(3) calibração com óbitos reais, que é o próximo passo.

**Por que Runge-Kutta?** Precisão maior que Euler com o mesmo passo.

**O que acontece se desligar os módulos?** Vira um SEIRD de metapopulação simples.
