# Skin por retextura (Meshy Retexture com os UV originais): o modelo da arma fica igual, só mudam as texturas.
# python3 -I tools/meshy_retex_pack.py <retexturado.glb> <arma> <linha> [--glow]
# -> game/assets/weapons/<arma>_<linha>{.glb (cópia do modelo de origem), _a.png, _orm.png, _n.png}
# ORM: R = máscara de brilho (só com --glow: partes claras e saturadas acendem), G = rugosidade, B = metálico.
# As texturas ficam do mesmo tamanho das da arma de origem (o telemóvel não paga mais memória).
import io, json, os, shutil, struct, sys
import numpy as np
from PIL import Image

src, weapon, line = sys.argv[1], sys.argv[2], sys.argv[3]
glow = "--glow" in sys.argv
here = os.path.dirname(os.path.abspath(__file__))
wdir = os.path.join(here, "..", "game", "assets", "weapons")
key = "%s_%s" % (weapon, line)

def glb_images(path):
    data = open(path, "rb").read()
    magic, ver, length = struct.unpack_from("<III", data, 0)
    assert magic == 0x46546C67, "não é GLB"
    off = 12; js = None; bin_ = b""
    while off < length:
        clen, ctype = struct.unpack_from("<II", data, off); off += 8
        chunk = data[off:off + clen]; off += clen
        if ctype == 0x4E4F534A: js = json.loads(chunk)
        elif ctype == 0x004E4942: bin_ = chunk
    imgs = {}
    for i, im in enumerate(js.get("images", [])):
        bv = js["bufferViews"][im["bufferView"]]
        o = bv.get("byteOffset", 0)
        imgs[i] = Image.open(io.BytesIO(bin_[o:o + bv["byteLength"]]))
    mat = js["materials"][0]
    pbr = mat.get("pbrMetallicRoughness", {})
    tex = lambda t: js["textures"][t["index"]]["source"] if t else None
    return {"base": imgs.get(tex(pbr.get("baseColorTexture"))),
            "mr": imgs.get(tex(pbr.get("metallicRoughnessTexture"))),
            "normal": imgs.get(tex(mat.get("normalTexture")))}

t = glb_images(src)
assert t["base"] is not None, "o GLB não tem textura de cor"
ref = Image.open(os.path.join(wdir, weapon + "_a.png"))
RA = ref.size
RO = Image.open(os.path.join(wdir, weapon + "_orm.png")).size
RN = Image.open(os.path.join(wdir, weapon + "_n.png")).size
alb = t["base"].convert("RGB").resize(RA, Image.LANCZOS)
alb.save(os.path.join(wdir, key + "_a.png"), optimize=True)
if t["mr"] is not None:
    mr = np.asarray(t["mr"].convert("RGB").resize(RO, Image.LANCZOS)).astype(np.float32) / 255.0
    rough, metal = mr[..., 1], mr[..., 2]
else:   # sem PBR: fica com a rugosidade e o metálico da arma de origem
    o = np.asarray(Image.open(os.path.join(wdir, weapon + "_orm.png")).convert("RGB")).astype(np.float32) / 255.0
    rough, metal = o[..., 1], o[..., 2]
em = np.zeros_like(rough)
if glow:
    a = np.asarray(alb.resize(RO, Image.LANCZOS).convert("HSV")).astype(np.float32) / 255.0
    em = np.clip((a[..., 2] - 0.62) / 0.25, 0, 1) * np.clip((a[..., 1] - 0.45) / 0.3, 0, 1)
orm = np.stack([em, rough, metal], 2)
Image.fromarray((orm * 255 + 0.5).astype(np.uint8)).save(os.path.join(wdir, key + "_orm.png"), optimize=True)
if t["normal"] is not None:
    t["normal"].convert("RGB").resize(RN, Image.LANCZOS).save(os.path.join(wdir, key + "_n.png"), optimize=True)
else:
    shutil.copy(os.path.join(wdir, weapon + "_n.png"), os.path.join(wdir, key + "_n.png"))
shutil.copy(os.path.join(wdir, weapon + ".glb"), os.path.join(wdir, key + ".glb"))
print("ok", key, "glow %.1f%%" % (em.mean() * 100))
