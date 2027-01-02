# Glompers (glompers.com)

Jogo do Dinis: uma cápsula de brinquedo com uma personagem lá dentro rola por uma cidade, tudo o que for mais pequeno cola e ela cresce. Uma só cidade online para toda a gente, rondas de 10 minutos, entra-se a meio, até 20 pessoas, bots nos lugares vazios. Sempre na horizontal. Telemóvel, tablet e computador jogam juntos.

- `sites/glompers/`: o jogo (módulos JavaScript simples, sem compilação; three.js em `lib/`). `js/sim.js` são as regras e a física, `js/net.js` o lado online, `js/render.js` e `js/fx.js` o desenho, `js/main.js` menus e controlos.
- `glompers/servidor/`: código do servidor. Usa **os mesmos** `sim.js`, `wire.js`, `world.js`, `town.js` e `types.js` do jogo. `glompers/server.mjs` é esse código junto num só ficheiro (`ferramentas/server.sh`), e é o que corre em `glompers-srv.service` (127.0.0.1:3290; `/srv/ws` e `/srv/saude`).
- Mudar regras, modelos ou cidade obriga a gerar `server.mjs` outra vez e a publicar os dois juntos. Se o protocolo mudar, subir `PV` em `wire.js`.
- `glompers/modelos/`: os modelos 3D feitos em Python com o Blender (`nature.py`, `people.py`, `town.py`, `props.py`, `kit.py`) e os originais CC0 dos restantes (`originais.tar.xz`, arredondados por `round.py`).
- Ordem para refazer modelos: scripts de `modelos/`, `ferramentas/bake.mjs`, `b64.py`, `gen_world.mjs`, `atlas.py`, `server.sh`, `site.sh`.
- Testes: `bots.mjs <ws> <jogadores> <segundos> <atraso ms> <variação ms>` joga a sério com internet fraca e mede as correções; `multi.py` abre telemóvel, tablet e computador na mesma cidade.
