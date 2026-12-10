class_name ViewArms
extends Node3D
## First-person arms: the player's own forearms and hands (outfit sleeves), posed by ArmRig.
## The held item sits on a pivot in front of the camera; hands grip it. Idle breathing, walk bob, sprint,
## swings, punches, recoil, reaching and item switches are all procedural.
## Poses are written in camera space at real size; the whole rig is shrunk towards the eye (same picture,
## but it never pokes through walls).

const SHRINK := 0.4
## Armas maiores e mais perto da câmara (como nos outros FPS: vê-se quase toda, no canto inferior direito).
## [deslocamento na câmara (m), escala] por classe, afinado por capturas (dev/vmtune): pistolas, submetralhadoras, resto.
const VM_PISTOL := [Vector3(-0.09, 0.12, 0.12), 1.7]
const VM_SMG := [Vector3(-0.01, 0.11, 0.09), 1.3]
const VM_RIFLE := [Vector3(0.0, 0.045, 0.13), 1.55]
## Ajustes finos por arma (deslocamento extra, multiplicador de escala) onde o modelo foge à média da classe.
## Pose de cada arma ao estilo do Valorant (a arma desloca-se e roda dentro dos braços; os ombros ficam onde estão e as mãos
## seguem-na pelo IK): [deslocamento (m, espaço da câmara), rotação extra (graus)]. Encontrada com dev/vmpose.gd
## (boca, mão do punho e mão de apoio no sítio do ecrã da referência, cotovelos fora do ecrã, mãos nos punhos, sem limites cortados).
## pose de cada arma no ecrã, como no Valorant Mobile (procurada com dev/vmpose.gd e vista em dev/fparms.gd):
## [deslocamento, rotação em graus, ombros, mão esquerda mais para trás no guarda-mão]
const VM_POSE := {
	"vanguard": [Vector3(-0.071, -0.038, -0.063), Vector3(-17.8, -13.7, 2.4), Vector3(0.0, 0.075, -0.027), Vector3(0.0, 0.0, 0.15)],
	"pulse": [Vector3(0.027, 0.002, 0.045), Vector3(-12.0, 12.0, -6.0), Vector3(0.0, 0.0, 0.0)],
	"edge": [Vector3(0.045, 0.012, 0.119), Vector3(7.44, 4.44, -7.84), Vector3(0.0, 0.1, -0.015)],   # 10/12: mais alta e a apontar ao centro, lâmina a ~25° (Valorant, docs/viewmodel_study.md)
	"edge_butterfly": [Vector3(0.127, -0.102, 0.15), Vector3(28.2, 8.9, 15.1), Vector3(0.0, 0.073, -0.161)],
	"anvil": [Vector3(-0.137, 0.029, 0.029), Vector3(-11.9, -20.3, 4.2), Vector3(0.0, -0.052, 0.011), Vector3(0.0, 0.0, 0.15)],
	"bruiser": [Vector3(-0.137, 0.074, -0.01), Vector3(-4.0, 4.0, 4.0), Vector3(0.0, -0.053, 0.016)],
	"buzz": [Vector3(0.021, 0.006, 0.055), Vector3(-9.4, 15.3, -6.0), Vector3(0.0, 0.0, 0.0)],
	"gavel": [Vector3(-0.114, -0.02, 0.049), Vector3(-19.6, -14.8, 5.0), Vector3(0.0, 0.021, 0.02)],
	"halberd": [Vector3(-0.065, -0.097, -0.076), Vector3(-13.5, -16.2, -9.5), Vector3(0.0, -0.095, -0.014), Vector3(0.0, 0.0, 0.15)],
	"hornet": [Vector3(-0.095, 0.043, 0.073), Vector3(-13.2, -4.9, 5.0), Vector3(0.0, 0.015, 0.007)],
	"jackal": [Vector3(-0.014, -0.023, 0.003), Vector3(-14.9, 16.6, -6.0), Vector3(0.0, 0.0, 0.0)],
	"kestrel": [Vector3(-0.117, 0.002, -0.02), Vector3(-12.8, -18.2, 5.5), Vector3(0.0, -0.067, -0.004), Vector3(0.0, 0.0, 0.15)],
	"longbow": [Vector3(0.107, 0.058, -0.168), Vector3(6.8, 6.3, -1.4), Vector3(0.0, -0.016, -0.29), Vector3(0.0, 0.0, 0.15)],   # 10/12: vmpose --clip --start --maxroll=5 com a recarga (mãos dentro da arma 455 -> 36; antes -0.215, -22.9/-10.4/6.3, ombros z -0.213)
	"mastiff": [Vector3(-0.077, 0.01, -0.068), Vector3(-16.8, -11.6, -3.7), Vector3(0.0, -0.049, -0.011), Vector3(0.0, 0.0, 0.15)],
	"needle": [Vector3(0.06, -0.06, -0.043), Vector3(-15.2, 12.0, -6.0), Vector3(0.0, 0.0, 0.0)],
	"outrider": [Vector3(0.001, -0.084, -0.323), Vector3(-29.4, 2.0, 0.0), Vector3(0.0, 0.059, -0.108), Vector3(0.0, 0.0, 0.15)],   # 09/12: arma toda à vista (vmpose --maxroll=10)
	"phase": [Vector3(-0.132, 0.007, -0.082), Vector3(-9.9, -12.9, -10.4), Vector3(0.0, -0.046, -0.01), Vector3(0.0, 0.0, 0.15)],
	"sentry": [Vector3(-0.096, -0.039, -0.036), Vector3(-19.4, -17.6, -7.6), Vector3(0.0, -0.065, 0.078), Vector3(0.0, 0.0, 0.15)],
	"snub": [Vector3(-0.003, 0.058, -0.007), Vector3(-12.0, 4.0, -6.0), Vector3(0.0, 0.0, 0.0)],
	"titan": [Vector3(-0.111, -0.039, -0.014), Vector3(-13.6, -16.3, 1.0), Vector3(0.0, -0.071, 0.001), Vector3(0.0, 0.0, 0.15)],
	"verdict": [Vector3(0.06, -0.058, -0.058), Vector3(-12.6, 11.6, -5.9), Vector3(0.0, 0.0, 0.0)],
	"wasp": [Vector3(0.15, 0.069, 0.007), Vector3(-29.9, 8.0, -3.1), Vector3(0.0, 0.01, 0.093), Vector3(0.0, 0.0, 0.0)],   # 09/12: Stinger v3 (punho e guarda-mão), vmpose --maxroll=5
}
static var POSE_OVERRIDE := {}     # só para dev/vmpose.gd e dev/fparms.gd
var _av_base := Vector3.ZERO
var _av_scale := 1.0
var _sh_off := Vector3.ZERO
const VM_TWEAK := {"jackal": [Vector3(0.03, -0.03, 0.0), 0.78], "snub": [Vector3(0.0, 0.07, 0.04), 1.6]}
const WRIST := Vector2(0.09, 0.03)   # grip centre from the wrist: along the fingers, out of the palm (m)

# Per item: pivot pose in camera space (pos, rot deg), the model's own placement inside the pivot (fix deg, off,
# scale), grips in the model's space for the right hand and optionally the left, finger curl, trigger finger
# (-1 = curl), thumb, and the attack motion.
# A grip is [position, handle axis towards its top]: the hand wraps the handle and turns around it to whatever
# angle keeps the wrist straightest for where the arm comes from (so wrists never bend past what they can).
# [position, fingers, thumb] fixes the hand completely (flat things like a phone).
const G_PISTOL := Vector3(0, 0.97, -0.24)    # eixo do punho (para o topo, inclinado para a frente)
const G_RIFLE := Vector3(0, 0.95, -0.3)
const FWD := Vector3(0, 0, -1)
static var ADS_LDROP := {}   # (espaço da arma) quanto a mão esquerda desce/recua a apontar
const LH_ANG_W := {"phase": 50.0}   # guarda-mão alto e grosso: dedos mais para cima para o pulso não passar do limite
const LH_ANG := 35.0   # mão esquerda no guarda-mão: dedos para o lado de lá da arma, este ângulo acima da horizontal (graus)
const G_SUPPORT := Vector3(0.2875, 0.9297, -0.23)  # mão esquerda de apoio na pistola (procurado em dev/grip_search)                  # eixo do guarda-mão (mão esquerda) ao longo do cano
const SPEC := {
	"pulse": {"pos": Vector3(0.14, -0.14, -0.34), "rot": Vector3(4, 0, 6), "r": [Vector3(0, -0.07, 0.015), G_PISTOL], "l": [Vector3(-0.025, -0.09, 0.012), G_SUPPORT],
		"trig": 0.45, "atk": "gun", "muzzle": Vector3(0, 0.002, -0.157), "mag": Vector3(0, -0.1, 0.02)},
	"needle": {"pos": Vector3(0.14, -0.14, -0.34), "rot": Vector3(4, 0, 6), "r": [Vector3(0, -0.07, 0.015), G_PISTOL], "l": [Vector3(-0.025, -0.09, 0.012), G_SUPPORT],
		"trig": 0.45, "atk": "gun", "muzzle": Vector3(0, 0.0, -0.282), "mag": Vector3(0, -0.1, 0.02)},
	"verdict": {"pos": Vector3(0.14, -0.135, -0.34), "rot": Vector3(4, 0, 6), "r": [Vector3(0, -0.075, 0.035), Vector3(0, 0.92, -0.38)], "l": [Vector3(-0.025, -0.092, 0.03), G_SUPPORT],
		"trig": 0.45, "atk": "gun", "muzzle": Vector3(0, 0.01, -0.252), "mag": Vector3(0, 0.0, -0.03)},
	"hornet": {"pos": Vector3(0.13, -0.17, -0.36), "rot": Vector3(1, 3, 0), "r": [Vector3(0, -0.075, 0.06), G_RIFLE], "l": [Vector3(0, -0.05, -0.08), FWD],
		"trig": 0.45, "atk": "gun", "muzzle": Vector3(0, 0.006, -0.29), "mag": Vector3(0, -0.15, -0.035)},
	"bruiser": {"pos": Vector3(0.13, -0.17, -0.34), "rot": Vector3(1, 3, 0), "r": [Vector3(0, -0.08, 0.1), G_RIFLE], "l": [Vector3(0, -0.035, -0.2), FWD],
		"trig": 0.45, "atk": "gun", "muzzle": Vector3(0, 0.016, -0.57), "mag": Vector3(0, -0.04, 0.04)},
	"vanguard": {"pos": Vector3(0.13, -0.165, -0.34), "rot": Vector3(1, 3, 0), "r": [Vector3(0, -0.08, 0.1), G_RIFLE], "l": [Vector3(0, -0.03, -0.25), FWD],
		"trig": 0.45, "atk": "gun", "muzzle": Vector3(0, 0.008, -0.64), "mag": Vector3(0, -0.15, -0.06)},
	"phase": {"pos": Vector3(0.13, -0.165, -0.34), "rot": Vector3(1, 3, 0), "r": [Vector3(0, -0.075, 0.11), G_RIFLE], "l": [Vector3(0, -0.03, -0.26), FWD],
		"trig": 0.45, "atk": "gun", "muzzle": Vector3(0, 0.004, -0.59), "mag": Vector3(0, -0.15, -0.06)},
	"kestrel": {"pos": Vector3(0.13, -0.17, -0.32), "rot": Vector3(1, 3, 0), "r": [Vector3(0, -0.08, 0.15), G_RIFLE], "l": [Vector3(0, -0.04, -0.24), FWD],
		"trig": 0.45, "atk": "gun", "muzzle": Vector3(0, 0.012, -0.74), "mag": Vector3(0, -0.065, 0.02)},
	"longbow": {"pos": Vector3(0.13, -0.17, -0.32), "rot": Vector3(1, 3, 0), "r": [Vector3(0, -0.08, 0.15), G_RIFLE], "l": [Vector3(0, -0.04, -0.24), FWD],
		"trig": 0.45, "atk": "gun", "muzzle": Vector3(0, 0.012, -0.96), "mag": Vector3(0, -0.065, 0.02)},
	"snub": {"pos": Vector3(0.14, -0.135, -0.34), "rot": Vector3(4, 0, 6), "r": [Vector3(0, -0.075, 0.035), Vector3(0, 0.92, -0.38)], "l": [Vector3(0, -0.068, -0.075), FWD],
		"trig": 0.45, "atk": "gun", "muzzle": Vector3(0, 0.008, -0.13), "mag": Vector3(0, -0.03, 0.03)},
	"buzz": {"pos": Vector3(0.14, -0.14, -0.34), "rot": Vector3(4, 0, 6), "r": [Vector3(0, -0.07, 0.015), G_PISTOL], "l": [Vector3(-0.025, -0.09, 0.012), G_SUPPORT],
		"trig": 0.45, "atk": "gun", "muzzle": Vector3(0, 0.0, -0.15), "mag": Vector3(0, -0.13, 0.03)},
	"jackal": {"pos": Vector3(0.14, -0.14, -0.34), "rot": Vector3(4, 0, 6), "r": [Vector3(0, -0.07, 0.015), G_PISTOL], "l": [Vector3(-0.025, -0.09, 0.012), G_SUPPORT],
		"trig": 0.45, "atk": "gun", "muzzle": Vector3(0, 0.002, -0.2), "mag": Vector3(0, -0.1, 0.02)},
	"wasp": {"pos": Vector3(0.13, -0.17, -0.36), "rot": Vector3(1, 3, 0), "r": [Vector3(0, -0.07, 0.045), G_RIFLE], "l": [Vector3(0, -0.03, -0.11), FWD],
		"trig": 0.45, "atk": "gun", "muzzle": Vector3(0, 0.008, -0.22), "mag": Vector3(0, -0.13, -0.04)},
	"gavel": {"pos": Vector3(0.13, -0.17, -0.34), "rot": Vector3(1, 3, 0), "r": [Vector3(0, -0.08, 0.1), G_RIFLE], "l": [Vector3(0, -0.03, -0.22), FWD],
		"trig": 0.45, "atk": "gun", "muzzle": Vector3(0, 0.018, -0.46), "mag": Vector3(0, -0.14, -0.05)},
	"mastiff": {"pos": Vector3(0.13, -0.165, -0.34), "rot": Vector3(1, 3, 0), "r": [Vector3(0, -0.085, 0.1), G_RIFLE], "l": [Vector3(0, -0.035, -0.24), FWD],
		"trig": 0.45, "atk": "gun", "muzzle": Vector3(0, 0.01, -0.52), "mag": Vector3(0, -0.15, -0.04)},
	"sentry": {"pos": Vector3(0.13, -0.165, -0.33), "rot": Vector3(1, 3, 0), "r": [Vector3(0, -0.075, 0.12), G_RIFLE], "l": [Vector3(0, -0.03, -0.27), FWD],
		"trig": 0.45, "atk": "gun", "muzzle": Vector3(0, 0.008, -0.74), "mag": Vector3(0, -0.12, -0.04)},
	"halberd": {"pos": Vector3(0.13, -0.165, -0.34), "rot": Vector3(1, 3, 0), "r": [Vector3(0, -0.08, 0.1), G_RIFLE], "l": [Vector3(0, -0.035, -0.26), FWD],
		"trig": 0.45, "atk": "gun", "muzzle": Vector3(0, 0.008, -0.65), "mag": Vector3(0, -0.13, -0.05)},
	"outrider": {"pos": Vector3(0.13, -0.17, -0.32), "rot": Vector3(1, 3, 0), "r": [Vector3(0, -0.08, 0.15), G_RIFLE], "l": [Vector3(0, -0.04, -0.24), FWD],
		"trig": 0.45, "atk": "gun", "muzzle": Vector3(0, 0.012, -0.78), "mag": Vector3(0, -0.065, 0.02)},
	"anvil": {"pos": Vector3(0.13, -0.185, -0.32), "rot": Vector3(1, 3, 0), "r": [Vector3(0, -0.085, 0.12), G_RIFLE], "l": [Vector3(0, -0.06, -0.18), FWD],
		"trig": 0.45, "atk": "gun", "muzzle": Vector3(0, 0.012, -0.6), "mag": Vector3(0, -0.08, 0.0)},
	"titan": {"pos": Vector3(0.13, -0.17, -0.32), "rot": Vector3(1, 3, 0), "r": [Vector3(0, -0.09, 0.13), G_RIFLE], "l": [Vector3(0, -0.07, -0.2), FWD],
		"trig": 0.45, "atk": "gun", "muzzle": Vector3(0, 0.014, -0.65), "mag": Vector3(0, -0.1, -0.02)},
	"edge": {"pos": Vector3(0.19, -0.2, -0.44), "rot": Vector3(-20, 28, 8), "r": [Vector3(0, -0.002, 0.065), FWD], "atk": "stab", "scale": 1.5},
	# canivete borboleta: os dois cabos fechados na mão, lâmina para a frente
	"edge_butterfly": {"pos": Vector3(0.13, -0.15, -0.42), "rot": Vector3(-18, 26, 8), "r": [Vector3(0, 0.0, 0.058), FWD], "atk": "stab", "scale": 1.6},
	# karambit: cabo na vertical dentro do punho, indicador no anel, garra a sair por baixo e a curvar para a frente
	"edge_karambit": {"pos": Vector3(0.18, -0.17, -0.40), "rot": Vector3(8, 18, -38), "r": [Vector3(0, 0.022, 0.0), Vector3(0, 1, 0)], "atk": "hook", "scale": 1.75},
}

