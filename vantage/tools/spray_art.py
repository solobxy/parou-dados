#!/usr/bin/env python3
"""Arte dos sprays do TURF (originais): desenhos em SVG (rsvg-convert) + textura de tinta em spray (PIL/numpy).

Cada spray é um autocolante/graffiti de 512x512 com contorno de tinta, cores planas com uma sombra e um reflexo,
e por cima a textura do spray: grão dentro, pontinhos de tinta à volta (overspray) e bordas um pouco comidas.
Uso: python3 tools/spray_art.py [id ...]   ->  game/assets/cosmetics/sprays/<id>.png
Letras: Anton/Antonio (OFL), já usadas no jogo (assets/fonts).
"""
import os, subprocess, sys, tempfile, zlib
import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'game', 'assets', 'cosmetics', 'sprays')
INK = '#14161b'
S = f'stroke="{INK}" stroke-linejoin="round" stroke-linecap="round"'


def svg(body, defs=''):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="512" height="512" viewBox="0 0 512 512">
<defs>{defs}</defs>{body}</svg>'''


def star4(cx, cy, r, col='#ffffff'):
    k = r * 0.28
    return (f'<path d="M{cx} {cy - r} Q{cx + k} {cy - k} {cx + r} {cy} Q{cx + k} {cy + k} {cx} {cy + r} '
            f'Q{cx - k} {cy + k} {cx - r} {cy} Q{cx - k} {cy - k} {cx} {cy - r}Z" fill="{col}" {S} stroke-width="5"/>')


ART = {}

# 1) TURF: a marca em letras de graffiti inclinadas, extrusão escura, escorridos e a seta vermelha da casa
ART['turf_tag'] = svg(f'''
<g transform="translate(256 292) skewX(-11)">
  <path d="M-170 52 Q0 118 182 44 L170 26 L232 34 L196 84 L190 66 Q0 150 -176 74 Z" fill="#ff4655" {S} stroke-width="9"/>
  <text x="10" y="12" font-family="Anton" font-size="190" text-anchor="middle" fill="{INK}" stroke="{INK}" stroke-width="30" stroke-linejoin="round">TURF</text>
  <text x="0" y="0" font-family="Anton" font-size="190" text-anchor="middle" fill="url(#tg)" stroke="{INK}" stroke-width="12" stroke-linejoin="round" paint-order="stroke">TURF</text>
  <text x="0" y="0" font-family="Anton" font-size="190" text-anchor="middle" fill="none" stroke="#e9fff8" stroke-width="3" opacity="0.65" clip-path="url(#top)">TURF</text>
  <path d="M-118 -2 q0 34 -8 44 q-12 6 -14 -6 q2 -18 4 -38 Z" fill="#45d9b1" {S} stroke-width="6"/>
  <path d="M38 -2 q4 50 -6 62 q-14 6 -14 -8 q2 -30 4 -54 Z" fill="#45d9b1" {S} stroke-width="6"/>
  <path d="M120 -2 q2 26 -6 34 q-10 4 -11 -6 l2 -28 Z" fill="#45d9b1" {S} stroke-width="6"/>
</g>
{star4(96, 120, 26)}{star4(430, 150, 18)}{star4(410, 420, 14, '#ff4655')}
<circle cx="92" cy="402" r="9" fill="#ff4655" {S} stroke-width="5"/>
''', defs='''<linearGradient id="tg" x1="0" y1="-150" x2="0" y2="0" gradientUnits="userSpaceOnUse">
<stop offset="0" stop-color="#b8fff0"/><stop offset="0.45" stop-color="#7cffd8"/><stop offset="1" stop-color="#22b893"/></linearGradient>
<clipPath id="top"><rect x="-300" y="-200" width="600" height="110"/></clipPath>''')

# 2) GG: letras gordas a amarelo com contorno grosso, sombra rosa e brilho por cima
gg_txt = 'font-family="Anton" font-size="250" text-anchor="middle" letter-spacing="14"'
ART['gg'] = svg(f'''
<g transform="translate(262 352) rotate(-7) skewX(-6)">
  <text x="16" y="16" {gg_txt} fill="{INK}" stroke="{INK}" stroke-width="40" stroke-linejoin="round">GG</text>
  <text x="11" y="11" {gg_txt} fill="#ff4fa3" stroke="#ff4fa3" stroke-width="22" stroke-linejoin="round">GG</text>
  <text x="0" y="0" {gg_txt} fill="#ffd166" stroke="{INK}" stroke-width="34" stroke-linejoin="round" paint-order="stroke">GG</text>
  <text x="0" y="0" {gg_txt} fill="#ffd166" stroke="#ffd166" stroke-width="10" stroke-linejoin="round">GG</text>
  <text x="0" y="0" {gg_txt} fill="#fff2c4" clip-path="url(#hi)">GG</text>
