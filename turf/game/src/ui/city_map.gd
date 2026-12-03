class_name CityMap
extends Control
## Phone map drawn from city data: blocks by district (tinted by the crew holding them), buildings, shops
## with labels, my places, me, my courier delivery and (for police) wanted players.

const K = preload("res://src/ui/kit.gd")
const DCOL := {"downtown": Color("2a2f3a"), "midtown": Color("262a33"), "residential": Color("242a2a"), "industrial": Color("2b2a26")}
const SHOP_COL := {"casino": Color("f29a2e"), "bank": Color("9be38f"), "police": Color("4c8dff"), "hospital": Color("e5484d"),
	"lockup": Color("f2c94c"), "growshop": Color("6fbf4a"), "electronics": Color("5ec8f2")}

var pan := Vector2.ZERO
var zoom := 2.2

func _ready() -> void:
	clip_contents = true
	mouse_filter = Control.MOUSE_FILTER_STOP
	gui_input.connect(func(e):
		if e is InputEventScreenDrag or (e is InputEventMouseMotion and e.button_mask & MOUSE_BUTTON_MASK_LEFT):
			pan -= e.relative / zoom
		if e is InputEventMouseButton and e.pressed:
			if e.button_index == MOUSE_BUTTON_WHEEL_UP: zoom = minf(5.0, zoom * 1.15)
			if e.button_index == MOUSE_BUTTON_WHEEL_DOWN: zoom = maxf(1.0, zoom / 1.15))

func _process(_d: float) -> void:
	queue_redraw()

func _draw() -> void:
	var c: City = Game.city
	if c == null: return
	var pl0: Player = Game.world.player
	var sc := zoom
	var centre := Vector2(pl0.global_position.x, pl0.global_position.z) + pan
	var off := size / 2.0 - centre * sc
	var tp := func(x: float, z: float) -> Vector2: return off + Vector2(x, z) * sc
	draw_rect(Rect2(Vector2.ZERO, size), Color("101217"))
	var blink := 0.5 + 0.5 * sin(Time.get_ticks_msec() / 160.0)
	for i in c.data.blocks.size():
		var bl: Dictionary = c.data.blocks[i]
		var r: Array = bl.rect
		var a: Vector2 = tp.call(r[0], r[1])
		var b: Vector2 = tp.call(r[2], r[3])
		draw_rect(Rect2(a, b - a), DCOL.get(bl.district, Color("262a33")))
		# turf: the holding crew's colour, a pulsing edge while it's being taken or fought over
		var t: Dictionary = Game.turf.get("t%02d" % i, {})
		if t.get("g") != null and str(t.get("g", "")) != "":
			var cc := Game.crew_col(str(t.g))
			draw_rect(Rect2(a, b - a), Color(cc, 0.22))
			draw_rect(Rect2(a, b - a), Color(cc, 0.8), false, 2.0)
		if t.get("war", false) or (t.get("cap") != null and str(t.get("cap", "")) != ""):
			var ac := K.BAD if t.get("war", false) else Game.crew_col(str(t.get("cap", "")))
			draw_rect(Rect2(a, b - a), Color(ac, 0.35 + 0.5 * blink), false, 4.0)
	for b in c.data.buildings:
		var col := Color("3a4050")
		var sk: String = b.get("extra", {}).get("shop", "")
		if sk != "": col = SHOP_COL.get(sk, Color("5a6070"))
		var mine := false
		for u in b.units:
			if Game.claim_owner_is_me(u): mine = true
		if mine: col = K.ORANGE
		var w := b.w as float
		var d := b.d as float
		var rot := deg_to_rad(float(b.rot))
		var pts := PackedVector2Array()
		for cc in [Vector2(-w, -d), Vector2(w, -d), Vector2(w, d), Vector2(-w, d)]:
			var v: Vector2 = (cc / 2.0).rotated(-rot)
			pts.append(tp.call(b.x + v.x, b.z + v.y))
		draw_colored_polygon(pts, col)
	var f := K.f_label
	for p in c.data.pois:
		var at: Vector2 = tp.call(p.p[0], p.p[1])
		draw_circle(at, 5, SHOP_COL.get(p.t, Color("c8ccd4")))
		draw_string(f, at + Vector2(-90, -10), p.name.to_upper(), HORIZONTAL_ALIGNMENT_CENTER, 180, 16, Color(1, 1, 1, 0.9))
	var job = Game.me.get("job")
	if job is Dictionary and job.has("to"):
		var at: Vector2 = tp.call(job.to[0], job.to[1])
		draw_circle(at, 9, K.WARN)
		draw_string(f, at + Vector2(12, 6), "DELIVERY", HORIZONTAL_ALIGNMENT_LEFT, -1, 16, K.WARN)
	if Game.me.get("duty", false):
		for id in Game.world.remotes:
			var r: RemotePlayer = Game.world.remotes[id]
			if r.flags & 2: draw_circle(tp.call(r.global_position.x, r.global_position.z), 6, K.BAD)
	var pl: Player = Game.world.player
	var me: Vector2 = tp.call(pl.global_position.x, pl.global_position.z)
	var fwd := Vector2(-sin(pl.yaw), -cos(pl.yaw))
	draw_colored_polygon(PackedVector2Array([me + fwd * 14, me + fwd.rotated(2.5) * 9, me + fwd.rotated(-2.5) * 9]), Color.WHITE)
