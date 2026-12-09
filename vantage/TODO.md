# TURF (FPS tático; código em vantage/, nome interno) — requisitos do Dinis e estado

Lista viva: tudo o que o Dinis pediu, para nunca se perder. Marcar [x] só com prova (teste, captura, APK a correr).

## Checklist ativa — bugs, pedidos e verificações (atualizar sempre; só [x] com prova)
Regra (08/12/2026): tudo o que o Dinis pede, nota ou eu noto entra aqui no momento; nada se perde entre conversas.

### Pedidos de 08/12 (ramo `fix/v27-pedidos`)
- [x] Pedir arma à equipa no menu de compra (servidor `request`/`buyfor`, teste na economia)
- [x] Narradora diz «Defeat» quando se perde
- [x] Shorty: arma maior, a mão já não a tapa
- [x] Todos os tempos iguais ao Valorant — compra 30 s / 45 s (1.ª ronda de cada metade e decisiva) ✓, ronda 100 s ✓, spike 45 s ✓, plantar 4 s ✓, desarmar 7 s com marca aos 3,5 s ✓, pós-ronda 7 s ✓, primeiro a 13 e troca ao fim de 12 ✓, seleção de agente 20 → 80 s (feito); compra só até as barreiras caírem (o Valorant fecha o menu quando as barreiras caem; buyGraceS 5 → 0)
- [x] Escudo leve/pesado absorve 66% de cada tiro (estava a 100%) — teste com o valor da PC Gamer (Classic 26: 17 no escudo, 9 na vida)
- [x] Escudo regenerativo (650, 25 + reserva 50): servidor, teste, carta no menu (verde) e número verde no HUD
- [x] «Mínimo na próxima ronda» no topo do menu de compra (servidor + menu)
- [x] Operator: o tiro soa a scout; tem de soar a .50 BMG (estrondo grave, estalo seco, eco longo) — som original, sem copiar o do Valorant
- [x] Som 3D em tudo (tiros, habilidades, passos, spike…): auditado; tiros, habilidades, portas, impactos e passos já eram 3D; passaram a 3D o bip da spike, recarregar e aterrar dos outros e o som de plantar/desarmar; atrás de paredes ouve-se mais baixo e abafado; corrigido o conjunto de vozes 3D que cortava sons (teste dev/sfx3d.gd)
- [x] Pistolas com as duas mãos (como no Valorant e na vida real): mão esquerda a apoiar o punho por baixo/ao lado — refazer a pose das 6 pistolas
- [x] Karambit: animação suave com voltas completas de 360° à volta do indicador — 2 voltas ao equipar (0,85 s), 3 variantes de inspeção (2+pausa+2, vai-e-volta, 4 a acelerar) com som a cada volta; faca maior (1,75) e mão sobe a mostrar a lâmina; dedos abrem durante o giro (dev/karview.gd, ARMS OK)
- [x] Dedos «partidos», em posições impossíveis e mãos ora grandes ora pequenas — poses de mão feitas à mão (ArmRig.POSES: punho, guarda-mão, apoio da pistola, faca), cada dedo com a sua forma; a pega só decide quanto a mão abre por inteiro (a forma não muda), a pele pode encostar mas o centro do dedo nunca atravessa a arma; mão do mesmo tamanho em todas as armas (1,6x); teste por articulação no arms_check (FINGERS: 0° para trás, 0° além do limite, 0,1° de lado, 0 dedos dentro de pegas em 21 armas) + grandes planos (dev/handview.gd)
- [x] Comparação com o Valorant (interfaces, jogabilidade, tiro). Já iguais: tempos, economia, escudos, pedir arma, tagging, mínimo da próxima ronda, sensibilidades, giroscópio, mira, assistência, marcações, tabela, minimapa, relatório de combate, AFK, reconexão. Corrigido já: (1) editor de botões táteis (arrastar e mudar tamanho, guarda em fração do ecrã, avisa sobreposições; Definições > Controls > Edit button layout; teste dev/hudedit.gd em 16:9, 20:9, 19.5:9, 4:3); (2) votação para desistir (a partir da 4.ª ronda de cada metade, 1 por equipa por metade, 80% dos presentes, 15 s; servidor + painel SIM/NÃO; test/surrender_test.mjs)
- [ ] Do Valorant ainda falta (maiores): modo Competitivo com ranks [feito 09/12: Ferro a Imortal × 3 + Radiante, RR por partida (vitória +15..+28, derrota −8..−22, o ACS mexe), começa em Prata 1; rank no cartão do jogador e RR no fim; test/rank_test.mjs], Deathmatch [Team Deathmatch feito 09/12] / Spike Rush [feito 09/12: a mesma arma ao calhas para todos, escudo pesado, cargas cheias, primeiro a 4; test/rush_test.mjs] / Swiftplay [Swiftplay feito 09/12: primeiro a 5, troca à 4.ª; test/swift_test.mjs], disparo inteligente (o Valorant Mobile tem «smart firing») [feito 09/12: dispara sozinho com a mira em cima do corpo de um inimigo visível, 0,07 s; não em snipers sem mira; Definições › Smart firing; testado em dev/assist], mais agentes (10 vs ~29) e mapas (2), chat de voz [feito 09/12: segurar TALK (ou V), só a equipa ouve, µ-law 8 kHz em blocos de 0,1 s pelo servidor; Definições › Voice chat; permissão do microfone no Android; dev/voicecheck; falta ouvir num telemóvel]
- [ ] Mãos ATRAVESSAM as armas (Dinis, 08/12 22:29) — 09/12 tarde (v38): mão esquerda nas espingardas com orientação fixa da arma (palma por baixo do guarda-mão, dedos do lado de lá, LH_ANG 35°, como no Valorant) + handfit nas duas mãos (palma até 3,6 cm, mão ±1,6 cm ao longo da pega): 4712 → 1463 vértices dentro, arms_check OK; plano completo em reports/FPS hands grips and fingers.md (pegas à mesma grossura, 6 poses fixas, testes). 09/12: handfit ligado só para a mão direita (data/hand_fit.json; a esquerda com os dedos abertos espetava-se por cima da arma): 6507 → 4682 vértices dentro, mão direita quase limpa; falta a mão esquerda nas espingardas/pesadas — medido com a malha real (dev/clipcheck.gd): 6566 vértices da mão dentro das armas (quase tudo em espingardas, SMG, caçadeiras e pesadas; pistolas e faca quase limpas). Causas encontradas: (1) ponto de pega da mão direita no topo do punho, colado ao corpo da arma (dev/gripfind.gd acha o meio do punho na malha; atenção: a vista dev/gunside.gd NÃO está no mesmo espaço do jogo); (2) a mão direita fica rodada: o corpo da mão à frente do punho e os dedos a dar a volta por trás (dev/gripview.gd mostra). Ferramenta de ajuste: dev/handfit.tscn (tabela data/hand_fit.json, desligada até ficar bem). Tentado sem resultado: rodar os dedos para a frente (FWD_BIAS, fica a 0). Próximo: corrigir a orientação da mão no punho no ArmRig._wrap e repetir o handfit; só fechar com clipcheck ≈0 e grandes planos bons — 09/12 noite: a mão esquerda puxada para trás (VM_POSE[3]) ficava em cima do carregador (Longbow em garra por cima da arma, Sentry, Phase atrás do carregador) e a pega era medida 15 cm ao lado de onde a mão estava; agora o grip_fix mede no sítio real e põe a mão 8,5 cm à frente do carregador (tabela MAG_FRONT, dev/gunprofile.gd), handfit com palma até 5,2 cm e verificação de contacto (mão não pode flutuar): 1463 → 639 vértices dentro, arms_check OK; falta Longbow L (292, por baixo, não se vê) e Outrider R (193, mínimo)
- [ ] v28 — vista em 1.ª pessoa à escala real (Dinis disse «2», 08/12 23:42). Causa medida (dev/handaxes.gd): no espaço da vista a arma está colada ao olho (punho a 8,5 cm à frente, coronha 40 cm atrás do olho) e os ombros 60 cm abaixo → o cotovelo vai para a frente da arma e a mão chega ao punho pela frente, rodada (palma à frente, dedos por trás) → nós dos dedos dentro da arma. Experiências desta noite (desligadas, valores a 0/false): VM_DEPTH (arma mais funda + FOV da arma mais estreito), ELBOW_BACK/ELBOW_POLE (cotovelo atrás e em baixo: pulso passa a ficar atrás do punho), FWD_BIAS (não ajudou). Plano: (1) arma e braços à escala real com a arma a ~30–40 cm, ombros realistas, desenhada com câmara/FOV de arma própria; (2) refazer as poses VM_POSE com o otimizador dev/vmpose.gd acrescentando o clipcheck (vértices dentro da arma) e «cotovelo atrás do pulso, pulso atrás do punho» como penalizações; (3) ponto do punho do gripfind + handfit para os dedos; (4) só fechar com clipcheck ≈0, arms_check OK e grandes planos de todas as armas
- [x] Análise de vídeos do Valorant (pedido do Dinis 08/12 23:18) — feita: docs/valorant_video_notes.md: descarregar gameplay e medir frame a frame posição da arma e das mãos no ecrã, como agarram cada arma, recuo por tiro, tempos de mira/recarregar/sacar/inspecionar; igualar e comparar lado a lado (sem copiar arte)
- [x] Publicar v27 (servidor + APK) — publicado 09/12 00:52; v28 01:54 (Regalia v3) (o servidor atualiza-se sozinho)
- [x] (depois do v27) Pesquisa completa das skins do Valorant ANTES da 1.ª skin: nomes reais dos escalões e o que cada um muda (modelo, som de tiro, animações de inspeção/equipar, efeito de kill, finisher da última kill da ronda, som de kill, luzes ao disparar, variantes de cor, níveis); como funcionam pacotes (só faca, faca + Vandal, 4 armas, 5–6 armas), loja diária/ofertas, Night Market, passe; mesmos escalões e mesma lógica no TURF
- [x] Pesquisa das skins do Valorant: reports/Valorant skin tiers and store.md (escalões, o que cada um muda, pacotes, loja, Night Market, EU)
- [x] 4 skins de teste, uma por raridade (Dinis, 09/12). Dinis: Premium+ tem de ter MODELO NOVO (só Select/Deluxe são retextura), e cada skin uma só direção de design (nada de misturar lava + ouro, nada de circuitos «de criança»). Feito como o Vandal Azulejo: vista de lado da arma -> Meshy image-to-image (nano-banana-pro) -> image-to-3d -> tools/meshy_weapon_bake.py + meshy_weapon_pack.py. Regalia Vandal (Ultra: nogueira, laca preta, ouro gravado; tools/skin_recolor.py aquece o ouro que o Meshy deixou bege), Redline Phantom (Premium: hot rod vermelho-doce, coletores cromados, silenciador-escape, risca, manómetro; sons de motor/escape), Voidglass Knife (Exclusive: lâmina de cristal violeta; o Dinis gostou), Arctic Grid Operator (Select, só textura). Configs e conceitos em art/meshy/<modelo>.json/_concept.png. Pega: grip_fix mede também modelos de skin de armas (dev/grip_fix.gd); nas 2 armas usa-se a da arma de origem (mesma silhueta; a medição saltava para os coletores). Testes PARSE, SONS, NOSKINS, ARMS, LOJA OK
- [x] Regalia v3 (Dinis: a Ultra tinha menos peças novas do que a Premium): boca dourada em coroa de sol, carregador de ouro gravado, gaiola dourada no guarda-mão, punho de madrepérola, sol em relevo na coronha; ouro aquecido e mais claro (já se lê dourado na 1.ª pessoa); 22k triângulos. Publicada (saiu como v28 pelo cron)
- [x] 3 skins novas (Dinis, 09/12): Lawbringer Sheriff (Ultra: níquel gravado, marfim, estrela de xerife, cão em cabeça de águia), Shogun Spectre (Ultra: laca carmim, placas lamelares com cordão, máscara oni na coronha, tsuba, silenciador em bainha de katana), Abyss Diver Classic (Premium: latão de escafandro, vigia com água, roda de válvula, boca de capacete). Modelos Meshy próprios, 18 sons ElevenLabs, efeitos de abate novos (kfx_dust, kfx_petal, kfx_bubble). Níquel e latão clareados com skin_recolor (o Meshy deixou-os escuros)
- [x] Bug: depois de morrer, ao nascer na ronda nova ficavam as skins do colega que estava a ver (ou as de origem): o reset da ronda (econ) não fechava o modo espectador. Corrigido
- [x] Recarga: os sons tocavam no início e no FIM (depois da animação) e baixos; agora presos à animação (carregador fora 22%, dentro 66%, ferrolho 84%), +5 dB; teste dev/reloadsfx.gd
- [x] Skins Premium+ com tiro e recarga próprios (shot_<col>, rl_<col>_out/_in/_bolt): Regalia, Redline, Lawbringer, Shogun, Abyss (no v29)
- [x] Shogun: máscara oni mais pequena no lado da caixa (debaixo da mira de trás) e na ponta da coronha um leque de guerra (gunbai) com borla (Dinis) — leque já no modelo (70d602a); máscara 30% mais pequena com tools/glb_region_scale.py (09/12)
- [x] Letra dos menus ao estilo do Valorant (Dinis): títulos/números em Antonio Bold (parecida com a Tungsten), texto em Sofia Sans Semi Condensed / Condensed (parecida com a DIN Next), sem itálicos; licença OFL, assets/fonts/CREDITS.txt
- [x] Menu de compra (Dinis): a 2.ª carga perdia-se porque a compra era ao LARGAR o dedo e o menu refaz as cartas a cada resposta do servidor; agora compra ao tocar (teste dev/buytap.gd: antes 0 de 2, agora 2 de 2). Painel a 84% da altura, fundo e cartas mais transparentes (escurecer 22%); capturas 1600x720/900/1200
- [x] Análise de 2 vídeos do Valorant frame a frame (Dinis, 09/12): feito com VODs da Twitch (o YouTube bloqueia downloads aqui) → docs/valorant_video_notes.md. Já entrou: MATCH POINT / LAST ROUND BEFORE SWAP / CLUTCH, nome do sítio no minimapa
- [x] (do vídeo) Ecrã de compra de bundle: IN PROGRESS → item em 3D + faixa com todos os itens + EQUIP / CONTINUE
- [x] (do vídeo) Ecrã MATCH FOUND em ecrã cheio com contagem
- [x] (do vídeo) Contorno dourado nas minhas kills + placa "<HABILIDADE> DESTROYED" ao partir utilidade (só existe a parede como utilidade destrutível)
- [ ] (do vídeo) Fase de compra: etiquetas por cima dos colegas (créditos, escudo, arma) — feito no código, falta captura com colegas à vista
- [x] (do vídeo) Combat report: cartão do assassino + nome da skin + boneco com tiros cabeça/corpo/pernas (servidor manda agente e skin do assassino; test/report_test.mjs; captura com --open=report)
- [x] (do vídeo) Fim de jogo: ACS, first bloods, trocas (TR, novas no servidor), plantas/desarmes (P/D), PLAY AGAIN (volta à fila) e CONTINUE sozinho ao fim de 20 s (09/12)
- [x] (do vídeo) Animação de sacar própria nas skins Premium+ (arma fica quase vertical, rola para mostrar a skin, toque seco no fim; 1,1 s como no vídeo; --flourish=U no fparms) (09/12)
- [ ] (do vídeo) Coleção: pontos amarelos nos itens novos; mais tarde níveis/variantes de skin com Radianite
- [x] (do vídeo) Carreira com histórico de partidas; lobby com cartões do grupo e menu de modos; modo deathmatch — carreira e lobby feitos; modo TEAM DEATHMATCH (5v5, renasce em 3 s, 9000 créditos e 8 s de loja ao renascer, primeiro a 50 mortes ou 8 min; test/tdm_test.mjs) (09/12)
- [ ] Mapas iguais aos do Valorant: layout primeiro (medidas reais, blocos, colisão, linhas de visão, locais da spike) no motor; o Meshy só para adereços e texturas (Dinis perguntou, 09/12)
- [x] Pacotes completos (ideia guardada) — FEITO 09/12 (Meshy Retexture, 21 × 10 créditos): Ember Circuit e Jade Lacquer (Deluxe, 7 cada) e Arctic Grid (Select, 8); na loja como pacotes; test/store_test.mjs — — 09/12: o Dinis deu OK; ficou à espera porque o pedido ao Meshy (retextura) precisa de autorização dele nesta sessão: Ember Circuit (faca, Vanguard, Verdict, Hornet, Longbow, Bruiser, Pulse), Arctic Grid (Phase, Needle, Gavel, Kestrel, Titan, Wasp, Snub), Jade Lacquer (Buzz, Jackal, Mastiff, Sentry, Halberd, Outrider, Anvil) — depois de o Dinis ver as 4 de teste
- [x] Loja: com uma skin sozinha (destaque ou oferta) já não há faixa de miniaturas; o palco fica maior

