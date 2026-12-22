# Draft helper do Brawl Stars (app Android do Dinis)

App Android que fica em overlay por cima do Brawl Stars, lê o draft no ecrã e aconselha em tempo real.
Só mostra informação: **nunca toca no jogo** (sem cliques automáticos, sem mexer em ficheiros nem na ligação).

## O que a app tem de fazer (pedidos do Dinis, 02/12/2026)
- Overlay por cima do jogo (sem minimizar). Tem de ser **automático**: no Ranked há ~20 s por pick.
- Ler do ecrã: mapa, bans de cada lado, picks feitos, de quem é a vez e a posição na ordem (1·2·2·1).
- Saber os brawlers do Dinis e os upgrades (nível, gadgets, star powers, gears, hypercharges) pela API, com a tag.
- Aconselhar: o que banir, o que escolher (counters, sinergia com os colegas, mapa), o que sugerir aos
  colegas random (sugestão de ban, troca de ordem, quick chat), a build (gadget, star power, gears,
  hypercharge) no ecrã de preparação e dicas de como jogar contra aqueles picks.
- Ter em conta os picks dos colegas; ajudar mesmo com randoms que não ligam ao draft.
- Sem perder FPS nem fazer lag: captura pequena e só durante o draft; em pausa total durante a partida.
- Para de capturar e esconde-se quando o Brawl Stars fecha; margem de 30 s se só minimizar.
- Gastar poucos dados móveis: fora do draft só sondas pequenas (~10 MB por hora com o jogo aberto, contra ~100 MB antes).
- Informação sempre atualizada, sozinha, sem depender dele.
- Tem de funcionar bem em **todos os tamanhos de ecrã e dispositivos** (16:9 a 21:9+, notch, tablets 4:3):
  leitura do ecrã por posições relativas e com várias escalas; overlay em dp, fora do notch, arrastável.
  Testar com as capturas reais redimensionadas para vários formatos.
- Cada recomendação mostra a evidência (n.º de batalhas, % de vitórias); nada com poucos dados é recomendado.

## Factos do Ranked (nov. 2026)
- Bronze–Ouro: blind pick. Diamante para cima: cada jogador bane 1 brawler, bans simultâneos e escondidos;
  picks em snake, um de cada vez (1 | 2 | 3 | 4 | 5 | 6; equipa A 1-4-5, B 2-3-6). Melhor de 3 quando alguém no jogo é Mítico ou acima (medido em 1100+ jogos, dez. 2026), senão jogo único; ~20 s por pick. Desde nov. 2026: nível 11 em todos os ranks, colegas podem trocar a ordem dos picks no início do draft. O mapa é o mesmo nos jogos de uma série, e os brawlers e bans também (medido, dez. 2026: em 1,45 M pares de jogos seguidos com o mesmo mapa e os mesmos ranks, 212 mil tinham os 6 brawlers iguais e só ~1 000 diferiam em 1 ou 2; o resto eram lobbies diferentes). Há um draft por série: o plano vale para os 3 jogos.
- Depois dos picks há o ecrã de preparação (loadout, troca de brawler, skin, pré-visualização 3D do mapa).
- Desde novembro: sugerir ban aos colegas, propor troca de ordem, quick chat a pedir classe/counter/papel.
- Ranked exige brawlers no nível 11 (12 brawlers a partir de Diamante).

## Arquitetura
1. **Servidor** (`brawl/servidor`), dois processos que partilham `/var/lib/brawl-srv`:
   - `brawl-recolha` (`recolha.py`): recolha contínua pela API oficial (a chave só aceita o IP do servidor):
     semente nos rankings, battlelogs, bola de neve pelos jogadores de Ranked, com uma quota de visitas por nível dos
     lobbies (`QUOTAS`; antes ia sempre primeiro o rank mais alto e quase não havia jogos sem Míticos). A base SQLite
     só guarda 5 dias (para não contar a mesma batalha duas vezes); o histórico fica em ficheiros compactos por dia
     (`compacto.py`, 54 bytes por batalha, 35 dias). De 2 em 2 horas lança `estatisticas.py` num processo à parte:
     treina o modelo (`modelo.py`) e escreve `modelo.npz` e `dados.json` (~400 MB de memória, ~1 min). Se falhar, tenta
     dali a 10 min com metade das batalhas. `/api/saude` traz `dados_ha_h` e `dados_velhos` (mais de 12 h).
   - `brawl-srv` (`api.py`, 127.0.0.1:3210, `brawl.<servidor>/api/*`): só serve a app, nunca espera pela recolha.
     `/api/ler` (captura do draft → leitura + recomendações; com `X-Sonda` só diz se o "VS" está no ecrã),
     `/api/resumo/<tag>?desde=&eu=` (resumo do jogo a seguir ao draft, pelo battlelog oficial),
     `/api/saude`, `/api/jogador/<tag>`, `/api/brawlers`, `/api/img/<id>`, `/api/recomendar`.
     Limites de pedidos por IP e por sessão (amigos na mesma rede não se bloqueiam).
