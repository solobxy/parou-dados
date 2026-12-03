extends Node
## Global state: catalog, the local player's account (from the server), settings and saved token.

const SERVER_URL := "wss://turf.2-31-13-85.sslip.io/srv/ws"
const PROTO := 4
const CFG := "user://turf.cfg"

var items: Dictionary = {}
var outfits: Dictionary = {}
var cars: Dictionary = {}
var catalog: Dictionary = {}       # the whole items.json (recipes etc.)
var jobs: Dictionary = {}
var me: Dictionary = {}          # last "me" message
var my_id := 0
var token := ""
var name_ := ""
var look := CharKit.default_look("m")
var xp_table: Array = []
var btc := 3000
var btc_hist: Array = []
var claims := {}                 # unit id -> {n, id, open, pl}
var settings := {
	# graphics (preset 0 low, 1 medium, 2 high, 3 ultra, 4 custom)
	"quality": 1, "scale": 0.7, "shadows": 1, "ishadows": 0, "ao": true, "ssao": false, "view": 160.0,
	"fps": 60, "aa": 1, "glow": true, "reflections": false, "show_fps": false, "auto": true,
	# audio
	"master": 1.0, "music": 0.6, "sfx": 0.9, "amb": 0.7,
	# controls
	"sens": 1.0, "invert": false, "btn_size": 1.0, "btn_alpha": 0.85, "vibrate": true,
	# gameplay
	"fov": 75.0, "bob": true, "names": true, "clock24": true, "kmh": true, "motion": 1, "chat": true, "tips": 1,
}
## Graphics presets: render scale, sun shadows, lamp shadows indoors, AA, view distance, glow, reflections.
const PRESETS := [
	{"scale": 0.5, "shadows": 0, "ishadows": 0, "aa": 0, "view": 110.0, "glow": false, "reflections": false, "ao": true},
	{"scale": 0.7, "shadows": 1, "ishadows": 0, "aa": 1, "view": 160.0, "glow": false, "reflections": false, "ao": true},
	{"scale": 0.85, "shadows": 2, "ishadows": 1, "aa": 1, "view": 210.0, "glow": true, "reflections": true, "ao": true},
	{"scale": 1.0, "shadows": 2, "ishadows": 2, "aa": 2, "view": 260.0, "glow": true, "reflections": true, "ao": true},
]
signal settings_changed
var day := {"t0": 0, "len": 1440000, "off": 0}
var test_mode := ""              # TURF_TEST env: automated runs
var city: City
var world: Node

signal me_changed
signal claims_changed(unit: String)
signal crews_changed

var gangs := {}                    # crew id -> {id, name, tag, col, n, blocks}
var turf := {}                     # block id -> {g, p, cap, c, war}

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	var d = JSON.parse_string(FileAccess.get_file_as_string("res://data/items.json"))
	items = d.items
	outfits = d.outfits
	cars = d.cars
	jobs = d.jobs
	catalog = d
	test_mode = OS.get_environment("TURF_TEST")
	if OS.get_environment("TURF_HOUR") != "": hour_override = float(OS.get_environment("TURF_HOUR"))
	_load_cfg()
	_crash_check()
	apply_settings()

func _load_cfg() -> void:
	var c := ConfigFile.new()
	if c.load(CFG) != OK:
		# first run: phones with little memory start on Low (the city and its textures need a lot of it)
		var ram := float(OS.get_memory_info().get("physical", 0)) / 1073741824.0
		if test_mode == "" and ram > 0.0 and ram < 5.5:
			for k in PRESETS[0]: settings[k] = PRESETS[0][k]
			settings.quality = 0
		return
	token = c.get_value("acc", "token", "")
	name_ = c.get_value("acc", "name", "")
	look = CharKit.normalize(c.get_value("acc", "look", look))
	var old_cfg := not c.has_section_key("set", "scale")      # saved by 0.1.x: only had the preset number
	for k in settings: settings[k] = c.get_value("set", k, settings[k])
	settings.ssao = FileAccess.file_exists("user://override.cfg")
	if old_cfg:
		var q := clampi(int(settings.quality), 0, 3)
		settings.quality = q
		for k in PRESETS[q]: settings[k] = PRESETS[q][k]
		settings.auto = true

