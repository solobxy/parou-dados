extends Node
## WebSocket link to the TURF server. act() sends a request and calls back with the reply.

signal connected
signal disconnected(reason: String)
signal msg(m: Dictionary)

var ws: WebSocketPeer
var state := "idle"          # idle, connecting, open, closed
var _rid := 0
var _cbs := {}
var _last_send := 0
var _retry_at := 0.0
var ping_ms := 0

func connect_server() -> void:
	ws = WebSocketPeer.new()
	ws.inbound_buffer_size = 1 << 20
	ws.outbound_buffer_size = 1 << 18
	var err := ws.connect_to_url(Game.server_url())
	state = "connecting" if err == OK else "closed"
	if err != OK: disconnected.emit("Could not reach the server")

func close() -> void:
	if ws: ws.close()
	state = "closed"

func _process(_d: float) -> void:
	if ws == null: return
	ws.poll()
	var s := ws.get_ready_state()
	if s == WebSocketPeer.STATE_OPEN:
		if state != "open":
			state = "open"
			connected.emit()
		while ws.get_available_packet_count() > 0:
			var txt := ws.get_packet().get_string_from_utf8()
			var m = JSON.parse_string(txt)
			if typeof(m) != TYPE_DICTIONARY: continue
			if m.t == "r":
				var id := int(m.get("rid", 0))
				if _cbs.has(id):
					var cb: Callable = _cbs[id]
					_cbs.erase(id)
					if cb.is_valid(): cb.call(m)
				continue
			msg.emit(m)
	elif s == WebSocketPeer.STATE_CLOSED and state != "closed":
		state = "closed"
		_cbs.clear()
		disconnected.emit(ws.get_close_reason() if ws.get_close_reason() != "" else "Connection lost")

func send(o: Dictionary) -> void:
	if state != "open": return
	ws.send_text(JSON.stringify(o))

## Request with a reply. cb receives the reply dictionary ({ok, e, ...}).
func act(t: String, o: Dictionary = {}, cb: Callable = Callable()) -> void:
	if state != "open":
		if cb.is_valid(): cb.call({"ok": false, "e": "Not connected"})
		return
	_rid += 1
	var m := o.duplicate()
	m.t = t
	m.rid = _rid
	if cb.is_valid(): _cbs[_rid] = cb
	send(m)
