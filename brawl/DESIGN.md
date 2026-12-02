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
- Informação sempre atualizada, sozinha, sem depender dele.
- Tem de funcionar bem em **todos os tamanhos de ecrã e dispositivos** (16:9 a 21:9+, notch, tablets 4:3):
  leitura do ecrã por posições relativas e com várias escalas; overlay em dp, fora do notch, arrastável.
  Testar com as capturas reais redimensionadas para vários formatos.
- Cada recomendação mostra a evidência (n.º de batalhas, % de vitórias); nada com poucos dados é recomendado.

## Factos do Ranked (nov. 2026)
- Bronze–Ouro: blind pick. Diamante para cima: cada jogador bane 1 brawler, bans simultâneos e escondidos;
  picks em snake. Mythic+: melhor de 3, ~20 s por pick. O mapa é o mesmo nos jogos de uma série.
- Depois dos picks há o ecrã de preparação (loadout, troca de brawler, skin, pré-visualização 3D do mapa).
- Desde novembro: sugerir ban aos colegas, propor troca de ordem, quick chat a pedir classe/counter/papel.
- Ranked exige brawlers no nível 11 (12 brawlers a partir de Diamante).

## Arquitetura
1. **Servidor** (`brawl/servidor`, serviço `brawl-srv`, 127.0.0.1:3210, `brawl.<servidor>/api/*`)
   - Recolha contínua pela API oficial (chave só aceita o IP do servidor): semente nos rankings,
     battlelogs, bola de neve pelos jogadores de Ranked, prioridade aos ranks mais altos. Guarda 35 dias.
   - Estatísticas a cada hora, com peso a decair (meia-vida 7 dias): por mapa, modo e global — vitórias
     de cada brawler, confrontos (A contra B) e pares de colegas (A com B).
   - API: `/api/saude`, `/api/sonda`, `/api/jogador/<tag>`, `/api/dados`.
2. **Motor de draft**: encolhimento para 50 % (mapa → modo → global), soma de força no mapa + counters
   contra os picks inimigos + sinergia com os colegas + risco de ser counterado pelos picks que faltam.
3. **App Android**: serviço de captura (MediaProjection, resolução baixa, só no draft), reconhecimento dos
   ícones no telemóvel, overlay pequeno.

## Segredos
- Chave da API: `servidor/brawl-api.age` (cifrada para a chave SSH do servidor) → `/etc/brawl/api.env`
  com `servidor.yml`, `acao=chaves-brawl`. O repositório é público: nunca pôr a chave em texto simples.