func set_preset(i: int, manual := true) -> void:
	settings.quality = i
	if manual: settings.auto = false
	if i < PRESETS.size():
		for k in PRESETS[i]: settings[k] = PRESETS[i][k]
	save_cfg()
	apply_settings()

## A single setting changed from the settings screen: graphics edits turn the preset into "Custom".
func set_opt(k: String, v) -> void:
	settings[k] = v
	if k in ["scale", "shadows", "ishadows", "aa", "view", "glow", "reflections", "ao"]:
		settings.quality = 4
		settings.auto = false
	save_cfg()
	apply_settings()

func apply_settings() -> void:
	_buses()
	for b in [["Master", "master"], ["Music", "music"], ["SFX", "sfx"], ["Ambience", "amb"]]:
		var i := AudioServer.get_bus_index(b[0])
		var v: float = float(settings[b[1]])
		AudioServer.set_bus_volume_db(i, linear_to_db(maxf(v, 0.0001)))
		AudioServer.set_bus_mute(i, v <= 0.001)
	Engine.max_fps = int(settings.fps)
	if is_instance_valid(world) and world.has_method("apply_quality"): world.apply_quality()
	settings_changed.emit()

func _buses() -> void:
	for n in ["Music", "SFX", "Ambience"]:
		if AudioServer.get_bus_index(n) == -1:
			AudioServer.add_bus()
			var i := AudioServer.bus_count - 1
			AudioServer.set_bus_name(i, n)
			AudioServer.set_bus_send(i, "Master")

## Full SSAO/SSIL need the Forward+ renderer, chosen at startup through user://override.cfg
## (application/config/project_settings_override). Takes effect after a restart.
func set_full_ao(on: bool) -> void:
	if on:
		var f := FileAccess.open("user://override.cfg", FileAccess.WRITE)
		f.store_string('[rendering]\nrenderer/rendering_method="forward_plus"\nrenderer/rendering_method.mobile="forward_plus"\n')
		f.close()
	elif FileAccess.file_exists("user://override.cfg"):
		DirAccess.remove_absolute(ProjectSettings.globalize_path("user://override.cfg"))
	var now := RenderingServer.get_current_rendering_method() == "forward_plus"
	if on != now and is_instance_valid(world) and world.get("hud"):
		world.hud.toast("Close and reopen TURF to apply", "info")

## Short phone vibration (if enabled).
func buzz(ms := 40) -> void:
	if settings.vibrate and OS.has_feature("mobile"): Input.vibrate_handheld(ms)

func save_cfg() -> void:
	var c := ConfigFile.new()
	c.set_value("acc", "token", token)
	c.set_value("acc", "name", name_)
	c.set_value("acc", "look", look)
	for k in settings: c.set_value("set", k, settings[k])
	c.save(CFG)

func server_url() -> String:
	var e := OS.get_environment("TURF_SERVER")
	return e if e != "" else SERVER_URL

func item(k: String) -> Dictionary:
	return items.get(k, {"name": k.capitalize(), "cat": "misc"})

func inv_count(k: String) -> int:
	return int(me.get("inv", {}).get(k, 0))

func level() -> int:
	return int(me.get("lvl", 1))

func xp_progress() -> float:
	var l := level()
	if xp_table.size() <= l + 1: return 0.0
	var a: float = xp_table[l]
	var b: float = xp_table[l + 1]
	return clampf((float(me.get("xp", 0)) - a) / maxf(1.0, b - a), 0.0, 1.0)

## "$12,450"
static func money(v) -> String:
	var n := int(v)
	var neg := n < 0
	var s := str(absi(n))
	var out := ""
	while s.length() > 3:
		out = "," + s.substr(s.length() - 3) + out
		s = s.substr(0, s.length() - 3)
	return ("-$" if neg else "$") + s + out