### Problemas conhecidos (por resolver)
- [x] Redline Phantom ~70% mais gorda que a Phantom (13 cm vs 7,6 cm): no tablet (3:2) fica colada à câmara e a coronha estica-se no canto (Dinis, 09/12 10:44) → feito: Redline ×0,7 largura e mira achatada, Abyss ×0,75, Shogun ×0,85, Voidglass ×0,9 (tools/glb_width_scale.py); as outras estão a ≤1,25× da base
- [ ] Shaders das armas a brilhar de mais / com falhas, sombras nas armas estragadas (Dinis, 09/12 10:50) — feito: arma em 1.ª pessoa sem sombras do mundo (sol gémeo sem sombra), verniz 0,3× e rugosidade mín. 0,2; falta ele confirmar no tablet
- [x] Skins na loja muito escuras (Dinis, 09/12 10:50) — faltava algo para os metais refletirem (céu só para reflexos no palco, coleção e miniaturas)
- [ ] Algumas armas de lado na mão (Dinis, 09/12 10:50; Spectre de lado 11:34) → feito: pistolas mais deitadas (apontam em frente/esquerda), Spectre/Bruiser/Gavel/Wasp sem o rolo de 23–32° (agora 5°). Bruiser já não aponta para cima e a mão esquerda da Wasp desceu para a frente do carregador (v37). Shorty: mão esquerda passou para a telha, por baixo dos canos (09/12 tarde). Falta: mão esquerda nas espingardas ainda entra no guarda-mão (escondida dentro da arma); mãos grandes de mais (ARM_SCALE 1,6)
- [x] Hemlock: riscas na textura do pescoço (vem do Meshy) — pele do pescoço repintada e normais aplanadas (tools/tex_neck_fix.py, faixa 0,836–0,859 da altura) (09/12)
- [x] Frenzy v4 mais fina que a Classic (15% mais larga: 2,0 cm vs 2,2 cm da Classic)
- [x] Guardian: o carregador não mexe ao recarregar (modelo refeito com o carregador à parte)
- [x] Loja: tocar em qualquer oferta diária (comprada ou não) abre-a no palco 3D grande com nome, escalão e botão (comprar ou OWNED), «◀ FEATURED» para voltar; storeshot --open=N --owned=N
- [ ] Stinger: mira ADS tapada pela mão — 09/12: visto com fparms --ads: a mira traseira fica livre ao centro; a mão esquerda desce um pouco a apontar (ADS_LDROP). A mão direita ainda ocupa o canto inferior esquerdo (punho muito fino e perto da câmara): resolver com a pega à grossura padrão (relatório das mãos)
- [ ] Nada foi testado num telemóvel real (só capturas no computador). 09/12: no xvfb (llvmpipe) o cliente passa de 2 GB para >6 GB de RAM ~20 s depois de começar a ronda e o sistema mata-o (memória do motor estável em 122 MB: parece o compilador de shaders do llvmpipe, mas confirmar num telemóvel)

