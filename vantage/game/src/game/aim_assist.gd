class_name AimAssist
extends RefCounted
## Assistência de mira para ecrã tátil (como nos FPS de telemóvel: CODM, Valorant Mobile, Standoff):
## - travão: a mira abranda quando passa por cima de um inimigo (fica mais fácil parar nele)
## - seguir: enquanto o jogador está a apontar, a disparar ou a andar, a mira acompanha o movimento do inimigo
##   à frente dela (compensa o ADAD dele e o nosso próprio movimento)
## - puxar (aim lock): a disparar, a fazer mira (ADS) ou a mexer na mira, a mira desliza para o peito do inimigo
##   que já está perto dela; ao entrar em ADS com um inimigo perto, encaixa quase logo nele
## Nunca puxa para um inimigo longe da mira, não atravessa paredes nem fumos, e desliga quando o jogador está cego.
## Com a mira feita (ADS) a bolha fica um pouco maior (ADS_GROW).
## Força nas definições: 0 desligada, 1 leve, 2 forte (por defeito).

## por nível: [travão (fração da sensibilidade tirada), seguir (fração do movimento do alvo), puxar (1/s),
##             ângulo do encaixe ao fazer ADS (graus), altura do ponto de mira (m acima dos pés)]
# (10/12, pedido do Dinis: um pouco mais forte) travão 0,6 → 0,66, seguir 0,85 → 0,9, puxar 7 → 8,5/s, encaixe 11° → 12,5°,
# bolha 1,3 → 1,5 m e raio mínimo 4° → 4,6°. Continua a não ser um encaixe: só puxa um pouco por frame e nunca de longe.
# (13/12, pedido do Dinis: a assistência estava fraca e não puxava bem para o alvo) forte: travão 0,66 → 0,8,
# seguir 0,9 → 0,95, puxar 8,5 → 13/s, encaixe do ADS 12,5° → 14°, bolha 1,5 → 1,8 m, raio mínimo 4,6° → 5,5°;
# leve sobe na mesma proporção. O puxar passa a atuar também enquanto se anda sem mexer na mira (mais suave),
# e em ADS a bolha fica 25% maior. Continua sem saltar para o alvo, sem puxar de longe nem através de paredes/fumo,
# e o ponto de mira continua no peito (1,32 m), não na cabeça.
# (13/12, pedido do Dinis) o ponto de mira passa a ser a cabeça ou o peito, o que estiver mais perto da mira
# (ângulo da mira a cada ponto); com margem de HEAD_STICK para não tremer na fronteira entre os dois.
const STR := [[0.0, 0.0, 0.0, 0.0, 1.15], [0.62, 0.75, 6.5, 9.0, 1.2], [0.8, 0.95, 13.0, 14.0, 1.32]]
const BUBBLE := 1.8       # metros à volta do corpo do inimigo onde a assistência atua
const MIN_DEG := 5.5      # raio mínimo em graus (alvos longe)
const ADS_GROW := 1.25    # em ADS a bolha cresce esta fração
const WALK_PULL := 0.45   # fração do puxar quando só se anda (sem mexer na mira, disparar ou ADS)
const HEAD_Y := 1.64      # centro da cabeça (hitbox da cabeça 1,48–1,80 m), menos 0,35 × agachado
const HEAD_STICK := 0.8   # histerese: a outra parte só ganha se estiver mais perto por esta fração do ângulo cabeça–peito
const MAX_DIST := 60.0
const ACTIVE_S := 0.3     # o jogador mexeu na mira há menos disto: está a apontar
const SNAP_S := 0.18      # duração do encaixe ao entrar em ADS
const SNAP_RATE := 22.0   # rapidez do encaixe (1/s)