## time of day in hours (0..24), synced to the server's cycle
var hour_override := -1.0
func hour() -> float:
	if hour_override >= 0.0: return hour_override
	if day.len <= 0: return 12.0
	var now_ms: float = Time.get_unix_time_from_system() * 1000.0 + day.off
	var f: float = fmod(now_ms - float(day.t0), float(day.len)) / float(day.len)
	return fmod(f * 24.0 + 8.0, 24.0)   # cycle starts at 08:00

func unit(uid: String) -> Dictionary:
	return city.units.get(uid, {}) if city else {}

func claim_owner_is_me(uid: String) -> bool:
	return claims.has(uid) and int(claims[uid].get("id", 0)) == my_id

## Android back button / back gesture: closes what is open, never drops you out of the game by accident.
func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_GO_BACK_REQUEST: go_back()
	elif what == NOTIFICATION_PREDELETE or what == NOTIFICATION_WM_CLOSE_REQUEST:
		_write_run(true)
		CharKit.finish()
	# in the background Android may close the app to free memory: that isn't a crash
	elif what == NOTIFICATION_APPLICATION_PAUSED: _write_run(true)
	elif what == NOTIFICATION_APPLICATION_RESUMED: _write_run(false)

# --- crash reports ---------------------------------------------------------------------------------------------
# The phone notes how far it got (stage, memory, graphics) in user://run.json. If the last run didn't close
# cleanly, the next start sends that note, the device and the end of the last log to the server (/srv/crash),
# and lowers the graphics one step so the game gets in this time.
const RUN := "user://run.json"
var _stage := ""
var _run_t := 0.0
var crashed_last := ""          # where the last run died ("" = it closed fine)
var graphics_lowered := ""      # what the crash recovery changed, for the notice on the title screen

func mark(stage: String) -> void:
	if stage == _stage: return
	_stage = stage
	_write_run(false)

func _write_run(clean: bool) -> void:
	if test_mode != "" and OS.get_environment("TURF_CRASHTEST") == "": return
	var f := FileAccess.open(RUN, FileAccess.WRITE)
	if f == null: return
	var where := ""
	if is_instance_valid(world) and world.has_method("_where"): where = world._where()
	f.store_string(JSON.stringify({"v": str(ProjectSettings.get_setting("application/config/version", "")), "stage": _stage, "where": where, "clean": clean,
		"t": int(Time.get_unix_time_from_system()), "mem": roundi(OS.get_static_memory_usage() / 1048576.0),
		"vmem": roundi(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1048576.0), "q": int(settings.quality), "sc": float(settings.scale)}))
	f.flush()

func _process(d: float) -> void:
	# in the world: refresh the note every 20 s (memory grows as the city streams in)
	if _stage.begins_with("world"):
		_run_t += d
		if _run_t >= 20.0:
			_run_t = 0.0
			_write_run(false)

func _crash_check() -> void:
	if test_mode != "" and OS.get_environment("TURF_CRASHTEST") == "": return
	if FileAccess.file_exists(RUN):
		var prev = JSON.parse_string(FileAccess.get_file_as_string(RUN))
		if prev is Dictionary and not bool(prev.get("clean", true)) and str(prev.get("stage", "")) != "":
			crashed_last = str(prev.stage)
			_safer_graphics()
			_send_crash(prev)
	mark("boot")

## One step down: Ultra → High → Medium → Low → Low with fewer pixels and a shorter view.
func _safer_graphics() -> void:
	var q := int(settings.quality)
	if q >= 1 and q <= 3:
		set_preset(q - 1, false)
		graphics_lowered = ["Low", "Medium", "High"][q - 1]
	elif q == 4:
		set_preset(0, false)
		graphics_lowered = "Low"
	elif float(settings.scale) > 0.41:
		settings.scale = 0.4
		settings.view = 90.0
		save_cfg()
		graphics_lowered = "Low, fewer pixels"

