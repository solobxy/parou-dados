# TURF — TODO (atualizar a cada passo)

## Estado (03/12/2026, 0.6.0 — polícia da cidade quando não há polícias online, lancis, relatório de FPS, VIP pago pronto a ligar; 0.5.0 — mais para fazer no início: revistar a rua, carteirista, contratos diários, colheita em 5 min; 0.4.2 — primeiros minutos revistos como jogador novo; 0.4.1 — bairros com identidade, texturas novas, lixo nas ruas; 0.4.0: personagens novos com roupa e VIP, cidade com cor, NPCs que reagem, objetivos)
- Servidor ao vivo: wss://turf.2-31-13-85.sslip.io/srv/ws (turf-srv.service, porta 3200). Teste automático: workflow «TURF online» → ramo turf-teste.
- APK assinado com /root/turf.keystore (recriado em cada sessão nova → desinstalar o antigo e entrar com nome + palavra-passe). A palavra-passe já não está no export_presets.cfg: exportar com GODOT_ANDROID_KEYSTORE_RELEASE_PATH/USER/PASSWORD.
- Testes: `node server/test/sim.mjs` e `node server/test/sim2.mjs` (procurar, fabrico, gangues; servidor de teste com TURF_DEV e TURF_FAST), anatomia dos braços `godot --headless --path game res://src/dev/arms_check.tscn` (falha se um pulso/antebraço passa do limite ou uma mão sai do cabo), pré-visualização dos braços `gshot.sh … res://src/dev/vm_preview.tscn` (VM_KEYS, VM_SIDE, VM_ANIM), e `TURF_TEST=play TURF_PART=flow|smoke|back|visual|interiors|holo|elevator|perf` (interiors: TURF_PLAN=1 vista de cima, TURF_ONLY=tipo) com TURF_DEV=1 no servidor local (porta 3291, TURF_SERVER=ws://127.0.0.1:3291/ws); em lavapipe usar `--rendering-driver opengl3` (o Vulkan por software encrava com muitos materiais).

## 0.2 — desempenho e acabamento (02/12)
- [x] Cidade: blocos fundidos agora em threads sem esperar pelo RenderingServer (cópia das malhas em memória: 5–20 s → ~35 ms por bloco); LODs automáticos por bloco (meshoptimizer) e limiar de LOD por preset
- [x] Interiores: paredes/chão/tetos fundidos por material (poucos draw calls), móveis criados aos poucos por frame, só se constroem a ≤16 m, luzes e reflexos só no piso onde estás; modelos e materiais pré-carregados no ecrã de carregamento
- [x] Presets mais leves (Baixo 55 %, Médio 70 %, Alto 85 %, Ultra 100 %), céu recalculado só a cada 15 min de jogo, qualidade automática, peões reciclados
- [x] Teste de desempenho: `TURF_PART=perf` (headless) → pior frame 29 ms, 0 picos > 50 ms (antes 250–280 ms); carregar a cidade 26 s → 2,4 s
- [x] Definições completas, ecrã de carregamento com %, círculo de progresso nas ações, AO de contacto, sombras dos candeeiros, animações na UI e no mundo
- [x] 0.2.1: menus num ecrã holográfico curvo 3D (estilo The Division) com transições suaves; textos do HUD com contorno; DOF ao longe em Ultra
- [x] 0.2.2: elevador deixava o ecrã preto (a viagem corria no elevador do piso que é apagado ao chegar → agora corre no mundo + rede de segurança no fade); caixa do Claim fora do ecrã (offsets do anchor); scroll nos menus 3D por arrasto próprio com inércia (um arrasto que começa num botão já não o carrega); menos luzes por preset, cidade cortada dentro dos prédios (−40 % triângulos), sombras a metade dentro de casa, contador de FPS com GPU/CPU/draws/triângulos, qualidade automática mais rápida
- [x] 0.2.3 (caça aos bugs): gesto/botão «voltar» do Android fechava o jogo → agora fecha o menu aberto, cancela a colocação ou volta ao ecrã inicial (painéis de caído/preso/desligado ficam); «Voltar ao menu» depois de perder a ligação dava erro (a cidade era apagada com o mundo) → a cidade passa para o menu sem recarregar; «Terminar sessão» deixava o menu 3D aberto por cima do ecrã inicial; servidor não respondia ao «acordar no hospital»; chat em excesso agora avisa «Slow down»; barra de progresso antiga que ficava perdida na memória. Testes novos: `TURF_PART=back` (voltar, desligar, entrar outra vez, terminar sessão) e mais passos no sim.mjs (banco, comida, cacifo, penhor, roupa, estafeta, KO → saque → hospital)
- [ ] Confirmar FPS no telemóvel do Dinis (viu 10 FPS dentro de um apartamento na 0.2.1) — pedido outra vez com a 0.4

## 0.4 — personagens, cor e primeiros minutos (03/12, depois do teste do Dinis: «depressivo, sem cores, repetido, NPCs não dá para bater, interiores com lag, não se sabe o que fazer»)
- [x] Personagens: Quaternius Universal Base Characters (CC0, corpo homem/mulher com 5 dedos) + 22 peças de roupa feitas a partir do corpo (tools/char_build.py, Blender): t-shirt, manga comprida, cavas, hoodie, hoodie com capuz, bomber, colete, kispo, jeans, joggers, calções, cargo, sapatilhas, botas de cano alto, botas, boné, gorro, passa-montanhas, óculos, bandana, luvas, fio. Cabelo (5 + barba, cabelos do outro corpo ajustados à cabeça), 15 cores de cabelo, 8 tons de pele
- [x] Uma malha e um material por personagem (CharKit): cores, padrões (camuflado, urbano, riscas, xadrez, xadrez escocês, tigre, digital, leopardo, holográfico), tecidos ambientCG (algodão, ganga, nylon, acolchoado, pele, malha) e metal/néon gravados nos vértices; partes do corpo tapadas pela roupa não se desenham; botas por cima das calças; LODs; construção em threads depois do aquecimento no ecrã de carregamento (sem picos ao chegar a lojas)
- [x] Guarda-roupa (Threadline e telemóvel): separadores por peça, cores, raridade (comum → lendário, VIP), desbloqueio por nível, conquista, gangue e território; VIP $25 000 / 30 dias no jogo + endpoint de admin (/admin/vip, TURF_ADMIN_KEY) para quando houver pagamentos a sério; servidor valida tudo (look v2, PROTO 4); contas antigas recebem o dinheiro das roupas pagas no banco
- [x] Criador de personagem no menu (corpo, pele, cabelo, cor, barba); NPCs com 16 visuais
- [x] Braços em 1.ª pessoa com o corpo novo (mãos com 5 dedos, mangas da tua roupa): proporções calibradas para as poses (ARM_K/CLAV_K), eixo dos dedos pela linha dos nós; arms_check OK
- [x] Cor: ACES + saturação, sol mais quente; fachadas pintadas por prédio (70 % pintados, 16 cores) com shader próprio; árvores e arbustos nas ruas (Stylized Nature MegaKit, CC0); letreiros luminosos nas lojas
- [x] Interiores: paredes pintadas por estilo (moderno, clássico, simples, estudante) em vez de betão cinzento/mofo; tetos brancos; madeira mais clara
- [x] NPCs: o soco não os apanhava (camada da colisão) → agora levam dano, fogem, caem e podem ser revistados (servidor dá $8–60, 40 % de ficar procurado, 1 por 20 s)
- [x] Objetivos para começar: próximo passo no HUD com seta e um feixe no mundo (casa → vaso e sementes → plantar → vender → banco → roupa → gangue → território); tocar esconde, volta nas Definições
- [x] Ruas com vida: ~340 carros estacionados junto ao passeio (cores de rua reais, sombra, colisão, 1 desenho por bloco), trânsito a circular (9 carros à volta do jogador, faixas da direita, viram nos cruzamentos, travam para pessoas e carros, faróis à noite), setas na estrada antes dos cruzamentos, ~245 graffitis (throw-ups, tags, stencils) nas paredes livres do rés-do-chão
- [x] Janelas: quartos com profundidade (paredes, chão, teto, móveis, quadros, cortinas/estores; lojas com prateleiras), acesos à noite; vidro com reflexo; de dentro vê-se a rua
- [x] Letreiros: texto maior e legível, tubos de néon na cor da loja
- [x] Congelamento: o merge dos blocos lia a malha de volta do RenderingServer numa thread (espera pela thread principal → podia bloquear o jogo ao entrar em prédios/carregar); agora usa arrays. Crash ao sair: tarefas dos personagens nunca eram esperadas
- [x] Bairros com identidade (pedido 03/12 13:28 «faz tudo mesmo tudo»): The Rows (residencial: tijolo vermelho, laranja ou creme, cores vivas, árvores, contentores de casa), Midtown (tons quentes, passeio em espinha), Downtown (tijolo claro e betão arquitetónico, neutros, granito, quase sem sujidade, táxis), The Docks (betão rachado, chapas pintadas desbotadas, sujidade e escorridos, sem árvores, carrinhas e pickups, mais graffitis). Nome do bairro aparece ao entrar
- [x] Texturas novas (ambientCG CC0) por prédio: 3 tijolos e 3 betões em texture arrays, aplicados por um mapa da cidade (1 texel/m) no shader das fachadas; sujidade por bairro (pé da parede e escorridos)
- [x] Lixo e objetos de rua por bairro (modelos feitos para o TURF em Blender): contentores grandes, contentores de casa, bidões, sacos do lixo, caixas de cartão, pneus, paletes (~360, com colisão nos maiores) e ~550 manchas/lixo no chão (óleo, rachas, jornais, latas, folhas, beatas, pastilhas)
- [x] Cada prédio com detalhes próprios (pedido 03/12 14:09 «detalhes dos sítios e prédios super repetidos e aborrecidos»): toldos às riscas nas montras e por cima de portas, varandas (cor do gradeamento por prédio), floreiras com flores, escadas de incêndio, chaminés, depósitos de água, ar condicionado, antenas e parabólicas nos telhados, 4 murais originais em paredes cegas (~18), portas da rua de 8 cores; estilo sorteado por prédio, tudo junto num desenho por bloco
- [x] Interiores: com o jogador lá dentro deixam de se desenhar os NPCs longe (~250 mil triângulos) e o mobiliário de rua dos blocos afastados; notícias do BTC já não ficam por cima do objetivo
- [x] Bug: as cores dos prédios saíam quase todas iguais (o hash dos ids só mudava nos bits baixos) — agora cada prédio tem a sua
- [x] Jogar como jogador novo (pedido 03/12 14:36), com teste automático `node server/test/newbie.mjs` (conta nova $400, nível 1) e `TURF_PART=newbie` no cliente. Corrigido: estafeta não dava para entregar (o cliente nunca enviava a entrega; agora entrega sozinha ao chegar, com feixe até à morada); planta secava a meio sem aviso (agora avisa); o objetivo voltava a «compra vaso e sementes» depois de plantar; feixe apontava para apartamentos em andares de cima sem dizer (agora prefere portas ao nível da rua e diz o andar); «cria uma crew» pedia nível 5 sem dizer; NPCs reaproveitados não se podiam revistar outra vez; um toque sem querer escondia as dicas (agora são 2)
- [x] Objetivo diz sempre o passo seguinte exato a partir do estado real (pôr o vaso, plantar, regar, a crescer com %, seco, colher, comprar sacos, ensacar em casa, vender, depositar com o valor, chegar ao nível 5); enquanto a planta cresce, sugere e aponta para a estafeta
- [x] Subida de nível mostra o que desbloqueou (armas, carros, sementes, roupa, receitas, empregos, crews)
- [x] 0.5 (pedido 03/12 16:11 «melhora tudo isso e o jogo por completo»): primeira colheita em 5 min (OG Kush 300 s) e a água dura 5 min (uma rega ao plantar chega); 281 contentores, caixotes do lixo, sacos e caixas da rua revistáveis (data/clutter.json gerado por src/dev/dump_clutter.gd e lido pelo servidor; loot novo: fio de cobre $8, telemóvel partido $15 na casa de penhores); carteirista (agachado atrás de um peão, 68 % de dia / 80 % à noite, falhar = procurado 60 s); contratos diários (3 por dia por nível, progresso pelos contadores de estatísticas, bónus $150 por fazer os 3, separador «Today» no telemóvel e no cartão de objetivos depois do tutorial); criar crew custa $1500 (era $5000)
- [x] Bug: o que aparecia ao olhar para um peão era sempre «TALK» (o texto real — vender, revistar — nunca era usado); agora o prompt segue o que dá para fazer
- [x] 0.6 (pedido 03/12 16:49 «faz isso tudo»): polícia da cidade (NPC) quando não há polícias de serviço — o servidor manda uma patrulha (chega em 8–21 s conforme o bairro), carro preto e branco com luzes e sirene pelas estradas (escolhe as curvas para chegar a ti, faz inversão de marcha, passa pelo trânsito), agentes de farda saem e correm atrás de ti (contornam os blocos), algemam ao apanhar (1,5 s, bater-lhes ou fugir solta), arrancam-te do carro parado; 3 níveis de procura (★: carteirista/assalto; ★★: roubo, droga, agressão — taser; ★★★: tiros ou bater num agente — armas e reforço); à vista ficas procurado, fora de vista 12 s (9 à noite) ou escondido dentro de um prédio 25 s com eles à porta = perdes a polícia (conquista, XP, contrato novo «Lose the police»); preso pela polícia: multa 15–25 % e 60–120 s; outros jogadores perto veem a perseguição (posições retransmitidas). Testes: `node server/test/police.mjs` e `TURF_PART=police`
- [x] Bug antigo encontrado com os agentes: não se conseguia subir do asfalto para o passeio a andar (lancil de 16 cm, a cápsula batia como numa parede) — agora há uma rampa invisível em cada lancil
- [x] Relatório automático de desempenho: a cada minuto o telemóvel envia FPS médio, 1 % low, picos > 50 ms e o sítio do pior (bairro, prédio, andar), modelo, GPU, RAM, ecrã e preset; o servidor guarda em perf.jsonl e resume em /srv/perf; o workflow «TURF online» corre a cada 6 h e escreve o resumo no ramo turf-teste (já não depende de capturas do Dinis)
- [x] Pagamento real do VIP pronto a ligar (Stripe Checkout: cartão, MB WAY, Multibanco; 2,99 € / 30 dias por defeito, TURF_VIP_EUR_CENTS): ligação de uso único a partir do guarda-roupa, webhook assinado (criado sozinho pelo servidor) dá o VIP uma vez por pagamento, Multibanco só quando pago; segredos selados com a chave pública do servidor (/srv/seal.pub, `node tools/seal.mjs`) em server/secrets.sealed.json. Teste: `node server/test/vip.mjs`
- [ ] VIP: falta a conta Stripe do Dinis (em nome dele, com IBAN) → chave secreta → selar STRIPE_SECRET_KEY; atividade aberta nas Finanças e faturas
- [ ] Polícia: hoje é o telemóvel de quem foge que corre os agentes (um cliente adulterado pode não se deixar apanhar); se houver batota, passar a decisão para o servidor

## 0.3 — tudo o que faltava (03/12)
- [x] Braços em 1.ª pessoa: antebraços e mãos da própria roupa (ArmsFilter), IK de dois ossos (ArmRig) com limites anatómicos (pulso ≤72°, desvio lateral ≤30°, rotação do antebraço ±90° a partir da posição neutra, dedos só dobram para dentro: 80/95/65°), mão que roda à volta do cabo e cotovelo escolhido para o pulso ficar direito; poses por item (SPEC em view_arms.gd), socos alternados, golpes (slash/bash/stab), recuo, clarão no cano real, alcançar, comer (a comida aparece na mão), trocar de item, sprint, balanço ao andar e ao olhar. Teste arms_check: 0 falhas em 32 itens × todas as fases (antes 1088)
- [x] Armas brancas novas: martelo, taco de golfe, machado (arromba portas), cano, soqueira, navalha, marreta (arromba em 3 s), katana; armas de fabrico: zip gun (1 tiro) e caçadeira de canos serrados (dano cai com a distância); cartuchos 12ga
- [x] Fabrico na bancada (comprada na Iron & Edge ou a que vem nos armazéns-oficina da tua casa): 11 receitas em items.json «recipes», nível, materiais, planta (fica) e hipótese de falhar (perde metade); servidor valida tempo e bancada
- [x] Procurar: caixotes da rua (84) e móveis dentro de casas (roupeiro, gaveta, secretária, estante, caixas, caixote, bancada — 2668): sucata, carvão, comida, gazuas, relógios, colares, portáteis, molas/pinos, pólvora, plantas raras; casas vazias dão pouco, casas arrombadas dão mais e põem-te procurado; tempos de espera por objeto
- [x] Gangues: fundar ($5000, nível 5, nome, sigla, 8 cores), convidar (perto ou a olhar para a pessoa), aceitar, cargos (chefe/tenente/membro), expulsar, sair (o último a sair dissolve), banco do gangue, chat do gangue, sem fogo amigo, sigla e cor nos nomes
- [x] Território: 42 quarteirões; conquista-se a pé, com o gangue e sem rivais no quarteirão (desgasta o dono e depois toma; ~75 s sozinho, mais rápido com 2–3; rivais presentes = contestado); mapa com as cores dos gangues e o que está a ser atacado; indicador no HUD; cada quarteirão paga $30 ao banco do gangue a cada 10 min; vendas de rua no território +15%
- [x] Personagem 3D nos menus (Bolsos do telemóvel e loja de roupa): roda com o dedo, mostra a roupa e o item na mão, experimentar roupa antes de comprar; miniaturas das roupas renderizadas (antes os cartões não tinham imagem)
- [x] Música feita por código (sem licenças): menu trip-hop noturno e casino jazz lounge, loops sem corte, crossfade, volume «Música» das definições (tools/music_gen.py)
- [ ] Confirmar FPS no telemóvel do Dinis — pedir print do contador e o modelo
- [x] Modelo de braços com 5 dedos (0.4: corpo Quaternius)

## v0.1 (em curso)
- [x] Toolchain: Godot 4.7.2 + templates, SDK mínimo, keystore (/root/turf.keystore — recriar se a sessão for nova)
- [x] Retarget das animações UAL → personagem Kenney (lib.res, 42 animações)
- [x] Assets: armas (Quaternius Ultimate Gun Pack + armas brancas), carros, mobília, vasos/plantas, mineradoras, sons, fontes, ícones (game-icons.net, CC BY 3.0)
- [x] Gerador da cidade (JSON partilhado cliente/servidor), +300 unidades
- [x] Jogador em primeira pessoa, controlos táteis, portas, interiores carregados ao aproximar, elevadores
- [x] Servidor Node + deploy (turf-srv.service, Caddy turf.{HOST_TESTE}, atualizar.sh)
- [x] Claims (15 min), colocar móveis, lockpick/assaltos, alerta ao dono
- [x] Droga (plantar, regar, crescer, colher, embalar), venda a NPCs com denúncia
- [x] Mineradoras com ecrã, preço BTC no servidor
- [x] Banco (depositar) e cacifo de save (extração); morte larga dinheiro/itens não guardados
- [x] Lojas: roupa, comida, armas brancas, eletrónica, sementes; mercado negro de armas de fogo/balas (raro)
- [x] Casino: slots, roleta, blackjack (RNG no servidor), safe zone
- [x] Polícia: só flagrante (heat), algemar, multa/prisão, penalizações por abuso
- [x] Níveis, XP, profissões (estafeta, polícia…), achievements
- [x] Carros (comprar, conduzir, sincronizar)
- [x] NPCs a andar nos passeios
- [x] ~~Trânsito de NPCs~~ — cancelado: o Dinis não quer NPCs a conduzir (só peões)
- [x] UI estilo Overwatch: menu, criador de personagem, HUD, telemóvel, lojas, casino, créditos
- [x] Testes automáticos com capturas, bots no servidor, desempenho, APK assinado, publicar, confirmar ao vivo

## A seguir (0.2)
- [x] Opções de gráficos (baixo/médio/alto/ultra + personalizado) — falta só medir no telemóvel do Dinis (ver acima)
- [x] Chat escrito no HUD; prender procurados (polícia de serviço); marcadores de WANTED nos jogadores e no mapa
- [x] Variedade nos interiores: 4 estilos por prédio/casa (moderno, clássico, simples, estudante: chão, paredes, mobília), casas de banho, cozinhas completas, quarto com porta, cantos (escritório/biblioteca), penthouses com lustre e 2.ª sala; casas com 2 pisos variados. Corrigido: estúdios do rés-do-chão não tinham porta na parede do átrio; entrada da penthouse bloqueada pela parede do meio
- [x] Armazéns: 3 variantes (armazém com estantes, oficina, depósito) e escritório ao fundo
- [x] Música (menu e casino) CC0 (0.3)
- [x] Animações em 1.ª pessoa com braços (0.3; 5 dedos na 0.4)
- [x] Mais armas brancas e fabrico raro de armas/balas (0.3)

## v0.2
- [x] Gangues/facções com território (0.3)
