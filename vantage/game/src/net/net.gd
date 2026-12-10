extends Node
## Ligação ao servidor: WebSocket (TLS, pelo Caddy) para mensagens de controlo em JSON e, quando a rede deixa,
## UDP direto para o tempo real (entradas e snapshots). Sem UDP, o tempo real vai pelo WebSocket.

signal message(m: Dictionary)
signal snapshot(buf: PackedByteArray)
signal status_changed(s: String)

const PV := 2
const T_INPUT := 1
const T_SNAP := 2
const T_PING := 3
const T_PONG := 4
const T_BIND := 5
const T_BOUND := 6
const DEFAULT_HOST := "vantage.2-31-13-85.sslip.io"
const DEFAULT_UDP := 7790

var ws := WebSocketPeer.new()
var udp := PacketPeerUDP.new()
var url := ""
var udp_host := ""
var udp_ip := ""
var udp_port := DEFAULT_UDP
var resolve_id := -1
var token := PackedByteArray()
var udp_ok := false
var udp_last := 0.0
var udp_bind_t := 0.0
var state := "offline"
var key := ""
var profile := {}
var welcome := {}
var rtt := 60.0              # ms (média suavizada)
var jitter := 4.0            # ms
var _ping_t := 0.0
var _online_t := -100.0   # quando ficou online (pings rápidos nos primeiros segundos)
var _retry_t := 0.0
var _retry := 0.5
var _ws_state := WebSocketPeer.STATE_CLOSED
var sent_bytes := 0
var recv_bytes := 0
var stats_t := 0.0
var kbps_in := 0.0
var kbps_out := 0.0
var snaps_in := 0
var loss := 0.0
var _last_snap_tick := 0
var _snap_gaps := 0
var _snap_count := 0

func _ready() -> void:
	process_priority = -100
	key = _load_key()
	var server := DEFAULT_HOST
	udp_host = DEFAULT_HOST
	url = "wss://%s/srv/ws" % server
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--server="): url = a.substr(9)
		elif a.begins_with("--udp="):
			var p := a.substr(6).split(":")
			udp_host = p[0]; udp_port = int(p[1])
		elif a.begins_with("--key="): key = a.substr(6)
	ws.inbound_buffer_size = 1 << 20
	ws.outbound_buffer_size = 1 << 18
	connect_server()

func _load_key() -> String:
	var f := FileAccess.open("user://device.key", FileAccess.READ)
	if f:
		var k := f.get_as_text().strip_edges()
		if k.length() >= 32: return k
	var c := Crypto.new()
	var k2 := c.generate_random_bytes(16).hex_encode()
	var w := FileAccess.open("user://device.key", FileAccess.WRITE)
	if w: w.store_string(k2)
	return k2

func _set_state(s: String) -> void:
	if s == state: return
	state = s
	status_changed.emit(s)

func connect_server() -> void:
	ws = WebSocketPeer.new()
	ws.inbound_buffer_size = 1 << 20
	ws.outbound_buffer_size = 1 << 18
	var err := ws.connect_to_url(url)
	_set_state("connecting" if err == OK else "offline")
	udp_ok = false
	token = PackedByteArray()
	if resolve_id < 0 and udp_ip == "":
		if udp_host.is_valid_ip_address(): udp_ip = udp_host
		else: resolve_id = IP.resolve_hostname_queue_item(udp_host, IP.TYPE_IPV4)

func send_json(d: Dictionary) -> void:
	if ws.get_ready_state() != WebSocketPeer.STATE_OPEN: return
	var s := JSON.stringify(d)
	sent_bytes += s.length()
	ws.send_text(s)

func send_realtime(b: PackedByteArray) -> void:
	sent_bytes += b.size()
	if udp_ok and Time.get_ticks_msec() / 1000.0 - udp_last < 1.5:
		var p := PackedByteArray([0x56])
		p.append_array(token)
		p.append_array(b)
		udp.put_packet(p)
	elif ws.get_ready_state() == WebSocketPeer.STATE_OPEN:
		ws.send(b, WebSocketPeer.WRITE_MODE_BINARY)

func using_udp() -> bool:
	return udp_ok and Time.get_ticks_msec() / 1000.0 - udp_last < 1.5