2. **Motor de draft** (`motor.py`): modelo conjunto (regressão logística com encolhimento por grupo) de força no mapa e
   na faixa de rank, sinergia dos pares e confrontos. Para os 6 melhores candidatos avaliam-se todas as equipas
   inimigas possíveis (até ~210 mil), cada uma com a probabilidade de aparecer: média, pior e melhor caso (1 em 10).
   Lobbies sem Míticos: picks ao mesmo tempo, sem desconto por counters (ninguém os pode fazer) e plano de jogo feito
   com o que é provável (`plano.plano_cego`), porque os picks deles nunca se veem.
3. **App Android** (`brawl/android`, CI `trunfo-android.yml`, release `trunfo-android`):
   - fora do draft envia a cada 2 s só a zona do "VS" a 270 px (~5 KB); quando a sonda vê o "VS", passa a
     capturas de 540 px a cada ~0,6 s. Pausa de 75 s depois do draft (não lê a partida).
   - plano de jogo ~25 s depois do draft; resumo do jogo (vitória/derrota, quem decidiu, os 6 jogadores) quando
     o battlelog o mostra (1–9 min depois), durante 30 s ou até tocar.
   - bolha arrastável (coordenadas do ecrã), sempre dentro do ecrã; invisível e sem apanhar toques na partida.

## Qualquer língua do jogo
- De quem é a vez: vistos verdes de "pick confirmado" (nossas linhas e quadrados deles) + n.º do pick de cada
  linha nossa (dígitos, lidos até a equipa confirmar o 1.º; só contam se forem 1-4-5 ou 2-3-6 com pelo menos 2
  lidos: a troca de ordem de novembro de 2026 muda a linha de cada pick) + bans da outra equipa revelados
  (caixas deixam de ser lisas). Conta-se quantos vistos tem cada equipa (os picks saem pela ordem dos números).
  O texto do cabeçalho (inglês) só confirma. Fim do draft: título FINAL PREPARATION (inglês) ou draft acabado
  com 5-6 picks confirmados. Depois de os picks começarem, uma leitura "ban" é erro de leitura (não volta).
- Ainda no draft com o "VS" tapado (bolha do quick chat, aviso, o cartão do Trunfo): o painel vermelho dos
  picks inimigos (≥ 35 % de vermelho; draft 0,76-0,96, lobby e preparação 0,0) confirma, até 25 s depois de
  ver o "VS". "VS" entre 0,6 e 0,9 só conta com o painel. A posição do "VS" fica guardada por tag (30 min):
  um draft a seguir a outro cancelado já começa com ela.

## Recomendações: o que foi medido
- 22/12/2026, treino até 10/12 e teste em 1,75 M jogos de 11/12: AUC 0,627 (conta antiga 0,621; só força 0,603; com o
  rank dos jogadores 0,637). Calibração: equipas a que o modelo dava 75-80 % ganharam 77 % (36 mil casos). Num juiz
  independente (treinado noutros dias), 3 mil drafts por formato: +0,7 pp às cegas e +1,5 pp um a um sobre o motor
  antigo com os mesmos dados. Pares por mapa não acrescentam nada.
- Os jogadores quase não fazem counter-pick (peso 0,1 a 0,3 na escolha).
- Teste em jogos que o motor nunca viu (treino até ao dia anterior; 1,35 mil jogos de Mítico+ e 317 de
  Diamante, 1-3/12/2026): AUC da previsão da partida 0,561 com o encolhimento antigo dos pares (k0 = 20), pior
  do que só as forças no mapa (0,582); 0,595-0,599 com k0 = 250-800. Ficou K_RES = 400. Prioridade de classes
  e pares do SeeMeta contra as forças globais: sem diferença medida (±0,005).
- Modo: ícone do cabeçalho (imagens `game-modes` do Brawlify). Mapa: nome em inglês; noutra língua, o nome
  lido no draft liga-se ao mapa do battlelog quando chega a análise pós-jogo (`mapas_traduzidos.json`),
  aprendido uma vez para todos. Até lá as sugestões usam o modo.

## Segredos
- Chave da API: `servidor/brawl-api.age` (cifrada para a chave SSH do servidor) → `/etc/brawl/api.env`
  com `servidor.yml`, `acao=chaves-brawl`. O repositório é público: nunca pôr a chave em texto simples.
