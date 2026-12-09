extends Node
## Teste: folha com as variantes de cor (chromas) de todas as skins que as têm — uma linha por skin, a origem e cada
## variante lado a lado (miniaturas a cores, as mesmas da loja e da coleção). Grava /tmp/chromas.png.
## Uso: godot --path . -- --dev=chromas [--only=redline,shogun] [--out=/tmp/x.png]
const CW := 384
const CH := 144
var t := 0.0
var rows := []     # [nome, [texturas]]
var out := "/tmp/chromas.png"

func _ready() -> void:
	var only := []
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--only="): only = a.substr(7).split(",")
		elif a.begins_with("--out="): out = a.substr(6)
	for c in Data.skins.collections:
		var vs: Array = Data.variants_of(c.key)
		if vs.is_empty() or (not only.is_empty() and not only.has(c.key)): continue
		for w in c.weapons:
			var base := "%s:%s" % [c.key, w]
			var texs := [Icons.get_icon(w, base, false, Vector2i(CW, CH))]
			for v in vs: texs.append(Icons.get_icon(w, base + ":" + str(v.id), false, Vector2i(CW, CH)))
			rows.append([base, texs])

func _process(d: float) -> void:
	t += d
	if t < 8.0: return
	var ncol := 1
	for r in rows: ncol = maxi(ncol, (r[1] as Array).size())
	var img := Image.create(CW * ncol, CH * maxi(1, rows.size()), false, Image.FORMAT_RGBA8)
	img.fill(Color(0.07, 0.08, 0.1))
	var empty := []
	for i in rows.size():
		var texs: Array = rows[i][1]
		for j in texs.size():
			var im: Image = (texs[j] as Texture2D).get_image()
			if im == null or im.is_empty(): empty.append("%s#%d" % [rows[i][0], j]); continue
			im.convert(Image.FORMAT_RGBA8)
			img.blend_rect(im, Rect2i(Vector2i.ZERO, im.get_size()), Vector2i(j * CW, i * CH))
	img.save_png(out)
	print("CHROMAS ", rows.size(), " linhas, vazios: ", empty)
	get_tree().quit()