var friction := 1.0       # multiplicador da sensibilidade neste frame (lido pelo toque)
## disparo inteligente (Valorant Mobile «smart firing»): segundos seguidos com a mira EM CIMA do corpo de um inimigo
## visível (não a bolha da assistência). MatchView dispara sozinho a partir de SMART_DELAY.
var on_body_t := 0.0
const SMART_DELAY := 0.07
const BODY_R := 0.33      # meia-largura do corpo (m) para contar «em cima»
var look_t := 99.0        # segundos desde o último movimento de mira feito pelo jogador
var _tgt := -1
var _last_dir := Vector2.ZERO   # yaw/pitch da direção ao alvo no frame anterior
var _zoom_prev := 0
var _snap_t := 0.0
var on_head := false       # o ponto de mira atual é a cabeça (lido pelos testes)
var _head_pid := -1

func touched() -> void:
	look_t = 0.0

## devolve a correção (yaw, pitch) em radianos para este frame
func update(view: Node, eye: Vector3, d: float) -> Vector2:
	look_t += d
	friction = 1.0
	var lvl := clampi(int(Settings.get_v("aim_assist", 2)), 0, 2)
	var zoom := 0
	if "st" in view and view.st != null and Data.weapon(view.st.inv[view.st.slot]).has("ads"): zoom = int(view.st.zoom)
	if zoom > 0 and _zoom_prev == 0: _snap_t = SNAP_S   # entrou em ADS agora
	_zoom_prev = zoom
	_snap_t = maxf(0.0, _snap_t - d)
	var on_body := false
	if lvl == 0 or view.hud.is_blind() or not (view.phase in ["live", "planted", "buy"]):
		_tgt = -1
		_head_pid = -1
		on_head = false
		on_body_t = 0.0
		return Vector2.ZERO
	# o alvo é escolhido pelo que está debaixo da mira NO ECRÃ: a câmara inclui o recuo na vista (recoil_view), que é para
	# onde as balas vão. O «puxar» mais abaixo continua a corrigir a pontaria crua (yaw/pitch), por isso a assistência
	# nunca compensa o recuo sozinha: na rajada a vista sobe e o jogador tem de puxar para baixo, como no Valorant.
	var vy: float = view.yaw
	var vp: float = view.pitch
	if "recoil_view" in view:
		vy += float(view.recoil_view.x); vp += float(view.recoil_view.y)
	var fwd := Vector3(-sin(vy) * cos(vp), sin(vp), -cos(vy) * cos(vp))
	var best := -1
	var best_a := 1e9
	var best_dir := Vector2.ZERO
	var best_r := 0.0
	var best_head := false
	for pid in view.remotes:
		if view.is_mate(pid): continue
		var rp = view.remotes[pid]   # RemotePlayer (sem tipo para o teste poder usar um falso)
		if not rp.alive or not rp.visible: continue
		var dk := 0.35 * float(rp.duck)
		var chest: Vector3 = rp.global_position + Vector3(0, float(STR[lvl][4]) - dk, 0)
		var hp: Vector3 = rp.global_position + Vector3(0, HEAD_Y - dk, 0)
		var vc := chest - eye
		var vh := hp - eye
		var dist := vc.length()
		if dist > MAX_DIST or dist < 0.5: continue
		var a_chest := rad_to_deg(fwd.angle_to(vc))
		var a_head := rad_to_deg(fwd.angle_to(vh))
		# cabeça ou peito: o mais perto da mira; a escolha anterior deste inimigo aguenta uma margem (histerese)
		var use_head := a_head < a_chest
		if pid == _head_pid:
			var marg := HEAD_STICK * rad_to_deg(vc.angle_to(vh))
			use_head = (a_head < a_chest + marg) if on_head else (a_head + marg < a_chest)
		var c: Vector3 = hp if use_head else chest
		var v := c - eye
		var a := a_head if use_head else a_chest
		var r := maxf(MIN_DEG, rad_to_deg(atan2(BUBBLE, dist)))
		if zoom > 0: r *= ADS_GROW   # com a mira feita a assistência apanha um pouco mais à volta
		if _snap_t > 0.0: r = maxf(r, float(STR[lvl][3]))   # no encaixe do ADS a bolha é maior
		# disparo inteligente: a mira está dentro da silhueta (cabeça aos joelhos) e há linha de vista
		if not on_body and Data.world.clear(eye.x, eye.y, eye.z, c.x, c.y, c.z) and (view.abil == null or not view.abil.blocks_view(eye, c)):
			var side := rad_to_deg(atan2(BODY_R, dist))
			var feet: Vector3 = rp.global_position + Vector3(0, 0.45, 0)
			var head: Vector3 = rp.global_position + Vector3(0, 1.75 - 0.35 * float(rp.duck), 0)
			var hz := (feet - eye).normalized(); var hh := (head - eye).normalized()
			var yaw_ok := absf(rad_to_deg(Vector2(fwd.x, fwd.z).angle_to(Vector2(v.x, v.z)))) < side
			var pf := asin(clampf(fwd.y, -1.0, 1.0))
			if yaw_ok and pf >= asin(hz.y) and pf <= asin(hh.y): on_body = true
		if minf(a_head, a_chest) > r or minf(a_head, a_chest) >= best_a: continue
		# linha de vista ao peito, como antes (paredes e fumos)
		if not Data.world.clear(eye.x, eye.y, eye.z, chest.x, chest.y, chest.z): continue
		if view.abil != null and view.abil.blocks_view(eye, chest): continue
		# se a cabeça foi escolhida mas está tapada (cobertura baixa), fica o peito
		if use_head and (not Data.world.clear(eye.x, eye.y, eye.z, hp.x, hp.y, hp.z) or (view.abil != null and view.abil.blocks_view(eye, hp))):
			use_head = false
		c = hp if use_head else chest
		v = vh if use_head else vc
		a = a_head if use_head else a_chest
		if a > r or a >= best_a: continue
		best = pid; best_a = a; best_r = r
		best_head = use_head
		best_dir = Vector2(atan2(-v.x, -v.z), atan2(v.y, Vector2(v.x, v.z).length()))
	on_body_t = on_body_t + d if on_body else 0.0
	if best < 0:
		_tgt = -1
		_head_pid = -1
		on_head = false
		return Vector2.ZERO
	var switched := best == _tgt and best_head != on_head
	on_head = best_head
	_head_pid = best
	var s: Array = STR[lvl]
	# travão: mais forte no centro do alvo
	friction = 1.0 - float(s[0]) * (1.0 - clampf(best_a / best_r, 0.0, 1.0) * 0.6)
	var out := Vector2.ZERO
	var aiming: bool = look_t < ACTIVE_S or (view.buttons & Sim.FIRE) != 0 or view.move != Vector2.ZERO
	if best == _tgt and aiming and not switched:
		var dy := wrapf(best_dir.x - _last_dir.x, -PI, PI)
		var dp := best_dir.y - _last_dir.y
		# só movimentos pequenos (um teletransporte ou o alvo a reaparecer não arrasta a mira)
		if absf(dy) < 0.08 and absf(dp) < 0.08: out = Vector2(dy, dp) * float(s[1])
	# puxar: a mira desliza para o ponto do alvo (mais depressa no encaixe do ADS)
	var firing: bool = (view.buttons & Sim.FIRE) != 0
	var walking: bool = view.move != Vector2.ZERO
	if firing or zoom > 0 or look_t < ACTIVE_S or _snap_t > 0.0 or walking:
		var rate := SNAP_RATE if _snap_t > 0.0 else float(s[2]) * (1.0 if (firing or zoom > 0) else 0.6)
		# só a andar: puxão mais suave, para não parecer que a mira se cola sozinha
		if _snap_t <= 0.0 and not (firing or zoom > 0 or look_t < ACTIVE_S): rate = float(s[2]) * WALK_PULL
		var k := 1.0 - exp(-rate * d)
		var ey: float = wrapf(best_dir.x - float(view.yaw), -PI, PI)
		var ep: float = best_dir.y - float(view.pitch)
		out += Vector2(ey, ep) * k
	_tgt = best
	_last_dir = best_dir
	return out
