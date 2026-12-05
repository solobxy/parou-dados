# Nyx: albedo / normal / ORM (R = linhas que brilham, G = rugosidade, B = metálico) + glb  ->  game/assets/chars/nyx*
import os, shutil, sys
import numpy as np
from PIL import Image, ImageFilter
src = sys.argv[1]
dst = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "game", "assets", "chars")
RO = 1024
alb = Image.open(os.path.join(src, "albedo.png")).convert("RGB")
a = np.asarray(alb.resize((RO, RO), Image.LANCZOS)).astype(np.float32) / 255.0
r, g, b = a[..., 0], a[..., 1], a[..., 2]
mx = a.max(2); mn = a.min(2); sat = (mx - mn) / np.maximum(mx, 1e-4); lum = 0.3 * r + 0.59 * g + 0.11 * b
glow = ((b > 0.8) & (sat > 0.25) & (lum > 0.5) & (b - g > 0.15)).astype(np.uint8) * 255
glow = np.asarray(Image.fromarray(glow).filter(ImageFilter.GaussianBlur(1.0))).astype(np.float32) / 255.0
ld = lambda n: np.asarray(Image.open(os.path.join(src, n)).convert("L").resize((RO, RO), Image.LANCZOS)).astype(np.float32) / 255.0
orm = np.stack([glow, ld("rough.png"), ld("metal.png")], 2)
Image.fromarray((orm * 255 + 0.5).astype(np.uint8)).save(os.path.join(dst, "nyx_orm.png"), optimize=True)
alb.save(os.path.join(dst, "nyx_a.png"), optimize=True)
Image.open(os.path.join(src, "normal.png")).convert("RGB").save(os.path.join(dst, "nyx_n.png"), optimize=True)
shutil.copy(os.path.join(src, "nyx.glb"), os.path.join(dst, "nyx.glb"))
print("brilho %.2f%% | rugosidade %.2f..%.2f | metálico %.3f" % (glow.mean() * 100, orm[..., 1].min(), orm[..., 1].max(), orm[..., 2].mean()))