func _send_crash(prev: Dictionary) -> void:
	var url := server_url().replace("wss://", "https://").replace("ws://", "http://")
	url = url.substr(0, url.rfind("/")) + "/crash"
	var scr := DisplayServer.screen_get_size()
	var mem: Dictionary = OS.get_memory_info()
	var body := JSON.stringify({"v": str(ProjectSettings.get_setting("application/config/version", "")), "last": prev,
		"dev": OS.get_model_name(), "gpu": RenderingServer.get_video_adapter_name(), "os": "%s %s" % [OS.get_name(), OS.get_version()],
		"ram": snappedf(float(mem.get("physical", 0)) / 1073741824.0, 0.1), "scr": "%dx%d" % [scr.x, scr.y], "log": _last_log()})
	var h := HTTPRequest.new()
	h.timeout = 20.0
	add_child(h)
	h.request_completed.connect(func(_r, _c, _h, _b): h.queue_free())
	h.request(url, PackedStringArray(["content-type: application/json"]), HTTPClient.METHOD_POST, body)

## The end of the previous run's log (Godot renames it when a new run starts).
func _last_log() -> String:
	var dir := DirAccess.open("user://logs")
	if dir == null: return ""
	var best := ""
	var best_t := 0
	for f in dir.get_files():
		if f == "godot.log" or not f.ends_with(".log"): continue
		var t := FileAccess.get_modified_time("user://logs/" + f)
		if t > best_t:
			best_t = t
			best = f
	if best == "": return ""
	var s := FileAccess.get_file_as_string("user://logs/" + best)
	return s.substr(maxi(0, s.length() - 7000))

func go_back() -> void:
	if is_instance_valid(world) and world.is_inside_tree():
		world.hud.go_back()
		return
	var m := get_tree().current_scene
	if m and m.has_method("go_back") and m.go_back(): return
	quit_clean()

## Quit without leaving a background city build waiting on a main loop that has stopped.
func quit_clean(code := 0) -> void:
	_write_run(true)
	if is_instance_valid(city): await city.drain()
	CharKit.finish()
	get_tree().quit(code)

## Crews and turf ---------------------------------------------------------------------------------------
## What reaching level lv opens up, by name (for the level-up banner).
func unlocks_at(lv: int) -> PackedStringArray:
	var out := PackedStringArray()
	for k in items:
		var it: Dictionary = items[k]
		var need := int(it.get("lvl", (it.get("grow", {}) as Dictionary).get("lvl", 0)))
		if need == lv and (it.has("price") or it.has("grow")): out.append(str(it.get("name", k)))
	for k in cars:
		if int(cars[k].get("lvl", 0)) == lv and not cars[k].get("police", false): out.append(str(cars[k].name))
	for k in jobs:
		if int(jobs[k].get("lvl", 0)) == lv: out.append(str(jobs[k].name) + " job")
	var cat: Dictionary = catalog
	for k in cat.get("recipes", {}):
		var rc: Dictionary = cat.recipes[k]
		if int(rc.get("lvl", 0)) == lv: out.append("craft " + str(item(k).get("name", k)))
	for k in cat.get("wear", {}):
		if int(cat.wear[k].get("lvl", 0)) == lv: out.append(str(cat.wear[k].get("name", k)))
	if lv == 5: out.append("crews")
	return out

func my_gang() -> String:
	var g = me.get("gang")
	return str(g.id) if g is Dictionary else ""

func crew_col(gid: String) -> Color:
	var g: Dictionary = gangs.get(gid, {})
	return UIKit.CREW[clampi(int(g.get("col", 0)), 0, UIKit.CREW.size() - 1)] if not g.is_empty() else Color.WHITE

func crew_tag(gid: String) -> String:
	return str(gangs.get(gid, {}).get("tag", ""))

## The city block (turf) at a position, or {}.
func block_at(p: Vector3) -> Dictionary:
	if city == null: return {}
	var blocks: Array = city.data.blocks
	for i in blocks.size():
		var r: Array = blocks[i].rect
		if p.x >= r[0] and p.x <= r[2] and p.z >= r[1] and p.z <= r[3]:
			return {"id": "t%02d" % i, "district": blocks[i].district, "rect": r}
	return {}

func set_gangs(list: Array) -> void:
	gangs.clear()
	for g in list: gangs[str(g.id)] = g
	crews_changed.emit()

func set_turf(list: Array) -> void:
	for t in list: turf[str(t.b)] = t
	crews_changed.emit()
