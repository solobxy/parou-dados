#!/bin/bash
# Arte 2D do TURF gerada com o Meshy (nano-banana-pro) -> ficheiros do jogo.
# As folhas originais e os pedidos (prompts) estão em art/meshy/ui/<nome>.png/.json (tools/meshy_img.py).
# Aqui só se recorta, tira o fundo de cor lisa e redimensiona (tools/ai_cutout.py); não se desenha nada.
set -e
cd "$(dirname "$0")/.."
U=art/meshy/ui
G=game/assets
C="python3 tools/ai_cutout.py"

# ranks: 0..23 = Ferro 1 .. Imortal 3 (3 divisões por escalão), 24 = Radiante; -1 = sem rank
R=$G/ui/ranks
seq6() { local s=$1 e=""; for i in $(seq $s $(($s+5))); do e="$e,$R/rank_$i.png"; done; echo ${e#,}; }
$C icons $U/rank_iron_bronze.png $(seq6 0) --size=256
$C icons $U/rank_silver_gold.png $(seq6 6) --size=256
$C icons $U/rank_plat_diamond.png $(seq6 12) --size=256
$C icons $U/rank_asc_immortal_v2.png $(seq6 18) --size=256

# símbolos (ícones com fundo transparente)
I=$G/icons/ui
$C icons $U/modes.png $I/mode_unrated.png,$I/mode_comp.png,$I/mode_swift.png,$I/mode_rush.png,$I/mode_deathmatch.png,$I/mode_tdm.png,$I/mode_escalation.png,$I/mode_replication.png,$I/mode_practice.png,$I/mode_range.png,$I/mode_custom.png,$I/bots.png --size=192 --holes=60
$C icons $U/roles_currency.png $I/role_duelist.png,$I/role_controller.png,$I/role_initiator.png,$I/role_sentinel.png,$I/prism.png,$I/radianite.png,$I/credits.png,$I/xp.png,$I/title.png --size=192 --holes=60
# emblemas de kill: tamanho fixo à volta de cada um (o escudo fica do mesmo tamanho em todos os níveis)
$C icons $U/killbanner.png $I/kill_1.png,$I/kill_2.png,$I/kill_3.png,$I/kill_4.png,$I/kill_ace.png,$I/kill_hs.png --fixed=460x400 --holes=60
$C icons $U/pings.png $I/ping_enemy.png,$I/ping_look.png,$I/ping_go.png,$I/ping_help.png,$I/ping_rotate.png,$I/ping_wait.png,$I/ping_nice.png,$I/ping_pin.png --size=128
$C icons $U/misc.png $I/spike.png,$I/defuser.png,$I/lock.png,$I/headshot.png,$I/logo.png,$I/mastery.png,$I/mastery_max.png,$R/rank_unranked.png,$R/rank_24.png --size=256 --holes=60
# folha das raridades: as legendas que o Meshy escreveu por baixo ficam de fora (só os 12 maiores desenhos, por ordem)
$C icons $U/tiers_borders.png $I/tier_select.png,$I/tier_deluxe.png,$I/tier_premium.png,$I/tier_ultra.png,$I/tier_exclusive.png,-,-,-,-,-,$I/body.png,$I/mvp.png --size=192 --minfrac=0.006 --maxaspect=2.2 --erase=235:282,503:566,803:872
$C icons $U/tiers_borders.png -,-,-,-,-,$I/level_1.png,$I/level_2.png,$I/level_3.png,$I/level_4.png,$I/level_5.png,-,- --size=192 --global --minfrac=0.006 --maxaspect=2.2 --erase=235:282,503:566,803:872

# sprays (512x512, transparentes) — mesmos ids, a posse no servidor não muda
S=$G/cosmetics/sprays
$C icons $U/sprays_A.png $S/turf_tag.png,$S/gg.png,$S/kovac_plans.png,$S/hemlock_flask.png --size=512 --pad=0.04
$C icons $U/sprays_B.png $S/static_air.png,$S/sola_drone.png,$S/bram_harbour.png,$S/kairo_wings.png --size=512 --pad=0.04
$C icons $U/sprays_C.png $S/igna_poi.png,$S/riot_boom.png,$S/faro_beam.png,$S/saba_bee.png --size=512 --pad=0.04
$C icons $U/sprays_D.png $S/s1_tide.png,$S/s1_gull.png,$S/s1_crab.png,$S/s1_sardine.png --size=512 --pad=0.04

# cartões de jogador: alto 320x640 e largo 720x120, mesmos ids
K=$G/ui/cards
for ag in kovac hemlock static sola bram kairo igna riot tecton faro saba suzu caju; do
  fy=0.3
  [ $ag = saba ] && fy=0.3,0.3,0.0,0.3     # o 3.º painel da Saba traz letras em baixo: corta-se por cima
  $C panels $U/cards_$ag.jpg x $K/${ag}_1.jpg,$K/${ag}_2.jpg,$K/${ag}_3.jpg,$K/${ag}_4.jpg --crop=320x640 --fy=$fy
done
$C panels $U/cards_s1.jpg x $K/s1_c1.jpg,$K/s1_c2.jpg,$K/s1_c3.jpg,$K/s1_c4.jpg --crop=320x640 --fy=0.4
$C panels $U/cards_turf.jpg x $K/turf.jpg,$K/turf_night.jpg,-,- --crop=320x640 --fy=0.45
w8() { echo $K/${1}_1_w.jpg,$K/${1}_2_w.jpg,$K/${1}_3_w.jpg,$K/${1}_4_w.jpg; }
for pr in kairo:caju kovac:hemlock static:sola bram:igna riot:tecton faro:saba; do
  a=${pr%:*}; b=${pr#*:}
  $C panels $U/wide_${a}_$b.jpg y $(w8 $a),$(w8 $b) --crop=720x120 --fy=0.45
done
$C panels $U/wide_suzu_s1.jpg y $(w8 suzu),$K/s1_c1_w.jpg,$K/s1_c2_w.jpg,$K/s1_c3_w.jpg,$K/s1_c4_w.jpg --crop=720x120 --fy=0.45
$C panels $U/wide_turf.jpg y $K/turf_w.jpg,$K/turf_night_w.jpg,-,- --crop=720x120 --fy=0.45 --fx=0.9

# cartões dos mapas (1280x662)
for m in lumen kiln lota bruma; do $C cells $U/map_$m.jpg 1x1 $G/ui/maps/$m.jpg --crop=1280x662; done

# ícone da aplicação: a marca gerada sobre o fundo escuro da marca (192 e a camada da frente adaptativa 432)
python3 - <<'EOF'
from PIL import Image
logo = Image.open('game/assets/icons/ui/logo.png').convert('RGBA')
for size, frac, path in [(192, 0.78, 'game/assets/ui/icon.png'), (432, 0.5, 'game/assets/ui/icon_432.png')]:
    bg = Image.new('RGBA', (size, size), (11, 14, 20, 255))
    s = int(size * frac)
    l = logo.resize((s, s), Image.LANCZOS)
    bg.alpha_composite(l, ((size - s) // 2, (size - s) // 2))
    bg.save(path, optimize=True)
EOF
echo feito