</g>
{star4(86, 112, 30)}{star4(430, 92, 22, '#7cffd8')}{star4(452, 410, 16)}
''', defs='<clipPath id="hi"><rect x="-300" y="-185" width="600" height="38"/></clipPath>')

# 3) KOVAC: capacete de obra laranja em cima de uma planta azul com a marca da brecha
grid = ''.join(f'<line x1="{x}" y1="0" x2="{x}" y2="230" stroke="#7aa3e6" stroke-width="1.5" opacity="0.6"/>' for x in range(20, 300, 24))
grid += ''.join(f'<line x1="0" y1="{y}" x2="300" y2="{y}" stroke="#7aa3e6" stroke-width="1.5" opacity="0.6"/>' for y in range(18, 230, 24))
ART['kovac_plans'] = svg(f'''
<g transform="translate(112 196) rotate(-7)">
  <rect x="8" y="10" width="300" height="230" rx="6" fill="{INK}"/>
  <rect x="0" y="0" width="300" height="230" rx="6" fill="#2b5fb5" {S} stroke-width="9"/>
  {grid}
  <path d="M40 180 L40 70 L150 70 L150 110 M190 70 L260 70 L260 180 Z" fill="none" stroke="#eaf2ff" stroke-width="5"/>
  <path d="M150 110 L170 84 L190 120 L172 140 L196 168" fill="none" stroke="#ff4655" stroke-width="8" stroke-linecap="round"/>
  <path d="M152 92 L206 146 M206 92 L152 146" stroke="#ff4655" stroke-width="10" stroke-linecap="round"/>
  <path d="M40 200 L260 200 M40 194 L40 206 M260 194 L260 206" stroke="#eaf2ff" stroke-width="3"/>
  <text x="150" y="224" font-family="Antonio" font-size="20" text-anchor="middle" fill="#eaf2ff" letter-spacing="3">4.20 M</text>
</g>
<g transform="translate(256 190)">
  <path d="M-150 30 Q-150 -2 -118 -2 L118 -2 Q150 -2 150 30 L150 40 L-150 40 Z" fill="#b8692e" {S} stroke-width="10"/>
  <path d="M-112 -2 Q-112 -128 0 -128 Q112 -128 112 -2 Z" fill="#d98b4a" {S} stroke-width="10"/>
  <path d="M-22 -126 Q0 -132 22 -126 L26 -2 L-26 -2 Z" fill="#f0a868" {S} stroke-width="8"/>
  <path d="M-86 -60 Q-70 -104 -30 -116" fill="none" stroke="#ffd3a6" stroke-width="10" stroke-linecap="round" opacity="0.85"/>
  <rect x="-60" y="-50" width="40" height="22" rx="4" fill="#ffd166" {S} stroke-width="5"/>
</g>
<g transform="translate(372 404) rotate(-14)">
  <rect x="-84" y="-28" width="168" height="56" rx="6" fill="none" stroke="#ff4655" stroke-width="7"/>
  <text x="0" y="17" font-family="Anton" font-size="44" text-anchor="middle" fill="#ff4655" letter-spacing="2">BREACH</text>
</g>
''')

# 4) HEMLOCK: balão de laboratório com líquido verde a ferver e uma bolha-caveira
ART['hemlock_flask'] = svg(f'''
<g>
  <circle cx="262" cy="334" r="134" fill="{INK}"/>
  <path d="M222 92 L290 92 L290 214 A126 126 0 1 1 222 214 Z" fill="#e9fbf0" fill-opacity="0.38" {S} stroke-width="11"/>
  <path d="M136 318 Q176 296 214 318 T296 318 T378 318 L378 330 A122 122 0 0 1 134 330 Z" fill="url(#liq)" clip-path="url(#bulb)"/>
  <path d="M136 318 Q176 296 214 318 T296 318 T378 318" fill="none" stroke="#b4ffc8" stroke-width="7" clip-path="url(#bulb)"/>
  <circle cx="256" cy="330" r="122" fill="none" stroke="{INK}" stroke-width="11"/>
  <rect x="210" y="76" width="92" height="26" rx="8" fill="#e9fbf0" {S} stroke-width="10"/>
  <path d="M176 262 Q186 238 208 226" fill="none" stroke="#ffffff" stroke-width="12" stroke-linecap="round" opacity="0.85"/>
  <circle cx="230" cy="380" r="12" fill="#b4ffc8" {S} stroke-width="5"/>
  <circle cx="300" cy="404" r="8" fill="#b4ffc8" {S} stroke-width="4"/>
  <circle cx="274" cy="354" r="6" fill="#b4ffc8"/>
  <circle cx="246" cy="178" r="11" fill="#8ff0a8" {S} stroke-width="5"/>
  <circle cx="268" cy="140" r="8" fill="#8ff0a8" {S} stroke-width="4"/>
  <g transform="translate(256 40)">
    <path d="M-44 6 A44 42 0 1 1 44 6 Q44 28 26 34 L26 48 L-26 48 L-26 34 Q-44 28 -44 6Z" fill="#8ff0a8" {S} stroke-width="8"/>
    <ellipse cx="-16" cy="6" rx="11" ry="13" fill="{INK}"/><ellipse cx="16" cy="6" rx="11" ry="13" fill="{INK}"/>
    <path d="M-12 36 L-12 48 M0 36 L0 48 M12 36 L12 48" stroke="{INK}" stroke-width="5"/>
  </g>
  <path d="M378 352 q10 30 0 46 q-12 8 -16 -6 q4 -20 16 -40Z" fill="#5fd17a" {S} stroke-width="6"/>
</g>
''', defs='''<clipPath id="bulb"><circle cx="256" cy="330" r="122"/></clipPath>
<linearGradient id="liq" x1="0" y1="300" x2="0" y2="450" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#7ae896"/><stop offset="1" stop-color="#2e9e52"/></linearGradient>''')

# 5) STATIC: mastro de rádio pirata com ondas e o letreiro ON AIR
lat = ''
for i in range(5):
    y0 = 150 + i * 56
    w0 = 26 + i * 12; w1 = 26 + (i + 1) * 12
    lat += f'<path d="M{256 - w0} {y0} L{256 + w1} {y0 + 56} M{256 + w0} {y0} L{256 - w1} {y0 + 56} M{256 - w1} {y0 + 56} L{256 + w1} {y0 + 56}" stroke="{INK}" stroke-width="7" fill="none"/>'
