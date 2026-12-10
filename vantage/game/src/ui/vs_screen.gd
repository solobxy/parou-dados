class_name VsScreen
extends Control
## Ecrã VS entre a escolha de agentes e a 1.ª ronda (fase "load" do servidor), enquanto o cliente monta o mapa:
## a minha equipa à esquerda e a outra à direita, uma faixa por jogador com o cartão de jogador (arte larga) por trás,
## o retrato do agente, a mestria desse agente, nome, título, agente, nível da conta e rank. Em cima: mapa, modo e
## quem ataca. Em baixo: barra de carregamento até ao fim da fase.

var view: MatchView
var t := 0.0
var _out := -1.0          # a sair (fim da fase): desvanece
var _map_tex: Texture2D

func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	add_to_group("vs_screen")
	_map_tex = Mastery.map_tex(str(Data.map.meta.name))
	Sfx.play("lock", -6.0)

func leave() -> void:
	if _out < 0.0: _out = 0.0

func _process(d: float) -> void:
	t += d
	if _out >= 0.0:
		_out += d
		modulate.a = maxf(0.0, 1.0 - _out / 0.35)
		if _out > 0.35: queue_free()
	queue_redraw()

func _ids(team_i: int) -> Array:
	var ids := []
	for pid in view.roster:
		if int(view.roster[pid].get("team", -1)) == team_i: ids.append(int(pid))
	ids.sort_custom(func(a, b): return (0 if a == view.me else 1) < (0 if b == view.me else 1) or ((a == view.me) == (b == view.me) and a < b))
	return ids

