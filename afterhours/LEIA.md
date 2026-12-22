# After Hours: servidor online
Só o servidor vive aqui (o jogo é um APK Android em Godot e não está neste repositório). Trata de: identidades (AH-XXXXXX), amigos, pedidos, bloqueios, salas com código (privadas ou públicas), quem está pronto, expulsar, e passa as mensagens entre os telemóveis da mesma viagem. O jogo em si corre nos telemóveis; o do dono da sala é o anfitrião.
- `server/src/server.mjs` é o código; `server/server.mjs` é o mesmo num só ficheiro, com as bibliotecas `ws` e `obscenity` lá dentro (é este que o Hetzner corre).
- Alterar: editar `src`, `npm i`, `node test.mjs`, depois `npx esbuild server.mjs --bundle --platform=node --format=esm --target=node20 --banner:js="import{createRequire as __cr}from'node:module';const require=__cr(import.meta.url);" --outfile=../server.mjs` e `F=../server.mjs node test.mjs`.
- No servidor: `afterhours-srv.service`, 127.0.0.1:3280, estado em `/var/lib/afterhours-srv`. Público: `wss://afterhours.<servidor>/srv/ws`, saúde em `/srv/saude`.
- Guarda só: nome escolhido, nível, roupa, título, lista de amigos e o hash da chave do telemóvel. Sem emails, sem palavras-passe, sem texto livre entre jogadores.
