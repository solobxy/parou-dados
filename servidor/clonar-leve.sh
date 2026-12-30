#!/bin/bash
# Cópia leve deste repositório para o servidor: só a última versão e sem a arte dos jogos (1,1 GB de modelos 3D e texturas que
# só a compilação do APK usa, no GitHub). Uso: clonar-leve.sh <pasta nova>
# As atualizações seguintes (parou-atualizar: fetch + reset) respeitam o que aqui fica escolhido.
set -euo pipefail
PASTA=${1:?falta a pasta}
[ ! -e "$PASTA" ] || { echo "$PASTA já existe" >&2; exit 1; }
N="$PASTA.nova-$$"        # só fica com o nome final depois de completa
git clone -q --depth 1 --filter=blob:none --no-checkout -b main https://github.com/solobxy/parou-dados.git "$N"
git -C "$N" sparse-checkout set --no-cone '/*' '!/vantage/art/' '!/vantage/game/assets/'
git -C "$N" checkout -q main
mv -T "$N" "$PASTA"
