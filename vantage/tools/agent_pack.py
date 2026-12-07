# Agente: albedo (1024) / normal (1024) / ORM (R = brilho 0: sem linhas a brilhar, G = rugosidade, B = metálico) + glb -> game/assets/chars/<key>*
# python3 tools/agent_pack.py <pasta_bake> <key>    (generaliza nyx_pack.py)
import os, shutil, sys
import numpy as np
from PIL import Image
src, key = sys.argv[1], sys.argv[2]
dst = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "game", "assets", "chars")
RA, RN, RO = 1024, 1024, 512
alb = Image.open(os.path.join(src, "albedo.png")).convert("RGB").resize((RA, RA), Image.LANCZOS)
ld = lambda n: np.asarray(Image.open(os.path.join(src, n)).convert("L").resize((RO, RO), Image.LANCZOS)).astype(np.float32) / 255.0
r, m = ld("rough.png"), ld("metal.png")
r = np.maximum(r, 0.35)  # acabamento mate (o Meshy deixa zonas a 0 = espelho)
orm = np.stack([np.zeros_like(r), r, m], 2)
Image.fromarray((orm * 255 + 0.5).astype(np.uint8)).save(os.path.join(dst, key + "_orm.png"), optimize=True)
alb.save(os.path.join(dst, key + "_a.png"), optimize=True)
Image.open(os.path.join(src, "normal.png")).convert("RGB").resize((RN, RN), Image.LANCZOS).save(os.path.join(dst, key + "_n.png"), optimize=True)
shutil.copy(os.path.join(src, key + ".glb"), os.path.join(dst, key + ".glb"))
print("PACK", key, "rugosidade %.2f..%.2f | metálico %.3f" % (r.min(), r.max(), m.mean()))
