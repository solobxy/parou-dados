# TURF — TODO (atualizar a cada passo)

## Estado (02/12/2026, 0.1.0 entregue)
- Servidor ao vivo: wss://turf.2-31-13-85.sslip.io/srv/ws (turf-srv.service, porta 3200). Teste automático: workflow «TURF online» → ramo turf-teste.
- APK assinado com /root/turf.keystore (recriado em cada sessão nova → desinstalar o antigo e entrar com nome + palavra-passe).
- Testes: `node server/test/sim.mjs` (servidor) e `TURF_TEST=play TURF_PART=flow|visual` com TURF_DEV=1 no servidor local (porta 3291); em lavapipe usar `--rendering-driver opengl3` (o Vulkan por software encrava com muitos materiais).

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
- [ ] Trânsito de NPCs nas estradas
- [x] UI estilo Overwatch: menu, criador de personagem, HUD, telemóvel, lojas, casino, créditos
- [ ] Testes automáticos com capturas, bots no servidor, desempenho, APK assinado, publicar, confirmar ao vivo

## A seguir (0.2)
- [ ] Opções de gráficos (baixo/médio/alto) e medir FPS no telemóvel do Dinis
- [ ] Chat escrito no HUD; botão de algemar para a polícia; marcadores de WANTED
- [ ] Variedade nos interiores (layouts e mobília diferentes por unidade), armazéns e casinhas revistos
- [ ] Música (menu e casino) CC0
- [ ] Animações em 1.ª pessoa com braços (hoje: objeto preso à câmara)
- [ ] Mais armas brancas e fabrico raro de armas/balas

## v0.2
- [ ] Gangues/facções com território
