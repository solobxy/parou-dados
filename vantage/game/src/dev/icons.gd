extends Node
## Teste: gera os ícones (silhueta e a cores) de todas as armas e grava uma folha em /tmp/icons.png.
var t := 0.0
var texs := []

func _ready() -> void:
	for w in Data.weapons:
		texs.append([w.key, Icons.get_icon(w.key), Icons.get_icon(w.key, "", false)])

func _process(d: float) -> void:
	t += d
	if t < 6.0: return
	var img := Image.create(512 * 2, 96 * texs.size(), false, Image.FORMAT_RGBA8)
	img.fill(Color(0.1, 0.11, 0.13))
	var empty := []
	for i in texs.size():
		for j in 2:
			var tx: Texture2D = texs[i][1 + j]
			var im := tx.get_image()
			if im == null or im.is_empty(): empty.append(texs[i][0]); continue
			im.convert(Image.FORMAT_RGBA8)
			var used := im.get_used_rect()
			if used.size.x < 4: empty.append("%s(%s)" % [texs[i][0], "sil" if j == 0 else "col"])
			img.blend_rect(im, Rect2i(Vector2i.ZERO, im.get_size()), Vector2i(j * 512, i * 96))
	img.save_png("/tmp/icons.png")
	print("ICONS ", texs.size(), " vazios: ", empty)
	get_tree().quit()
