# Simulador de Epidemias (TCC)

Simulador computacional de epidemias para comparar estratégias de contenção. Modelo **SEIRD de
metapopulação** (municípios ligados pelo deslocamento de pessoas), com parâmetros ligados a fontes
científicas e **módulos opcionais** que o usuário liga ou desliga.

**Autor:** Felipe Almeida da Silva · Ciência da Computação · UVA

> **Versão 0.1 (reconstrução).** Esta versão reorganiza o projeto para ser simples de ler e de explicar.
> O núcleo do modelo foi conferido contra a versão anterior (v3.2): os números são idênticos
> (`tests/test_equivalencia.py`). A interface Streamlit e os gráficos ainda serão portados (veja
> "Próximos passos").

## Como rodar
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest                                     # 53 testes
python -m scripts.exemplo                            # roda um cenário e mostra o resumo
```

## Escopo desta versão
| Núcleo (implementado) | Futuro (fora desta versão) |
|---|---|
| SEIRD em vários municípios, com mobilidade | Economia (renda e pressão econômica) |
| Quarentena fixa ou reativa | Medo da população |
| Adesão com **fadiga** e **desinformação** | Mutação / variante |
| Catálogo de parâmetros com fontes | Dados reais (TABNET/DATASUS) e calibração |
| Banco SQLite (MER corrigido) | |

Detalhes e justificativa em `docs/ESCOPO.md`.

## Estrutura
```
src/
  parametros.py    todos os números que o usuário pode mudar (e a validação deles)
  dados.py         leitura da lista de municípios
  mobilidade.py    quem se desloca para onde (modelo gravitacional)
  modelo.py        as equações e o cálculo dia após dia
  indicadores.py   séries diárias, Rt e números-resumo
  catalogo.py      de onde veio cada parâmetro (fontes)
  banco.py         salvar e reabrir simulações no SQLite
  schema.sql       as tabelas do banco
scripts/exemplo.py exemplo completo de uso
tests/             testes (53)
docs/              explicação para a banca, equações, escopo
data/              municípios de exemplo (10 do RJ)
```
Cada arquivo faz uma coisa só, e `modelo.py` não conhece o banco nem a interface. Quem usa o modelo
(interface, scripts, testes) só chama `simular(parametros, municipios)`.

## Documentação
* `docs/EXPLICACAO_PARA_A_BANCA.md`: o projeto em linguagem simples, com perguntas e respostas.
* `docs/MODELO.md`: as equações, uma por uma.
* `docs/ESCOPO.md`: o que está no núcleo, o que é trabalho futuro e por quê.
* `docs/FONTES.md`: origem e status de cada parâmetro.

## Próximos passos
- [ ] Interface Streamlit (mesmo visual da versão anterior) e gráficos.
- [ ] MER e diagrama de casos de uso atualizados para o escopo.
- [ ] Baixar óbitos reais (TABNET/DATASUS) e calibrar o modelo.
- [ ] Trocar os 10 municípios de exemplo pelos dados do IBGE (Censo 2022).
