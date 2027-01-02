#!/bin/bash
# builds the one-file server from the same rules that the game uses
cd /home/claude/build && rm -rf srv && mkdir srv && cp /home/claude/glompers/*.mjs srv/ && ln -s /home/claude/game/js srv/game && NODE_PATH=/home/claude/build/node_modules npx esbuild srv/main.mjs --bundle --platform=node --format=esm --target=node20 --outfile=/home/claude/build/server.mjs --banner:js="import {createRequire as __cr} from 'node:module';const require=__cr(import.meta.url);" --log-level=warning && ls -l server.mjs | awk '{print $5}'
