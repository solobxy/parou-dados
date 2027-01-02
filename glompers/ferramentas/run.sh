#!/bin/bash
# restart the local game server
P=$(cat /tmp/srv.pid 2>/dev/null); [ -n "$P" ] && kill $P 2>/dev/null; for i in 1 2 3 4 5 6 7 8 9 10; do ss -ltn | grep -q ':3290 ' || break; sleep .5; done
cd /home/claude/build; GLOMPERS_STATIC=/home/claude/game PORT=3290 GLOMPERS_MIN=${1:-10} setsid nohup node server.mjs > /tmp/srv.log 2>&1 & echo $! > /tmp/srv.pid; sleep 1.2; curl -s localhost:3290/saude; echo
