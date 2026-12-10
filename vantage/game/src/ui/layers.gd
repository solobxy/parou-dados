extends RefCounted
## Desenho adiado por camadas, para juntar draw calls: formas de cor lisa (Tris, uma draw call), depois os ícones
## agrupados por textura (as silhuetas das armas vêm todas de um atlas: uma draw call para todas) e por fim os textos
## agrupados por fonte e tamanho. Serve quando vários widgets que não se sobrepõem desenham cada um fundo + ícone +
## texto: desenhados um a um, cada troca de textura ou fonte partia o lote (a loja chegava às ~250 draw calls).
## `offset` desloca o que se acrescenta (a posição do widget dentro do nó que pinta).

const Tris := preload("res://src/ui/tris.gd")

var solid := Tris.new()
var icons: Array = []      # [textura, destino, origem (Rect2 vazio = inteira), cor]
var texts: Array = []      # [fonte, posição, texto, alinhamento, largura, tamanho, cor]
var offset := Vector2.ZERO

func clear() -> void:
	solid.clear(); icons.clear(); texts.clear()

func rect(r: Rect2, col: Color, filled := true, width := -1.0) -> void:
	r.position += offset
	if filled: solid.rect(r, col)
	elif width >= r.size.x or width >= r.size.y: solid.rect(r.grow(0.5 * width), col)
	else: solid.polyline(PackedVector2Array([r.position, Vector2(r.end.x, r.position.y), r.end, Vector2(r.position.x, r.end.y), r.position]), col, width)

func circle(c: Vector2, r: float, col: Color) -> void:
	solid.circle(c + offset, r, col)

func arc(c: Vector2, r: float, a0: float, a1: float, n: int, col: Color, w := -1.0, aa := false) -> void:
	solid.arc(c + offset, r, a0, a1, n, col, w, aa)

func poly(p: PackedVector2Array, col: Color) -> void:
	var q := PackedVector2Array()
	for v in p: q.append(v + offset)
	solid.poly(q, col)

func texture_rect(t: Texture2D, dst: Rect2, col := Color.WHITE) -> void:
	if t == null: return
	icons.append([t, Rect2(dst.position + offset, dst.size), Rect2(), col])

func texture_rect_region(t: Texture2D, dst: Rect2, src: Rect2, col := Color.WHITE) -> void:
	if t == null: return
	icons.append([t, Rect2(dst.position + offset, dst.size), src, col])

func string(f: Font, p: Vector2, s: String, al: int, w: float, fs: int, col: Color) -> void:
	texts.append([f, p + offset, s, al, w, fs, col])

## pinta tudo no CanvasItem (dentro do _draw dele): formas, ícones por textura, textos por fonte/tamanho
func flush(ci: CanvasItem) -> void:
	solid.flush(ci)
	var items := []
	for it in icons:
		var t: Texture2D = it[0]
		var src: Rect2 = it[2]
		var reg = WeaponAtlas.find(t)
		if reg != null:
			var base: Rect2 = reg[1]
			if src.size == Vector2.ZERO: src = Rect2(Vector2.ZERO, t.get_size())
			items.append([reg[0], it[1], Rect2(base.position + src.position, src.size), it[3]])
		else: items.append(it)
	items.sort_custom(func(a, b): return a[0].get_instance_id() < b[0].get_instance_id())
	for it in items:
		if it[2].size == Vector2.ZERO: ci.draw_texture_rect(it[0], it[1], false, it[3])
		else: ci.draw_texture_rect_region(it[0], it[1], it[2], it[3])
	texts.sort_custom(func(a, b): return a[5] < b[5] if a[0] == b[0] else a[0].get_instance_id() < b[0].get_instance_id())
	for t in texts: ci.draw_string(t[0], t[1], t[2], t[3], t[4], t[5], t[6])
	icons.clear(); texts.clear()

## Atlas das silhuetas das armas (assets/icons/weapons, 256×96): loja, botões das armas, etiquetas da compra.
## Copiadas inteiras com 2 px de orla repetida à volta: o filtro lê os mesmos texels que lia na textura própria.
class WeaponAtlas:
	static var _tex: ImageTexture
	static var _map := {}       # id da textura original -> Rect2 no atlas
	static var _built := false
	static func find(t: Texture2D):
		if not _built: _build()
		if _tex == null or t == null: return null
		var r = _map.get(t.get_instance_id())
		return null if r == null else [_tex, r]
	static func _build() -> void:
		_built = true
		var keys := []
		for w in Data.weapons:
			if w is Dictionary and w.has("key") and ResourceLoader.exists("res://assets/icons/weapons/%s.png" % w.key): keys.append(str(w.key))
		if keys.is_empty(): return
		var imgs := []
		for k in keys:
			var t: Texture2D = Icons.get_icon(k)     # a mesma instância que o resto do jogo usa
			if t == null or t.get_width() == 0: continue
			var im := t.get_image()
			if im == null: continue
			if im.is_compressed(): im.decompress()
			im.convert(Image.FORMAT_RGBA8)
			imgs.append([t, im])
		if imgs.is_empty(): return
		var pad := 2
		var cw := 0; var ch := 0
		for e in imgs: cw = maxi(cw, e[1].get_width()); ch = maxi(ch, e[1].get_height())
		var cols := 4
		var rows := ceili(imgs.size() / float(cols))
		var atlas := Image.create(cols * (cw + pad * 2), rows * (ch + pad * 2), false, Image.FORMAT_RGBA8)
		for i in imgs.size():
			var im: Image = imgs[i][1]
			var o := Vector2i((i % cols) * (cw + pad * 2) + pad, (i / cols) * (ch + pad * 2) + pad)
			var w := im.get_width(); var h := im.get_height()
			atlas.blit_rect(im, Rect2i(0, 0, w, h), o)
			for k in range(1, pad + 1):
				atlas.blit_rect(im, Rect2i(0, 0, w, 1), o + Vector2i(0, -k))
				atlas.blit_rect(im, Rect2i(0, h - 1, w, 1), o + Vector2i(0, h - 1 + k))
				atlas.blit_rect(im, Rect2i(0, 0, 1, h), o + Vector2i(-k, 0))
				atlas.blit_rect(im, Rect2i(w - 1, 0, 1, h), o + Vector2i(w - 1 + k, 0))
			_map[(imgs[i][0] as Texture2D).get_instance_id()] = Rect2(o, Vector2(w, h))
		_tex = ImageTexture.create_from_image(atlas)