waves = ''
for r, a in [(70, 1.0), (115, 0.85), (160, 0.7)]:
    for sgn in (1, -1):
        x0 = 256 + sgn * r * 0.5
        waves += f'<path d="M{256 + sgn * r * 0.62} {118 - r * 0.78} A{r} {r} 0 0 {1 if sgn > 0 else 0} {256 + sgn * r * 0.62} {118 + r * 0.78}" fill="none" stroke="{INK}" stroke-width="22" stroke-linecap="round" opacity="{a}"/>'
        waves += f'<path d="M{256 + sgn * r * 0.62} {118 - r * 0.78} A{r} {r} 0 0 {1 if sgn > 0 else 0} {256 + sgn * r * 0.62} {118 + r * 0.78}" fill="none" stroke="#e8e3d4" stroke-width="10" stroke-linecap="round" opacity="{a}"/>'
ART['static_air'] = svg(f'''
{waves}
<path d="M230 150 L282 150 L330 430 L182 430 Z" fill="#cfc8b3" fill-opacity="0.35" {S} stroke-width="10"/>
{lat}
<rect x="246" y="96" width="20" height="56" fill="#e8e3d4" {S} stroke-width="8"/>
<circle cx="256" cy="92" r="20" fill="#ff4655" {S} stroke-width="8"/>
<circle cx="250" cy="86" r="6" fill="#ffd0d4"/>
<g transform="translate(256 392) rotate(-4)">
  <rect x="-118" y="-40" width="236" height="80" rx="12" fill="{INK}" transform="translate(6 6)"/>
  <rect x="-118" y="-40" width="236" height="80" rx="12" fill="#ff4655" {S} stroke-width="9"/>
  <text x="0" y="26" font-family="Anton" font-size="62" text-anchor="middle" fill="#fff4f0" letter-spacing="4">ON AIR</text>
</g>
''')

# 6) SOLA: drone de corrida visto de cima, braços amarelos, hélices a girar e o olho da câmara
rot = ''
for cx, cy in [(144, 144), (368, 144), (144, 368), (368, 368)]:
    rot += f'<circle cx="{cx}" cy="{cy}" r="78" fill="#fff4cf" fill-opacity="0.22" {S} stroke-width="6"/>'
    rot += f'<path d="M{cx - 64} {cy - 20} A68 68 0 0 1 {cx + 20} {cy - 64}" fill="none" stroke="#ffffff" stroke-width="7" stroke-linecap="round" opacity="0.8"/>'
    rot += f'<path d="M{cx + 64} {cy + 20} A68 68 0 0 1 {cx - 20} {cy + 64}" fill="none" stroke="#ffffff" stroke-width="7" stroke-linecap="round" opacity="0.5"/>'
    rot += f'<circle cx="{cx}" cy="{cy}" r="18" fill="#ffc44d" {S} stroke-width="7"/>'
ART['sola_drone'] = svg(f'''
<path d="M144 144 L368 368 M368 144 L144 368" stroke="{INK}" stroke-width="54" stroke-linecap="round"/>
<path d="M144 144 L368 368 M368 144 L144 368" stroke="#ffc44d" stroke-width="34" stroke-linecap="round"/>
<path d="M156 150 L240 234 M356 150 L272 234" stroke="#ffe39a" stroke-width="8" stroke-linecap="round"/>
{rot}
<rect x="196" y="196" width="120" height="120" rx="30" fill="#3b3f48" {S} stroke-width="10" transform="rotate(45 256 256)"/>
<circle cx="256" cy="256" r="40" fill="{INK}"/>
<circle cx="256" cy="256" r="30" fill="url(#lens)"/>
<circle cx="246" cy="246" r="9" fill="#ffffff" opacity="0.9"/>
<circle cx="256" cy="186" r="6" fill="#7cffd8"/><circle cx="256" cy="326" r="6" fill="#ff4655"/>
''', defs='<radialGradient id="lens" cx="0.4" cy="0.4" r="0.7"><stop offset="0" stop-color="#9fe3ff"/><stop offset="0.6" stop-color="#2a6fd1"/><stop offset="1" stop-color="#0f2a55"/></radialGradient>')

# 7) BRAM: âncora verde-água à frente de uma boia de salvação, com a cruz de médico
ART['bram_harbour'] = svg(f'''
<circle cx="256" cy="250" r="150" fill="none" stroke="{INK}" stroke-width="74"/>
<circle cx="256" cy="250" r="150" fill="none" stroke="#f3f1ea" stroke-width="56"/>
<circle cx="256" cy="250" r="150" fill="none" stroke="#ff4655" stroke-width="56" stroke-dasharray="117.8 117.8" stroke-dashoffset="58.9"/>
<circle cx="256" cy="250" r="150" fill="none" stroke="#ffffff" stroke-width="6" stroke-dasharray="30 60" opacity="0.5" transform="rotate(-20 256 250)"/>
<g {S} stroke-width="10" fill="#4fd1a5">
  <circle cx="256" cy="92" r="30" fill="none" stroke="{INK}" stroke-width="30"/>
  <circle cx="256" cy="92" r="30" fill="none" stroke="#4fd1a5" stroke-width="14"/>
  <rect x="238" y="118" width="36" height="290" rx="8"/>
  <rect x="166" y="160" width="180" height="34" rx="12"/>
  <path d="M120 318 Q140 432 256 438 Q372 432 392 318 L420 330 L398 262 L346 300 L370 310 Q352 392 256 398 Q160 392 142 310 L166 300 L114 262 L92 330 Z"/>
</g>
<path d="M250 130 L250 396" stroke="#a6f5dc" stroke-width="7" stroke-linecap="round" opacity="0.8"/>
<circle cx="256" cy="262" r="40" fill="#ffffff" {S} stroke-width="9"/>
<path d="M246 236 h20 v16 h16 v20 h-16 v16 h-20 v-16 h-16 v-20 h16 Z" fill="#ff4655" {S} stroke-width="4"/>
''')

