# TURF (FPS tático; código em vantage/, nome interno) — requisitos do Dinis e estado

Lista viva: tudo o que o Dinis pediu, para nunca se perder. Marcar [x] só com prova (teste, captura, APK a correr).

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
- [ ] LUMEN: mais alturas no B (escadas/plataforma) e telhados visitáveis
- [x] Efeitos de tiro com texturas reais (Kenney Particle Pack, CC0)
- [x] Skins com texturas reais (ambientCG): lava com brasas, kintsugi com veios de ouro, carbono com néon, musgo, mármore, ouro
- [x] Sons de tiro reais para as 21 armas
- [x] Export Android local testado; CI vantage-android.yml com chave persistente cifrada (HCLOUD_TOKEN) → release turf-tatico-android
- [x] Deploy do servidor preparado: vantage-srv.service, bloco no atualizar.sh (+ ufw 7790/udp), Caddy vantage.<servidor>/srv/*
- [x] Servidor ao vivo (/srv/saude) e APK do CI a ligar-se
- [ ] Desempenho: medir FPS em telemóvel/llvmpipe, LOD, draw calls, escala de render
