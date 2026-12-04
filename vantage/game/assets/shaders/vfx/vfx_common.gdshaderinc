// Comum aos efeitos das habilidades e das skins. Ruído: assets/fx/vfx_noise.png (tools/vfx_noise.py)
// R suave, G fino, B células, A linhas; repete sem costura.
uniform sampler2D noise_tex : hint_default_white, filter_linear_mipmap, repeat_enable;

float vfx_fres(vec3 n, vec3 v, float p) {
	return pow(1.0 - clamp(abs(dot(n, v)), 0.0, 1.0), p);
}
// ruído com o domínio torcido por outra amostra (fumo e fogo menos "carimbados")
float vfx_warp(vec2 uv, float t) {
	vec2 w = texture(noise_tex, uv * 0.7 + vec2(t * 0.05, -t * 0.03)).rg - 0.5;
	return texture(noise_tex, uv + w * 0.35 + vec2(-t * 0.02, t * 0.04)).r;
}