# 8) KAIRO: ténis com asa no calcanhar e linhas de velocidade
ART['kairo_wings'] = svg(f'''
<g stroke-linecap="round">
  <path d="M40 250 L150 250 M24 300 L130 300 M56 350 L150 350" stroke="{INK}" stroke-width="22"/>
  <path d="M40 250 L150 250 M24 300 L130 300 M56 350 L150 350" stroke="#7fd8ff" stroke-width="10"/>
</g>
<g transform="translate(14 0)">
  <path d="M190 202 Q170 150 214 136 L238 132 Q260 180 300 196 Q352 214 420 248 Q470 270 468 316 L182 316 Q160 300 168 262 Z" fill="#7fd8ff" {S} stroke-width="11"/>
  <path d="M170 312 L470 312 Q478 352 440 360 L196 360 Q160 356 170 312 Z" fill="#f4f6fa" {S} stroke-width="11"/>
  <path d="M182 340 L452 340" stroke="#c6cfdb" stroke-width="6"/>
  <path d="M300 196 Q330 240 420 248 L468 300 Q380 290 330 270 Q290 250 280 208 Z" fill="#3aa6e0" {S} stroke-width="8"/>
  <path d="M248 160 L262 186 M268 154 L284 180 M290 152 L306 176" stroke="#ffffff" stroke-width="9" stroke-linecap="round"/>
  <path d="M248 160 L262 186 M268 154 L284 180 M290 152 L306 176" stroke="{INK}" stroke-width="3" stroke-linecap="round" opacity="0.5"/>
  <path d="M196 214 Q200 176 226 160" fill="none" stroke="#d8f4ff" stroke-width="9" stroke-linecap="round"/>
  <g transform="translate(222 246) rotate(-8)">
    <path d="M10 -14 C-24 -86 -104 -126 -180 -108 L-150 -84 C-138 -74 -146 -66 -162 -60 L-120 -46 C-110 -38 -118 -30 -132 -24 L-84 -14 C-76 -6 -84 2 -96 6 L-30 12 Q4 10 10 -14 Z" fill="#ffffff" {S} stroke-width="10"/>
    <path d="M-12 -18 Q-70 -70 -150 -92 M-20 -8 Q-70 -40 -128 -50 M-24 2 Q-56 -10 -96 -14" fill="none" stroke="#b9d3e6" stroke-width="6" stroke-linecap="round"/>
  </g>
</g>
''')

# 9) IGNA: coração de fogo feito pelo rasto de duas poi a girar
heart = 'M256 440 C120 350 60 280 70 200 C80 120 170 90 256 168 C342 90 432 120 442 200 C452 280 392 350 256 440 Z'
inner = 'M256 372 C164 312 128 266 134 214 C140 168 196 152 256 214 C316 152 372 168 378 214 C384 266 348 312 256 372 Z'
flames = ('M104 152 Q88 96 122 64 Q118 104 146 116 Q140 72 176 44 Q176 92 204 104 Z '
          'M308 104 Q336 92 336 44 Q372 72 366 116 Q394 104 390 64 Q424 96 408 152 Z')
ART['igna_poi'] = svg(f'''
<path d="{flames}" fill="url(#fire)" {S} stroke-width="9"/>
<path d="{heart} {inner}" fill="url(#fire)" fill-rule="evenodd" {S} stroke-width="11"/>
<path d="M120 196 C124 150 170 134 214 160" fill="none" stroke="#fff1b8" stroke-width="10" stroke-linecap="round" opacity="0.9"/>
<path d="M256 418 C200 380 160 350 132 316" fill="none" stroke="#ffd166" stroke-width="8" stroke-linecap="round" opacity="0.7"/>
<line x1="256" y1="300" x2="150" y2="186" stroke="{INK}" stroke-width="6" stroke-dasharray="10 7"/>
<line x1="256" y1="300" x2="362" y2="186" stroke="{INK}" stroke-width="6" stroke-dasharray="10 7"/>
<circle cx="256" cy="300" r="16" fill="#3b3f48" {S} stroke-width="7"/>
<circle cx="150" cy="186" r="30" fill="#3b3f48" {S} stroke-width="9"/>
<circle cx="362" cy="186" r="30" fill="#3b3f48" {S} stroke-width="9"/>
<circle cx="141" cy="177" r="9" fill="#ffd166"/><circle cx="353" cy="177" r="9" fill="#ffd166"/>
''', defs='<linearGradient id="fire" x1="0" y1="60" x2="0" y2="440" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#ffe07a"/><stop offset="0.45" stop-color="#ff8a3d"/><stop offset="1" stop-color="#e2352a"/></linearGradient>')

# 10) RIOT: bomba de desenho animado com cara de má e uma explosão rosa atrás
import math
pts = []
for i in range(28):
    r = 230 if i % 2 == 0 else 160
    a = i / 28 * math.tau - math.pi / 2
    pts.append(f'{256 + r * math.cos(a):.1f},{262 + r * math.sin(a):.1f}')