var av: FPArmsModel     # mãos de 5 dedos + manga e antebraço do modelo do Meshy do agente
var _arms_mdl := "-"
var rig: ArmRig
var pivot: Node3D
var item: Node3D
var key := ""            # wanted item
var shown := "-"         # item on screen
var hv := 0.0            # horizontal speed of the player
var sprinting := false
var crouching := false
var t := 0.0
var _swap := 0.0         # 0..1 lowered for an item switch
## Sacar com floreado (skins Premium para cima, como no Valorant): 0..1, a arma sobe a boca, rola para mostrar o lado e
## assenta com um toque seco; -1 parado. _fspeed 0 congela (capturas de teste).
var _flourish := -1.0
var _fspeed := 1.0
const FLOURISH_S := 1.1
var _swapping := false
var _kick := 0.0         # gun recoil (posição da mola do coice: 0 repouso, 1 coice cheio, <0 ressalto)
var _kick_v := 0.0       # velocidade da mola do coice
var aim_kick := Vector2.ZERO   # recuo na vista (yaw, pitch rad), posto pela MatchView: a arma acompanha um pouco a subida
var _swing := -1.0       # 0..1 progress of a melee swing / punch
var _swing_len := 0.4
var _eat := -1.0         # 0..1 bringing the item to the mouth
var cur := ""            # action animation shown to other players (see Player.ANIM_CODES)
var _temp := ""          # item shown for a moment (food being eaten)
var _temp_until := 0.0
var _punch_left := false
var _reach := -1.0       # 0..1 progress of a reach (use, plant, pick up)
var work := false        # hands busy (lockpicking, fixing)
var _bob := 0.0
var _lag := Vector2.ZERO # look lag (sway against camera turns)
var knuck: Node3D
var skins := {}         # arma -> skin equipada
var levels := {}        # arma -> nível da skin (1..4, como no Valorant); sem entrada = nível máximo
var _reload := -1.0     # 0..1 progresso da recarga
var _reload_len := 2.5
var _inspect := -1.0    # 0..1 progresso da inspeção
var _kspin := false     # karambit a girar no dedo (os outros dedos abrem para a lâmina passar)
var _ka_prev := 0.0
var _item_base := Transform3D()   # pose da arma na mão sem as voltas das facas (as mãos agarram esta)
var _form := ""         # modelo da arma (knife_butterfly, knife_karambit, ...)
var _kparts := {}       # peças animadas das facas: nome -> [nó, pose de repouso]
var _draw_k := -1.0     # 0..1 animação de sacar a faca (todas as formas)
var _kst := ""          # assinatura da faca com skin ao sacar (skins.json "kdraw"): toss, twirl, rise; "" = sacar normal
var _kst_i := ""        # gesto da skin a meio da 1.ª inspeção (skins.json "kinspect"): toss, twirl
var _kopen := 0.0       # 0..1 a mão abre (a faca no ar, no «toss»)
## Faca na mão como no Valorant (docs/viewmodel_study.md): a mão esquerda fica à vista em baixo à esquerda, aberta e
## solta, de guarda; entra ~0,1 s depois da faca ao sacar e sai do ecrã enquanto se inspeciona.
static var KNIFE_LH := Vector3(-0.3, -0.34, -0.32)   # pulso da mão esquerda de guarda (espaço da câmara, antes de ARM_SCALE)
const KNIFE_LH_LOW := Vector3(-0.22, -0.58, -0.24)
static var KNIFE_LH_ROLL := 85.0                      # antebraço rodado: costas da mão para cima, palma para baixo
const KNIFE_DRAW_S := {"": 0.5, "toss": 0.95, "twirl": 0.9, "rise": 1.0}
var _marks := {}        # sons já tocados na animação atual
var _mag: Node3D = null  # carregador à parte (só os modelos que o têm): acompanha a mão na recarga
var _mag_rest := Transform3D()
var _parts := {}         # peças móveis do modelo (tools/meshy_weapon_bake.py): nome -> [nó, pose de repouso, curso]
var _slide_k := 0.0      # 1 -> 0 depois de cada tiro: corrediça atrás e a voltar (pistolas)
var _bolt_j := 0.0       # 1 -> 0: sacão curto do ferrolho em cada tiro (automáticas)
var _trig_k := 0.0       # 1 -> 0: gatilho premido
var _cyl_a := 0.0        # tambor do revólver: ângulo atual e o alvo (um sexto de volta por tiro)
var _cyl_to := 0.0
var _trail: MeshInstance3D      # rasto de luz da lâmina nas skins com brilho (golpes e voltas)
var _trail_pts: Array = []      # [tempo, ponta, base] no espaço deste nó
var _trail_col := Color.WHITE
var _tip := [Vector3.ZERO, Vector3.ZERO, ""]   # ponta e base da lâmina (espaço do nó que a leva) e esse nó
var _ivar := 0          # variante da inspeção (0, 1, 2), ao calhas e sem repetir a anterior
var _ispeed := 1.0      # tocar outra vez a meio encadeia a seguinte, mais rápida (combo)
var _icombo := 0        # voltas encadeadas seguidas: à 3.ª a skin mostra a aura completa
var _aura := 0.0        # 1 → 0: aura da skin da faca (partículas e rasto mais forte)
var _aura_p: CPUParticles3D
var _glow := Color.WHITE
var _glow2 := Color.WHITE
var ads := false        # a apontar (MatchView): a mira traseira da arma (weapons.json ads.sight) vai ao centro do ecrã
var ads_k := 0.0        # 0 anca .. 1 apontado
## Tempos medidos no Valorant fotograma a fotograma (docs/viewmodel_study.md): a arma sobe à cara em ~0,15 s e sai
## mais depressa (~0,1 s); nas lunetas a arma vem ao centro em ~0,13 s e só então entra a mira da luneta.
const ADS_S := 0.15     # tempo de subida da arma (s)
const ADS_OUT_S := 0.11 # tempo de descida (s)
const SCOPE_SHOW := 0.9 # nas lunetas, a vista da luneta (e o zoom) entra quando a arma chega aqui
## Luneta: a ocular (weapons.json ads.sight das lunetas) vem ao centro do ecrã; quando chega a SCOPE_SHOW entra a
## vista da luneta e a arma esconde-se
static var SCOPE_D := 0.3
static var SCOPE_SCALE := 1.2
static var SCOPE_DROP := 0.02
static var SCOPE_REACH := 0.45
const ADS_D := 0.10     # distância da mira traseira ao olho ao apontar (m): perto, a arma lê-se grande
const ADS_SCALE := 2.6  # a arma cresce à volta da mira ao apontar (FOV próprio da arma, como nos outros FPS)
const ADS_DROP := 0.15 # a mira fica logo abaixo da base da moldura (holograma por cima da arma, como no Valorant)
const ADS_PITCH := 22.0  # graus: o cano desce um pouco para o ponto da frente também ficar abaixo da moldura
const ADS_DEPTH := 0.5  # encurta a arma em profundidade ao apontar (de trás não se nota): o ponto da frente fica abaixo da moldura
var _item_rear := 0.0   # z mais atrás do modelo (coronha), no espaço do modelo

