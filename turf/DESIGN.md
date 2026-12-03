# TURF — design (fonte única de verdade)

Tudo o que o Dinis pediu fica aqui. Antes de mexer no jogo, ler isto e o TODO.md. Nunca apagar um pedido: marcar como feito.

## Pedidos do Dinis (02/12/2026)

### Base
- Godot 4 (4.7.2), **APK Android** (não browser). Jogo em **inglês**.
- **Primeira pessoa.** Todos os objetos com **modelo 3D detalhado** (sementes, sacos, telemóvel, mineradoras, vasos…).
- Assets **gratuitos** da internet (os POLYGON da Synty são pagos → equivalentes CC0: Quaternius, Kenney, Poly Haven, ambientCG). Nada de imagens, ícones ou sons gerados por código. Créditos no ecrã de créditos.
- Boas físicas, personagens com animações, carros, sons reais gratuitos.
- Interface muito trabalhada, estilo das capturas do Overwatch que enviou (cartões inclinados, títulos itálicos condensados, botões laranja/azul, barra de teclas em baixo). Nada que pareça IA. Usar as skills de design.
- Otimizado desde o início. Rever sempre, procurar bugs, nunca entregar com ar de inacabado.
- Inspiração: Garry's Mod DarkRP, Minecraft Factions, Minecraft Plots/Skyblock, FiveM roleplay, APB.

### Online
- Jogadores criam personagem, entram no servidor (Hetzner do Dinis, deploy pelo parou-dados como o Kurogane).

### Cidade
- Grande, super detalhada, com lógica. **Todas** as casas, prédios, armazéns e lojas dão para entrar; todas as portas abrem e fecham.
- **+300 unidades para claim**: penthouses, apartamentos, casinhas, armazéns… todas com diferenças entre si; dentro do mesmo prédio os apartamentos podem ser iguais (ex.: 5 andares × 2 apartamentos).
- Safe zones só em lojas, casinos e afins.

### Claims
- Qualquer jogador entra em qualquer casa livre e dá **claim** à porta → fica trancada para ele.
- Preço cresce com o tamanho/tipo. **Não é compra**: dura enquanto o jogador está online. Economia: claims baratos.
- Ao sair do jogo: **15 minutos** para voltar, senão a casa faz reset.
- Dentro da casa: **colocar móveis e equipamento livremente** (estilo Plots/FiveM housing). No reset, volta ao inventário.
- **Assaltos estilo DarkRP**: outros jogadores podem arrombar (lockpick demora e faz barulho), dono recebe alerta, polícia pode fazer rusga com mandado.

### Atividades
- Cultivar droga em casa (ver a planta a crescer, regar, colher, embalar).
- Comprar **mineradoras de cripto**, tê-las em casa a minar; ecrã tipo computador onde se vê a mineração.
- Comprar e vender armas. **Armas brancas muito mais comuns que armas de fogo**; armas de fogo e balas **difíceis** de arranjar/fabricar.
- Casinos com vários jogos/slots. Lojas de roupa, comida, etc.
- Droga vende-se a **NPCs na rua**, com risco de denúncia à polícia.
- Muitos NPCs e coisas para fazer. Carros.
- **Sem NPCs condutores** (pedido 02/12 16:03): os NPCs só andam a pé, nos passeios e afins. Os carros na estrada são só dos jogadores.
- Objetivos: colecionar, ficar rico, ter poder, achievements, desbloquear armas, carros, dominar a economia, customizações.

### Polícia e profissões
- Polícia = jogadores que escolhem essa função, com limites: **só atuam em flagrante** (não podem matar/trollar sem motivo).
- O nível do jogador desbloqueia profissões novas, com cargos e regalias.
- Ilegal (droga, etc.) não precisa de profissão: qualquer um faz em casa.
- Polícia da cidade (NPC, 0.6, pedido 03/12 16:49): só quando não há polícias jogadores de serviço; patrulha com carro, sirene e agentes a pé; 3 níveis (taser a partir do 2.º, armas no 3.º); fugir = sair da vista ou esconder-se dentro; apanhado = multa, apreensão e cela. Os jogadores polícias continuam a ser os principais.

### Extração (pedido 02/12 12:12)
- Estilo extraction shooter: dinheiro **na mão** só fica guardado de vez quando se **deposita no banco**; itens só ficam guardados quando se vai a um local de **"save"** (armazém/cacifo). Aumenta o risco de perder coisas no caminho.
- Foco do jogo **não é PvP**, mas quem quiser pode.

