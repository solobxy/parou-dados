class_name Motion
extends RefCounted
## Movimento da interface, num só sítio para ser igual em todo o lado:
##  - entradas 150–300 ms em ease-out (cúbica), saídas mais curtas em ease-in, nada linear;
##  - interrompível: cada animação mata a anterior do mesmo nó e canal e parte do estado em que ele está;
##  - stagger de 40 ms (nunca mais de 60) entre itens, só na 1.ª entrada;
##  - «Reduce motion» (Definições): só fades curtos, sem deslizar, saltar nem escalar;
##  - «Battery saver»: menus a 30 FPS e sem animações contínuas de fundo (faixas, brilhos a passar, pulsos).

const IN := 0.22        # entrada normal
const OUT := 0.14       # saída
const STAGGER := 0.04

## milissegundos no relógio da interface (ver Sfx.clock)
static func now_ms() -> int:
	return int(Sfx.clock * 1000.0)

static func reduced() -> bool:
	return bool(Settings.get_v("reduce_motion", false))

## animações contínuas (faixas a correr, brilho a passar, pulsos): desligadas com Reduce motion ou Battery saver
static func ambient() -> bool:
	return not reduced() and not bool(Settings.get_v("battery_saver", false))

## relógio para animações contínuas: parado quando não há animações de fundo (o desenho fica fixo e bonito)
static func amb_t(t: float) -> float:
	return t if ambient() else 0.0

## tween novo e único por nó e canal: o anterior morre, a nova parte de onde o nó está (interrompível)
static func tw(n: Node, key := "m") -> Tween:
	var meta := "_tw_" + key
	if n.has_meta(meta):
		var old = n.get_meta(meta)
		if old is Tween and (old as Tween).is_valid(): (old as Tween).kill()
	var t := n.create_tween()
	n.set_meta(meta, t)
	return t

## entrada: aparece e desliza «off» píxeis até ao sítio (Controls posicionados à mão, não dentro de contentores)
static func enter(c: CanvasItem, delay := 0.0, off := Vector2(0, 10), dur := IN) -> void:
	if c == null: return
	var base: Vector2 = c.position
	c.modulate.a = 0.0
	var t := tw(c, "enter").set_parallel()
	t.tween_property(c, "modulate:a", 1.0, dur * 0.8).set_delay(delay).set_ease(Tween.EASE_OUT)
	if not reduced() and off != Vector2.ZERO:
		c.position = base + off
		t.tween_property(c, "position", base, dur).set_delay(delay).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)

## entrada com escala (cartas, cartões, diálogos): de k até 1 a partir do centro
static func pop_in(c: Control, delay := 0.0, k := 0.94, dur := IN) -> void:
	c.pivot_offset = c.size / 2.0
	c.modulate.a = 0.0
	var t := tw(c, "enter").set_parallel()
	t.tween_property(c, "modulate:a", 1.0, dur * 0.7).set_delay(delay).set_ease(Tween.EASE_OUT)
	if not reduced():
		c.scale = Vector2(k, k)
		t.tween_property(c, "scale", Vector2.ONE, dur).set_delay(delay).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_BACK)

## «pulo» de confirmação (comprar, trancar): cresce um pouco e volta com mola
static func pop(c: Control, k := 1.06, dur := 0.26) -> void:
	if reduced(): return
	c.pivot_offset = c.size / 2.0
	var t := tw(c, "press")
	t.tween_property(c, "scale", Vector2(k, k), dur * 0.3).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	t.tween_property(c, "scale", Vector2.ONE, dur * 0.7).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_BACK)

## feedback de toque em qualquer controlo: encolhe 3,5 % ao pousar o dedo e volta com mola ao largar (ou ao sair);
## som de toque ao pousar (snd = "" sem som). Com Reduce motion fica só o som e um clarão breve.
static func press_fx(c: Control, snd := "tap", db := -8.0) -> void:
	if c.has_meta("_press"): return
	c.set_meta("_press", true)
	c.gui_input.connect(func(e: InputEvent):
		if UI.tap_down(e):
			if c is BaseButton and (c as BaseButton).disabled:
				Sfx.play("deny", -12.0)
				return
			if snd != "" and not c.has_meta("press_silent"): Sfx.play(snd, db)
			if reduced():
				c.modulate = Color(1.18, 1.18, 1.18, c.modulate.a)
				tw(c, "press").tween_property(c, "modulate", Color(1, 1, 1, c.modulate.a), 0.18)
				return
			c.pivot_offset = c.size / 2.0
			tw(c, "press").tween_property(c, "scale", Vector2(0.965, 0.965), 0.06).set_ease(Tween.EASE_OUT)
		elif UI.tap_up(e):
			_release(c))
	c.mouse_exited.connect(func(): if c.scale != Vector2.ONE: _release(c))

static func _release(c: Control) -> void:
	if reduced(): return
	tw(c, "press").tween_property(c, "scale", Vector2.ONE, 0.2).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_BACK)

## número a subir (créditos, RR, XP, Prism): chama setter com o valor a cada frame, ease-out, com um tique a cada
## mudança visível (no máximo ~14 por segundo, senão vira ruído)
static func count(owner: Node, from: float, to: float, setter: Callable, dur := 0.6, sound := true) -> void:
	if reduced() or is_equal_approx(from, to) or not owner.is_inside_tree():
		setter.call(to)
		return
	var last := [Time.get_ticks_msec(), int(from)]
	var t := tw(owner, "count")
	t.tween_method(func(v: float):
		setter.call(v)
		var now := Time.get_ticks_msec()
		if sound and int(v) != int(last[1]) and now - int(last[0]) > 70:
			last[0] = now; last[1] = int(v)
			Sfx.play("count", -16.0, 1.0 + clampf((v - from) / maxf(1.0, to - from), 0.0, 1.0) * 0.25, false),
		from, to, dur).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)

## clarão por cima de um controlo (trancar agente, revelar): um retângulo que acende e apaga
static func flash(parent: Control, rect: Rect2, col := Color(1, 1, 1, 0.55), dur := 0.35) -> void:
	var f := ColorRect.new()
	f.color = col
	f.mouse_filter = Control.MOUSE_FILTER_IGNORE
	f.position = rect.position; f.size = rect.size
	parent.add_child(f)
	var t := f.create_tween()
	t.tween_property(f, "modulate:a", 0.0, dur).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_CUBIC)
	t.tween_callback(f.queue_free)

## saída: apaga (e desliza) e liberta o nó
static func leave(c: CanvasItem, off := Vector2(0, 6), dur := OUT) -> void:
	var t := tw(c, "enter").set_parallel()
	t.tween_property(c, "modulate:a", 0.0, dur).set_ease(Tween.EASE_IN)
	if not reduced() and off != Vector2.ZERO:
		t.tween_property(c, "position", c.position + off, dur).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_CUBIC)
	t.chain().tween_callback(c.queue_free)

## desliga a entrada de toques numa árvore (página a sair enquanto desvanece)
static func mute_input(n: Node) -> void:
	if n is Control: (n as Control).mouse_filter = Control.MOUSE_FILTER_IGNORE
	for c in n.get_children(): mute_input(c)
