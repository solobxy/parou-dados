# Junta os mapas cozidos (tools/meshy_weapon_bake.py) no formato do jogo, para uma arma de ORIGEM: sem luz própria.
# python3 -I tools/meshy_weapon_pack.py <pasta_bake> <chave> [orm_res]
# -> game/assets/weapons/<chave>{.glb,_a.png,_n.png,_orm.png}  (ORM: R = 0 (sem brilho), G = rugosidade, B = metálico)
import os, shutil, sys
import numpy as np
from PIL import Image
src, key = sys.argv[1], sys.argv[2]
RO = int(sys.argv[3]) if len(sys.argv) > 3 else 512
dst = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "game", "assets", "weapons")
rough = np.asarray(Image.open(os.path.join(src, "rough.png")).convert("L").resize((RO, RO), Image.LANCZOS)).astype(np.float32) / 255.0
rough = np.where(rough < 0.08, np.median(rough), rough)   # raios falhados (0) -> rugosidade típica
metal = np.asarray(Image.open(os.path.join(src, "metal.png")).convert("L").resize((RO, RO), Image.LANCZOS)).astype(np.float32) / 255.0
orm = np.stack([np.zeros_like(rough), rough, metal], 2)
Image.fromarray((orm * 255 + 0.5).astype(np.uint8)).save(os.path.join(dst, key + "_orm.png"), optimize=True)
alb = np.asarray(Image.open(os.path.join(src, "albedo.png")).convert("RGB")).astype(np.float32) / 255.0
Image.fromarray((np.clip(alb, 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(dst, key + "_a.png"), optimize=True)
# normais viradas para dentro/de lado (raios da cozedura que apanharam outra peça) -> plano, senão brilham às pintas
nm = np.asarray(Image.open(os.path.join(src, "normal.png")).convert("RGB")).copy()
badn = nm[..., 2] < 140
nm[badn] = (128, 128, 255)
Image.fromarray(nm).save(os.path.join(dst, key + "_n.png"), optimize=True)
print("normais corrigidas %.2f%%" % (badn.mean() * 100))
shutil.copy(os.path.join(src, "low.glb"), os.path.join(dst, key + ".glb"))
# pegas medidas no modelo (spec.json do bake) -> data/grips.json[key] (r, l, muzzle, mag em espaço Godot)
import json
sp = os.path.join(src, "spec.json")
if os.path.exists(sp):
    gp = os.path.join(dst, "..", "..", "data", "grips.json")
    g = json.load(open(gp)); e = g.get(key, {})
    for k2 in ("r", "l", "muzzle", "mag"): e.pop(k2, None)
    e.update(json.load(open(sp))); g[key] = e
    open(gp, "w").write(json.dumps(g, indent=1))
    print("grips.json", key, e)
print("rugosidade %.2f..%.2f (média %.2f) | metálico médio %.3f" % (rough.min(), rough.max(), rough.mean(), metal.mean()))
