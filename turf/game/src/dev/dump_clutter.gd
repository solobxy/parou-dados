extends SceneTree
## Writes data/clutter.json (street clutter positions shared by the client and the server).
## godot --headless --path game -s res://src/dev/dump_clutter.gd
## (classes are loaded at run time: naming City / StreetDress here hangs the script compiler on their cycle)
func _init() -> void:
	await process_frame
	var city = load("res://src/world/city.gd").new()
	var sd = load("res://src/world/street_dress.gd")
	city.data = JSON.parse_string(FileAccess.get_file_as_string("res://data/city.json"))
	var pieces: Array = JSON.parse_string(FileAccess.get_file_as_string("res://data/city_pieces.json")).pieces
	var walls: Array = sd.wall_spots(pieces)
	var list: Array = sd.clutter_list(city, city.data, walls)
	var f := FileAccess.open("res://data/clutter.json", FileAccess.WRITE)
	f.store_string(JSON.stringify(list))
	f.close()
	var junk := 0
	for e in list: if sd.SEARCHABLE.has(e[0]): junk += 1
	print("CLUTTER ", list.size(), " searchable ", junk)
	city.free()
	quit()
