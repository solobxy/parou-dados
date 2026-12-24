# Pesquisa de moradas: a regra de ouro

Ninguém pode procurar a sua morada na PAROU e ela não aparecer. (Dinis, 24/12/2026)

## Metas, escritas antes de testar (24/12/2026, 03:15)

1. **Moradas oficiais ao acaso** (INE, 2000, todos os concelhos do continente e das ilhas), escritas como as pessoas escrevem
   (abreviaturas, sem acentos, com e sem localidade): a certa nos 3 primeiros resultados, a menos de 150 m, em **98%** com localidade.
   Com a localização de alguém no mesmo concelho e sem escrever a localidade: **95%**.
2. **Moradas de fora das nossas fontes** (juiz independente: moradas e posições do Google): a menos de 300 m em **90%**.
3. **Códigos postais** de 7 dígitos ao acaso: **100%** aparecem.
4. **Rapidez** no servidor: metade abaixo de 20 ms e 95% abaixo de 60 ms, sem pedir nada a serviços de fora.
5. **Sem repetidos**: a mesma morada nunca aparece duas vezes; ruas com o mesmo nome dizem sempre a zona que as distingue.
6. O que já funcionava (paragens, locais conhecidos: `auditoria/pesquisa-locais.mjs`) não piora.

Regra: só se diz «feito» com estes números medidos. O que ficar abaixo diz-se, com o número.

## Fontes
- Base Nacional de Moradas, INE (CC BY 4.0), pela cópia da OpenAddresses.
- OpenStreetMap (ODbL): ruas e números de porta que o INE não tem.
- GeoNames (CC BY 4.0): códigos postais que faltem.

## Resultados (24/12/2026, em produção)
| Meta | Antes | Agora |
| --- | --- | --- |
| 1. Moradas oficiais, com localidade (≥ 98%) | 23 em 60 | 98,5% (amostra nova: 98,8%) |
| 1. Sem localidade, com localização (≥ 95%) | 28 em 50 | 99,2% (amostra nova: 99,4%) |
| 2. Moradas do Google, a menos de 300 m (≥ 90%) | 85 em 110 | 89,9% (169 em 188): **falhou por pouco** |
| 3. Códigos postais (100%) | 40 em 40 | 2000 em 2000 |
| 4. Rapidez no servidor (20 / 60 ms) | 2100 / 3100 ms | 8 / 65 ms: a segunda **falhou por pouco** |
| 5. Sem repetidos | | 0 em 1864 pesquisas letra a letra |
| 6. Locais e paragens | | testes a passar, sem piorar |

Porta que não vem na lista: metade fica a menos de 12 m da posição certa e 98,2% a menos de 300 m.
