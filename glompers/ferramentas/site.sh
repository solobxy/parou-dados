#!/bin/bash
# copies the game to the folder that the website serves
S=/home/claude/parou-dados/sites/glompers; rm -rf $S && mkdir -p $S && cd /home/claude/game && cp -r index.html app.webmanifest css js lib sfx fonts icon $S/ && mkdir $S/data && cp data/town.bin data/sounds.bin data/icons.webp $S/data/ && sed -i 's#</head>#<script defer src="/_e.js" data-site="glompers"></script></head>#' $S/index.html
cp /home/claude/build/server.mjs /home/claude/parou-dados/glompers/server.mjs; cp /home/claude/glompers/*.mjs /home/claude/parou-dados/glompers/servidor/; cp /home/claude/blend/*.py /home/claude/parou-dados/glompers/modelos/; for f in bake.mjs gen_world.mjs b64.py server.sh multi.py bots.mjs site.sh;do cp /home/claude/build/$f /home/claude/parou-dados/glompers/ferramentas/;done; du -sh $S
