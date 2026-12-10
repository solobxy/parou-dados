class_name HudEditor
extends CanvasLayer
## Editor da disposição dos botões táteis (como o «Custom Layout» dos FPS mobile): arrastar cada botão,
## mudar o tamanho com − / +, repor o padrão, cancelar ou guardar. Guarda em fração do ecrã, por isso
## a mesma disposição serve em qualquer telemóvel ou tablet.

signal closed

var tc: TouchControls
var bar: Control
var name_lbl: Label
var size_lbl: Label
var warn: Label

## 3 dedos: disparo esquerdo no canto de cima à esquerda (indicador), saltar e agachar em cima à direita; fração do ecrã
const PRESET_3 := {
	"fire_l": [0.09, 0.30, 1.2], "jump": [0.93, 0.40, 1.0], "crouch": [0.85, 0.47, 1.0],
	"ads": [0.80, 0.80, 1.05], "reload": [0.95, 0.56, 1.0],
}

func _ready() -> void:
	layer = 120
	var vs := get_viewport().get_visible_rect().size
	var bg := ColorRect.new()
	bg.color = Color(0.13, 0.15, 0.18)
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	bg.mouse_filter = Control.MOUSE_FILTER_STOP   # nada passa para as definições por baixo
	add_child(bg)
	tc = TouchControls.new()
	tc.edit = true
	tc.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(tc)
	tc.selected.connect(func(_id): _refresh())
	# barra ao centro em cima (é onde há menos botões em todas as proporções)
	bar = PanelContainer.new()
	var sb := UI.box(Color(0.03, 0.04, 0.06, 0.94), Color(1, 1, 1, 0.12), 1)
	sb.content_margin_left = 14; sb.content_margin_right = 8; sb.content_margin_top = 6; sb.content_margin_bottom = 6
	bar.add_theme_stylebox_override("panel", sb)
	add_child(bar)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 8)
	bar.add_child(row)
	var info := VBoxContainer.new()
	info.custom_minimum_size = Vector2(170, 0)
	info.add_theme_constant_override("separation", 0)
	row.add_child(info)
	name_lbl = UI.label("TAP A BUTTON", "cond", 18, UI.TEXT)
	info.add_child(name_lbl)
	size_lbl = UI.label("then drag it", "cond", 14, UI.TEXT3)
	info.add_child(size_lbl)
	row.add_child(W.btn("−", Vector2(56, 50), false, func(): tc.scale_sel(1.0 / 1.1); _refresh()))
	row.add_child(W.btn("+", Vector2(56, 50), false, func(): tc.scale_sel(1.1); _refresh()))
	# predefinições por número de dedos (como no Valorant Mobile): 2 dedos = só os polegares (a de fábrica);
	# 3 dedos = o indicador esquerdo dispara e salta em cima, o polegar direito fica para mira e habilidades
	row.add_child(W.btn("2 FINGERS", Vector2(118, 50), false, func():
		tc.sel = ""
		tc._layout(false)
		_refresh()))
	row.add_child(W.btn("3 FINGERS", Vector2(118, 50), false, func():
		tc.sel = ""
		tc._layout(false)
		tc.apply_layout(PRESET_3)
		_refresh()))
	row.add_child(W.btn("RESET", Vector2(96, 50), false, func():
		tc.sel = ""
		tc._layout(false)
		_refresh()))
	row.add_child(W.btn("CANCEL", Vector2(104, 50), false, _close))
	row.add_child(W.btn("SAVE", Vector2(96, 50), true, _save))
	warn = UI.label("", "cond", 14, UI.ENEMY)
	add_child(warn)
	await get_tree().process_frame
	_place()
	get_viewport().size_changed.connect(_place)
	_refresh()

func _process(_d: float) -> void:
	if Engine.get_frames_drawn() % 8 == 0: _refresh()

func _place() -> void:
	var vs := get_viewport().get_visible_rect().size
	bar.reset_size()
	var bs := bar.get_combined_minimum_size()
	bar.position = Vector2(round((vs.x - bs.x) / 2.0), 12)
	bar.size = bs
	warn.position = Vector2(bar.position.x, bar.position.y + bs.y + 4)
	tc.ui_rects = [Rect2(bar.position, bs).grow(4)]

func _refresh() -> void:
	if tc.sel == "":
		name_lbl.text = "TAP A BUTTON"
		size_lbl.text = "then drag it"
	else:
		name_lbl.text = str(TouchControls.NAMES.get(tc.sel, tc.sel)).to_upper()
		size_lbl.text = "Size %d%%" % roundi(tc.sel_scale() * 100.0)
	var bad := tc.overlaps()
	warn.text = "" if bad.is_empty() else "Red buttons overlap: a tap could hit both"
	tc.queue_redraw()

func _save() -> void:
	Settings.set_v("layout", tc.layout_dict())
	Sfx.play("confirm", -10.0)
	_close()

func _close() -> void:
	closed.emit()
	queue_free()
