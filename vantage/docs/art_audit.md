# Auditoria da arte 2D (10/12/2026)

Pedido do Dinis: refazer com um gerador de imagens por IA tudo o que era imagem ou símbolo feito em código, criar
símbolos para o que faltava (ranks, modos, etc.) e confirmar no fim que nada parecido com um símbolo ficou desenhado
em código. Gerado com o Meshy (nano-banana-pro); folhas originais e pedidos em `art/meshy/ui/`, recorte e fundo
transparente com `tools/ai_art_build.sh` (só pós-processamento). Créditos: `game/assets/ui/CREDITS.txt`.

## 1. O que era feito em código e foi substituído

| Item | Onde estava | Como era feito | Agora |
|---|---|---|---|
| Cartões de jogador (58 × alto 320x640 + largo 720x120) | `tools/make_cards.py` → `assets/ui/cards` | PIL: gradientes, riscas, retrato, texto | Meshy image-to-image (retrato do agente como referência): 4 painéis por agente (ação, habilidade, cidade, mestria dourada), temporada S1, TURF; largos refeitos da mesma arte. Mesmos ids |
| Cartões dos 7 agentes novos (Zeca, Tala, Demir, Zorya, Thuy, Halmi, Tapio: 28 altos + 28 largos) | ainda do `make_cards.py` antigo (feitos antes de ele sair) | PIL | 10/12: Meshy image-to-image como os outros (`cards_<agente>`, nano-banana-pro, retrato como referência; habilidade do cartão 2 = a do nome em mastery.json, cidade = a do agente). Largos em 2 folhas de grelha 2x7 (`wide_zeca_tala_demir_zorya` em nano-banana-2 por causa do orçamento, `wide_zorya_thuy_halmi_tapio` em nano-banana-pro, que veio com 5 linhas: nos painéis com paisagem + agente, o painel inteiro é o largo do cartão do agente e a paisagem sozinha o da cidade/habilidade). Mesmos ids |
| Cartões dos mapas (4) | `make_cards.py` (vista aérea + vinheta) | render + PIL | Meshy image-to-image a partir da vista aérea de cada mapa (mesmo traçado) |
| Sprays (16) | `tools/spray_art.py` | SVG + PIL | Meshy text-to-image, 4 folhas 2x2. Mesmos ids (a posse não muda) |
| Ícone da app / adaptativo / logótipo do menu | `assets/ui/icon*.png`, `Menu.Logo` | polígonos | Marca nova gerada (8 direções → escudo com T recortado), ícone adaptativo com fundo próprio, ecrã de arranque |
| Emblema do rank (24 divisões + Radiante) | `Mastery.draw_rank`, `ResultScreen.RankStep._emblem` | polígonos + divisas | `assets/ui/ranks/rank_<r>.png` (+ `rank_unranked`) |
| Emblema do nível de mestria | `Mastery.draw_badge` | losango em polígonos | moldura gerada (`mastery`, `mastery_max`) + número |
| Cristal de Radianite | `CollectionScreen.draw_rad_icon` | polígonos | `radianite.png` |
| Prism ◆ e créditos ¤ no texto (≈30 sítios) | Labels, botões e `draw_string` | caracteres da letra | fonte de ícones (`UI.icon_font`, U+E000/E001) com `prism.png` e `credits.png` |
| Emblemas de kill (1–4, ACE, headshot) | `kill_banner.gd` | escudo, lâminas, coroa, mira em polígonos | `kill_1..4`, `kill_ace`, `kill_hs` (prateados levam a cor da skin/equipa) |
| Marca de tiro na cabeça (kill feed) | `Hud.HeadshotMark` | polígonos e arcos | `headshot.png` |
| Marcações (mundo e roda) | `pings.gd` | losangos / só texto | `ping_enemy, look, go, help, rotate, wait, nice, pin` |
| Inimigo revelado | `Hud.RevealMarks` | losango | `ping_enemy` a vermelho |
| Cadeados (passe, coleção, mestria, cartões, acessórios) | 6 sítios | arco + retângulo | `lock.png` |
| Boneco do relatório de combate | `combat_report.gd` | polígonos | `body.png` cortado em cabeça/corpo/pernas, cada faixa acende |
| Prémios Prism/Radianite/título no passe | `season.gd` | losango / só texto | `prism`, `radianite`, `title` |
| Moldura do nível da conta (fim da partida) | `ResultScreen.XpBlock` | chanfro | `level_1..5` (1–19, 20–49, 50–99, 100–199, 200+) |
| Símbolo ao centro da moldura do menu de compra | `BuyMenu.Frame` | losango | `logo.png` |