func _init(skin = "humanMaleA") -> void:
	scale = Vector3.ONE * SHRINK
	_make_arms(skin)
	pivot = Node3D.new()
	add_child(pivot)

## braços do agente: a manga e o antebraço do modelo dele (Meshy) com as mãos de 5 dedos que pegam nas armas
func _make_arms(look) -> void:
	if av != null:
		remove_child(av)
		av.queue_free()
	av = FPArmsModel.new(look)
	_av_base = av.model.position
	_av_scale = av.model.scale.x
	_arms_mdl = str(CharKit.normalize(look).get("mdl", ""))
	add_child(av)
	move_child(av, 0)
	for mi in av.find_children("*", "MeshInstance3D", true, false):
		(mi as MeshInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		(mi as MeshInstance3D).layers = 2
	rig = ArmRig.new()
	av.skel.add_child(rig)
	rig.setup(av.skel)
	rig.provider = self
	av.skel.modifier_callback_mode_process = Skeleton3D.MODIFIER_CALLBACK_MODE_PROCESS_MANUAL

## outro agente: braços dele (os da partida eram criados antes de escolher o agente e ficavam sempre os do 1.º)
func set_skin(s) -> void:
	if str(CharKit.normalize(s).get("mdl", "")) != _arms_mdl: _make_arms(s)
	else: av.set_look(s)

static var SPEC_OVERRIDE := {}   # só para ferramentas de afinação
## mão esquerda no guarda-mão do modelo de cada arma (tools/weapons_quaternius.py escreve data/grips.json)
static var _grips := {}
static var _spec_cache := {}
static var _gfix := {}
static var GFIX_OFF := false   # dev/grip_fix.gd mede sem a pega já medida
func spec(k: String) -> Dictionary:
	if not SPEC_OVERRIDE.is_empty(): return SPEC_OVERRIDE
	# a faca muda de forma com a skin (borboleta, karambit): cada forma tem a sua pega
	if k == "edge":
		var f := WeaponModels.knife_form(skins.get("edge", ""))
		if f != "" and SPEC.has("edge_" + f): k = "edge_" + f
	# a pega medida (grip_fix) é por modelo: uma karambit com modelo próprio tem o seu cabo, não o da forma de origem
	var gk := k
	if k.begins_with("edge_"):
		var mk0 := WeaponModels.model_key("edge", skins.get("edge", ""))
		if mk0 != "knife_" + k.substr(5): gk = mk0
	elif k != "edge" and skins.has(k):
		# arma com modelo próprio numa skin (modelo próprio de uma skin): pega medida nesse modelo, se houver
		var mk1 := WeaponModels.model_key(k, str(skins[k]))
		if mk1 != k: gk = mk1
	if _spec_cache.has(gk): return _spec_cache[gk]
	var s: Dictionary = SPEC.get(k, SPEC["vanguard"])
	if _grips.is_empty() and FileAccess.file_exists("res://data/grips.json"):
		_grips = JSON.parse_string(FileAccess.get_file_as_string("res://data/grips.json"))
	var g: Dictionary = _grips.get(k, {})
	if g.has("l") and s.has("l") and (s.l as Array).size() == 2 and s.l[1] is Vector3 and (s.l[1] as Vector3) == FWD:
		s = s.duplicate(true)
		var l: Array = g.l
		s.l = [Vector3(float(l[0]), float(l[1]), float(l[2])), FWD]
	# modelos de origem do Meshy (tools/meshy_weapon_bake.py escreve estes): pega da mão direita, boca e carregador
	# medidos no próprio modelo, em vez dos valores escritos à mão em SPEC
	if g.has("r") and s.has("r") and (s.r as Array).size() == 2:
		s = s.duplicate(true)
		s.r = [Vector3(float(g.r[0]), float(g.r[1]), float(g.r[2])), s.r[1]]
	for f in ["muzzle", "mag"]:
		if g.has(f):
			s = s.duplicate(true)
			s[f] = Vector3(float(g[f][0]), float(g[f][1]), float(g[f][2]))
	# VM_POSE[3]: mão esquerda mais para trás no guarda-mão (perto da câmara, grande como no Valorant). Aplica-se
	# ANTES da pega medida: o dev/grip_fix.gd corta o modelo já neste ponto (e foge do carregador), por isso o
	# centro e o contorno guardados são os do sítio onde a mão fica de facto
	var vp0: Array = POSE_OVERRIDE.get(k, VM_POSE.get(k, []))
	if vp0.size() >= 4 and s.has("l"):
		s = s.duplicate(true)
		s.l = [(s.l[0] as Vector3) + (vp0[3] as Vector3), s.l[1]]
	# centro real do punho / guarda-mão e grossura, medidos no próprio modelo (dev/grip_fix.gd)
	if GFIX_OFF: pass
	elif _gfix.is_empty() and FileAccess.file_exists("res://data/grip_fix.json"):
		_gfix = JSON.parse_string(FileAccess.get_file_as_string("res://data/grip_fix.json"))
	var gf: Dictionary = {} if GFIX_OFF else _gfix.get(gk, _gfix.get(k, {}))
	if not gf.is_empty():
		s = s.duplicate(true)
		for side in ["r", "l"]:
			if gf.has(side) and s.has(side) and (s[side] as Array).size() == 2:
				var c: Array = gf[side]
				s[side] = [Vector3(float(c[0]), float(c[1]), float(c[2])), s[side][1]]
				s[side + "_rad"] = float(c[3])
				if gf.has(side + "_hull"):
					var hv := PackedVector3Array()
					var hl: Array = gf[side + "_hull"]
					for i in range(0, hl.size() - 2, 3): hv.append(Vector3(float(hl[i]), float(hl[i + 1]), float(hl[i + 2])))
					s[side + "_hull"] = hv
	if str(s.get("atk", "")) == "gun":
		# arma maior e mais ao centro (como nos outros FPS: vê-se quase toda); a pose original ficava recuada e pequena
		s = s.duplicate(true)
		var mz: float = (s.get("muzzle", Vector3(0, 0, -1)) as Vector3).z
		var cls: Array = VM_PISTOL if (s.rot as Vector3).z > 5.0 else (VM_SMG if mz > -0.3 else VM_RIFLE)
		s.pos = (s.pos as Vector3) + (cls[0] as Vector3)
		s.scale = float(s.get("scale", 1.0)) * float(cls[1])
		if VM_TWEAK.has(k):
			s.pos = (s.pos as Vector3) + (VM_TWEAK[k][0] as Vector3)
			s.scale = float(s.scale) * float(VM_TWEAK[k][1])
	# pose no ecrã (VM_POSE), para armas e faca
	var vp: Array = POSE_OVERRIDE.get(k, VM_POSE.get(k, []))
	if vp.size() >= 2:
		s = s.duplicate(true)
		s.pos = (s.pos as Vector3) + (vp[0] as Vector3)
		s.rot = (s.rot as Vector3) + (vp[1] as Vector3)
	_spec_cache[gk] = s
	return s

## Campo de visão próprio da arma (como em todos os FPS): o mundo usa o FOV largo das definições, mas a arma e os
## braços são desenhados como se a câmara tivesse um FOV vertical fixo (VM_VFOV). Faz-se escalando x e y no espaço
## da câmara (sem 2.ª renderização, de graça no telemóvel). Por ser vertical, a altura da arma no ecrã é a mesma em
## qualquer formato (antes, num telemóvel 20:9 a pistola ficava quase toda abaixo do ecrã); nos ecrãs largos
## puxa-se a arma para fora, para ficar no mesmo sítio relativo que num 16:9.
static var vm_vfov := 64.0
const VM_REF_ASPECT := 16.0 / 9.0
const VM_PIVOT := Vector3(0.08, -0.09, -0.22)   # onde a arma costuma ficar, no espaço da câmara (centro da rotação e do tamanho do ajuste)
const VM_GRIP := Vector2(0.3, -0.4)
## Profundidade real: a arma fica VM_DEPTH mais à frente do olho (como na vida real, com o pulso atrás do punho e o
## cotovelo atrás do pulso) e o FOV da arma estreita na mesma proporção, para no ecrã ficar do mesmo tamanho
static var VM_DEPTH := 0.0
const VM_ZREF := -0.25     # direção típica do punho da arma vista do olho (x/z, y/z)
var vm_on := true
var _vf_user := -1.0   # último valor do FOV da arma lido das definições (só aplica quando muda)

func _vm_fit() -> void:
	if _vf_user != float(Settings.get_v("vm_fov")):
		_vf_user = float(Settings.get_v("vm_fov"))
		vm_vfov = _vf_user
	var cam := get_parent() as Camera3D
	if cam == null or not vm_on:
		transform = Transform3D(Basis.from_scale(Vector3.ONE * SHRINK), Vector3.ZERO)
		return
	var vs := get_viewport().get_visible_rect().size
	var asp := vs.x / maxf(1.0, vs.y)
	var tf := tan(deg_to_rad(cam.fov) * 0.5)
	var th := tf if cam.keep_aspect == Camera3D.KEEP_WIDTH else tf * asp
	var tv := th / asp
	var tvm := tan(deg_to_rad(vm_vfov) * 0.5)
	var k := tv / tvm * (VM_ZREF + VM_DEPTH) / VM_ZREF
	var d := VM_GRIP.x / tvm * (1.0 / VM_REF_ASPECT - 1.0 / maxf(asp, VM_REF_ASPECT))
	var ox := d * th * SHRINK * 0.4
	var base := Transform3D(Basis.from_scale(Vector3(SHRINK * k, SHRINK * k, SHRINK)), Vector3(ox, 0.0, 0.0))
	# ajuste do jogador (definições › VIEWMODEL): posição em cm, rotação e tamanho à volta do sítio onde costuma ficar a arma
	var us: float = float(Settings.get_v("vm_scale"))
	var off := Vector3(float(Settings.get_v("vm_x")), float(Settings.get_v("vm_y")), float(Settings.get_v("vm_z"))) * 0.01
	var rot := Vector3(float(Settings.get_v("vm_rx")), float(Settings.get_v("vm_ry")), float(Settings.get_v("vm_rz"))) * (PI / 180.0)
	var turn := Transform3D(Basis.from_euler(rot, EULER_ORDER_YXZ).scaled(Vector3.ONE * us), Vector3.ZERO)
	transform = Transform3D(Basis(), off + VM_PIVOT) * turn * Transform3D(Basis(), -VM_PIVOT) * base

func _process(d: float) -> void:
	t += d
	_vm_fit()
	var want := _temp if (_temp != "" and t < _temp_until) else key
	if t >= _temp_until: _temp = ""
	if want != shown and not _swapping: _start_swap(want)
	_kick_spring(d)
	if _swing >= 0.0:
		_swing += d / _swing_len
		if _swing >= 1.0: _swing = -1.0
	if _eat > -1.0:
		_eat += d / 1.1
		if _eat >= 1.0: _eat = -1.0
	if _reach >= 0.0:
		_reach += d / 0.9
		if _reach >= 1.0: _reach = -1.0
	if _reload >= 0.0:
		var r0 := _reload
		_reload += d / maxf(0.3, _reload_len)
		_reload_sfx(r0, _reload)
		if _reload >= 1.0: _reload = -1.0
	if _flourish >= 0.0:
		_flourish += d / FLOURISH_S * _fspeed
		if _flourish >= 1.0 or _reload >= 0.0 or _inspect >= 0.0: _flourish = -1.0
	if _inspect >= 0.0:
		_inspect += d / 2.6 * _ispeed
		if _inspect >= 1.0:
			_inspect = -1.0
			_icombo = 0
			_ispeed = 1.0
	_knife_anim(d)
	_mag_update()
	_parts_update(d)
	_aura_update(d)
	_trail_update()
	ads_k = move_toward(ads_k, 1.0 if ads else 0.0, d / (ADS_S if ads else ADS_OUT_S))
	_bob += d * clampf(hv, 0.0, 7.0) * 1.9
	_lag = _lag.lerp(Vector2.ZERO, minf(1.0, d * 9.0))
	# ombros por arma (VM_POSE[2]): numa espingarda os ombros vão mais à frente, para a mão direita ficar à vista
	var vp: Array = POSE_OVERRIDE.get(shown, VM_POSE.get(shown, []))
	var sh_want: Vector3 = vp[2] if vp.size() >= 3 else Vector3.ZERO
	_sh_off = _sh_off.lerp(sh_want, minf(1.0, d * 10.0))
	av.model.position = _av_base + _sh_off
	av.model.scale = Vector3.ONE * _av_scale
	_place_item()
	av.skel.advance(d)

func look_delta(v: Vector2) -> void:
	_lag += Vector2(clampf(v.x, -0.08, 0.08), clampf(v.y, -0.08, 0.08)) * 0.6

func _start_swap(want: String) -> void:
	_swapping = true
	var tw := create_tween()
	if shown != "-": tw.tween_property(self, "_swap", 1.0, 0.14).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_SINE)
	tw.tween_callback(func(): _set_item(want))
	tw.tween_property(self, "_swap", 0.0, 0.22).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_BACK)
	tw.tween_callback(func():
		_swapping = false
		_flourish = 0.0 if _has_flourish(shown) else -1.0)

