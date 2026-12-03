# TURF — TODO (atualizar a cada passo)

## Estado (02/12/2026, 0.2.3 entregue — desempenho, definições, carregamento, caça aos bugs)
- Servidor ao vivo: wss://turf.2-31-13-85.sslip.io/srv/ws (turf-srv.service, porta 3200). Teste automático: workflow «TURF online» → ramo turf-teste.
- APK assinado com /root/turf.keystore (recriado em cada sessão nova → desinstalar o antigo e entrar com nome + palavra-passe). A palavra-passe já não está no export_presets.cfg: exportar com GODOT_ANDROID_KEYSTORE_RELEASE_PATH/USER/PASSWORD.
- Testes: `node server/test/sim.mjs` (servidor) e `TURF_TEST=play TURF_PART=flow|smoke|back|visual|interiors|holo|elevator|perf` (interiors: TURF_PLAN=1 vista de cima, TURF_ONLY=tipo) com TURF_DEV=1 no servidor local (porta 3291, TURF_SERVER=ws://127.0.0.1:3291/ws); em lavapipe usar `--rendering-driver opengl3` (o Vulkan por software encrava com muitos materiais).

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
- [ ] Ideia: personagem 3D à esquerda nos menus de inventário/aparência (como nas referências)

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
