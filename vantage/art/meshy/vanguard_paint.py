# Vandal v5 (Meshy sem textura): acabamento por defeito pintado no modelo alto (frame do jogo: boca +Y, cima +Z).
# Cinza / preto / gunmetal, metal limpo, sem brilho próprio. Atributo "finish": R = albedo, G = rugosidade, B = metálico.
import numpy as np
me = hi.data
co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
x, y, z = co[:, 0], co[:, 1], co[:, 2]
POLY  = (0.040, 0.62, 0.00)   # polímero preto (punho, carregador, guarda-mão)
STOCK = (0.052, 0.58, 0.00)   # coronha: polímero carvão
RCV   = (0.065, 0.45, 0.20)   # caixa da culatra: metal preto/carvão
GUNM  = (0.200, 0.32, 0.70)   # gunmetal: cano, freio de boca, mira, tubo de gás, gatilho
f = np.tile(np.array(RCV), (len(co), 1))
f[y < -0.165] = STOCK
f[(y > -0.175) & (y < -0.04) & (z < -0.042)] = POLY                      # punho
f[(y > 0.012) & (y < 0.20) & (z < -0.044)] = POLY                        # carregador
f[(y > 0.17) & (y < 0.405) & (z < 0.022)] = POLY                         # guarda-mão (fino)
f[(y > 0.17) & (y < 0.43) & (z >= 0.022)] = GUNM                         # tubo de gás por cima
f[(y > 0.105) & (y < 0.205) & (z > 0.042)] = GUNM                        # mira traseira
f[y >= 0.405] = GUNM                                                      # bloco de gás, mira da frente, cano, freio
f[(y > -0.056) & (y < -0.030) & (z < -0.045) & (z > -0.080) & (np.abs(x) < 0.008)] = GUNM   # gatilho
f[(y > -0.12) & (y < -0.03) & (z > -0.03) & (z < -0.003) & (np.abs(x) > 0.022)] = GUNM      # alavanca lateral
ca = me.color_attributes.new("finish", "FLOAT_COLOR", "POINT")
ca.data.foreach_set("color", np.c_[f, np.ones(len(f))].ravel().astype(np.float32))
me.materials.clear()
m = bpy.data.materials.new("vandal_default"); m.use_nodes = True; nt = m.node_tree
pr = [n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"][0]
at = nt.nodes.new("ShaderNodeVertexColor"); at.layer_name = "finish"
sp = nt.nodes.new("ShaderNodeSeparateColor")
nt.links.new(at.outputs["Color"], sp.inputs["Color"])
g = nt.nodes.new("ShaderNodeCombineColor")
for i in ("Red", "Green", "Blue"): nt.links.new(sp.outputs["Red"], g.inputs[i])
nt.links.new(g.outputs["Color"], pr.inputs["Base Color"])
nt.links.new(sp.outputs["Green"], pr.inputs["Roughness"])
nt.links.new(sp.outputs["Blue"], pr.inputs["Metallic"])
me.materials.append(m)
print("PAINT", {k: int((np.abs(f - np.array(v)).sum(1) < 1e-6).sum()) for k, v in dict(POLY=POLY, STOCK=STOCK, RCV=RCV, GUNM=GUNM).items()}, flush=True)