## 2. O que faltava e passou a ter imagem

| Sítio | Antes | Agora |
|---|---|---|
| Modos (PLAY, modo do dia, histórico) — unrated, comp, swift, rush, deathmatch, tdm, escalation, replication, practice, range, custom | só texto | `mode_<modo>.png` (+ `bots.png`) |
| Funções dos agentes (escolha, carreira) | ícones genéricos de terceiros | `role_duelist/controller/initiator/sentinel` |
| Bomba no HUD / plantar / desarmar | ícone de granada; barra sem símbolo | `spike.png`, `defuser.png` junto à barra |
| Raridade das skins (loja, coleção) | só cor e texto | gemas `tier_select..exclusive` no texto (U+E010–E014) |
| MVP no fim da partida | placa só com texto | `mvp.png` |
| Histórico de partidas | sem mapa nem modo | arte do mapa esbatida à direita + símbolo do modo |
| Relatório de combate | inicial do agente | retrato do agente; `headshot.png` na etiqueta |

## 3. Recheck — o que continua desenhado em código, e porquê

- Mira, marcadores de acerto, molduras de mira (ADS), barras de vida/escudo/XP/RR, minimapa (seta, pontos, cone),
  joystick e anéis dos botões táteis, rodas (fundo das rodas de sprays/marcações), letras dos sítios no HUD,
  onda de choque e brilho do emblema de kill, painéis chanfrados, riscas e fundos: geometria de interface, não símbolos.
- Pontos amarelos de «novo», losangos de progresso dos trilhos (passe, mestria, desafios) e o losango do modo do dia:
  marcadores de estado de 4–10 px.
- Pino de colega caído (`Hud.draw_mark`): disco na cor do agente com a inicial; marcador de posição.
- Ícones de terceiros (game-icons.net, CC BY 3.0; desenhados por pessoas, não por código): habilidades `ab_*.svg`,
  escudos, roda dentada, carrinho, balas, caveira e sprint dos botões táteis.
- Gun buddies: modelos 3D low-poly feitos em código (`src/game/gun_buddy.gd`) e ícones renderizados deles. Não são
  imagens 2D; trocá-los pede modelos 3D (Meshy image-to-3d), fora deste pedido.
- Menu de compra: os colegas aparecem com o retrato do agente (`icons/portraits`, render do modelo) sobre um quadrado da cor
  dele (10/12; antes eram as iniciais). As iniciais só ficam se faltar o retrato.

## Provas

10/12 (cartões dos 7 agentes novos): `--open=mastery:zeca`, `--open=mastery:tapio`, `--open=identity`, ecrã VS e
`--dev=buyshot` (colegas Zeca, Halmi, Tapio, Thuy com retrato). Os largos `zeca_4_w`, `tala_4_w`, `demir_4_w` (mestria) e
`demir_1_w`/`demir_4_w` (o nano-banana-2 vestiu o Demir de fato) ficaram mais fracos do que os outros: refazer com uma folha
nano-banana-pro (9 créditos) quando houver orçamento.


Capturas a 1280x720 vistas uma a uma (PLAY, loja, coleção › sprays, passe, carreira, fim da partida › RANK, emblemas de
kill, roda de marcações, relatório de combate, menu de compra, cartão do mapa). Folhas: `docs/rank_check_asc_immortal.png`,
`docs/logo_directions_test.png`, `docs/logo_final_in_use.png`.
