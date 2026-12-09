extends Node
## Teste: títulos especiais antes da ronda (MATCH POINT / LAST ROUND BEFORE SWAP)
func _ready() -> void:
	var H = load("res://src/ui/hud.gd")
	var cases := [[1, [0, 0], ""], [12, [6, 5], "LAST ROUND BEFORE SWAP"], [13, [7, 5], ""], [20, [12, 7], "MATCH POINT"],
		[24, [12, 11], "MATCH POINT"], [25, [12, 12], "MATCH POINT"], [12, [12, 0], "MATCH POINT"]]
	var ok := true
	for c in cases:
		var got: String = H.round_title(c[0], c[1], 13, 12)
		if got != c[2]: ok = false; print("ROUNDTITLE FAIL ", c, " got ", got)
	print("ROUNDTITLE OK" if ok else "ROUNDTITLE FAIL")
	get_tree().quit()
