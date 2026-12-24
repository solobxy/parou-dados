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