ART['riot_boom'] = svg(f'''
<polygon points="{' '.join(pts)}" fill="#ff4fa3" {S} stroke-width="10"/>
<polygon points="{' '.join(pts)}" fill="#ff8cc6" transform="translate(256 262) scale(0.72) translate(-256 -262)"/>
<circle cx="250" cy="292" r="122" fill="#24262d" {S} stroke-width="12"/>
<path d="M170 244 Q186 196 236 182" fill="none" stroke="#6b707c" stroke-width="16" stroke-linecap="round"/>
<rect x="222" y="148" width="64" height="42" rx="8" fill="#3d414b" {S} stroke-width="10" transform="rotate(14 254 170)"/>
<path d="M274 152 Q300 96 350 104 Q380 108 388 78" fill="none" stroke="{INK}" stroke-width="16" stroke-linecap="round"/>
<path d="M274 152 Q300 96 350 104 Q380 108 388 78" fill="none" stroke="#c79a6a" stroke-width="7" stroke-linecap="round"/>
{star4(394, 70, 40, '#ffd166')}{star4(394, 70, 18, '#ffffff')}
<path d="M196 276 L246 296 M314 276 L264 296" stroke="#ff4fa3" stroke-width="14" stroke-linecap="round"/>
<ellipse cx="226" cy="312" rx="12" ry="14" fill="#ffffff"/><ellipse cx="284" cy="312" rx="12" ry="14" fill="#ffffff"/>
<path d="M222 362 Q256 344 290 362" fill="none" stroke="#ffffff" stroke-width="9" stroke-linecap="round"/>
<path d="M150 392 L362 392" stroke="{INK}" stroke-width="0"/>
<g transform="translate(256 470) rotate(-5)">
  <text x="4" y="4" font-family="Anton" font-size="78" text-anchor="middle" fill="{INK}" stroke="{INK}" stroke-width="14" stroke-linejoin="round">BOOM</text>
  <text x="0" y="0" font-family="Anton" font-size="78" text-anchor="middle" fill="#ffd166" stroke="{INK}" stroke-width="10" stroke-linejoin="round" paint-order="stroke">BOOM</text>
</g>
''')

# 11) FARO: farol às riscas com o feixe azul a varrer e ondas por baixo
stripes = ''
for i, (y0, y1) in enumerate([(206, 250), (294, 338)]):
    stripes += f'<path d="M{229 - (y0 - 166) * 0.17:.1f} {y0} L{283 + (y0 - 166) * 0.17:.1f} {y0} L{283 + (y1 - 166) * 0.17:.1f} {y1} L{229 - (y1 - 166) * 0.17:.1f} {y1} Z" fill="#ff4655"/>'
ART['faro_beam'] = svg(f'''
<path d="M256 128 L18 60 L18 196 Z" fill="url(#beamL)"/>
<path d="M256 128 L494 70 L494 186 Z" fill="url(#beamR)"/>
<path d="M229 166 L283 166 L316 400 L196 400 Z" fill="#f6f4ee" {S} stroke-width="11"/>
{stripes}
<path d="M229 166 L283 166 L316 400 L196 400 Z" fill="none" {S} stroke-width="11"/>
<path d="M244 176 L230 392" stroke="#ffffff" stroke-width="7" opacity="0.7" stroke-linecap="round"/>
<rect x="210" y="154" width="92" height="18" rx="4" fill="#3b3f48" {S} stroke-width="8"/>
<rect x="228" y="106" width="56" height="50" rx="6" fill="#ffe27a" {S} stroke-width="9"/>
<circle cx="256" cy="131" r="13" fill="#ffffff"/>
<path d="M220 108 L256 72 L292 108 Z" fill="#ff4655" {S} stroke-width="9"/>
<rect x="244" y="330" width="24" height="40" rx="10" fill="#3b3f48" {S} stroke-width="6"/>
<path d="M150 404 Q256 380 362 404 L370 430 L142 430 Z" fill="#6b707c" {S} stroke-width="9"/>
<path d="M60 448 Q92 418 124 448 T188 448 T252 448 T316 448 T380 448 T444 448" fill="none" stroke="{INK}" stroke-width="26" stroke-linecap="round"/>
<path d="M60 448 Q92 418 124 448 T188 448 T252 448 T316 448 T380 448 T444 448" fill="none" stroke="#3f7bff" stroke-width="14" stroke-linecap="round"/>
<path d="M100 482 Q132 456 164 482 T228 482 T292 482 T356 482 T420 482" fill="none" stroke="{INK}" stroke-width="20" stroke-linecap="round"/>
<path d="M100 482 Q132 456 164 482 T228 482 T292 482 T356 482 T420 482" fill="none" stroke="#7fa8ff" stroke-width="9" stroke-linecap="round"/>
''', defs='''<linearGradient id="beamL" x1="256" y1="0" x2="18" y2="0" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#fff6c0" stop-opacity="0.95"/><stop offset="1" stop-color="#3f7bff" stop-opacity="0.15"/></linearGradient>
<linearGradient id="beamR" x1="256" y1="0" x2="494" y2="0" gradientUnits="userSpaceOnUse"><stop offset="0" stop-color="#fff6c0" stop-opacity="0.95"/><stop offset="1" stop-color="#3f7bff" stop-opacity="0.15"/></linearGradient>''')

# 12) SABA: abelha gorducha à frente de favos de mel
def hexp(cx, cy, r):
    return ' '.join(f'{cx + r * math.cos(math.pi / 3 * k):.1f},{cy + r * math.sin(math.pi / 3 * k):.1f}' for k in range(6))
combs = ''.join(f'<polygon points="{hexp(cx, cy, 58)}" fill="#f7c35a" fill-opacity="{o}" {S} stroke-width="8"/>'
                for cx, cy, o in [(110, 150, 0.9), (197, 100, 0.6), (110, 250, 0.5), (404, 380, 0.85), (404, 280, 0.45)])
