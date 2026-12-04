class_name AimAssist
extends RefCounted
## Assistência de mira para ecrã tátil (o que fazem o CODM e os outros FPS de telemóvel, em versão leve):
## - travão: a mira abranda quando passa por cima de um inimigo (fica mais fácil parar nele)
## - seguir: enquanto o jogador está a apontar, a disparar ou a andar, a mira acompanha parte do movimento do
##   inimigo à frente dela (compensa o ADAD dele e o nosso próprio movimento)
## Nunca puxa a mira para um inimigo que não está já perto dela, não atravessa paredes nem fumos, e desliga
## quando o jogador está cego. Força nas definições: 0 desligada, 1 leve (por defeito), 2 forte.

const STR := [[0.0, 0.0], [0.35, 0.3], [0.5, 0.45]]   # [travão (fração da sensibilidade tirada), seguir (fração do movimento do alvo)]
const BUBBLE := 0.9       # metros à volta do corpo do inimigo onde a assistência atua
const MIN_DEG := 2.5      # raio mínimo em graus (alvos longe)
const MAX_DIST := 45.0
const ACTIVE_S := 0.25    # o jogador mexeu na mira há menos disto: está a apontar

var friction := 1.0       # multiplicador da sensibilidade neste frame (lido pelo toque)
var look_t := 99.0        # segundos desde o último movimento de mira feito pelo jogador
var _tgt := -1
var _last_dir := Vector2.ZERO   # yaw/pitch da direção ao alvo no frame anterior

func touched() -> void:
	look_t = 0.0

## devolve a correção (yaw, pitch) em radianos para este frame
func update(view: Node, eye: Vector3, d: float) -> Vector2:
	look_t += d
	friction = 1.0
	var lvl := clampi(int(Settings.get_v("aim_assist", 1)), 0, 2)
	if lvl == 0 or view.hud.is_blind() or not (view.phase in ["live", "planted", "buy"]):
		_tgt = -1
		return Vector2.ZERO
	var fwd := Vector3(-sin(view.yaw) * cos(view.pitch), sin(view.pitch), -cos(view.yaw) * cos(view.pitch))
	var best := -1
	var best_a := 1e9
	var best_dir := Vector2.ZERO
	var best_r := 0.0
	for pid in view.remotes:
		if view.is_mate(pid): continue
		var rp = view.remotes[pid]   # RemotePlayer (sem tipo para o teste poder usar um falso)
		if not rp.alive or not rp.visible: continue
		var c: Vector3 = rp.global_position + Vector3(0, 1.15 - 0.33 * float(rp.duck), 0)
		var v := c - eye
		var dist := v.length()
		if dist > MAX_DIST or dist < 0.5: continue
		var a := rad_to_deg(fwd.angle_to(v))
		var r := maxf(MIN_DEG, rad_to_deg(atan2(BUBBLE, dist)))
		if a > r or a >= best_a: continue
		if not Data.world.clear(eye.x, eye.y, eye.z, c.x, c.y, c.z): continue
		if view.abil != null and view.abil.blocks_view(eye, c): continue
		best = pid; best_a = a; best_r = r
		best_dir = Vector2(atan2(-v.x, -v.z), atan2(v.y, Vector2(v.x, v.z).length()))
	if best < 0:
		_tgt = -1
		return Vector2.ZERO
	var s: Array = STR[lvl]
	# travão: mais forte no centro do alvo
	friction = 1.0 - float(s[0]) * (1.0 - clampf(best_a / best_r, 0.0, 1.0) * 0.6)
	var out := Vector2.ZERO
	var aiming: bool = look_t < ACTIVE_S or (view.buttons & Sim.FIRE) != 0 or view.move != Vector2.ZERO
	if best == _tgt and aiming:
		var dy := wrapf(best_dir.x - _last_dir.x, -PI, PI)
		var dp := best_dir.y - _last_dir.y
		# só movimentos pequenos (um teletransporte ou o alvo a reaparecer não arrasta a mira)
		if absf(dy) < 0.08 and absf(dp) < 0.08: out = Vector2(dy, dp) * float(s[1])
	_tgt = best
	_last_dir = best_dir
	return out
