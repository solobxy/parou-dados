extends Node
## Global state: catalog, the local player's account (from the server), settings and saved token.

const SERVER_URL := "wss://turf.2-31-13-85.sslip.io/srv/ws"
const PROTO := 3
const CFG := "user://turf.cfg"

var items: Dictionary = {}
var outfits: Dictionary = {}
var cars: Dictionary = {}
var jobs: Dictionary = {}
var me: Dictionary = {}          # last "me" message
var my_id := 0
var token := ""
var name_ := ""
var look := {"skin": "humanMaleA", "h": 1.0}
var xp_table: Array = []
var btc := 3000
var btc_hist: Array = []
var claims := {}                 # unit id -> {n, id, open, pl}
var settings := {"sens": 1.0, "music": 0.6, "sfx": 0.9, "quality": 1, "fov": 75.0, "invert": false}
var day := {"t0": 0, "len": 1440000, "off": 0}
var test_mode := ""              # TURF_TEST env: automated runs
var city: City
var world: Node

signal me_changed
signal claims_changed(unit: String)

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	var d = JSON.parse_string(FileAccess.get_file_as_string("res://data/items.json"))
	items = d.items
	outfits = d.outfits
	cars = d.cars
	jobs = d.jobs
	test_mode = OS.get_environment("TURF_TEST")
	if OS.get_environment("TURF_HOUR") != "": hour_override = float(OS.get_environment("TURF_HOUR"))
	_load_cfg()

func _load_cfg() -> void:
	var c := ConfigFile.new()
	if c.load(CFG) != OK: return
	token = c.get_value("acc", "token", "")
	name_ = c.get_value("acc", "name", "")
	look = c.get_value("acc", "look", look)
	for k in settings: settings[k] = c.get_value("set", k, settings[k])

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