## Pedidos (palavras dele, em resumo)
1. FPS tático mobile equivalente a Valorant/CS2, 4v4, APK Android.
2. Movimento super smooth e "snappy" para mobile; o que os jogadores tryhard gostam.
3. Netcode super sincronizado, tiros a registar super bem, armas e tiros bem afinados.
4. Interface/HUD super profissional, menus como as 5 capturas do Valorant que enviou (loja com pacote em destaque + 4 ofertas, agentes, menu principal, lobby competitivo com cartões da party).
5. Skins de armas e facas como no Valorant (escalões, coleções, loja).
6. Personagens com o mesmo tamanho e as mesmas hitboxes (como no Valorant).
7. Mesmas armas que o Valorant (mesma quantidade e lógica), nomes e aspeto diferentes.
8. Mesmas personagens com as mesmas habilidades (nomes/aspeto diferentes), estudar bem o jogo.
9. Pelo menos 1 mapa jogável igual ao mais jogado do Valorant (Ascent → LUMEN), mesma lógica.
10. Nada de sons nem efeitos visuais gerados por código: usar ficheiros reais (CC0/licença livre).
11. Kills/headshots/tiros satisfatórios: emblema animado a cada kill (1, 2, 3, 4, ACE), headshot especial, som próprio por nível.
12. Interfaces com animações e transições smooth e de topo.
13. Funcionar em todos os dispositivos e tamanhos de ecrã (16:9, 19.5:9, 20:9, 21:9, tablets 4:3/16:10).
14. Super otimizado em FPS (60/90/120 Hz).
15. Gráficos o mais parecidos possível com o estilo do Valorant (estilizado, limpo, cores fortes, leitura clara) — com arte original, sem copiar assets.
16. Mãos/braços anatómicos (skill maos-anatomicas-em-jogos): teste de ângulos + capturas.
17. O jogo chama-se TURF (03/12), com logótipo em T de desenho próprio. Pendente: o jogo da cidade (turf/) também se chama TURF — perguntado ao Dinis se muda de nome ou é substituído; até lá este usa o pacote pt.dinissousa.turftactical.
18. Commits em nome de Dinis Sousa, sem qualquer atribuição ao Claude; estatísticas ligadas ao painel privado; o que depende de dados atualizados atualiza-se sozinho.

