# Junta os mapas cozidos do Meshy no formato do jogo: albedo, normal e ORM (R = máscara de brilho, G = rugosidade, B = metálico).
# python3 -I tools/meshy_pack.py <pasta_bake> <chave>   ->  game/assets/weapons/<chave>{.glb,_a.png,_n.png,_orm.png}
import os, shutil, sys
import numpy as np
from PIL import Image
src, key = sys.argv[1], sys.argv[2]
NOGLOW = len(sys.argv) > 3 and sys.argv[3] == "noglow"   # sem luz própria (ex.: faca dourada)
dst = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "game", "assets", "weapons")
RO = 1024
alb = Image.open(os.path.join(src, "albedo.png")).convert("RGB")
a = np.asarray(alb.resize((RO, RO), Image.LANCZOS)).astype(np.float32) / 255.0
mx = a.max(2); mn = a.min(2); sat = (mx - mn) / np.maximum(mx, 1e-4)
# luz do ladrilho: azul vivo e claro (a tinta é azul escuro, o esmalte é branco/pouco saturado)
glow = ((a[..., 2] > 0.80) & (sat > 0.28) & (a[..., 0] < 0.70) & (a[..., 2] - a[..., 0] > 0.22)).astype(np.float32)
glow = np.asarray(Image.fromarray((glow * 255).astype(np.uint8)).filter(__import__("PIL.ImageFilter", fromlist=["x"]).GaussianBlur(1.2))).astype(np.float32) / 255.0
rough = np.asarray(Image.open(os.path.join(src, "rough.png")).convert("L").resize((RO, RO), Image.LANCZOS)).astype(np.float32) / 255.0
metal = np.asarray(Image.open(os.path.join(src, "metal.png")).convert("L").resize((RO, RO), Image.LANCZOS)).astype(np.float32) / 255.0
if NOGLOW: glow = glow * 0.0
orm = np.stack([glow, rough, metal], 2)
Image.fromarray((orm * 255 + 0.5).astype(np.uint8)).save(os.path.join(dst, key + "_orm.png"), optimize=True)
alb.save(os.path.join(dst, key + "_a.png"), optimize=True)
Image.open(os.path.join(src, "normal.png")).convert("RGB").save(os.path.join(dst, key + "_n.png"), optimize=True)
shutil.copy(os.path.join(src, "low.glb"), os.path.join(dst, key + ".glb"))
print("brilho %.2f%% | rugosidade %.2f..%.2f | metálico médio %.3f" % (glow.mean() * 100, rough.min(), rough.max(), metal.mean()))
