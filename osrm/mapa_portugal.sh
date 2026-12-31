#!/bin/bash
# Descarrega o mapa de Portugal do OpenStreetMap (Geofabrik) para o ficheiro pedido.
# A Geofabrik às vezes recusa as máquinas do GitHub (28 e 31/12/2026) e os desenhos das linhas novas não saíam nesse dia. Por isso cada
# mapa bom fica guardado na release «mapa» e, se a Geofabrik falhar, usa-se esse: uma semana a mais num mapa das estradas não se nota.
# © Contribuidores do OpenStreetMap, licença ODbL.
# Uso: mapa_portugal.sh <ficheiro.osm.pbf>   (GH_TOKEN no ambiente para guardar a cópia; sem ele só descarrega)
set -uo pipefail
destino=$1
origem=${MAPA_ORIGEM:-https://download.geofabrik.de/europe/portugal-latest.osm.pbf}
copia=${MAPA_COPIA:-https://github.com/solobxy/parou-dados/releases/download/mapa/portugal.osm.pbf}
minimo=${MAPA_MINIMO:-100000000} # bytes: um mapa inteiro tem mais de 300 MB

serve() { [ -f "$1" ] && [ "$(stat -c %s "$1")" -ge "$minimo" ] && head -c 32 "$1" | grep -q OSMHeader; }

if curl -fL --no-progress-meter --retry 5 --retry-delay 30 --retry-all-errors --connect-timeout 30 -o "$destino" "$origem" && serve "$destino"; then
  echo "Mapa da Geofabrik: $(stat -c %s "$destino") bytes"
  if [ -n "${GH_TOKEN:-}" ]; then
    guardado=$(gh api repos/solobxy/parou-dados/releases/tags/mapa --jq '.assets[]|select(.name=="portugal.osm.pbf").updated_at' 2>/dev/null || true)
    if [ -z "$guardado" ] || [ "$(date -d "$guardado" +%s 2>/dev/null || echo 0)" -lt "$(date -d '-6 days' +%s)" ]; then
      gh release view mapa -R solobxy/parou-dados >/dev/null 2>&1 || gh release create mapa -R solobxy/parou-dados --prerelease --title "Mapa de Portugal (OpenStreetMap)" --notes "Cópia do extrato da Geofabrik, para quando ela não responde. © Contribuidores do OpenStreetMap, ODbL."
      mkdir -p /tmp/mapa && cp "$destino" /tmp/mapa/portugal.osm.pbf
      gh release upload mapa /tmp/mapa/portugal.osm.pbf -R solobxy/parou-dados --clobber && echo "Cópia guardada." || echo "::warning::A cópia do mapa não ficou guardada."
      rm -f /tmp/mapa/portugal.osm.pbf
    fi
  fi
  exit 0
fi
echo "::warning::A Geofabrik não respondeu; a usar a última cópia do mapa."
curl -fL --no-progress-meter --retry 3 --retry-delay 10 -o "$destino" "$copia" && serve "$destino" && { echo "Mapa da cópia: $(stat -c %s "$destino") bytes"; exit 0; }
echo "::error::Sem mapa: a Geofabrik não respondeu e não há cópia."
exit 1