func _process(dt: float) -> void:
	var now := Time.get_ticks_msec() / 1000.0
	# DNS do servidor UDP (sem bloquear)
	if resolve_id >= 0:
		var st := IP.get_resolve_item_status(resolve_id)
		if st == IP.RESOLVER_STATUS_DONE:
			udp_ip = IP.get_resolve_item_address(resolve_id)
			IP.erase_resolve_item(resolve_id); resolve_id = -1
		elif st == IP.RESOLVER_STATUS_ERROR:
			IP.erase_resolve_item(resolve_id); resolve_id = -1
	ws.poll()
	var rs := ws.get_ready_state()
	if rs != _ws_state:
		_ws_state = rs
		if rs == WebSocketPeer.STATE_OPEN:
			_retry = 0.5
			send_json({ "t": "hello", "pv": PV, "key": key, "data": Data.hash, "name": Settings.get_v("name", "") })
		elif rs == WebSocketPeer.STATE_CLOSED:
			_set_state("offline")
			udp_ok = false
			_retry_t = now + _retry
			_retry = minf(_retry * 2.0, 8.0)
	if rs == WebSocketPeer.STATE_CLOSED and now >= _retry_t and _retry_t > 0.0:
		_retry_t = 0.0
		connect_server()
	while rs == WebSocketPeer.STATE_OPEN and ws.get_available_packet_count() > 0:
		var pk := ws.get_packet()
		recv_bytes += pk.size()
		if ws.was_string_packet():
			var m = JSON.parse_string(pk.get_string_from_utf8())
			if m is Dictionary: _on_json(m)
		else:
			_on_binary(pk)
	# UDP
	if token.size() == 8 and udp_ip != "":
		if not udp.is_socket_connected():
			udp.connect_to_host(udp_ip, udp_port)
		if (not udp_ok or now - udp_last > 1.5) and now - udp_bind_t > 0.25:
			udp_bind_t = now
			var p := PackedByteArray([0x56]); p.append_array(token); p.append(T_BIND)
			udp.put_packet(p)
		while udp.get_available_packet_count() > 0:
			var pk := udp.get_packet()
			if pk.size() < 2 or pk[0] != 0x56: continue
			recv_bytes += pk.size()
			udp_last = now
			if pk[1] == T_BOUND:
				udp_ok = true
				continue
			_on_binary(pk.slice(1))
	# ping
	# ping: 4 por segundo durante a partida e nos primeiros 10 s depois de ligar (o RTT e o jitter acertam depressa a
	# folga das entradas e a interpolação); 1 por segundo nos menus. São 5 bytes por ping.
	var ping_iv := 0.25 if (Settings.in_match or now - _online_t < 10.0) else 1.0
	if state == "online" and now - _ping_t > ping_iv:
		_ping_t = now
		var b := PackedByteArray([T_PING, 0, 0, 0, 0])
		b.encode_u32(1, Time.get_ticks_msec() & 0xFFFFFFFF)
		send_realtime(b)
	if now - stats_t >= 1.0:
		var el := now - stats_t
		kbps_in = recv_bytes * 8.0 / 1000.0 / el
		kbps_out = sent_bytes * 8.0 / 1000.0 / el
		recv_bytes = 0; sent_bytes = 0; stats_t = now
		if _snap_count > 0: loss = lerpf(loss, float(_snap_gaps) / float(_snap_count + _snap_gaps), 0.5)
		_snap_gaps = 0; _snap_count = 0

func _on_json(m: Dictionary) -> void:
	match m.get("t", ""):
		"welcome":
			welcome = m
			profile = m.profile
			token = String(m.udp.token).hex_decode()
			udp_port = int(m.udp.port) if udp_host == DEFAULT_HOST else udp_port
			udp_ok = false
			_online_t = Time.get_ticks_msec() / 1000.0
			_set_state("online")
		"profile", "name", "equip", "purchase", "seen", "chroma", "level", "cosbuy", "cosequip":
			if m.has("profile") and m.profile is Dictionary: profile = m.profile
		"pong":
			pass
	message.emit(m)

func _on_binary(b: PackedByteArray) -> void:
	if b.is_empty(): return
	match b[0]:
		T_SNAP:
			snaps_in += 1
			var t := b.decode_u32(1)
			if _last_snap_tick > 0 and t > _last_snap_tick:
				var gap := int(t - _last_snap_tick) / int(Data.cfg.snapshotEvery) - 1
				if gap > 0 and gap < 50: _snap_gaps += gap
			_last_snap_tick = maxi(_last_snap_tick, t)
			_snap_count += 1
			snapshot.emit(b)
		T_PONG:
			var sent := b.decode_u32(1)
			var r := float((Time.get_ticks_msec() & 0xFFFFFFFF) - sent)
			if r >= 0.0 and r < 5000.0:
				jitter = lerpf(jitter, absf(r - rtt), 0.2)
				rtt = r if rtt <= 0.0 else lerpf(rtt, r, 0.25)
