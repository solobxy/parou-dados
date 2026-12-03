# Dayla Araújo Body Piercing: design

Ler antes de mexer no site (`dayla/modelo.html` + `dayla/textos.py`, construído por `python3 dayla/construir.py`)
ou no painel (`sites/dayla/painel-dayla-r7k3/index.html`). Desenho próprio: não copiar o do AdriBodyPiercing.

## Tema
Piercer independente no Porto, sem estúdio fixo (atende no estúdio onde estiver nesse dia). Comunicativa, calma,
engraçada, estilosa, apaixonada por ténis de skate (Vans). Pedido do Dinis (14/11/2026): **preto em quase tudo,
detalhes brancos, rosa só onde dá charme**. Fotografia e vídeo reais dela à frente.

Ideia: **o xadrez dos ténis de skate** aparece só como assinatura (faixa que vira casa a casa, tira vertical ao lado
do vídeo, canhoto do bilhete) e há sempre **uma única casa rosa** em cada xadrez.

## Paleta
| Nome | Valor | Função |
|---|---|---|
| fundo | #0A0A0A | fundo de quase tudo |
| sup / sup-2 | #141414 / #1D1D1D | degrau de tom (preços, como funciona, perguntas, campos, cartões) |
| tx | #F4F3F0 | texto, casas brancas do xadrez |
| tx-2 | #A3A3A0 | texto secundário (8:1 no fundo) |
| linha / linha-2 | branco a 12 % / 28 % | divisórias de listas e contornos finos de botões secundários |
| rosa | #F2B5CB | argola do logótipo, uma casa de cada xadrez, ponto dos pinos, ponto da barra, erros, último passo; contorno das ações e das escolhas (ver Componentes) |

## Tipo
Archivo variável (ficheiro próprio). Títulos 800, largura 74 %, entrelinha 0,94; preços 800 a 108 %; texto 400 a 17–18 px.
O h1 está partido em duas linhas fixas (`.l`), que sobem por máscara ao abrir.

## Componentes
- Botão principal (pedido da Dayla, 11/2026): pílula preta com contorno rosa de 2 px e letra branca (Marcar, Enviar pedido, Instagram, barra). Rosa cheio com letra branca não: o contraste não chega. Secundário: contorno de 1 px branco a 28 %, ou ligação com seta.
- Contorno rosa de 1,5 px também em PT/EN, nos «+» das perguntas e da cicatrização e nas escolhas de dias, alturas do dia e horas. Escolhido ou aberto = rosa cheio com letra preta. O «+» dos preços fica com contorno neutro (são muitas linhas) e fica rosa cheio quando está no pedido.
- Textos editáveis: marcados no modelo como {{~chave}}; a Dayla muda-os no painel (Site › Textos). Lista em construir.py (EDITAVEIS).
- Linha de preço: nome + cicatrização, preço, botão redondo «+» (contorno fino) que fica branco com visto quando escolhido.
- Visagismo: fotos reais da Dayla com pinos (anel branco, ponto rosa, onda 2 vezes) e etiquetas; «Projeto 1/2» alterna.
- Bilhete do pedido: cartão sup com canhoto em xadrez; cada escolha pinta uma casa de rosa.
- Campos: fundo sup, contorno 1 px, foco branco com halo rosa suave.
- Nada de rolagem lateral escondida: os botões das categorias quebram linha; no painel, «Site» é um menu em lista.

## Movimento
h1 por máscara (0,9 s), resto do herói a aparecer; faixa de xadrez vira casa a casa; pinos com onda; botões com mola curta.
Vídeo do herói: é fundo, não conteúdo. Toca sempre, sem som e sem botões (pedido do Dinis, 14/11/2026), em câmara lenta (2,5×, frames interpolados), estabilizado, com cor fria e dessaturada e um ciclo sem corte (dissolve de 1,2 s). Por cima, uma aproximação lenta (22 s) que desliga com redução de movimento; o vídeo continua. Pausa só quando sai do ecrã. Em poupança de bateria no iPhone arranca ao primeiro toque. Ficheiros com nome novo a cada versão (/vid/ fica 30 dias em cache).
(fica o cartaz). Com redução de movimento tudo passa a fades curtos.

## Fotos
`dayla/fotos-iniciais/` (com `lista.json`) entram na galeria na primeira vez que a agenda arranca; depois a Dayla gere-as
no painel. As mesmas estão em `sites/dayla/img/t-*.webp` para a página funcionar sem a API.
Os pontos do visagismo estão em `PROJETOS` (`dayla/construir.py`), em % da foto.

## Verificar
12 larguras (320 a 1920), com e sem redução de movimento, PT e EN: sem rolagem lateral e títulos em 2 linhas no máximo.

## Pré-visualizações dos links
Imagens de 1200×630 em sites/dayla/partilha (site PT e EN, painel, avaliar), geradas por `python3 dayla/partilha.py` com a letra e o logótipo do site: foto real com a margem esquerda a fundir no preto, título em duas linhas, faixa de xadrez em baixo com a casa rosa alinhada ao texto. No site, uma argola rosa marca o flat da foto (a mesma das marcações do visagismo). As etiquetas og: ficam no início do head. O servidor troca daylapiercing.pt pelo endereço que está a funcionar, para a imagem nunca falhar. Ao mudar uma imagem, mudar também o nome do ficheiro: o WhatsApp e o Facebook guardam a pré-visualização em cache.

## Meio-tom (12/2026)
- Salpicos de tinta feitos de pontos de meio-tom num canvas: núcleo branco, degradê largo de pontos rosa a encolher, raios e gotas para um lado (como tinta atirada). Rosa e branco, nunca vermelho: sangue assusta quem tem medo de furar.
- Onda: quando o salpico entra no ecrã, os pontos nascem do centro para fora em rosa, ficam brancos no núcleo, e passados uns segundos apagam-se em onda pelo cinzento até ao preto; recomeça (ciclo de 12 s). Parado fora do ecrã e com a aba escondida; só redesenha durante as ondas.
- Onde: herói (sobre o vídeo no telemóvel, atrás do canto do vídeo no computador), Sobre (computador; com foto fica atrás da foto), Perguntas (computador, coluna da esquerda), Fala comigo (canto direito) e ecrã de pedido enviado (rebenta uma vez e fica a 20 %). Nunca por baixo de texto.
- Toque e rato: os pontos crescem em rosa à volta do dedo ou do cursor, e revelam o salpico mesmo quando está apagado.
- Animações reduzidas: salpico parado, já formado; sem ondas nem toque.
- Transições entre fundos: as secções claras (Preços, Como funciona, Perguntas) dissolvem-se em 6 filas de pontos para dentro das escuras.
- Entradas: títulos passam como um rolo de tinta (máscara da esquerda para a direita), fotos da galeria sobem por uma máscara depois de carregadas, separadores dos preços entram com fade. PT ↔ EN com transição entre páginas (View Transitions) onde o browser deixa.