ART['saba_bee'] = svg(f'''
{combs}
<ellipse cx="210" cy="190" rx="78" ry="46" fill="#ffffff" fill-opacity="0.75" {S} stroke-width="8" transform="rotate(-35 210 190)"/>
<ellipse cx="300" cy="168" rx="84" ry="48" fill="#ffffff" fill-opacity="0.75" {S} stroke-width="8" transform="rotate(-62 300 168)"/>
<g transform="rotate(-18 262 300)">
  <path d="M380 300 L432 300 L380 318 Z" fill="{INK}"/>
  <ellipse cx="270" cy="300" rx="118" ry="88" fill="#f0a020" {S} stroke-width="12"/>
  <path d="M236 214 Q216 300 236 386 L276 388 Q256 300 276 212 Z M314 222 Q296 300 314 380 L344 368 Q330 300 344 234 Z" fill="{INK}" clip-path="url(#body)"/>
  <path d="M180 250 Q210 222 260 220" fill="none" stroke="#ffd98a" stroke-width="10" stroke-linecap="round"/>
  <circle cx="150" cy="300" r="70" fill="#f0a020" {S} stroke-width="12"/>
  <ellipse cx="124" cy="290" rx="18" ry="22" fill="{INK}"/><ellipse cx="170" cy="290" rx="18" ry="22" fill="{INK}"/>
  <circle cx="118" cy="282" r="6" fill="#ffffff"/><circle cx="164" cy="282" r="6" fill="#ffffff"/>
  <path d="M130 330 Q148 344 168 330" fill="none" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>
  <path d="M126 236 Q110 180 82 170 M168 234 Q178 178 212 160" fill="none" stroke="{INK}" stroke-width="8" stroke-linecap="round"/>
  <circle cx="82" cy="170" r="11" fill="{INK}"/><circle cx="212" cy="160" r="11" fill="{INK}"/>
</g>
''', defs='<clipPath id="body"><ellipse cx="270" cy="300" rx="112" ry="82"/></clipPath>')


# ---------------- Temporada 1: Low Tide (prémios do passe; não se vendem) ----------------

# 13) LOW TIDE: a marca da temporada — letras de graffiti em areia molhada, onda por baixo e a lua grande atrás
wave = 'M40 360 Q86 318 132 360 T224 360 T316 360 T408 360 T480 352 L480 420 L40 420 Z'
ART['s1_tide'] = svg(f'''
<circle cx="372" cy="150" r="96" fill="#ffe9b8" {S} stroke-width="10"/>
<circle cx="350" cy="128" r="16" fill="#f2cf8a"/><circle cx="404" cy="178" r="10" fill="#f2cf8a"/><circle cx="396" cy="112" r="7" fill="#f2cf8a"/>
<path d="{wave}" fill="#1f6fb2" {S} stroke-width="10"/>
<path d="M40 392 Q90 370 140 392 T240 392 T340 392 T440 392" fill="none" stroke="#7fd4ff" stroke-width="8" stroke-linecap="round"/>
<path d="M60 448 Q150 420 256 440 Q360 460 452 436 L452 470 L60 470 Z" fill="#e3b977" {S} stroke-width="9"/>
<g transform="translate(240 300) rotate(-6) skewX(-10)">
  <text x="9" y="9" font-family="Anton" font-size="150" text-anchor="middle" fill="{INK}" stroke="{INK}" stroke-width="26" stroke-linejoin="round">LOW</text>
  <text x="0" y="0" font-family="Anton" font-size="150" text-anchor="middle" fill="url(#lt)" stroke="{INK}" stroke-width="12" stroke-linejoin="round" paint-order="stroke">LOW</text>
  <text x="34" y="96" font-family="Anton" font-size="92" text-anchor="middle" fill="{INK}" stroke="{INK}" stroke-width="22" stroke-linejoin="round" letter-spacing="8">TIDE</text>
  <text x="28" y="90" font-family="Anton" font-size="92" text-anchor="middle" fill="#ff4655" stroke="{INK}" stroke-width="10" stroke-linejoin="round" paint-order="stroke" letter-spacing="8">TIDE</text>
</g>
{star4(84, 96, 24)}{star4(150, 168, 13, '#7fd4ff')}
''', defs='''<linearGradient id="lt" x1="0" y1="-130" x2="0" y2="0" gradientUnits="userSpaceOnUse">
<stop offset="0" stop-color="#e8fbff"/><stop offset="0.5" stop-color="#7fd4ff"/><stop offset="1" stop-color="#2a8fd4"/></linearGradient>''')

