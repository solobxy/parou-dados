"""Textures that set the districts apart (ambientCG, CC0), packed for the city shaders.

Walls (texture arrays, one slice per building variant, see assets/city_facade.gdshader):
  wall_brick_{alb,nrm,orm}.png  cream glazed brick (Bricks019), sooty dark brick (Bricks023), orange brick (Bricks016)
  wall_conc_{alb,nrm,orm}.png   architectural concrete panels (Concrete008), cracked render (Concrete022),
                                smooth concrete (Concrete017)
Sidewalks (plain textures):
  G_Granite (PavingStones006, downtown), G_Herring (PavingStones008, midtown), G_Cracked (Concrete021, docks)
ORM = R ambient occlusion, G roughness, B metal (0).
Usage: python3 tools/district_tex.py /path/to/ambientcg-mirrors   (bricks/, concrete/, paving-stones/ checkouts)
"""
import os
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "game", "assets", "city_extra")
SRC = sys.argv[1] if len(sys.argv) > 1 else "/tmp/cc0"

WALLS = {
    "brick": [("bricks", "Bricks019"), ("bricks", "Bricks023"), ("bricks", "Bricks016")],
    "conc": [("concrete", "Concrete008"), ("concrete", "Concrete022"), ("concrete", "Concrete017")],
}
GROUND = {"G_Granite": ("paving-stones", "PavingStones006"), "G_Herring": ("paving-stones", "PavingStones008"),
          "G_Cracked": ("concrete", "Concrete021")}


def maps(repo, name):
    base = os.path.join(SRC, repo, name, "1K-JPG", name + "_1K-JPG_")
    alb = Image.open(base + "Color.jpg").convert("RGB")
    nrm = Image.open(base + "NormalGL.jpg").convert("RGB")
    rough = Image.open(base + "Roughness.jpg").convert("L")
    ao = Image.open(base + "AmbientOcclusion.jpg").convert("L") if os.path.exists(base + "AmbientOcclusion.jpg") \
        else Image.new("L", rough.size, 255)
    orm = Image.merge("RGB", (ao.resize(rough.size), rough, Image.new("L", rough.size, 0)))
    return alb, nrm, orm


def stack(imgs, size):
    out = Image.new("RGB", (size, size * len(imgs)))
    for i, im in enumerate(imgs):
        out.paste(im.resize((size, size), Image.LANCZOS), (0, i * size))
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    for key, layers in WALLS.items():
        a, n, o = zip(*(maps(r, m) for r, m in layers))
        stack(a, 1024).save(os.path.join(OUT, "wall_%s_alb.png" % key), optimize=True)
        stack(n, 512).save(os.path.join(OUT, "wall_%s_nrm.png" % key), optimize=True)
        stack(o, 512).save(os.path.join(OUT, "wall_%s_orm.png" % key), optimize=True)
        print("walls", key, len(layers))
    for out, (r, m) in GROUND.items():
        a, n, o = maps(r, m)
        a.resize((1024, 1024), Image.LANCZOS).save(os.path.join(OUT, out + "_BaseColor.png"), optimize=True)
        n.resize((512, 512), Image.LANCZOS).save(os.path.join(OUT, out + "_Normal.png"), optimize=True)
        print("ground", out)


if __name__ == "__main__":
    main()
