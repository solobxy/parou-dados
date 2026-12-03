# TURF (FPS tático; código em vantage/, nome interno) — requisitos do Dinis e estado

Lista viva: tudo o que o Dinis pediu, para nunca se perder. Marcar [x] só com prova (teste, captura, APK a correr).

## Pedidos (palavras dele, resumidas)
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
- [x] Bots humanos (perceção, reação, erro de mira), A* no mapa LUMEN, partida completa
- [x] Modelos das 21 armas (GLB) + teste de anatomia OK
- [x] Menus: início com agente 3D, barra de topo, loja, coleção, carreira, definições, nome, resultado
- [ ] Capturas e polimento dos menus em vários tamanhos de ecrã
- [x] Emblemas de kill (1–3, ACE, headshot) + sons por nível (gravações reais CC0)
- [ ] Lobby com cartões da party (captura 5)
- [ ] Ecrã de agentes à imagem da captura (grelha + habilidades)
- [ ] Habilidades: roster de agentes completo em vagas (primeiro os 10 originais)
- [x] LUMEN: chão estava invisível (faces ao contrário) — corrigido; materiais estilizados com texturas ambientCG e paleta própria
- [ ] LUMEN: alturas, portas, cobertura, mais detalhe (telhados, janelas, adereços)
- [x] Efeitos de tiro com texturas reais (Kenney Particle Pack, CC0)
- [ ] Skins com texturas PBR reais em vez de padrões do shader
- [ ] Sons de tiro das 11 armas que faltam
- [x] Export Android local testado; CI vantage-android.yml com chave persistente cifrada (HCLOUD_TOKEN) → release turf-tatico-android
- [x] Deploy do servidor preparado: vantage-srv.service, bloco no atualizar.sh (+ ufw 7790/udp), Caddy vantage.<servidor>/srv/*
- [ ] Confirmar o servidor ao vivo (/srv/saude) e o APK a ligar-se
- [ ] Desempenho: medir FPS em telemóvel/llvmpipe, LOD, draw calls, escala de render
