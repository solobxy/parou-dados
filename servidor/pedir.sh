#!/bin/bash
# Corre um script no servidor com o comando e o resultado cifrados (o repositório é público).
# Uso: servidor/pedir.sh ficheiro.sh|.mjs|.js|.py [sufixo]     Precisa de gh com sessão e de age.
set -euo pipefail
AQUI=$(cd "$(dirname "$0")" && pwd); R=solobxy/parou-dados; F=$1; SUF=${2:-$RANDOM}; B="servidor-resultado-$SUF"
K=${PAROU_CHAVE_LER:-$HOME/.parou-ler.key}; [ -f "$K" ] || (umask 077; age-keygen -o "$K" 2>/dev/null)
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
X=$(gzip -9c "$F" | base64 -w0); E=${F##*.}
case $E in
  js|mjs) printf 'f=$(mktemp --suffix=.mjs); echo %s | base64 -d | gunzip > $f; node --no-warnings $f; rm -f $f\n' "$X" ;;
  py) printf 'f=$(mktemp --suffix=.py); echo %s | base64 -d | gunzip > $f; python3 -B $f; rm -f $f\n' "$X" ;;
  *) printf 'f=$(mktemp); echo %s | base64 -d | gunzip > $f; bash $f; rm -f $f\n' "$X" ;;
esac > "$T/c"
C=$(age -R "$AQUI/chave-ssh.pub" "$T/c" | base64 -w0)
[ ${#C} -lt 64000 ] || { echo "Script grande demais (${#C})"; exit 1; }
VELHO=$(gh api "repos/$R/git/ref/heads/$B" --jq .object.sha 2>/dev/null || true)
gh api -X POST "repos/$R/actions/workflows/servidor.yml/dispatches" -f ref="${PAROU_REF:-main}" -f 'inputs[acao]=comando' -f "inputs[comando]=$C" -f "inputs[ramo]=$B" -f "inputs[para]=$(age-keygen -y "$K")"
for i in $(seq 1 ${ESPERA:-95}); do sleep 6; N=$(gh api "repos/$R/git/ref/heads/$B" --jq .object.sha 2>/dev/null || true); [[ "$N" =~ ^[0-9a-f]{40}$ && "$N" != "$VELHO" ]] && break; N=; done
[ -n "${N:-}" ] || { echo "Sem resposta"; exit 1; }
# às vezes o GitHub devolve o ficheiro vazio ou cortado logo a seguir a ser criado: tenta outra vez antes de desistir
OK=
for i in 1 2 3 4 5 6; do
  gh api "repos/$R/contents/resultado.txt.age?ref=$N" -H 'Accept: application/vnd.github.raw' > "$T/r" 2>/dev/null \
    && age -d -i "$K" -o "$T/claro" "$T/r" 2>/dev/null && { cat "$T/claro"; OK=1; break; }
  sleep 3
done
[ -n "$OK" ] || gh api "repos/$R/contents/resultado.txt?ref=$N" -H 'Accept: application/vnd.github.raw'
gh api -X DELETE "repos/$R/git/refs/heads/$B" >/dev/null 2>&1 || true