# 14) MINE.: gaivota do porto a fugir com uma batata frita, o cone de papel caído e «MINE.» por baixo
ART['s1_gull'] = svg(f'''
<g transform="translate(112 352) rotate(14) scale(0.9)">
  <path d="M-40 -70 L40 -70 L20 60 L-20 60 Z" fill="#ff4655" {S} stroke-width="10"/>
  <path d="M-40 -70 L40 -70 L36 -44 L-36 -44 Z" fill="#ffffff" {S} stroke-width="7"/>
  <rect x="-30" y="-120" width="14" height="56" rx="4" fill="#ffd166" {S} stroke-width="6" transform="rotate(-10 -23 -92)"/>
  <rect x="-8" y="-128" width="14" height="62" rx="4" fill="#ffd166" {S} stroke-width="6"/>
  <rect x="14" y="-116" width="14" height="52" rx="4" fill="#ffd166" {S} stroke-width="6" transform="rotate(12 21 -90)"/>
</g>
<g transform="translate(290 186) rotate(-8) scale(0.86)">
  <path d="M-150 10 Q-90 -96 -10 -40 Q-70 -36 -100 30 Z" fill="#dfe6ee" {S} stroke-width="10"/>
  <path d="M-150 10 L-112 -12 L-118 22 Z" fill="#3a4250"/>
  <ellipse cx="0" cy="0" rx="92" ry="50" fill="#ffffff" {S} stroke-width="11"/>
  <path d="M60 -20 Q120 -30 150 -6 Q120 4 70 14 Z" fill="#ffffff" {S} stroke-width="10"/>
  <circle cx="112" cy="-14" r="44" fill="#ffffff" {S} stroke-width="11"/>
  <path d="M146 -4 L208 2 L150 18 Z" fill="#ffb020" {S} stroke-width="8"/>
  <circle cx="198" cy="4" r="5" fill="#ff4655"/>
  <rect x="186" y="-4" width="13" height="44" rx="4" fill="#ffd166" {S} stroke-width="6" transform="rotate(-28 192 18)"/>
  <circle cx="124" cy="-26" r="9" fill="{INK}"/><circle cx="127" cy="-29" r="3" fill="#ffffff"/>
  <path d="M108 -44 L140 -36" stroke="{INK}" stroke-width="7" stroke-linecap="round"/>
  <path d="M-40 -10 Q0 -60 50 -20 Q10 -6 -30 20 Z" fill="#c4cfdb" {S} stroke-width="9"/>
  <path d="M-40 46 L-48 90 M-10 48 L-4 92" stroke="#ffb020" stroke-width="9" stroke-linecap="round"/>
</g>
<path d="M330 252 q20 14 40 0 M360 280 q20 14 40 0" fill="none" stroke="#7fd4ff" stroke-width="7" stroke-linecap="round"/>
<g transform="translate(330 450) rotate(-5)">
  <text x="7" y="7" font-family="Anton" font-size="104" text-anchor="middle" fill="{INK}" stroke="{INK}" stroke-width="22" stroke-linejoin="round" letter-spacing="6">MINE.</text>
  <text x="0" y="0" font-family="Anton" font-size="104" text-anchor="middle" fill="#ffd166" stroke="{INK}" stroke-width="10" stroke-linejoin="round" paint-order="stroke" letter-spacing="6">MINE.</text>
</g>
''')

# 15) SIDESTEP: caranguejo vermelho de lado, pinças no ar, riscas de movimento e pegadas na areia
legs = ''.join(f'<path d="M{x} 300 Q{x + s * 34} 330 {x + s * 48} 372" fill="none" stroke="{INK}" stroke-width="20" stroke-linecap="round"/>'
               f'<path d="M{x} 300 Q{x + s * 34} 330 {x + s * 48} 372" fill="none" stroke="#e8483a" stroke-width="10" stroke-linecap="round"/>'
               for x, s in [(196, -1), (214, -1), (232, -1), (290, 1), (308, 1), (326, 1)])
ART['s1_crab'] = svg(f'''
<path d="M40 420 Q256 386 472 420 L472 470 L40 470 Z" fill="#e3b977" {S} stroke-width="9"/>
<g fill="#c99a58"><circle cx="90" cy="440" r="7"/><circle cx="118" cy="448" r="7"/><circle cx="150" cy="438" r="7"/><circle cx="178" cy="446" r="7"/></g>
<path d="M50 250 L120 250 M36 290 L110 290 M60 330 L124 330" stroke="#7fd4ff" stroke-width="10" stroke-linecap="round"/>
{legs}
<path d="M200 220 Q170 150 150 120 M312 220 Q342 150 362 120" fill="none" stroke="{INK}" stroke-width="22" stroke-linecap="round"/>
<path d="M200 220 Q170 150 150 120 M312 220 Q342 150 362 120" fill="none" stroke="#e8483a" stroke-width="12" stroke-linecap="round"/>
<g transform="translate(142 104) rotate(-20)">
  <path d="M0 30 Q-46 10 -30 -40 Q-6 -10 6 -22 Q2 -54 30 -60 Q48 -10 0 30 Z" fill="#ff5a48" {S} stroke-width="10"/>
</g>
<g transform="translate(372 104) rotate(20) scale(-1 1)">
  <path d="M0 30 Q-46 10 -30 -40 Q-6 -10 6 -22 Q2 -54 30 -60 Q48 -10 0 30 Z" fill="#ff5a48" {S} stroke-width="10"/>
</g>
<ellipse cx="258" cy="282" rx="112" ry="70" fill="#ff5a48" {S} stroke-width="12"/>
<path d="M176 262 Q220 226 300 232" fill="none" stroke="#ffb3a6" stroke-width="12" stroke-linecap="round"/>
<path d="M226 212 L218 180 M290 212 L298 180" stroke="{INK}" stroke-width="8" stroke-linecap="round"/>
<circle cx="216" cy="172" r="17" fill="#ffffff" {S} stroke-width="8"/><circle cx="300" cy="172" r="17" fill="#ffffff" {S} stroke-width="8"/>
<circle cx="222" cy="174" r="7" fill="{INK}"/><circle cx="306" cy="174" r="7" fill="{INK}"/>
<path d="M232 300 Q258 318 284 300" fill="none" stroke="{INK}" stroke-width="8" stroke-linecap="round"/>
{star4(430, 230, 20, '#ffd166')}{star4(456, 300, 12)}
''')