func _has_flourish(k: String) -> bool:
	if k == "" or k == "-" or k == "edge" or not skins.has(k): return false
	if str(Data.weapon_by_key.get(k, {}).get("cls", "")) in ["melee", ""]: return false
	return Data.skin_fx_at(str(skins[k]).split(":")[0], lv_of(k), "flourish")

## nível da skin desta arma (o que o dono escolheu mostrar)
func lv_of(k: String) -> int:
	return int(levels.get(k, Data.level_max()))

func _set_item(want = null) -> void:
	shown = key if want == null else String(want)
	if item: item.queue_free()
	item = null
	if shown == "": return
	item = WeaponModels.make(shown, skins.get(shown, ""), lv_of(shown))
	for mi in item.find_children("*", "MeshInstance3D", true, false):
		(mi as MeshInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		(mi as MeshInstance3D).layers = 2
	pivot.add_child(item)
	var sp := spec(shown)
	item.transform = Transform3D(Basis.from_euler(sp.get("fix", Vector3.ZERO) * PI / 180.0).scaled(Vector3.ONE * float(sp.get("scale", 1.0))), sp.get("off", Vector3.ZERO))
	_item_base = item.transform
	_item_rear = 0.0
	for mi in item.find_children("*", "MeshInstance3D", true, false):
		var bb: AABB = (mi as MeshInstance3D).transform * (mi as MeshInstance3D).get_aabb()
		_item_rear = maxf(_item_rear, bb.end.z)
	_form = str(item.get_meta("form", ""))
	_mag = item.get_meta("mag") if item.has_meta("mag") else null
	if _mag: _mag_rest = _mag.transform
	_parts.clear()
	_slide_k = 0.0; _bolt_j = 0.0; _trig_k = 0.0; _cyl_a = 0.0; _cyl_to = 0.0
	for pn in ["slide", "bolt", "trigger", "cyl"]:
		if not item.has_meta(pn): continue
		var nd: Node3D = item.get_meta(pn)
		var tr := Vector3.ZERO
		if item.has_meta(pn + "_end"): tr = (item.get_meta(pn + "_end") as Node3D).position - nd.position
		_parts[pn] = [nd, nd.transform, tr]
	_kparts.clear()
	for n in ["assy", "bite", "ring_c"]:
		if item.has_meta(n): _kparts[n] = [item.get_meta(n), (item.get_meta(n) as Node3D).transform]
	_kst = _knife_style("kdraw")
	_kst_i = _knife_style("kinspect")
	_draw_k = 0.0 if shown == "edge" else -1.0
	_kopen = 0.0
	_trail_pts.clear()
	_trail_col = Color(0, 0, 0, 0)
	_aura = 0.0
	_icombo = 0
	_ispeed = 1.0
	if shown == "edge":
		var fin := WeaponModels.finish_of(skins.get("edge", ""), lv_of("edge"))
		if float(fin.get("emit", 0.0)) >= 1.0 and int(Settings.get_v("skin_fx")) >= 1: _trail_col = Color(str(fin.get("glow", "#ffffff")))
		_glow = Color(str(fin.get("glow", "#ffffff")))
		_glow2 = Color(str(fin.get("glow2", fin.get("glow", "#ffffff"))))
		match "knife_butterfly" if _form.begins_with("knife_butterfly") else _form:
			"knife_butterfly":
				var ar: Transform3D = _kparts.assy[1] if _kparts.has("assy") else Transform3D()
				_tip = [ar.affine_inverse() * Vector3(0, 0.0026, -0.1185), ar.affine_inverse() * Vector3(0, 0, -0.025), "assy"]
			"knife_karambit": _tip = [Vector3(0, -0.1015, -0.046), Vector3(0, -0.052, 0.0), ""]
			"knife_karambit_neon": _tip = [Vector3(0, -0.098, -0.083), Vector3(0, -0.045, -0.02), ""]
			_: _tip = [Vector3(0, 0, -0.199), Vector3(0, 0, -0.03), ""]
	_marks.clear()
	if _form.begins_with("knife_"):
		Sfx.play("bf_open" if _form.begins_with("knife_butterfly") else "kr_draw", -4.0)
		_skin_fx(false, true)
	elif _kst != "":
		_skin_fx(false, true)

## Assinatura da faca de base com skin (nível 3 «flourish», como no Valorant: cada faca Premium+ saca à sua maneira).
## skins.json "kdraw" da coleção: toss = atira-a ao ar a rodar e apanha; twirl = roda a lâmina no eixo dela, de pé;
## rise = ergue a lâmina na vertical junto à margem direita, a mostrar a face, e assenta. "kinspect": o gesto a meio da
## inspeção (toss, twirl). Coleções com efeitos por nível: só a partir do nível «flourish»; as outras, sempre.
func _knife_style(field: String) -> String:
	if shown != "edge" or _form.begins_with("knife_"): return ""
	var sk := str(skins.get("edge", ""))
	if sk == "": return ""
	var col := sk.split(":")[0]
	if Data.skin_has_fx(col) and not Data.skin_fx_at(col, lv_of("edge"), "flourish"): return ""
	return str(Data.collections.get(col, {}).get(field, ""))

## Common motion layered on any pose: breathing, walk bob, look lag, crouch, sprint, switching.
func _motion() -> Transform3D:
	var k := clampf(hv / 4.0, 0.0, 1.0)
	var off := Vector3(sin(_bob) * 0.014 * k, -absf(cos(_bob)) * 0.012 * k + sin(t * 1.7) * 0.004, 0)
	off += Vector3(-_lag.x * 0.05, _lag.y * 0.05, 0)
	var rot := Vector3(_lag.y * 0.4, -_lag.x * 0.6, 0)
	if crouching: off += Vector3(-0.02, 0.02, 0)
	if sprinting and hv > 4.0:
		var k2 := 0.12 if shown != "" and shown != "-" and spec(shown).get("calm", false) else 1.0
		off += Vector3(-0.04, -0.07, 0.04) * k2
		# pistolas já vêm inclinadas 6°: menos rolo ao correr (a mão de apoio passava dos 90° no antebraço)
		var rz := 0.05 if str(Data.weapon_by_key.get(shown, {}).get("cls", "")) == "sidearm" else 0.15
		rot += Vector3(-0.3, 0.35, rz) * k2
	# a faca a ser sacada entra pela direita com a sua própria curva (_cam_fx); as outras sobem de baixo
	var sw := 0.0 if (shown == "edge" and _draw_k >= 0.0) else _swap
	off.y -= sw * 0.35
	rot.x -= sw * 0.6
	if _flourish >= 0.0:
		var u := _flourish
		var up := sin(clampf(u / 0.55, 0.0, 1.0) * PI)                 # a boca sobe e volta
		var roll := sin(clampf((u - 0.1) / 0.6, 0.0, 1.0) * PI)        # rola para mostrar o lado da skin
		var tap := maxf(0.0, 1.0 - absf(u - 0.78) / 0.07)              # toque seco no fim (palmada)
		rot.x += 0.75 * up
		rot.z += 0.5 * roll
		rot.y -= 0.18 * roll
		off += Vector3(-0.015 * roll, 0.035 * up - 0.012 * tap, 0.02 * up)
	return Transform3D(Basis.from_euler(rot), off)

func _place_item() -> void:
	if shown == "" or shown == "-": return
	var s := spec(shown)
	if s.get("fist", false): return
	# arma ligeiramente virada para o centro: vê-se o lado (o perfil que a identifica) e não só a traseira
	var extra := Vector3.ZERO
	var cls := str(Data.weapon_by_key.get(shown, {}).get("cls", ""))
	if cls in ["rifle", "sniper", "shotgun", "heavy"]: extra = Vector3(1.5, 9.0, -3.0)
	elif cls == "smg": extra = Vector3(1.0, 9.0, -4.0)     # SMG: mais inclinada para o antebraço não passar dos 90° (teste de anatomia)
	elif cls == "sidearm": extra = Vector3(0.0, 6.0, 0.0)
	var base := Transform3D(Basis.from_euler((s.rot + extra) * PI / 180.0), s.pos + Vector3(0, 0, VM_DEPTH))
	var fx := _cam_fx(s)      # turns about the item itself, not the eye
	pivot.transform = _motion() * Transform3D(fx.basis * base.basis, base.origin + fx.origin) * _swing_xf(s)
	_aim_center(s)
	_fit_reach()
	var hip_piv := pivot.transform
	var sg = sight(shown)
	if ads_k > 0.0 and sg != null and item:
		# ADS: arma direita e a mira traseira em cima do eixo da câmara (centro do ecrã), à mesma profundidade da anca.
		# Resolve-se no espaço deste nó, por isso vale com o ajuste do FOV da arma e o VIEWMODEL do jogador.
		var q: Vector3 = _item_base * (sg as Vector3)
		# como no Valorant: arma grande, direita e em baixo ao centro; a mira traseira fica ADS_DROP (fração da altura do ecrã)
		# abaixo do centro, a ADS_D metros do olho. A coronha pode passar o plano próximo (corta-se, como nos outros FPS).
		var cam := get_parent() as Camera3D
		var tv := 0.5
		if cam != null:
			var vs := get_viewport().get_visible_rect().size
			var tf := tan(deg_to_rad(cam.fov) * 0.5)
			tv = (tf if cam.keep_aspect == Camera3D.KEEP_WIDTH else tf * vs.x / maxf(1.0, vs.y)) / maxf(0.1, vs.x / maxf(1.0, vs.y))
		var wa: Dictionary = Data.weapon_by_key.get(shown, {}).get("ads", {})
		var tgt := Vector3(0.0, -ADS_DROP * 2.0 * tv * ADS_D, -ADS_D)
		var sc := float(wa.get("vscale", ADS_SCALE))
		var b := Basis(Vector3.RIGHT, -deg_to_rad(ADS_PITCH)) * Basis().scaled(Vector3(sc, sc, sc * ADS_DEPTH))
		if _scoped():
			# luneta (Valorant: a ocular vem ao centro em ~0,13 s e só então entra a vista da luneta): a ocular vai ao eixo
			# da câmara, mais longe que a mira de ferro e com a arma encurtada, para não atravessar o plano próximo
			tgt = Vector3(0.0, -SCOPE_DROP, -SCOPE_D)
			b = Basis().scaled(Vector3(SCOPE_SCALE, SCOPE_SCALE, SCOPE_SCALE * ADS_DEPTH))
		var p := transform.affine_inverse() * tgt - b * q
		# entrar: arranque rápido e assentar suave (como no Valorant); sair: a arma larga logo e volta à anca
		var e := (1.0 - pow(1.0 - ads_k, 3.0)) if ads else ads_k * ads_k * (3.0 - 2.0 * ads_k)
		if _scoped(): e *= SCOPE_REACH   # a luneta tapa o resto: a arma só faz parte do caminho (os pulsos ficam no limite)
		pivot.transform = pivot.transform.interpolate_with(Transform3D(b, p), e)
		if _scoped(): _fit_reach()       # arma comprida (Longbow): puxada para trás até a mão esquerda chegar ao guarda-mão
	_ads_arms(s, hip_piv)

## Braços a apontar: a arma cresce ADS_SCALE vezes à volta da mira e o punho fica atrás e abaixo do olho, fora do
## alcance natural dos ombros (o antebraço direito passava dos 90°, até 150°). Os braços acompanham a arma como um
## todo: deslocam-se e crescem na mesma proporção que a distância entre as duas pegas, de modo que ombros, cotovelos e
## mãos ficam com a mesma geometria da pose à anca (que passa no teste de anatomia), só que à volta da arma apontada.
## Fora do ecrã nas miras de ferro (a arma tapa o fundo do ecrã); as mãos continuam nas pegas da arma que se vê.
func _ads_arms(s: Dictionary, hip_piv: Transform3D) -> void:
	var pos := _av_base + _sh_off
	var sc := _av_scale
	if ads_k > 0.0 and item and not _scoped() and s.has("r") and s.has("l") and str(s.get("atk", "")) == "gun":
		var hh := hip_piv * _item_base
		var hc := _holder()
		var rh: Vector3 = hh * ((s.r as Array)[0] as Vector3)
		var rc: Vector3 = hc * ((s.r as Array)[0] as Vector3)
		var sep_h: float = (hh * ((s.l as Array)[0] as Vector3) - rh).length()
		var sep_c: float = (hc * ((s.l as Array)[0] as Vector3) - rc).length()
		if sep_h > 1e-4:
			var m := sep_c / sep_h
			pos = rc + (pos - rh) * m
			sc *= m
	av.model.position = pos
	av.model.scale = Vector3.ONE * sc

## Armas a apontar para a mira (como no Valorant): roda a arma à volta do punho até o cano apontar para um ponto
## AIM_D metros à frente do olho, no centro do ecrã (o cano visto no ecrã passa pela mira). AIM_K 0..1 = quanto.
## As mãos seguem a arma pelo IK. Facas e mãos vazias ficam como estão.
const AIM_D := 14.0
static var AIM_K := 1.0
var _aim_w := 1.0      # a inspecionar, a correção sai devagar (a animação roda a arma à vontade)
func _aim_center(s: Dictionary) -> void:
	_aim_w = move_toward(_aim_w, 0.0 if _inspect >= 0.0 else 1.0, get_process_delta_time() * 4.0)
	var k := AIM_K * _aim_w
	if k <= 0.0 or item == null or not s.has("muzzle") or str(s.get("atk", "")) != "gun": return
	var it := pivot.transform * item.transform
	var mz: Vector3 = it * (s.muzzle as Vector3)
	var back: Vector3 = it * ((s.muzzle as Vector3) + Vector3(0, 0, 0.3))
	var f := (mz - back).normalized()
	var tgt := transform.affine_inverse() * Vector3(0, 0, -AIM_D)
	var want := (tgt - mz).normalized()
	if f.dot(want) > 0.99999: return
	var q := Quaternion(f, want)
	if k < 1.0: q = Quaternion.IDENTITY.slerp(q, k)
	var g: Vector3 = it * ((s.r as Array)[0] as Vector3) if s.has("r") else mz
	pivot.transform = Transform3D(Basis(), g) * Transform3D(Basis(q), Vector3.ZERO) * Transform3D(Basis(), -g) * pivot.transform

func _scoped() -> bool:
	return bool(Data.weapon_by_key.get(shown, {}).get("ads", {}).get("scope", false))

## Ponto da mira traseira no modelo (weapons.json ads.sight, medido em dev/ads_sight.gd), ou null.
static var SIGHT_OVERRIDE := {}
func sight(k: String):
	if SIGHT_OVERRIDE.has(k): return SIGHT_OVERRIDE[k]
	var w: Dictionary = Data.weapon_by_key.get(k, {})
	if not w.has("ads") or not w.ads.has("sight"): return null
	var a: Array = w.ads.sight
	return Vector3(float(a[0]), float(a[1]), float(a[2]))

## Attack curve: short wind-up, fast strike, slower recovery. -0.2 .. 1 .. 0
func _atk_curve(u: float) -> float:
	if u < 0.16: return -0.2 * sin(u / 0.16 * PI * 0.5)
	if u < 0.4: return lerpf(-0.2, 1.0, ease((u - 0.16) / 0.24, 0.35))
	return 1.0 - ease((u - 0.4) / 0.6, 1.8)

## coice da arma como mola subamortecida (ω 30/s, ζ 0,6): sobe em ~40 ms, assenta em ~0,2 s com um ressalto de ~9 %
## para a frente — dá peso a cada tiro. Passos fixos de 8 ms para ser igual a qualquer FPS.
func _kick_spring(d: float) -> void:
	if _kick == 0.0 and _kick_v == 0.0: return
	var sd := minf(d, 0.05)
	var n := maxi(1, int(ceil(sd / 0.008)))
	var h := sd / float(n)
	for i in n:
		_kick_v += (-900.0 * _kick - 36.0 * _kick_v) * h
		_kick += _kick_v * h
	_kick = clampf(_kick, -0.3, 1.0)   # 1 = coice cheio (a pose que o dev/arms_check verifica)
	if absf(_kick) < 0.002 and absf(_kick_v) < 0.05: _kick = 0.0; _kick_v = 0.0

## Camera-space effects on the held item: stabs, recoil, reaching, eating.
func _cam_fx(s: Dictionary) -> Transform3D:
	var off := Vector3.ZERO
	var rot := Vector3.ZERO
	if _swing >= 0.0 and s.get("atk", "") == "stab":
		var a := _atk_curve(_swing)
		off += Vector3(-0.04, 0.04, -0.17) * a
		rot += Vector3(0.1, 0.0, 0) * a
	if _kick > 0.0:
		var k := ease(_kick, 0.5)
		off += Vector3(0.003, 0.012, 0.045) * k
		rot += Vector3(0.2, 0.02, 0.015) * k
	elif _kick < 0.0:
		# ressalto: a arma passa um pouco à frente do repouso antes de assentar
		off += Vector3(0.0, 0.006, 0.03) * _kick
		rot += Vector3(0.1, 0.0, 0.0) * _kick
	if aim_kick.y > 0.0:
		# rajada longa: a boca da arma sobe um pouco mais do que a vista e a arma encosta ao ombro
		var ak := minf(aim_kick.y, 0.08)
		rot.x += ak * 0.6
		off.z += ak * 0.12
	if _reach >= 0.0:
		var a := sin(_reach * PI)
		off += Vector3(-0.07, -0.12, -0.1) * a
		rot += Vector3(-0.32, 0.12, 0) * a
	if _reload >= 0.0:
		# inclina a arma para trocar o carregador e volta com um pequeno "toque" no fim
		var a := sin(clampf(_reload / 0.92, 0.0, 1.0) * PI)
		off += Vector3(-0.03, 0.01, 0.02) * a
		var rz := 0.45 if str(Data.weapon_by_key.get(shown, {}).get("cls", "")) == "sidearm" else 0.55
		rot += Vector3(0.22, 0.12, rz) * a
		if _reload > 0.8: rot.x -= sin((_reload - 0.8) / 0.2 * PI) * 0.08
	if _inspect >= 0.0:
		# inspeção: traz a arma ao centro e roda-a para mostrar o lado da skin
		var a := sin(clampf(_inspect, 0.0, 1.0) * PI)
		var spin := sin(clampf(_inspect * 1.3, 0.0, 1.0) * PI)
		# snipers (compridas): menos deslocamento e rolo, senão a mão esquerda deixa de chegar ao guarda-mão
		var icls := str(Data.weapon_by_key.get(shown, {}).get("cls", ""))
		var ik := 0.4 if icls == "sniper" else 1.0
		off += Vector3(-0.09, 0.05, 0.03) * a * ik
		# pistolas já estão inclinadas 6° para mostrar o lado direito: menos rolo extra (antebraço até 90°)
		var ir := (0.07 if icls == "sidearm" else 0.22) * ik
		var sp_y := 0.95
		if shown == "edge": sp_y = 0.25 if _form != "edge" else 0.55
		if _form.begins_with("knife_butterfly"):
			# borboleta: sobe para o meio do ecrã para se verem as voltas, e o pulso balança um pouco com elas
			sp_y = 0.45
			off += Vector3(-0.05, 0.08, 0.01) * a
			rot += Vector3(0.12 * sin(_inspect * TAU * 3.0) * a, 0.0, -0.1 * a)
		if _form.begins_with("knife_karambit"):
			# karambit: a mão sobe para o meio e vira a palma para a câmara, para se ver o giro inteiro
			sp_y = 0.2
			off += Vector3(-0.05, 0.1, 0.0) * a
			rot += Vector3(0.1 * a, 0.0, 0.35 * a)
		var iv := _ivar if shown == "edge" else 0
		if shown != "edge":
			# armas (como no Valorant): sobe ao centro com a boca a subir e rola para mostrar o lado esquerdo, pausa,
			# depois roda para mostrar o lado direito (a corrediça/carregador são verificados a meio), e volta
			off -= Vector3(-0.09, 0.05, 0.03) * a * ik
			var lift := _sstep(_inspect / 0.2) * (1.0 - _sstep((_inspect - 0.84) / 0.16))
			var s_l := _sstep(_inspect / 0.24) * (1.0 - _sstep((_inspect - 0.4) / 0.18))
			var s_r := _sstep((_inspect - 0.4) / 0.2) * (1.0 - _sstep((_inspect - 0.8) / 0.18))
			off += Vector3(-0.09, 0.05, 0.03) * lift * ik
			rot += Vector3((0.26 * s_l + 0.06 * s_r) * ik, 0.6 * sp_y * s_r, ir * (s_l - 0.35 * s_r))
		elif iv == 0 and not _form.begins_with("knife_"):
			# faca de base (visto no Valorant Mobile, 1034–1036 s): ergue-a quase na vertical, vira o punho para mostrar a
			# face da lâmina e segura, inclina para o outro lado e volta à guarda
			off -= Vector3(-0.09, 0.05, 0.03) * a * ik
			var up := _sstep(_inspect / 0.16) * (1.0 - _sstep((_inspect - 0.84) / 0.16))
			var flat := _sstep((_inspect - 0.12) / 0.18) * (1.0 - _sstep((_inspect - 0.5) / 0.14))
			var other := _sstep((_inspect - 0.5) / 0.14) * (1.0 - _sstep((_inspect - 0.74) / 0.14))
			off += Vector3(-0.07, 0.06, 0.01) * up
			rot += Vector3(0.18 * up, 0.75 * flat - 0.4 * other, -0.45 * up)
		else:
			match iv:
				1:  # lâmina levantada à frente da cara, a mostrar o outro lado
					off += Vector3(0.02, 0.04, 0.0) * a
					var kk := 0.4 if _form.begins_with("knife_karambit") else 1.0   # karambit: antebraço já vai rodado
					rot += Vector3(0.38 * kk * a, -0.6 * sp_y * spin, (0.1 * kk - 0.08 * (1.0 - kk)) * a)
				2:  # mais baixa e de lado, a mostrar o dorso e o padrão
					off += Vector3(0.0, -0.03, -0.02) * a
					rot += Vector3(-0.12 * a, 0.8 * sp_y * spin, ir * 1.4 * a)
				_: rot += Vector3(0.15 * a, sp_y * spin, ir * a)
	if _draw_k >= 0.0 and shown == "edge":
		# sacar a faca (Valorant Mobile 1737,8–1738,4 s, 15 fps): entra pela direita, deitada, sobe por cima da guarda e
		# assenta com um pequeno ressalto; com skin, a assinatura da coleção (rise: ergue-a na vertical junto à margem)
		var u := _draw_k
		var ent := 1.0 - _sstep(u / (0.42 if not _form.begins_with("knife_") else 0.3))
		off += Vector3(0.1, -0.12, 0.05) * ent * ent
		rot += Vector3(-0.2, 0.0, 0.4) * ent * ent
		if not _form.begins_with("knife_"):
			var bump := sin(clampf((u - 0.12) / 0.8, 0.0, 1.0) * PI)
			if _kst == "rise":
				var hold := _sstep((u - 0.15) / 0.2) * (1.0 - _sstep((u - 0.7) / 0.25))
				off += Vector3(-0.01, 0.1, 0.0) * hold
				rot += Vector3(0.18 * hold, 0.35 * sin(clampf((u - 0.3) / 0.45, 0.0, 1.0) * PI), -1.0 * hold)
			else:
				off += Vector3(-0.02, 0.04, 0.0) * bump
				rot += Vector3(0.1, 0.0, -0.25) * bump
	if _draw_k >= 0.0 and _form.begins_with("knife_butterfly"):
		# ao sacar a borboleta: a mão sobe um pouco para as voltas se verem e depois assenta
		var a := sin(clampf(_draw_k, 0.0, 1.0) * PI)
		off += Vector3(-0.04, 0.06, 0.0) * a
		rot += Vector3(0.1 * a, 0.0, -0.08 * a)
	if _eat >= 0.0:
		var a := sin(minf(_eat / 0.3, 1.0) * PI * 0.5) if _eat < 0.7 else 1.0 - ease((_eat - 0.7) / 0.3, 0.6)
		off += Vector3(-0.15, 0.13, 0.2) * a
		rot += Vector3(0.6, -0.4, 0) * a
	return Transform3D(Basis.from_euler(rot), off)

## Item-space swing for melee weapons.
func _swing_xf(s: Dictionary) -> Transform3D:
	if _swing < 0.0: return Transform3D()
	var a := _atk_curve(_swing)
	match s.get("atk", ""):
		"slash": return Transform3D(Basis.from_euler(Vector3(-1.25, 0.1, 0.95) * a), Vector3(-0.14, -0.02, -0.08) * a)
		"bash": return Transform3D(Basis.from_euler(Vector3(-1.3, 0.1, 0.62) * a), Vector3(-0.2, -0.03, -0.1) * a)
		# karambit: rasgão de lado (a garra puxa da direita para a esquerda), sem rodar o pulso para fora
		"hook": return Transform3D(Basis.from_euler(Vector3(-0.55, 0.75, -0.15) * a), Vector3(-0.13, 0.02, -0.08) * a)
	return Transform3D()

func swing(dur := 0.4) -> void:
	_swing = 0.0
	_swing_len = clampf(dur * 0.9, 0.22, 0.8)
	_punch_left = not _punch_left

## Shows an item in hand for a moment (the watering can while watering), then the previous one comes back.
func show_item(k: String, secs := 1.5) -> void:
	_temp = k
	_temp_until = t + secs

## Eating: the food comes into the hand, goes to the mouth, then the previous item comes back.
func eat(k := "") -> void:
	_eat = 0.0
	if k != "":
		_temp = k
		_temp_until = t + 1.6
		_eat = -0.25          # starts once the food is in hand

## Muzzle of the gun in hand, in world space (for the flash).
## janela de ejeção da arma (ponto «eject» do modelo; sem ele, um pouco atrás da boca) e a escala da vista da arma
func eject_point() -> Vector3:
	if item:
		for c in [item] + item.get_children():
			if c is Node and (c as Node).has_meta("eject") and is_instance_valid(c.get_meta("eject")): return (c.get_meta("eject") as Node3D).global_position
	var mz := muzzle()
	return mz.lerp(global_position, 0.55)

func view_scale() -> float:
	return global_transform.basis.get_scale().x

func muzzle() -> Vector3:
	var s := spec(shown)
	if item == null or not s.has("muzzle"): return global_transform * Vector3(0.12, -0.12, -0.75)
	return (pivot.global_transform * item.transform) * (s.muzzle as Vector3)

func reload(secs: float) -> void:
	_reload = 0.0
	_reload_len = secs
	_inspect = -1.0

## Sons da recarga presos à animação (como no Valorant): o carregador sai quando a mão o puxa (22%), entra quando
## volta ao sítio (66%) e o ferrolho/corrediça bate no fim (84%). Uma skin pode trazer os seus (rl_<coleção>_out/_in/_bolt).
const RL_SFX := [[0.22, "out", -1.0], [0.66, "in", 0.0], [0.84, "bolt", -2.0]]
func _reload_sfx(r0: float, r1: float) -> void:
	var w: Dictionary = Data.weapon_by_key.get(key, {})
	var c := str(w.get("cls", ""))
	if c == "" or c == "melee": return
	var sk := str(skins.get(key, ""))
	var col := sk.split(":")[0] if sk != "" else ""
	if col != "" and Data.skin_has_fx(col) and not Data.skin_fx_at(col, lv_of(key), "sound"): col = ""   # sons da skin: nível 2
	for e in RL_SFX:
		if r0 < float(e[0]) and r1 >= float(e[0]):
			var own := "rl_%s_%s" % [col, e[1]]
			if col != "" and Sfx.stream(own) != null: Sfx.play(own, float(e[2]) + 2.0)
			elif e[1] == "bolt":
				# sem som próprio de ferrolho: o da corrediça da pistola, mais grave nas armas maiores
				Sfx.play("rl_pistol_slide", float(e[2]), 1.0 if c == "sidearm" else 0.82)
			else: Sfx.play("reload_%s_%s" % [e[1], c], float(e[2]) + 2.0)

func cancel_reload() -> void:
	_reload = -1.0

func inspect() -> void:
	if _reload >= 0.0 or _swing >= 0.0: return
	var knife := _form.begins_with("knife_")
	if knife and _inspect > 0.3 and _inspect < 0.97:
		# combo: tocar outra vez a meio encadeia outra volta, mais rápida; à 3.ª seguida a aura acende
		_icombo += 1
		_ispeed = minf(1.0 + 0.3 * _icombo, 1.9)
		_inspect = 0.06
		if _icombo >= 2:
			_aura = 1.0
			_skin_fx(true)
	else:
		_icombo = 0
		_ispeed = 1.0
		_inspect = 0.0
		if knife: _skin_fx()
	var prev := _ivar
	_ivar = randi() % 3
	if _ivar == prev: _ivar = (_ivar + 1 + randi() % 2) % 3
	_marks.clear()

## Rasto de luz da lâmina (skins com brilho): fita entre a ponta e a base nos últimos 0,14 s, a desvanecer,
## só enquanto a faca golpeia, abre ou faz voltas.
func _trail_update() -> void:
	var col := _trail_col
	if col.a <= 0.0 and _aura > 0.0 and int(Settings.get_v("skin_fx")) >= 2 and str(skins.get("edge", "")).contains(":") \
		and Data.skin_fx_at(str(skins.get("edge", "")).split(":")[0], lv_of("edge"), "flourish"): col = _glow
	var active := item != null and shown == "edge" and col.a > 0.0 and (_swing >= 0.0 or _draw_k >= 0.0 or _inspect >= 0.0)
	if _trail == null:
		_trail = MeshInstance3D.new()
		_trail.mesh = ImmediateMesh.new()
		_trail.layers = 2
		_trail.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var m := StandardMaterial3D.new()
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
		m.cull_mode = BaseMaterial3D.CULL_DISABLED
		m.vertex_color_use_as_albedo = true
		_trail.material_override = m
		add_child(_trail)
	var im := _trail.mesh as ImmediateMesh
	im.clear_surfaces()
	if active:
		var holder := pivot.transform * item.transform
		if _tip[2] != "" and _kparts.has(_tip[2]): holder = holder * (_kparts[_tip[2]][0] as Node3D).transform
		_trail_pts.append([t, holder * (_tip[0] as Vector3), holder * (_tip[1] as Vector3)])
	# nas voltas da inspeção a ponta passa muito perto da câmara: rasto mais curto para não virar um leque
	var tl := 0.06 if (_inspect >= 0.0 and _swing < 0.0) else 0.14
	while not _trail_pts.is_empty() and t - float(_trail_pts[0][0]) > tl: _trail_pts.pop_front()
	if _trail_pts.size() < 2: return
	im.surface_begin(Mesh.PRIMITIVE_TRIANGLE_STRIP)
	for e in _trail_pts:
		var a := clampf(1.0 - (t - float(e[0])) / tl, 0.0, 1.0) * (0.6 if tl < 0.1 else 1.0)
		im.surface_set_color(Color(col, 0.85 * a * a))
		im.surface_add_vertex(e[1])
		im.surface_set_color(Color(col, 0.0))
		im.surface_add_vertex((e[1] as Vector3).lerp(e[2], 0.75))
	im.surface_end()

## som da skin da faca: ao sacar e no combo da inspeção o som próprio da coleção; ao inspecionar, o brilho curto
func _skin_fx(loud := false, draw := false) -> void:
	var col := str(skins.get("edge", "")).split(":")[0]
	if not Data.skin_fx_at(col, lv_of("edge"), "equip"): return
	if loud or draw: Sfx.play("skin_%s_equip" % col, -1.0 if loud else -6.0, 1.0, false)
	else: Sfx.play("skin_%s_layer" % col, -5.0)

## Aura da faca: partículas da cor da skin à volta da lâmina e rasto acesso mesmo nas skins sem brilho,
## enquanto dura o combo. Só com skin e com os efeitos ligados (reduzido = metade, sem rasto extra).
func _aura_update(d: float) -> void:
	var lvl := int(Settings.get_v("skin_fx"))
	var on := _aura > 0.0 and item != null and shown == "edge" and lvl > 0 and str(skins.get("edge", "")).contains(":") \
		and Data.skin_fx_at(str(skins.get("edge", "")).split(":")[0], lv_of("edge"), "flourish")
	if _aura > 0.0: _aura = maxf(0.0, _aura - d / (2.4 if _inspect >= 0.0 else 0.6))
	if on and _aura_p == null:
		_aura_p = CPUParticles3D.new()
		_aura_p.layers = 2
		_aura_p.amount = 28; _aura_p.lifetime = 0.55; _aura_p.local_coords = true
		_aura_p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
		_aura_p.emission_sphere_radius = 0.05
		_aura_p.direction = Vector3.UP; _aura_p.spread = 180.0
		_aura_p.initial_velocity_min = 0.05; _aura_p.initial_velocity_max = 0.25
		_aura_p.gravity = Vector3(0, 0.15, 0)
		_aura_p.scale_amount_min = 0.5; _aura_p.scale_amount_max = 1.0
		var qm := QuadMesh.new(); qm.size = Vector2(0.03, 0.03)
		var m := StandardMaterial3D.new()
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
		m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
		m.vertex_color_use_as_albedo = true
		m.albedo_texture = load("res://assets/fx/star_06.png")
		qm.material = m
		_aura_p.mesh = qm
		add_child(_aura_p)
	if _aura_p == null: return
	_aura_p.emitting = on
	if not on: return
	var g := Gradient.new()
	g.set_color(0, Color(_glow, 1.0)); g.set_color(1, Color(_glow2, 0.0))
	_aura_p.color_ramp = g
	_aura_p.color = Color(1, 1, 1, clampf(_aura * 1.4, 0.2, 1.0) * (1.0 if lvl >= 2 else 0.5))
	var holder := pivot.transform * item.transform
	if _tip[2] != "" and _kparts.has(_tip[2]): holder = holder * (_kparts[_tip[2]][0] as Node3D).transform
	_aura_p.position = holder * (_tip[0] as Vector3).lerp(_tip[1], 0.45)

func _mark(id: String, snd: String, db := -6.0) -> void:
	if _marks.has(id): return
	_marks[id] = true
	Sfx.play(snd, db)

## Carregador à parte: sai com a mão esquerda na recarga e volta a entrar; na inspeção desce um pouco e volta a
## encaixar (verificação do carregador).
func _mag_update() -> void:
	if not (_mag and is_instance_valid(_mag)): return
	var mt := _mag_rest
	if _reload >= 0.08 and _reload <= 0.82:
		var u := (_reload - 0.08) / 0.74
		var dip := sin(clampf((u - 0.2) / 0.6, 0.0, 1.0) * PI)
		mt.origin += Vector3(-0.012 * dip, -0.16 * dip, 0.012 * dip)
	elif _inspect >= 0.0 and not _parts.has("slide"):
		var mc := sin(clampf((_inspect - 0.62) / 0.26, 0.0, 1.0) * PI)
		mt.origin += Vector3(0.0, -0.028 * mc, 0.004 * mc)
	_mag.transform = mt

## Peças móveis (só nos modelos que as têm; sem a peça não acontece nada): a corrediça da pistola recua e volta em
## cada tiro, o ferrolho/manivela dá um sacão curto nos tiros e é puxado no fim da recarga, o gatilho é premido, e a
## inspeção puxa a corrediça (pistola) ou o ferrolho (espingarda) até meio para ver a câmara.
func _parts_update(d: float) -> void:
	_slide_k = move_toward(_slide_k, 0.0, d / 0.1)
	_bolt_j = move_toward(_bolt_j, 0.0, d / 0.08)
	_trig_k = move_toward(_trig_k, 0.0, d / 0.12)
	_cyl_a = move_toward(_cyl_a, _cyl_to, d * TAU * 1.2)
	if _cyl_a >= TAU and _cyl_to >= TAU: _cyl_a -= TAU; _cyl_to -= TAU
	if _parts.is_empty(): return
	var rl := 0.0      # 0..1: puxar e largar no fim da recarga
	if _reload >= 0.0: rl = _sstep(clampf((_reload - 0.8) / 0.06, 0.0, 1.0)) * (1.0 - _sstep(clampf((_reload - 0.9) / 0.035, 0.0, 1.0)))
	var ins := 0.0     # 0..1: verificação da câmara a meio da inspeção
	if _inspect >= 0.0: ins = 0.55 * _sstep(clampf((_inspect - 0.3) / 0.1, 0.0, 1.0)) * (1.0 - _sstep(clampf((_inspect - 0.52) / 0.08, 0.0, 1.0)))
	for pn in _parts:
		var pr: Array = _parts[pn]
		var nd: Node3D = pr[0]
		if not is_instance_valid(nd): continue
		var rest: Transform3D = pr[1]
		var tr: Vector3 = pr[2]
		match pn:
			"slide":
				var a := maxf(maxf(_slide_k * _slide_k, rl), ins)
				nd.transform = Transform3D(rest.basis, rest.origin + tr * a)
			"bolt":
				var a := maxf(maxf(0.35 * _bolt_j * _bolt_j, rl), ins)
				nd.transform = Transform3D(rest.basis, rest.origin + tr * a)
			"trigger":
				nd.transform = rest * Transform3D(Basis(Vector3.RIGHT, -0.35 * sin(_trig_k * PI * 0.5)), Vector3.ZERO)
			"cyl":
				# roda um sexto por tiro e, na inspeção, dá uma volta inteira
				var spin := TAU * _sstep(clampf((_inspect - 0.3) / 0.3, 0.0, 1.0)) if _inspect >= 0.0 else 0.0
				nd.transform = rest * Transform3D(Basis(Vector3.BACK, _cyl_a + spin), Vector3.ZERO)

## suavização 0→1 (devolve 0 antes e 1 depois do intervalo)
static func _sstep(x: float) -> float:
	var u := clampf(x, 0.0, 1.0)
	return u * u * (3.0 - 2.0 * u)

## Animações das facas: o canivete borboleta abre ao sacar e faz voltas na inspeção (a lâmina roda no pino do cabo
## seguro e o outro cabo abre e fecha); o karambit gira no dedo pelo anel. As mãos agarram a pose de base.
func _knife_anim(d: float) -> void:
	if item == null or shown != "edge": return
	if _draw_k >= 0.0:
		_draw_k += d / (1.05 if _form.begins_with("knife_butterfly") else (0.85 if _form.begins_with("knife_karambit") else float(KNIFE_DRAW_S.get(_kst, 0.5))))
		if _draw_k >= 1.0: _draw_k = -1.0
	if not _form.begins_with("knife_"):
		# faca de base com skin: «toss» (atira-a ao ar a rodar ponta sobre cabo e apanha) e «twirl» (roda no eixo da lâmina)
		# ao sacar e a meio da 1.ª inspeção; a mão abre enquanto a faca está no ar. As mãos agarram a pose de base.
		var u := -1.0
		var st := ""
		if _draw_k >= 0.0: u = (_draw_k - 0.14) / 0.56; st = _kst
		elif _inspect >= 0.0 and _ivar == 0: u = (_inspect - 0.3) / 0.28; st = _kst_i
		var a := 0.0
		var lift := 0.0
		var ax := Vector3.RIGHT
		_kopen = 0.0
		if u > 0.0 and u < 1.0:
			match st:
				"toss":
					a = -TAU * _sstep(u)
					lift = 0.09 * sin(u * PI)
					_kopen = clampf(sin(u * PI) * 1.6, 0.0, 1.0)
					if u > 0.85: _mark("catch", "knife", -8.0)
				"twirl":
					a = TAU * 2.0 * _sstep(u)
					ax = Vector3.BACK
					if u > 0.5: _mark("twirl", "knife", -10.0)
		if a == 0.0:
			item.transform = _item_base
		else:
			var s := spec(shown)
			var g: Vector3 = (s.r as Array)[0] if s.has("r") else Vector3.ZERO
			item.transform = _item_base * Transform3D(Basis(), g + Vector3(0, lift, 0)) * Transform3D(Basis(ax, a), Vector3.ZERO) * Transform3D(Basis(), -g)
		return
	if _form.begins_with("knife_butterfly") and _kparts.has("assy") and _kparts.has("bite"):
		var a := 0.0
		var b := 0.0
		if _draw_k >= 0.0:
			# ao sacar: abre com duas voltas aéreas (a lâmina roda no pino, o outro cabo bate e volta) e fecha no punho
			var u := ease(_draw_k, 0.7)
			a = -TAU * 2.0 * (1.0 - u) - PI * pow(1.0 - u, 3.0)
			b = deg_to_rad(165.0) * absf(sin((1.0 - u) * PI * 2.0))
			# os estalos das voltas e o fecho já vêm no bf_open (1,15 s), nos tempos desta curva (tools/sfx_v16.py)
		elif _inspect >= 0.0:
			# inspeção longa: as voltas ocupam quase toda a inspeção (0,05 a 0,93), em frases com pausas curtas
			var u := clampf((_inspect - 0.05) / 0.88, 0.0, 1.0)
			match _ivar:
				1:  # «aérea»: três voltas, pausa a mostrar a lâmina, mais três para o outro lado
					var e1 := _sstep(u / 0.42); var e2 := _sstep((u - 0.55) / 0.4)
					a = TAU * 3.0 * e1 - TAU * 3.0 * e2
					b = deg_to_rad(150.0) * (absf(sin(e1 * PI * 3.0)) + absf(sin(e2 * PI * 3.0)))
					for q in 3:
						if u > 0.42 * (0.2 + q * 0.31): _mark("flip%d" % q, "bf_flip", -8.0)
						if u > 0.55 + 0.4 * (0.2 + q * 0.31): _mark("flipb%d" % q, "bf_flip", -8.0)
				2:  # «leque»: quatro aberturas em ritmo, e no fim duas voltas aéreas até fechar
					var e1 := _sstep(u / 0.6); var e2 := _sstep((u - 0.62) / 0.35)
					var w := pow(sin(e1 * PI * 4.0), 2.0)
					a = -PI * 0.92 * w - TAU * 2.0 * e2
					b = PI * 0.92 * w + deg_to_rad(160.0) * absf(sin(e2 * PI * 2.0))
					for q in 4:
						if e1 > 0.2 + q * 0.25: _mark("fan%d" % q, "bf_click", -9.0)
					for q in 2:
						if e2 > 0.3 + q * 0.4: _mark("flipc%d" % q, "bf_flip", -8.0)
				_:  # «rolos»: duas voltas lentas, pausa, quatro rápidas
					var e1 := _sstep(u / 0.38); var e2 := _sstep((u - 0.5) / 0.48)
					a = -TAU * 2.0 * e1 - TAU * 4.0 * e2
					b = deg_to_rad(160.0) * (pow(sin(e1 * PI * 2.0), 2.0) + pow(sin(e2 * PI * 4.0), 2.0))
					for q in 2:
						if e1 > 0.25 + q * 0.5: _mark("flip%d" % q, "bf_flip", -8.0)
					for q in 4:
						if e2 > 0.12 + q * 0.25: _mark("flipd%d" % q, "bf_flip", -8.0)
			if u >= 1.0: _mark("close", "bf_click", -5.0)
		var A: Array = _kparts.assy
		var Bp: Array = _kparts.bite
		(A[0] as Node3D).transform = Transform3D((A[1] as Transform3D).basis * Basis(Vector3.RIGHT, a), (A[1] as Transform3D).origin)
		(Bp[0] as Node3D).transform = Transform3D((Bp[1] as Transform3D).basis * Basis(Vector3.RIGHT, b), (Bp[1] as Transform3D).origin)
	elif _form.begins_with("knife_karambit") and _kparts.has("ring_c"):
		# o karambit gira à volta do indicador, no anel: voltas completas de 360° com balanço (acelera e trava),
		# como nos jogos; ao sacar dá duas voltas e trava na mão
		var a := 0.0
		if _draw_k >= 0.0: a = -TAU * 2.0 * ease(_draw_k, 0.35)
		elif _inspect >= 0.0:
			var u := clampf((_inspect - 0.08) / 0.8, 0.0, 1.0)
			match _ivar:
				1:  # vai e volta: uma volta para trás, apanha, e duas para a frente
					var e1 := _sstep(u / 0.35); var e2 := _sstep((u - 0.45) / 0.5)
					a = TAU * e1 - TAU * 3.0 * e2
					for q in 4:
						if u > 0.12 + q * 0.22: _mark("spin%d" % q, "knife", -8.0)
				2:  # quatro voltas seguidas, cada vez mais depressa, e trava
					var f := _sstep(u / 0.9)
					a = -TAU * 4.0 * f * f
					for q in 6:
						if f > 0.1 + q * 0.15: _mark("spin%d" % q, "knife", -10.0)
				_:  # duas voltas, pausa a mostrar a lâmina, mais duas
					var e1 := _sstep(u / 0.4); var e2 := _sstep((u - 0.55) / 0.4)
					a = -TAU * 2.0 * e1 - TAU * 2.0 * e2
					for q in 4:
						if u > 0.08 + q * 0.24: _mark("spin%d" % q, "knife", -9.0)
		_kspin = absf(a - _ka_prev) > 0.02
		_ka_prev = a
		var rc: Vector3 = (_kparts.ring_c[1] as Transform3D).origin
		item.transform = _item_base * Transform3D(Basis(), rc) * Transform3D(Basis(Vector3.RIGHT, a), Vector3.ZERO) * Transform3D(Basis(), -rc)

func recoil(strength := 1.0) -> void:
	_inspect = -1.0
	# impulso na mola: o pico do coice fica ≈ strength (0,4 pistolas leves … 1,25 snipers, ver MatchView.vm_kick)
	_kick_v += 72.0 * strength
	_slide_k = 1.0; _bolt_j = 1.0; _trig_k = 1.0; _cyl_to += TAU / 6.0

func reach() -> void:
	_reach = 0.0

# --- targets for the rig (called during the skeleton update) ----------------------------------------
func _grip_target(g: Array, holder: Transform3D, right: bool, shoulder: Vector3) -> Transform3D:
	var p: Vector3 = holder * (g[0] as Vector3)
	var f: Vector3
	var th: Vector3
	if g.size() == 2:
		# wrap the handle: thumb towards its top, fingers turned towards where the forearm comes from
		th = (holder.basis * (g[1] as Vector3)).normalized()
		var from := p - shoulder
		f = from - th * from.dot(th)
		if f.length_squared() < 1e-6: f = Vector3.FORWARD
		f = f.normalized()
	else:
		f = (holder.basis * (g[1] as Vector3)).normalized()
		th = holder.basis * (g[2] as Vector3)
		th = (th - f * th.dot(f)).normalized()
	var palm := th.cross(f) if right else f.cross(th)
	var wrist := p - f * WRIST.x - palm * WRIST.y
	return Transform3D(Basis(f, th, f.cross(th)), wrist)

func _hand_pose(pos: Vector3, f: Vector3, th: Vector3) -> Transform3D:
	f = f.normalized()
	th = (th - f * th.dot(f)).normalized()
	return Transform3D(Basis(f, th, f.cross(th)), pos)

static var _hand_fit: Dictionary = {}
static var FIT_OVERRIDE := {}
static var FWD_BIAS := 0.0
static var ELBOW_BACK := false
static var ELBOW_POLE := Vector3(0.5, -0.7, 1.0)          # quanto os dedos da mão direita rodam para a frente da arma no punho      # dev/handfit.gd experimenta valores aqui
static func hand_fit() -> Dictionary:
	if _hand_fit.is_empty() and FileAccess.file_exists("res://data/hand_fit.json"):
		var f := FileAccess.open("res://data/hand_fit.json", FileAccess.READ)
		var j = JSON.parse_string(f.get_as_text())
		if j is Dictionary: _hand_fit = j
		if _hand_fit.is_empty(): _hand_fit = {"_": 0}
	return _hand_fit

func _set_wrap(a: ArmRig.Arm, g: Array, to_sk: Transform3D) -> void:
	var holder := _holder()
	a.wrap = true
	a.grip = to_sk * (holder * (g[0] as Vector3))
	a.grip_axis = (to_sk.basis * (holder.basis * (g[1] as Vector3))).normalized()
	a.grip_fwd = (to_sk.basis * (holder.basis * FWD)).normalized()
	a.fwd_bias = FWD_BIAS if a.right and str(Data.weapon_by_key.get(shown, {}).get("cls", "")) not in ["melee", ""] else 0.0
	if a.right and ELBOW_BACK and str(Data.weapon_by_key.get(shown, {}).get("cls", "")) not in ["melee", ""]:
		a.fwd_bias = -1.0
		a.pole = (to_sk.basis * ELBOW_POLE).normalized()
	a.side_dir = Vector3.ZERO
	if not a.right and a.pose == "handguard" and (g[1] as Vector3) == FWD:
		var ang := deg_to_rad(float(OS.get_environment("LH_ANG")) if OS.get_environment("LH_ANG") != "" else float(LH_ANG_W.get(shown.split("@")[0], LH_ANG)))
		a.side_dir = (to_sk.basis * (holder.basis * Vector3(cos(ang), sin(ang), 0.0))).normalized()
	a.grip_off = WRIST   # no espaço do esqueleto: a mão cresce com os braços (FPArmsModel.ARM_SCALE)
	# medido contra a malha real de cada arma (dev/handfit.gd): quanto a mão se afasta da pega e quanto
	# abre cada dedo para nenhum vértice da mão ficar dentro da arma
	var wk := shown.split("@")[0]
	var hf: Dictionary = (FIT_OVERRIDE.get(wk, hand_fit().get(wk, {})) as Dictionary).get("R" if a.right else "L", {})
	# ponto de pega corrigido (no espaço do modelo da arma): onde a mão fechada abraça o punho sem entrar na arma
	if hf.has("g"):
		var go: Array = hf.g
		a.grip = to_sk * (holder * ((g[0] as Vector3) + Vector3(float(go[0]), float(go[1]), float(go[2]))))
	a.fit_over = hf.get("f", {})
	var d: Array = hf.get("d", [0.0, 0.0])
	a.grip_off = WRIST + Vector2(float(d[0]), float(d[1]))
	# 3.º valor: a mão desce (−) ou sobe (+) ao longo da pega, em unidades do esqueleto
	if d.size() > 2: a.grip += a.grip_axis * float(d[2])
	# grossura da pega (para cada dedo dobrar até tocar na arma, sem a atravessar)
	var sd := spec(shown)
	var rk := ("r_rad" if a.right else "l_rad")
	a.grip_r = float(sd.get(rk, 0.0)) * holder.basis.get_scale().x * to_sk.basis.get_scale().x
	var hk := ("r_hull" if a.right else "l_hull")
	a.grip_hull.clear()
	if sd.has(hk):
		for q in (sd[hk] as PackedVector3Array): a.grip_hull.append(to_sk * (holder * q))

var _sh: Array[Vector3] = [Vector3(0.2, -0.37, 0.0), Vector3(-0.2, -0.37, 0.0)]   # shoulders, this node's space
var _reach_len := 0.58

func _holder() -> Transform3D:
	return pivot.transform * (_item_base if item else Transform3D())

## Keeps the item where the hands can actually hold it: pulled back towards the shoulders if an animation
## would carry it out of reach.
func _fit_reach() -> void:
	if item == null: return
	var s := spec(shown)
	if s.get("fist", false): return
	var push := Vector3.ZERO
	for i in 2:
		var key_ := "r" if i == 0 else "l"
		if not s.has(key_): continue
		# ombros à anca (sem o _ads_arms, que os leva com a arma apontada)
		var sh := _hip_shoulder(i)
		var w := _grip_target(s[key_], _holder(), i == 0, sh).origin
		var d := w - sh
		var lim := (rig.arms[0].l1 + rig.arms[0].l2) * _av_scale * 0.97 if not rig.arms.is_empty() else _reach_len * 0.97
		if d.length() > lim:
			var need := d.normalized() * (d.length() - lim)
			if need.length() > push.length(): push = need
	if push != Vector3.ZERO: pivot.position -= push

## ombro (0 direito, 1 esquerdo) no espaço deste nó com os braços na pose à anca (ombros da VM_POSE, tamanho normal)
func _hip_shoulder(i: int) -> Vector3:
	var sk := av.skel
	var b := sk.find_bone("RightUpperArm" if i == 0 else "LeftUpperArm")
	var mx := Transform3D(av.model.basis.orthonormalized().scaled_local(Vector3.ONE * _av_scale), _av_base + _sh_off)
	return av.transform * (mx * (sk.transform * sk.get_bone_global_rest(b).origin))

## Pulso da mão esquerda de guarda com a faca: entra depois da faca ao sacar, sai do ecrã a inspecionar, recua um
## pouco no golpe (contrapeso) e respira devagar, fora de fase com a direita.
func _knife_lh() -> Vector3:
	var w := 1.0
	if _draw_k >= 0.0: w = _sstep((_draw_k - 0.15) / 0.5)
	if _inspect >= 0.0: w *= 1.0 - _sstep(_inspect / 0.12) * (1.0 - _sstep((_inspect - 0.86) / 0.12))
	var p := KNIFE_LH_LOW.lerp(KNIFE_LH, w)
	if _swing >= 0.0: p += Vector3(-0.03, -0.04, 0.05) * maxf(0.0, _atk_curve(_swing))
	p += Vector3(0.0, sin(t * 1.6 + 1.0) * 0.004, 0.0)
	return p

func arm_targets(r: ArmRig, sk: Skeleton3D) -> void:
	# poses are in this node's space (camera space, real size): bring them into skeleton space
	var to_sk := sk.global_transform.affine_inverse() * global_transform
	var from_sk := to_sk.affine_inverse()
	var R: ArmRig.Arm = r.arms[0]
	var L: ArmRig.Arm = r.arms[1]
	_sh[0] = from_sk * sk.get_bone_global_pose(R.upper).origin
	_sh[1] = from_sk * sk.get_bone_global_pose(L.upper).origin
	_reach_len = (R.l1 + R.l2) * av.model.scale.x
	var mot := _motion()
	var rt: Transform3D
	var lt: Transform3D
	var s := spec(shown) if shown != "" and shown != "-" else {}
	# a apontar: em armas curtas a mão esquerda desce para o carregador, senão tapa a mira (Stinger)
	if ads_k > 0.0 and ADS_LDROP.has(shown) and s.has("l") and (s.l as Array).size() == 2:
		s = s.duplicate()
		s.l = [(s.l[0] as Vector3) + (ADS_LDROP[shown] as Vector3) * (ads_k * ads_k * (3.0 - 2.0 * ads_k)), s.l[1]]
	R.free = false; L.free = false
	R.pose = ""; L.pose = ""
	if work and (shown == "" or item == null):
		# both hands busy low in front (lockpicking, fixing)
		var j := Vector3(sin(t * 13.0) * 0.008, cos(t * 11.0) * 0.006, 0)
		rt = mot * Transform3D(Basis(), Vector3(0.07, -0.27, -0.37) * FPArmsModel.ARM_SCALE + j)
		lt = mot * Transform3D(Basis(), Vector3(-0.08, -0.28, -0.38) * FPArmsModel.ARM_SCALE - j)
		R.free = true; L.free = true; R.free_roll = 45.0; L.free_roll = 45.0
		R.curl = 0.7; L.curl = 0.6; R.thumb = 0.6; L.thumb = 0.5; R.index = 0.3; L.index = -1.0
	elif shown == "" or shown == "-" or item == null or s.get("fist", false):
		# fists: a loose guard low in the corners; punches jab forward
		rt = mot * Transform3D(Basis(), Vector3(0.17, -0.2, -0.38) * FPArmsModel.ARM_SCALE)
		lt = mot * Transform3D(Basis(), Vector3(-0.17, -0.2, -0.38) * FPArmsModel.ARM_SCALE)
		if _swing >= 0.0:
			var a := maxf(0.0, _atk_curve(_swing))
			var jab := Transform3D(Basis(), Vector3(0.0, 0.07, -0.22) * a)
			jab.origin.x = (0.05 if _punch_left else -0.05) * a
			if _punch_left: lt = jab * lt
			else: rt = jab * rt
		R.free = true; L.free = true; R.free_roll = 15.0; L.free_roll = 15.0
		R.curl = 1.0; L.curl = 1.0; R.thumb = 1.0; L.thumb = 1.0; R.index = -1.0; L.index = -1.0
	else:
		var holder := _holder()
		rt = _grip_target(s.r, holder, true, _sh[0])
		R.curl = s.get("curl", 0.95); R.index = s.get("trig", -1.0); R.thumb = s.get("thumb", 0.6)
		var cls := str(Data.weapon_by_key.get(shown, {}).get("cls", ""))
		R.pose = "knife" if cls == "melee" or shown.begins_with("edge") else "grip"
		if _kspin and _form.begins_with("knife_karambit"):
			R.pose = ""
			# a lâmina passa por baixo da mão: os outros dedos abrem, o indicador fica no anel
			R.curl = 0.35; R.thumb = 0.3
		if _kopen > 0.0:
			# faca no ar (assinatura «toss»): a mão abre e volta a fechar ao apanhar
			R.pose = ""
			R.curl = lerpf(R.curl, 0.2, _kopen); R.thumb = lerpf(R.thumb, 0.15, _kopen); R.index = -1.0
		var mag_out := _reload >= 0.08 and _reload <= 0.82 and s.has("mag")
		if s.has("l") and not mag_out:
			lt = _grip_target(s.l, holder, false, _sh[1])
			L.curl = s.get("curl", 0.95); L.index = -1.0; L.thumb = s.get("thumb", 0.6)
			# caçadeira de canos serrados: a mão esquerda segura a telha por baixo dos canos, não a mão direita
			L.pose = "handguard" if (s.l as Array)[1] is Vector3 and (s.l as Array)[1] == FWD else ("support" if cls == "sidearm" else "handguard")
		elif mag_out:
			# mão esquerda vai ao carregador, tira-o para baixo e volta a pô-lo
			var u := (_reload - 0.08) / 0.74
			var dip := sin(clampf((u - 0.2) / 0.6, 0.0, 1.0) * PI)
			var mp: Vector3 = holder * ((s.mag as Vector3) + Vector3(-0.02, -0.04 - 0.16 * dip, 0.02))
			lt = Transform3D(Basis(), mp)
			L.free = true; L.free_roll = 30.0
			L.curl = 0.8; L.index = -1.0; L.thumb = 0.5
		elif shown == "edge":
			# faca: mão esquerda de guarda, à vista em baixo à esquerda, aberta e solta (como no Valorant)
			lt = mot * Transform3D(Basis(), _knife_lh() * FPArmsModel.ARM_SCALE)
			L.free = true; L.free_roll = KNIFE_LH_ROLL
			L.curl = 0.12; L.index = -1.0; L.thumb = 0.1
		else:
			# free left hand rests low, out of view
			lt = mot * Transform3D(Basis(), Vector3(-0.22, -0.58, -0.24) * FPArmsModel.ARM_SCALE)
			L.free = true; L.free_roll = 0.0
			L.curl = 0.35; L.index = -1.0; L.thumb = 0.2
	if _reach >= 0.0 and (R.free or item == null):
		var a := sin(_reach * PI)
		rt = Transform3D(Basis(), Vector3(-0.05, -0.08, -0.08) * a) * rt
	R.target = Transform3D(to_sk.basis.orthonormalized() * rt.basis, to_sk * rt.origin)
	L.target = Transform3D(to_sk.basis.orthonormalized() * lt.basis, to_sk * lt.origin)
	R.pole = (to_sk.basis * Vector3(0.6, -1, 0.3)).normalized()
	L.pole = (to_sk.basis * Vector3(-0.6, -1, 0.3)).normalized()
	# handles: let the rig place hand and elbow
	R.wrap = false; L.wrap = false
	R.fit_over = {}; L.fit_over = {}
	if not R.free and item != null and not s.is_empty() and (s.r as Array).size() == 2: _set_wrap(R, s.r, to_sk)
	if not L.free and item != null and s.has("l") and (s.l as Array).size() == 2: _set_wrap(L, s.l, to_sk)
	# knuckles ride on the fist
	if knuck: knuck.visible = shown == "knuckles"
