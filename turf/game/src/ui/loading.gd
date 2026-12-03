class_name Loading
extends CanvasLayer
## Loading screen: blurred still of the city behind, big title, rotating tips, a slanted progress bar
## with the percentage and the current step, and a spinning ring while waiting on the network.
## Lives under the root so it survives the switch from the menu to the world.

const K = preload("res://src/ui/kit.gd")
const TIPS := [
	"Cash in your pockets drops when you go down. Bank it at Calder Savings.",
	"Items are only safe in a SafeKeep locker. Everything else is fair game.",
	"Your place stays yours for 15 minutes after you leave. Then it resets.",
	"Plants need water. A grow lamp makes them grow faster.",
	"Some people on the street will call the cops on you. Pick your buyers.",
	"Police can only arrest people who are WANTED — caught in the act.",
	"Miners only mine while you're online. Sell the coins at the bank.",
	"Guns are rare and loud. A bat or a crowbar does the job quietly.",
	"Lockpicking is slow and noisy. The owner gets an alert.",
	"Casinos, shops and the bank are safe zones.",
]

static var inst: Loading

var bar: UIW.Bar
var pct: Label
var step_l: Label
var tip_l: Label
var ring: UIW.Ring
var root: Control
var _shown := 0.0
var _target := 0.0
var _tip_t := 0.0
var _tip_i := 0

## Starts (or reuses) the loading screen. bg: optional still of the scene to blur behind.
static func begin(title: String, sub: String, bg: Texture2D = null) -> Loading:
	if inst and is_instance_valid(inst):
		inst.step(inst._target, sub)
		return inst
	var l := Loading.new()
	l.layer = 50
	inst = l
	l._build(title, sub, bg)
	(Engine.get_main_loop() as SceneTree).root.add_child.call_deferred(l)   # root may be busy during _ready
	return l

## Snapshot of the current frame, with mipmaps so the shader can blur it cheaply.
static func capture(vp: Viewport) -> Texture2D:
	var img := vp.get_texture().get_image()
	if img == null: return null
	img.generate_mipmaps()
	return ImageTexture.create_from_image(img)

static func close_now() -> void:
	if inst and is_instance_valid(inst): inst.queue_free()
	inst = null

func _build(title: String, sub: String, bg: Texture2D) -> void:
	root = Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_STOP
	root.theme = K.theme()
	add_child(root)
	var base := ColorRect.new()
	base.color = K.INK
	base.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.add_child(base)
	if bg:
		var tr := TextureRect.new()
		tr.texture = bg
		tr.set_anchors_preset(Control.PRESET_FULL_RECT)
		tr.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		tr.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		tr.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
		var sh := Shader.new()
		sh.code = "shader_type canvas_item;\nvoid fragment(){ vec3 c = textureLod(TEXTURE, UV, 3.2).rgb; COLOR = vec4(c * 0.55, 1.0); }"
		var sm := ShaderMaterial.new()
		sm.shader = sh
		tr.material = sm
		root.add_child(tr)
	var shade := TextureRect.new()
	shade.set_anchors_preset(Control.PRESET_FULL_RECT)
	var g := Gradient.new()
	g.set_color(0, Color(0.02, 0.025, 0.04, 0.92))
	g.set_color(1, Color(0.02, 0.025, 0.04, 0.25))
	var gt := GradientTexture2D.new()
	gt.gradient = g
	gt.fill_from = Vector2(0, 1)
	gt.fill_to = Vector2(0, 0)
	shade.texture = gt
	shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(shade)
	var logo := K.title("TURF", 54)
	logo.add_theme_color_override("font_color", K.ORANGE)
	logo.position = Vector2(64, 30)
	root.add_child(logo)
	var t := K.title(title, 120)
	t.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	t.position = Vector2(58, -440)
	root.add_child(t)
	tip_l = K.label("", 24, K.TXT2)
	tip_l.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	tip_l.position = Vector2(68, -236)
	tip_l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	tip_l.custom_minimum_size.x = 900
	root.add_child(tip_l)
	var hint := K.tag("Tip", 20, K.ORANGE)
	hint.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	hint.position = Vector2(68, -268)
	root.add_child(hint)
	ring = UIW.Ring.new(46, 5)
	ring.spinning = true
	ring.show_pct = false
	ring.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	ring.position = Vector2(64, -168)
	root.add_child(ring)
	step_l = K.head(sub, 30)
	step_l.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	step_l.position = Vector2(124, -164)
	root.add_child(step_l)
	pct = K.label("0%", 72, K.TXT, K.f_title)
	pct.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	pct.position = Vector2(-330, -200)
	pct.custom_minimum_size.x = 260
	pct.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	root.add_child(pct)
	bar = UIW.Bar.new(100, 16)
	bar.smooth = false
	bar.set_anchors_preset(Control.PRESET_BOTTOM_WIDE)
	bar.offset_left = 64
	bar.offset_right = -64
	bar.offset_top = -104
	bar.offset_bottom = -88
	root.add_child(bar)
	var credit := K.label("feito por dinissousa.pt", 18, K.TXT2, K.f_label)
	credit.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	credit.position = Vector2(-280, -56)
	root.add_child(credit)
	_tip_i = randi() % TIPS.size()
	tip_l.text = TIPS[_tip_i]
	root.modulate.a = 0.0

func _ready() -> void:
	create_tween().tween_property(root, "modulate:a", 1.0, UIW.dur(0.2))

## Moves the bar towards f (0..1) and shows what is happening.
func step(f: float, text := "") -> void:
	_target = maxf(_target, clampf(f, 0.0, 1.0))
	Game.mark("loading %d%%" % (int(_target * 10.0) * 10))     # crash notes: how far loading got
	if text != "": step_l.text = text.to_upper()

func waiting(on: bool) -> void:
	ring.spinning = on
	ring.visible = on

func _process(d: float) -> void:
	_shown = move_toward(_shown, _target, d * maxf(0.6, (_target - _shown) * 4.0))
	bar.value = _shown
	pct.text = "%d%%" % int(floor(_shown * 100.0))
	_tip_t += d
	if _tip_t > 4.5:
		_tip_t = 0.0
		_tip_i = (_tip_i + 1) % TIPS.size()
		var tw := create_tween()
		tw.tween_property(tip_l, "modulate:a", 0.0, 0.2)
		tw.tween_callback(func(): tip_l.text = TIPS[_tip_i])
		tw.tween_property(tip_l, "modulate:a", 1.0, 0.25)

## Fills to 100 %, then fades away.
func finish() -> void:
	if not is_inside_tree(): await tree_entered
	step(1.0, "Ready")
	waiting(false)
	while _shown < 0.999:
		await get_tree().process_frame
	await get_tree().create_timer(0.15).timeout
	var tw := create_tween()
	tw.tween_property(root, "modulate:a", 0.0, UIW.dur(0.35))
	await tw.finished
	if inst == self: inst = null
	queue_free()