## Estado
- [x] Simulação partilhada servidor/cliente bit a bit (paridade 18000 passos, 0 diferenças)
- [x] Servidor autoritário 128 Hz, UDP + WebSocket, previsão, reconciliação, interpolação, compensação de lag
- [x] 21 armas (stats do Valorant), ADS/zoom, rajada, spin-up, penetração, recuo
- [x] Bots humanos (perceção, reação, erro de mira), A* no mapa LUMEN, partida completa (destinos em cima de caixas já não falham: spawn de defesa → A)
- [x] Modelos das 21 armas (GLB) + teste de anatomia OK
- [x] Menus: início com agente 3D, barra de topo, loja, coleção, carreira, definições, nome, resultado
- [x] Capturas e polimento dos menus em vários tamanhos de ecrã (4:3, 16:10, 20:9)
- [x] Emblemas de kill (1–3, ACE, headshot) + sons por nível (gravações reais CC0)
- [x] Lobby com cartões da party (captura 5)
- [x] Ecrã de agentes à imagem da captura (grelha + 4 habilidades com ícones)
- [x] Habilidades dos 10 agentes (C, Q, E, X): servidor autoritário, previsão dos movimentos, bots usam-nas
- [ ] Mais agentes em vagas (depois dos 10)
- [x] LUMEN: chão estava invisível (faces ao contrário) — corrigido; materiais estilizados com texturas ambientCG e paleta própria
- [x] LUMEN: portas mecânicas A (Olive/Tree) e B (Bazaar/Market) com interruptor, vida (13 tiros) e bloqueio de passagem/tiros/caminhos dos bots
- [x] LUMEN: A Heaven (laje elevada com escadas, parapeito e A Hell por baixo); fachadas com cornijas, janelas, portadas e lanternas
- [x] LUMEN: mais alturas no B (escadas/plataforma) e telhados visitáveis — 09/12: B Heaven (plataforma de 2,5 m ao longo da parede esquerda do B, escada de 5 degraus, callout) e 3 telhados a 2,9 m com deck, parapeito parcial e escada num vão da fachada: A Lobby Roof (atacantes, vê o A Lobby e a boca do A Main), Mid Roof (defensores, vê a Plaza e o Mid Bottom), B Main Roof (vê o B Main e a ligação ao B Lobby, não o site); nenhum abre linhas novas para os spawns, a grelha dos bots e os caminhos ficam iguais (server/test/rooftops_test.mjs); o nome do sítio no HUD/pings diz a altura só a quem está em cima dela
- [x] Efeitos de tiro com texturas reais (Kenney Particle Pack, CC0)
- [x] Skins com texturas reais (ambientCG): lava com brasas, kintsugi com veios de ouro, carbono com néon, musgo, mármore, ouro
- [x] Sons de tiro reais para as 21 armas
- [x] Export Android local testado; CI vantage-android.yml com chave persistente cifrada (HCLOUD_TOKEN) → release turf-tatico-android
- [x] Deploy do servidor preparado: vantage-srv.service, bloco no atualizar.sh (+ ufw 7790/udp), Caddy vantage.<servidor>/srv/*
- [x] Servidor ao vivo (/srv/saude) e APK do CI a ligar-se
- [ ] Desempenho: medir FPS em telemóvel/llvmpipe, LOD, draw calls, escala de render

- [ ] Lição (09/12): o --dev=parsecheck fica PENDURADO (não falha) quando há um erro de sintaxe num script do arranque (main.gd/menu.gd...): correr sempre com timeout e tratar o timeout como erro