### Visual (pedido 02/12 13:37)
- Nada escuro nem sem luz: sombras, céu real, realismo, reflexos e luzes muito bem feitos (dia, pôr do sol e noite com candeeiros e janelas acesas).

### Acabamento (pedido 02/12 16:43)
- **Sombras em todos os objetos** (mobília, adereços, pessoas, carros) e **ambient occlusion**.
- **Animações em tudo** (UI: abrir/fechar painéis, botões, toasts, números; mundo: portas, plantas, máquinas).
- **Ecrãs de carregamento** com **barras de progresso com percentagem** e **círculos de progresso** (ex.: arrombar, colher, regar, crafting).
- **Definições onde se configura o jogo todo**: gráficos (qualidade, sombras, AO, resolução, distância, FPS), som (música, efeitos, ambiente), controlos (sensibilidade, inverter, tamanho/opacidade dos botões, vibração), jogo (FOV, nomes, chat), conta.
- Tudo com aspeto "top", nada de IA genérica.

### Menus 3D (pedido 02/12 19:53, referências The Division)
- Efeitos 3D e profundidade de qualidade nos menus e transições suaves em todas as trocas e cliques.
- Feito: ecrã holográfico curvo em 3D (lados inclinados para o jogador), mundo desfocado atrás, grelha e partículas com parallax, entrada/saída animadas, troca de painéis a deslizar, toques mapeados na curva; o mundo deixa de ser desenhado com o menu aberto.

### Desempenho (pedido 02/12 17:50: "demasiado lagado e travado")
- Fluidez primeiro no telemóvel: preset por defeito Médio com resolução 70 %, descida automática de qualidade se o FPS ficar baixo nos primeiros minutos (até o jogador escolher à mão).
- Nada de pausas ao andar: tudo o que é pesado é feito por trás do ecrã de carregamento ou em fatias pequenas por frame.

### Tudo o que faltava (pedido 03/12 00:22, «faz isso tudo, tudo mesmo»)
- Braços em 1.ª pessoa com animações; mãos anatómicas (pedido 00:52: dedos e pulsos nunca podem ir para posições impossíveis → limites anatómicos + teste automático + capturas de 3 ângulos)
- Personagem 3D à esquerda nos menus de inventário e aparência
- Música no menu e no casino
- Mais armas brancas e fabrico raro de armas e balas
- Gangues e facções com território (quarteirões)

### Personagens e vida na cidade (pedidos 03/12 02:5x «personagens com milhares de personalizações, desbloqueáveis e VIP» e 03:38 «depressivo, sem cores, repetido, NPCs não dá para bater, interiores com lag, não se sabe o que fazer»)
- Personagens Quaternius (corpo homem/mulher) com roupa modular por peça, cores, padrões e tecidos; raridades, desbloqueios (nível, conquista, gangue, território) e VIP; o servidor valida o visual.
- Cor e identidade: fachadas pintadas por prédio, árvores, letreiros de néon nas lojas, carros estacionados, trânsito a circular, setas na estrada, graffitis nas paredes, quartos com profundidade atrás das janelas (casas e lojas, acesos à noite).
- NPCs levam porrada, fogem, caem e podem ser revistados; objetivos para os primeiros minutos com seta e feixe.
- Nada pode congelar: nenhum trabalho em segundo plano lê malhas de volta do RenderingServer (espera pela thread principal) e todas as tarefas do WorkerThreadPool são esperadas.

### Fases
- v1: ciclo base sólido (claims, droga, cripto, casino, polícia, carros, lojas, NPCs, extração).
- v2: **gangues/facções** (nome, cor, território de bairros com rendimento passivo).

## Decisões técnicas
- Cliente: GDScript, renderer Mobile. Servidor: Node sem dependências (WebSocket próprio, como o Kurogane), autoritário na economia.
- Personagens: Kenney animated characters (pele/roupa por textura) + animações Quaternius UAL1/UAL2 retargetadas para SkeletonProfileHumanoid (%GeneralSkeleton). Biblioteca: `game/assets/anims/lib.res` (tools/mklib.gd).
- Cidade: Quaternius Downtown City MegaKit (CC0): módulos de 2 m, pisos de 3 m.
- Primeira pessoa: braços do próprio modelo (malha filtrada pelos ossos dos braços) presos à câmara; outros jogadores veem o corpo inteiro.