func _draw() -> void:
	var vs := get_viewport_rect().size
	var f := Settings.ui_factor()
	draw_rect(Rect2(Vector2.ZERO, vs), Color(0.025, 0.03, 0.045, 1.0))
	# o mapa por trás, escuro e quase parado
	if _map_tex:
		Mastery.draw_cover(self, _map_tex, Rect2(Vector2.ZERO, vs), 0.5 + 0.02 * sin(t * 0.2), 0.5, Color(0.32, 0.34, 0.4, 1.0))
	# metades na cor de cada equipa, separadas por uma diagonal
	var mid := vs.x / 2.0
	var sk := vs.y * 0.12
	draw_colored_polygon(PackedVector2Array([Vector2(0, 0), Vector2(mid + sk, 0), Vector2(mid - sk, vs.y), Vector2(0, vs.y)]), Color(UI.ALLY, 0.07))
	draw_colored_polygon(PackedVector2Array([Vector2(mid + sk, 0), Vector2(vs.x, 0), Vector2(vs.x, vs.y), Vector2(mid - sk, vs.y)]), Color(UI.ENEMY, 0.07))
	Menu.stripes(self, PackedVector2Array([Vector2(0, 0), Vector2(vs.x, 0), vs, Vector2(0, vs.y)]), vs, t * 18.0, 6, 2.0, Color(1, 1, 1, 0.025))
	# ---- topo: mapa, modo e lados
	var fd := UI.font("display")
	var fc := UI.font("cond")
	var top := 18.0 * f
	var mname := str(Data.map.meta.name).to_upper()
	var mfs := int(40 * f)
	draw_string(fd, Vector2(0, top + mfs * 0.9), mname, HORIZONTAL_ALIGNMENT_CENTER, vs.x, mfs, UI.TEXT)
	var mode := str(view.info.get("mode", "unrated"))
	var sub := str(Menu.mode_info(mode)[0])
	draw_string(fc, Vector2(0, top + mfs * 0.9 + 22 * f), sub, HORIZONTAL_ALIGNMENT_CENTER, vs.x, int(15 * f), UI.TEXT2)
	var me_atk := view.team == view.atk
	var tdm := view.tdm()
	var lx := 28.0 * f
	var side_fs := int(15 * f)
	var dm: bool = view.dm()
	draw_string(fc, Vector2(lx, top + 24 * f), "FREE FOR ALL" if dm else "YOUR TEAM" + ("" if tdm else ("  ·  ATTACKING" if me_atk else "  ·  DEFENDING")), HORIZONTAL_ALIGNMENT_LEFT, vs.x * 0.35, side_fs, UI.ALLY)
	draw_string(fc, Vector2(0, top + 24 * f), "EVERYONE IS AN ENEMY" if dm else ("" if tdm else ("DEFENDING  ·  " if me_atk else "ATTACKING  ·  ")) + "ENEMY TEAM", HORIZONTAL_ALIGNMENT_RIGHT, vs.x - lx, side_fs, UI.ENEMY)
	# ---- faixas dos jogadores
	var y0 := top + mfs + 46.0 * f
	var y1 := vs.y - 56.0 * f
	var mine := _ids(view.team)
	var theirs := _ids(1 - view.team)
	# Deathmatch: todos numa lista (eu primeiro), metade de cada lado; só eu a verde
	if dm:
		var all := mine + theirs
		all.sort_custom(func(a, b): return (0 if a == view.me else 1) < (0 if b == view.me else 1) or ((a == view.me) == (b == view.me) and a < b))
		var h := ceili(all.size() / 2.0)
		mine = all.slice(0, h); theirs = all.slice(h)
	var n := maxi(mine.size(), theirs.size())
	var gap := 8.0 * f
	var rh := minf((y1 - y0 - gap * (n - 1)) / maxf(1.0, n), 128.0 * f)
	var col_w := minf(vs.x * 0.4, rh * 6.2)
	var block := n * rh + (n - 1) * gap
	var yy := y0 + maxf(0.0, (y1 - y0 - block) / 2.0)
	for i in n:
		var ry := yy + i * (rh + gap)
		var k := clampf((t - 0.08 * i) / 0.4, 0.0, 1.0)
		k = 1.0 - pow(1.0 - k, 3.0)
		if i < mine.size(): _row(Rect2(lx - (1.0 - k) * 60.0, ry, col_w, rh), mine[i], true, k, dm and mine[i] != view.me)
		if i < theirs.size(): _row(Rect2(vs.x - lx - col_w + (1.0 - k) * 60.0, ry, col_w, rh), theirs[i], false, k)
	# VS ao centro
	var pop := clampf(t / 0.3, 0.0, 1.0)
	var vfs := int(minf(vs.y * 0.2, (vs.x - 2.0 * (lx + col_w)) * 0.9) * (1.25 - 0.25 * pop))
	if vfs > 20:
		draw_string(fd, Vector2(0, vs.y * 0.5 + vfs * 0.36), "VS", HORIZONTAL_ALIGNMENT_CENTER, vs.x, vfs, Color(UI.TEXT, 0.9 * pop))
	# ---- carregamento
	var total := float(Data.cfg.rounds.get("loadS", 7))
	var left := (view.phase_end - view.server_tick_now()) / view.T
	var prog := clampf(1.0 - left / maxf(0.1, total), 0.0, 1.0)
	var bw := minf(vs.x * 0.36, 520.0 * f)
	var by := vs.y - 26.0 * f
	draw_rect(Rect2(vs.x / 2.0 - bw / 2.0, by, bw, 3.0 * f), Color(1, 1, 1, 0.12))
	draw_rect(Rect2(vs.x / 2.0 - bw / 2.0, by, bw * prog, 3.0 * f), UI.ALLY)
	var dots := ".".repeat(int(t * 2.5) % 4)
	draw_string(fc, Vector2(0, by - 9.0 * f), "LOADING MAP" + dots, HORIZONTAL_ALIGNMENT_CENTER, vs.x, int(14 * f), UI.TEXT2)

