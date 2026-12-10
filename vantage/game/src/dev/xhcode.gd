extends Node
## Teste: código da mira (copiar → mudar → colar devolve o mesmo) e perfis prontos
func _ready() -> void:
	var S = load("res://src/ui/settings_screen.gd")
	var ok := true
	Settings.set_v("xh_len", 9.0); Settings.set_v("xh_color", "#ff4fd8"); Settings.set_v("xh_outer", true)
	var code: String = S.xh_code()
	Settings.set_v("xh_len", 2.0); Settings.set_v("xh_color", "#ffffff"); Settings.set_v("xh_outer", false)
	if not S.xh_apply_code(code): ok = false; print("XHCODE FAIL apply")
	if float(Settings.get_v("xh_len")) != 9.0 or str(Settings.get_v("xh_color")) != "#ff4fd8" or not bool(Settings.get_v("xh_outer")): ok = false; print("XHCODE FAIL values")
	if S.xh_apply_code("hello"): ok = false; print("XHCODE FAIL accepted junk")
	if S.xh_apply_code("TURF-XH:%%%"): ok = false; print("XHCODE FAIL accepted bad base64")
	for k in S.XH_PRESETS["DEFAULT"]: Settings.set_v(k, S.XH_PRESETS["DEFAULT"][k])
	Settings.set_v("xh_outer", false)
	print("XHCODE OK " + code.substr(0, 40) if ok else "XHCODE FAIL")
	get_tree().quit()