# 16) FRESH CATCH: sardinha prateada a saltar de uma etiqueta de lota com o preço riscado
ART['s1_sardine'] = svg(f'''
<g transform="translate(256 340) rotate(-8)">
  <rect x="-170" y="-10" width="340" height="120" rx="10" fill="{INK}" transform="translate(8 8)"/>
  <rect x="-170" y="-10" width="340" height="120" rx="10" fill="#f4ecd6" {S} stroke-width="10"/>
  <circle cx="-140" cy="50" r="11" fill="#e3b977" {S} stroke-width="6"/>
  <text x="10" y="58" font-family="Anton" font-size="62" text-anchor="middle" fill="{INK}" letter-spacing="4">FRESH</text>
  <text x="10" y="96" font-family="Antonio" font-size="28" text-anchor="middle" fill="#ff4655" letter-spacing="6">CATCH · LOTA</text>
</g>
<g transform="translate(262 196) rotate(-24)">
  <path d="M-170 0 Q-60 -78 110 -20 L176 -64 L160 0 L176 64 L110 20 Q-60 78 -170 0 Z" fill="url(#sd)" {S} stroke-width="11"/>
  <path d="M-120 -6 Q-10 -46 100 -14" fill="none" stroke="#2f4f7f" stroke-width="12" stroke-linecap="round" opacity="0.75"/>
  <g fill="#2f4f7f" opacity="0.8"><circle cx="-60" cy="-22" r="7"/><circle cx="-30" cy="-26" r="7"/><circle cx="0" cy="-26" r="7"/><circle cx="30" cy="-22" r="6"/></g>
  <path d="M-96 -40 Q-92 0 -96 40" fill="none" stroke="{INK}" stroke-width="6" stroke-linecap="round"/>
  <circle cx="-132" cy="-8" r="13" fill="#ffffff" {S} stroke-width="6"/><circle cx="-134" cy="-8" r="6" fill="{INK}"/>
  <path d="M-110 26 Q-40 44 60 22" fill="none" stroke="#ffffff" stroke-width="8" stroke-linecap="round" opacity="0.85"/>
  <path d="M-10 -52 L20 -84 L50 -46 Z" fill="#7fa3c8" {S} stroke-width="7"/>
</g>
<path d="M410 120 q18 -10 26 -32 M436 150 q24 -6 40 -26 M90 300 q-20 -8 -30 -28" fill="none" stroke="#7fd4ff" stroke-width="8" stroke-linecap="round"/>
{star4(110, 110, 22)}{star4(420, 420, 15, '#7fd4ff')}
''', defs='''<linearGradient id="sd" x1="0" y1="-60" x2="0" y2="60" gradientUnits="userSpaceOnUse">
<stop offset="0" stop-color="#4a74b0"/><stop offset="0.45" stop-color="#b9d3ec"/><stop offset="0.55" stop-color="#eef6ff"/><stop offset="1" stop-color="#c7d6e6"/></linearGradient>''')


def spray_texture(img, seed):
    """Tinta em spray: grão por dentro, bordas um pouco comidas e pontinhos de tinta à volta (overspray)."""
    rng = np.random.default_rng(seed)
    a = np.asarray(img).astype(np.float32) / 255.0
    rgb, al = a[..., :3], a[..., 3]
    h, w = al.shape
    # grão: a tinta não cobre por igual (manchas largas + grão fino)
    coarse = np.asarray(Image.fromarray((rng.random((h // 8, w // 8)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)).astype(np.float32) / 255.0
    fine = rng.random((h, w)).astype(np.float32)
    cover = np.clip(0.84 + 0.17 * coarse + 0.06 * (fine - 0.5), 0.0, 1.0)
    # bordas comidas: perto da borda (alfa desfocado entre 0 e 1) a tinta falha aos bocadinhos
    soft = np.asarray(Image.fromarray((al * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2.2))).astype(np.float32) / 255.0
    edge = (soft > 0.02) & (soft < 0.85)
    al2 = al * cover
    al2[edge] *= np.clip(0.55 + 0.6 * fine[edge], 0.0, 1.0)
    # overspray: pontinhos fora da forma, mais densos perto dela, com a cor da tinta ao lado
    halo = np.asarray(Image.fromarray((al * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(9))).astype(np.float32) / 255.0
    dots = (al < 0.05) & (fine < halo * 0.42)
    col = np.stack([np.asarray(Image.fromarray((rgb[..., k] * al * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(6))).astype(np.float32) / 255.0 for k in range(3)], -1)
    wsum = np.asarray(Image.fromarray((al * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(6))).astype(np.float32)[..., None] / 255.0
    col = np.clip(col / np.maximum(wsum, 1e-3), 0.0, 1.0)
    rgb2 = rgb.copy()
    rgb2[dots] = col[dots]
    al2[dots] = 0.35 + 0.5 * fine[dots]
    # um véu muito leve à volta (a névoa do spray)
    veil = (al2 < 0.05) & (halo > 0.05)
    al2[veil] = np.maximum(al2[veil], halo[veil] * 0.10)
    rgb2[veil & ~dots] = col[veil & ~dots]
    out = np.dstack([rgb2, al2])
    return Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8), 'RGBA')


def render(key):
    with tempfile.TemporaryDirectory() as td:
        sp = os.path.join(td, key + '.svg'); pp = os.path.join(td, key + '.png')
        open(sp, 'w').write(ART[key])
        subprocess.run(['rsvg-convert', '-w', '512', '-h', '512', '-o', pp, sp], check=True)
        img = Image.open(pp).convert('RGBA')
    img = spray_texture(img, zlib.crc32(key.encode()))
    os.makedirs(OUT, exist_ok=True)
    img.save(os.path.join(OUT, key + '.png'), optimize=True)
    print('spray', key)


if __name__ == '__main__':
    keys = sys.argv[1:] or list(ART)
    for k in keys: render(k)
