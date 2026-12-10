class_name PartyPanel
extends Control
## Grupo por código (abre ao tocar num lugar livre do PLAY): o teu código para dares aos amigos, entrar no grupo de
## outro com o código dele, sair do grupo. Só o líder põe o grupo na fila; o grupo joga sempre na mesma equipa.

signal closed
var menu: Menu
var code_in: LineEdit
var _busy := false

func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	Net.message.connect(_on_msg)
	_build()
	modulate.a = 0.0
	create_tween().tween_property(self, "modulate:a", 1.0, 0.16)

func _exit_tree() -> void:
	if Net.message.is_connected(_on_msg): Net.message.disconnect(_on_msg)

func _on_msg(m: Dictionary) -> void:
	if m.get("t", "") != "party": return
	_busy = false
	if m.has("error"): Menu.toast(self, str(m.error))
	elif m.get("code") != null and int(m.get("members", []).size()) > 1: Sfx.play("confirm", -6.0)
	_build()

func close() -> void:
	closed.emit()
	var tw := create_tween()
	tw.tween_property(self, "modulate:a", 0.0, 0.14)
	tw.tween_callback(queue_free)

func _gui_input(e: InputEvent) -> void:
	# tocar fora da caixa fecha
	if UI.tap_up(e) and not _box_rect().has_point(get_local_mouse_position()): close()

func _box_rect() -> Rect2:
	var vs := get_viewport_rect().size
	var w := minf(620.0, vs.x - 60.0)
	var h := minf(470.0, vs.y - 40.0)
	return Rect2((vs.x - w) / 2.0, (vs.y - h) / 2.0, w, h)

func _build() -> void:
	var typed := code_in.text if code_in and is_instance_valid(code_in) else ""
	for c in get_children(): c.queue_free()
	var dim := ColorRect.new()
	dim.color = Color(0.02, 0.025, 0.04, 0.82)
	dim.mouse_filter = Control.MOUSE_FILTER_IGNORE
	dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(dim)
	var r := _box_rect()
	var bx := Box.new()
	bx.position = r.position; bx.size = r.size
	add_child(bx)
	var p: Dictionary = menu.party if menu else {}
	var x0 := r.position.x + 32.0
	var y := r.position.y + 26.0
	var hd := UI.label("PARTY", "display", 38, UI.TEXT)
	hd.position = Vector2(x0, y - 6); add_child(hd)
	var xb := W.btn("CLOSE", Vector2(120, 42), false, close)
	xb.position = Vector2(r.end.x - 152, y); add_child(xb)
	y += 60.0
	var cw := r.size.x - 64.0
	if p.is_empty():
		var t := UI.label("Play with friends: make a party code and send it to them, or type a friend's code.", "body", 17, UI.TEXT2)
		t.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		t.position = Vector2(x0, y); t.size = Vector2(cw, 50); add_child(t)
		y += 66.0
		var mk := W.btn("MAKE A PARTY CODE", Vector2(cw, 54), true, func():
			if _busy: return
			_busy = true
			Net.send_json({"t": "party", "op": "create"}))
		mk.position = Vector2(x0, y); add_child(mk)
		y += 78.0
	else:
		var members: Array = p.get("members", [])
		var cap := UI.caps("YOUR PARTY CODE", 13, UI.TEXT3)
		cap.position = Vector2(x0, y); add_child(cap)
		var cd := UI.label(str(p.get("code", "")), "display", 54, UI.ALLY)
		cd.position = Vector2(x0, y + 14); add_child(cd)
		var cp := W.btn("COPY", Vector2(110, 42), false, func():
			DisplayServer.clipboard_set(str(p.get("code", "")))
			Menu.toast(self, "Code copied"))
		cp.position = Vector2(r.end.x - 142, y + 24); add_child(cp)
		y += 90.0
		var lst := UI.caps("IN THE PARTY  %d / %d" % [members.size(), int(p.get("max", 5))], 13, UI.TEXT3)
		lst.position = Vector2(x0, y); add_child(lst)
		y += 22.0
		for i in members.size():
			var mm: Dictionary = members[i]
			var who := str(mm.get("name", "Agent")) + ("  (you)" if i == int(p.get("me", -1)) else "")
			var l := UI.label(who, "cond", 20, UI.TEXT)
			l.position = Vector2(x0, y); l.size = Vector2(cw - 120, 26); add_child(l)
			var tag := UI.label(("LEADER   " if i == int(p.get("leader", 0)) else "") + "LV %d" % int(mm.get("level", 1)), "cond", 15, UI.GOLD if i == int(p.get("leader", 0)) else UI.TEXT3, HORIZONTAL_ALIGNMENT_RIGHT)
			tag.position = Vector2(x0 + cw - 180, y + 3); tag.size = Vector2(180, 22); add_child(tag)
			y += 28.0
		y += 6.0
	# entrar no grupo de outro
	var jc := UI.caps("JOIN A FRIEND", 13, UI.TEXT3)
	jc.position = Vector2(x0, y); add_child(jc)
	y += 20.0
	code_in = UI.text_field("Friend's code", 5, Vector2(cw - 150, 52), 24)
	code_in.text = typed
	code_in.position = Vector2(x0, y); add_child(code_in)
	code_in.text_changed.connect(func(s: String):
		var up := s.to_upper()
		if up != s:
			var cc := code_in.caret_column
			code_in.text = up; code_in.caret_column = cc)
	code_in.text_submitted.connect(func(_s): _join())
	var jb := W.btn("JOIN", Vector2(136, 52), true, _join)
	jb.position = Vector2(x0 + cw - 136, y); add_child(jb)
	y += 68.0
	if not p.is_empty():
		var lv := W.btn("LEAVE PARTY", Vector2(cw, 46), false, func():
			Net.send_json({"t": "party", "op": "leave"})
			if menu: menu.party = {}
			_build())
		lv.position = Vector2(x0, minf(y, r.end.y - 62.0)); add_child(lv)

func _join() -> void:
	var c := code_in.text.strip_edges().to_upper()
	if c.length() != 5:
		Menu.toast(self, "Codes have 5 letters")
		return
	if _busy: return
	_busy = true
	Net.send_json({"t": "party", "op": "join", "code": c})

class Box extends Control:
	func _ready() -> void: mouse_filter = Control.MOUSE_FILTER_IGNORE
	func _draw() -> void:
		var pts := UI.chamfer_points(Rect2(Vector2.ZERO, size), 18, [true, false, true, false])
		draw_colored_polygon(pts, Color(0.05, 0.06, 0.085, 0.98))
		var o := pts.duplicate(); o.append(pts[0])
		draw_polyline(o, Color(1, 1, 1, 0.12), 1.0, true)
		draw_rect(Rect2(0, 0, size.x * 0.4, 3), UI.ALLY)
