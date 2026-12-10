class_name Toast
extends PanelContainer
## aviso curto em baixo ao meio (equipar, trancado, erro…): entra a subir 12 px em 200 ms, fica 1,8 s e sai a descer
## e a desvanecer em 180 ms; fundo escuro próprio para o texto ler-se sobre qualquer ecrã (contraste ≥ 7:1)

static func make(text: String, col := UI.TEXT) -> Toast:
	var t := Toast.new()
	t.add_theme_stylebox_override("panel", _style())
	t.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var l := UI.label(text, "cond", 18, col, HORIZONTAL_ALIGNMENT_CENTER)
	t.add_child(l)
	var w := UI.font("cond").get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, 18).x + 44.0
	t.size = Vector2(clampf(w, 160.0, 640.0), 40)
	return t

static func _style() -> StyleBoxFlat:
	var s := UI.box(Color(0.05, 0.06, 0.085, 0.94), Color(1, 1, 1, 0.14), 1)
	s.content_margin_left = 22; s.content_margin_right = 22; s.content_margin_top = 8; s.content_margin_bottom = 8
	return s

var center_x := -1.0   # centro horizontal pedido (o tamanho final só se sabe depois do 1.º layout)

func play(hold := 1.8) -> void:
	modulate.a = 0.0
	Sfx.play("toast", -12.0)
	if center_x >= 0.0:
		await get_tree().process_frame
		if not is_inside_tree(): return
		position.x = center_x - size.x / 2.0
	var base := position
	var t := Motion.tw(self, "enter")
	t.set_parallel()
	t.tween_property(self, "modulate:a", 1.0, 0.16).set_ease(Tween.EASE_OUT)
	if not Motion.reduced():
		position = base + Vector2(0, 12)
		t.tween_property(self, "position:y", base.y, 0.2).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	t.chain().tween_interval(hold)
	t.chain().tween_property(self, "modulate:a", 0.0, 0.18).set_ease(Tween.EASE_IN)
	if not Motion.reduced(): t.parallel().tween_property(self, "position:y", base.y + 8, 0.18).set_ease(Tween.EASE_IN)
	t.chain().tween_callback(queue_free)