## uma faixa: cartão largo por trás, retrato do agente do lado de dentro do ecrã, textos, nível e rank
## foe: do lado esquerdo mas inimigo (Deathmatch)
func _row(r: Rect2, pid: int, mate: bool, a: float, foe := false) -> void:
	var p: Dictionary = view.roster.get(pid, {})
	var ag: Dictionary = Data.agent_by_key.get(str(p.get("agent", "")), {})
	var acol := Color(str(ag.get("color", "#8a93a0")))
	var tcol := UI.ALLY if mate and not foe else UI.ENEMY
	var me := pid == view.me
	var f := Settings.ui_factor()
	var pts := UI.chamfer_points(r, 12.0 * f, [true, false, true, false] if mate else [false, true, false, true])
	# cartão de jogador (arte larga) a cobrir a faixa, com um véu escuro do lado do texto
	var card := Mastery.card_tex(str(p.get("card", "turf")), true)
	if card: Mastery.draw_cover(self, card, r, 0.5, 0.5, Color(1, 1, 1, a))
	var veil := PackedColorArray()
	for v in pts:
		var u := (v.x - r.position.x) / r.size.x
		if not mate: u = 1.0 - u
		veil.append(Color(0.02, 0.025, 0.04, (0.94 - 0.42 * u) * a))
	draw_polygon(pts, veil)
	var o := pts.duplicate(); o.append(pts[0])
	draw_polyline(o, Color(tcol, (0.9 if me else 0.35) * a), 2.0 if me else 1.0, true)
	# retrato do agente (busto) num quadrado do lado de fora
	var ps := r.size.y
	var pr := Rect2(r.position.x, r.position.y, ps, ps) if mate else Rect2(r.end.x - ps, r.position.y, ps, ps)
	draw_rect(pr, Color(acol.darkened(0.55), 0.85 * a))
	if not ag.is_empty(): Mastery.draw_bust(self, str(ag.key), pr.grow(-1), Color(1, 1, 1, a), not mate)
	draw_rect(Rect2(pr.position.x if mate else pr.end.x - 3.0 * f, pr.position.y, 3.0 * f, pr.size.y), Color(tcol, a))
	# mestria do agente escolhido (só jogadores com perfil)
	var ml := int(p.get("ml", 0))
	if ml > 0 and not ag.is_empty():
		var bs := clampf(ps * 0.16, 9.0, 16.0 * f)
		var bc := Vector2(pr.end.x - bs - 4.0, pr.end.y - bs - 4.0) if mate else Vector2(pr.position.x + bs + 4.0, pr.end.y - bs - 4.0)
		Mastery.draw_badge(self, bc, bs, ml, acol)
	# textos
	var fd := UI.font("display")
	var fb := UI.font("bold")
	var fc := UI.font("cond")
	var pad := 14.0 * f
	var tx := pr.end.x + pad if mate else r.position.x + pad
	var tw := r.size.x - ps - pad * 2.0
	var align := HORIZONTAL_ALIGNMENT_LEFT if mate else HORIZONTAL_ALIGNMENT_RIGHT
	var nm := str(p.get("name", "?"))
	var bot := bool(p.get("bot", false))
	var name_fs := int(clampf(ps * 0.25, 13.0, 24.0 * f))
	var cy := r.position.y + r.size.y * 0.5
	var title := Mastery.title_text(str(p.get("title", "")))
	var agn := str(ag.get("name", "")).to_upper()
	# o texto fica do lado do retrato; do outro lado ficam o nível e o rank
	var nmw := tw * 0.7
	if not mate: tx += tw - nmw
	draw_string(fb, Vector2(tx, cy - name_fs * 0.15), nm, align, nmw, UI.fit_size(fb, nm, nmw, name_fs, 11), Color(UI.TEXT, a))
	var line2 := title.to_upper()
	var l2fs := int(clampf(ps * 0.15, 10.0, 15.0 * f))
	if line2 != "": draw_string(fc, Vector2(tx, cy + l2fs * 1.2), line2, align, nmw, l2fs, Color(UI.GOLD, 0.95 * a))
	draw_string(fc, Vector2(tx, cy + l2fs * (2.5 if line2 != "" else 1.3)), agn, align, nmw, l2fs, Color(acol.lerp(UI.TEXT, 0.3), a))
	# nível da conta (placa) e rank do outro lado da faixa
	var lv := int(p.get("lvl", 1))
	var lvs := "LV %d" % lv
	var lfs := int(clampf(ps * 0.15, 10.0, 15.0 * f))
	var lw := fc.get_string_size(lvs, HORIZONTAL_ALIGNMENT_LEFT, -1, lfs).x + 14.0 * f
	var lh := lfs + 8.0 * f
	var lpos := Vector2(r.end.x - lw - 10.0 * f, r.position.y + 8.0 * f) if mate else Vector2(r.position.x + 10.0 * f, r.position.y + 8.0 * f)
	draw_rect(Rect2(lpos, Vector2(lw, lh)), Color(0.02, 0.025, 0.04, 0.8 * a))
	draw_rect(Rect2(lpos, Vector2(lw, lh)), Color(1, 1, 1, 0.25 * a), false, 1.0)
	draw_string(fc, Vector2(lpos.x, lpos.y + lh - 5.0 * f), lvs, HORIZONTAL_ALIGNMENT_CENTER, lw, lfs, Color(UI.TEXT, a))
	var rk := int(p.get("rank", -1))
	var rx := lpos.x + lw / 2.0
	var ry := lpos.y + lh + clampf(ps * 0.22, 10.0, 24.0 * f)
	if bot:
		draw_string(fc, Vector2(lpos.x - 20.0 * f, ry + 4.0 * f), "BOT", HORIZONTAL_ALIGNMENT_CENTER, lw + 40.0 * f, lfs, Color(UI.TEXT3, a))
	elif rk >= 0 and ry + 14.0 * f < r.end.y:
		Mastery.draw_rank(self, Vector2(rx, ry), clampf(ps * 0.3, 14.0, 34.0 * f), rk)
