# TURF — TODO (atualizar a cada passo)

## Estado (03/12/2026, 0.3.0 entregue — braços em 1.ª pessoa, fabrico, procurar, gangues e território, personagem 3D nos menus, música)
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
- [ ] Confirmar FPS no telemóvel do Dinis (0.2.x) — ele viu 10 FPS dentro de um apartamento na 0.2.1; pedir print do contador novo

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
- [ ] Modelo de braços com 5 dedos (as mãos atuais são «luva» com indicador + polegar)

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
- [ ] Música (menu e casino) CC0
- [ ] Animações em 1.ª pessoa com braços (hoje: objeto preso à câmara)
- [ ] Mais armas brancas e fabrico raro de armas/balas

## v0.2
- [ ] Gangues/facções com território
