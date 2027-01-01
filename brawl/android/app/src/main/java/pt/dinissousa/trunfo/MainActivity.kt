package pt.dinissousa.trunfo

import android.Manifest
import android.app.AppOpsManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageInstaller
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.PowerManager
import android.os.Process
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.slideInVertically
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.draw.clip
import androidx.compose.runtime.produceState
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.compose.runtime.DisposableEffect
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import org.json.JSONObject

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        BuildConfigLite.versao = runCatching { packageManager.getPackageInfo(packageName, 0).versionName ?: "1" }.getOrDefault("1")
        runCatching { Avisos.canais(this); Avisos.agendar(this) }
        setContent { Ecra() }
    }
}

private fun temSobreposicao(c: Context) = Settings.canDrawOverlays(c)

private fun temUtilizacao(c: Context): Boolean {
    val ops = c.getSystemService(Context.APP_OPS_SERVICE) as AppOpsManager
    val modo = if (Build.VERSION.SDK_INT >= 29) ops.unsafeCheckOpNoThrow(AppOpsManager.OPSTR_GET_USAGE_STATS, Process.myUid(), c.packageName)
    else @Suppress("DEPRECATION") ops.checkOpNoThrow(AppOpsManager.OPSTR_GET_USAGE_STATS, Process.myUid(), c.packageName)
    return modo == AppOpsManager.MODE_ALLOWED
}

/** Permissão (Android 13+) e notificações da app ligadas nas definições (em qualquer versão podem ser desligadas). */
private fun temNotificacoes(c: Context) = Avisos.podeNotificar(c)

/** Abre o Brawl Stars (depois de ligar o Trunfo). false se não estiver instalado. */
private fun abrirBrawl(c: Context): Boolean {
    val i = c.packageManager.getLaunchIntentForPackage(PACOTE_BRAWL) ?: return false
    return runCatching { c.startActivity(i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }.isSuccess
}

private fun semLimiteBateria(c: Context) =
    (c.getSystemService(Context.POWER_SERVICE) as? PowerManager)?.isIgnoringBatteryOptimizations(c.packageName) == true

private fun pedirSemLimiteBateria(c: Context) {
    val pacote = Uri.parse("package:${c.packageName}")
    @Suppress("BatteryLife")
    val tentativas = listOf(Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, pacote),
        Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS), Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, pacote))
    for (i in tentativas) {
        if (runCatching { c.startActivity(i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }.isSuccess) return
    }
}

/** Página das notificações desta app nas definições do Android. */
private fun abrirNotificacoes(c: Context) {
    val i = Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, c.packageName)
    if (runCatching { c.startActivity(i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }.isFailure)
        abrirDefinicoes(c, Settings.ACTION_APPLICATION_DETAILS_SETTINGS, true)
}

private fun codigoInstalado(c: Context): Long = runCatching {
    val pi = c.packageManager.getPackageInfo(c.packageName, 0)
    if (Build.VERSION.SDK_INT >= 28) pi.longVersionCode else @Suppress("DEPRECATION") pi.versionCode.toLong()
}.getOrDefault(0L)

/** Abre um ecrã das definições; se o aparelho não tiver a versão com o nome da app, abre a geral. */
private fun abrirDefinicoes(c: Context, acao: String, comPacote: Boolean) {
    val pacote = Uri.parse("package:${c.packageName}")
    val tentativas = if (comPacote) listOf(Intent(acao, pacote), Intent(acao)) else listOf(Intent(acao))
    for (i in tentativas) {
        if (runCatching { c.startActivity(i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }.isSuccess) return
    }
}

/** Instalada pelo browser ou por um ficheiro (fora de uma loja): no Android 13+ algumas permissões ficam
 *  "restritas" até se escolher «Permitir definições restritas» na Info da app. */
private fun instaladaForaDaLoja(c: Context): Boolean {
    if (Build.VERSION.SDK_INT < 33) return false
    return runCatching {
        // tudo o que não veio de uma loja: instalada pelo WhatsApp ou por outra app conta como "outra" origem
        // (antes o aviso só aparecia para ficheiros do browser ou do gestor de ficheiros)
        c.packageManager.getInstallSourceInfo(c.packageName).packageSource != PackageInstaller.PACKAGE_SOURCE_STORE
    }.getOrDefault(true)
}

data class Perfil(val nome: String, val rank: String?, val rankN: Int?, val prontos: Int, val trofeus: Int?, val icone: Int?)
data class Encontrado(val tag: String, val nome: String, val rank: Int?)

private const val TAG_CHARS = "0289PYLQGRJCUV"

/** Imagem do servidor (ícone de rank, de perfil…), guardada em cache no telemóvel. */
@Composable
internal fun ImagemServidor(caminho: String, tamanho: Int, raio: Int = 0, descricao: String? = null) {
    val ctx = LocalContext.current
    val bm by produceState<android.graphics.Bitmap?>(initialValue = null, caminho) {
        value = withContext(Dispatchers.IO) { runCatching { Imagens.carregar(ctx, caminho) }.getOrNull() }
    }
    Box(Modifier.size(tamanho.dp).clip(RoundedCornerShape(raio.dp))) {
        bm?.let { Image(it.asImageBitmap(), contentDescription = descricao, contentScale = ContentScale.Fit, modifier = Modifier.size(tamanho.dp)) }
    }
}

@Composable
private fun Ecra() {
    val ctx = LocalContext.current
    val prefs = remember { Prefs(ctx) }
    var tag by remember { mutableStateOf(prefs.tag) }          // o que está escrito: tag ou nome no jogo
    var encontrados by remember { mutableStateOf<List<Encontrado>>(emptyList()) }
    var ligado by remember { mutableStateOf(TrunfoService.aCorrer) }
    var refrescar by remember { mutableIntStateOf(0) }
    var perfil by remember { mutableStateOf<Perfil?>(null) }
    var perfilErro by remember { mutableStateOf<String?>(null) }
    var jogos by remember { mutableStateOf<Int?>(null) }
    var servidorOk by remember { mutableStateOf<Boolean?>(null) }
    var dadosHa by remember { mutableStateOf<Double?>(null) }
    var versao by remember { mutableStateOf<EstadoVersao>(EstadoVersao.AVer) }
    var verVersao by remember { mutableIntStateOf(0) }
    var avisosLigados by remember { mutableStateOf(prefs.avisos) }
    var sonsLigados by remember { mutableStateOf(prefs.sons) }
    var vozLigada by remember { mutableStateOf(prefs.voz) }
    var autoLigado by remember { mutableStateOf(prefs.autoLigar) }
    var avisos by remember { mutableStateOf(Avisos.guardadas(ctx)) }
    var melhorias by remember { mutableStateOf<Melhorias?>(null) }
    var novas by remember { mutableStateOf<List<NovidadeInfo>>(emptyList()) }

    // volta a verificar as permissões quando o Dinis regressa das definições
    val dono = LocalLifecycleOwner.current
    DisposableEffect(dono) {
        val obs = LifecycleEventObserver { _, ev ->
            if (ev == Lifecycle.Event.ON_RESUME) {
                refrescar++
                // estava ligado mas o Android fechou-o (bateria, atualização, reinício): volta a ligar sozinho
                val religou = prefs.ligado && !TrunfoService.aCorrer && temSobreposicao(ctx) && temUtilizacao(ctx) &&
                    prefs.tag.isNotBlank() && Arranque.religar(ctx)
                ligado = TrunfoService.aCorrer || religou
            }
        }
        dono.lifecycle.addObserver(obs)
        onDispose { dono.lifecycle.removeObserver(obs) }
    }
    // ao ligar o Trunfo abre-se o Brawl Stars; se antes aparecer o pedido das notificações, só depois da resposta
    var abrirBrawlDepois by remember { mutableStateOf(false) }
    val notifLauncher = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) {
        refrescar++
        if (abrirBrawlDepois) {
            abrirBrawlDepois = false
            abrirBrawl(ctx)
        }
    }
    var pediuNotif by remember { mutableStateOf(false) }
    var tentouSobre by remember { mutableStateOf(false) }
    var tentouUso by remember { mutableStateOf(false) }

    // quando se ativa a permissão nas definições, a app volta sozinha para a frente (sem ter de carregar em "voltar")
    DisposableEffect(Unit) {
        val ops = ctx.getSystemService(Context.APP_OPS_SERVICE) as AppOpsManager
        val principal = android.os.Handler(android.os.Looper.getMainLooper())
        var tinhaSobre = temSobreposicao(ctx)
        var tinhaUso = temUtilizacao(ctx)
        val ouvinte = AppOpsManager.OnOpChangedListener { _, pacote ->
            if (pacote != ctx.packageName) return@OnOpChangedListener
            principal.post {
                val sobreAgora = temSobreposicao(ctx)
                val usoAgora = temUtilizacao(ctx)
                // só quando uma permissão acabou de ser dada (não quando é tirada noutro lado)
                if ((sobreAgora && !tinhaSobre) || (usoAgora && !tinhaUso)) {
                    runCatching {
                        ctx.startActivity(Intent(ctx, MainActivity::class.java)
                            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_REORDER_TO_FRONT))
                    }
                }
                tinhaSobre = sobreAgora
                tinhaUso = usoAgora
                refrescar++
            }
        }
        runCatching { ops.startWatchingMode(AppOpsManager.OPSTR_SYSTEM_ALERT_WINDOW, ctx.packageName, ouvinte) }
        runCatching { ops.startWatchingMode(AppOpsManager.OPSTR_GET_USAGE_STATS, ctx.packageName, ouvinte) }
        onDispose { runCatching { ops.stopWatchingMode(ouvinte) } }
    }

    LaunchedEffect(tag) {
        perfil = null; perfilErro = null
        val escrito = tag.trim()
        val t = escrito.uppercase().removePrefix("#").replace('O', '0')
        // tags antigas podem ser curtas (#2PP); se não for uma tag, procura logo pelo nome
        val pareceTag = t.length in 3..12 && t.all { it in TAG_CHARS }
        val porNome = !escrito.startsWith("#") && escrito.length >= 3
        if (!pareceTag && !porNome) { encontrados = emptyList(); return@LaunchedEffect }
        delay(550)              // espera que acabe de escrever
        if (pareceTag) {
            // guarda já (o serviço usa-a mesmo que o servidor esteja em baixo); uma tag curta só depois de confirmada,
            // porque pode ser um nome que por acaso só tem letras de tag
            if (t.length >= 6) prefs.tag = "#$t"
            val r = withContext(Dispatchers.IO) { runCatching { Api.getJson("/api/jogador/$t") as JSONObject }.getOrNull() }
            if (r != null && !r.has("erro")) {
                prefs.tag = "#$t"
                Avisos.agendar(ctx)
                encontrados = emptyList()
                val bs = r.optJSONArray("brawlers")
                var prontos = 0
                if (bs != null) for (i in 0 until bs.length()) if ((bs.optJSONObject(i)?.optInt("power") ?: 0) >= 11) prontos++
                val rank = r.optString("rankedRankName", "").takeIf { it.isNotBlank() }?.let { Brawlers.bonito(it) }
                val rankN = if (r.has("rankedRank") && !r.isNull("rankedRank")) r.optInt("rankedRank").takeIf { it in 1..22 } else null
                perfil = Perfil(r.optString("name"), rank, rankN, prontos, if (r.has("trophies")) r.optInt("trophies") else null,
                    r.optJSONObject("icon")?.optInt("id")?.takeIf { it > 0 })
                return@LaunchedEffect
            }
            if (!porNome) {
                perfilErro = when {
                    r == null -> "Sem ligação ao servidor"
                    r.optInt("estado") == 404 -> "Não encontrei esta tag"
                    else -> "O servidor não respondeu"
                }
                return@LaunchedEffect
            }
        }
        // procurar pelo nome no jogo
        val q = java.net.URLEncoder.encode(escrito, "UTF-8")
        val r = withContext(Dispatchers.IO) { runCatching { Api.getJson("/api/procurar?q=$q") as JSONObject }.getOrNull() }
        val a = r?.optJSONArray("resultados")
        encontrados = if (a == null) emptyList() else (0 until a.length()).mapNotNull { i ->
            a.optJSONObject(i)?.let { o -> Encontrado(o.optString("tag"), o.optString("nome"), if (o.isNull("rank")) null else o.optInt("rank")) }
        }
        if (r == null) perfilErro = "Sem ligação ao servidor"
        else if (encontrados.isEmpty()) perfilErro = "Não encontrei esse nome. Usa a tag (está no teu perfil, por baixo do nome)."
    }
    LaunchedEffect(refrescar) {
        // novidades para ti: com a app aberta ficam só na lista (sem notificação)
        withContext(Dispatchers.IO) { runCatching { Avisos.verificar(ctx, notificar = false) } }
        avisos = Avisos.guardadas(ctx)
        withContext(Dispatchers.IO) { runCatching { Brawlers.carregarNomes(ctx) } }
        val s = withContext(Dispatchers.IO) { runCatching { Api.getJson("/api/saude") as JSONObject }.getOrNull() }
        servidorOk = s?.optBoolean("ok") == true
        dadosHa = s?.takeIf { it.has("dados_ha_h") && !it.isNull("dados_ha_h") }?.optDouble("dados_ha_h")
        jogos = s?.optJSONObject("estatisticas")?.optInt("batalhas")?.takeIf { it > 0 }
    }
    // o que subir e o que há de novo nesta conta (à parte: a 1.ª conta do dia pode demorar uns segundos)
    LaunchedEffect(perfil?.nome, refrescar) {
        val t = prefs.tag.removePrefix("#").trim()
        if (perfil == null || t.isBlank()) { melhorias = null; novas = emptyList(); return@LaunchedEffect }
        withContext(Dispatchers.IO) { runCatching { melhoriasDe(Api.getJson("/api/melhorias/$t") as JSONObject) }.getOrNull() }?.let { melhorias = it }
        withContext(Dispatchers.IO) { runCatching { novidadesDe(Api.getJson("/api/novidades/$t") as JSONObject) }.getOrNull() }?.let { novas = it }
    }
    // à parte do resto, para não esperar pelo servidor. Ao voltar à app confirma outra vez, sem tirar o que já dizia
    LaunchedEffect(refrescar, verVersao) {
        val e = withContext(Dispatchers.IO) { Versao.verificar(codigoInstalado(ctx)) }
        if (e != EstadoVersao.SemSaber || versao == EstadoVersao.AVer) versao = e
    }

    val sobre = remember(refrescar) { temSobreposicao(ctx) }
    val uso = remember(refrescar) { temUtilizacao(ctx) }
    val notif = remember(refrescar) { temNotificacoes(ctx) }
    val bateria = remember(refrescar) { semLimiteBateria(ctx) }
    val foraDaLoja = remember { instaladaForaDaLoja(ctx) }
    val tagOk = tag.trim().uppercase().removePrefix("#").replace('O', '0').let { t ->
        t.all { it in TAG_CHARS } && (t.length in 6..12 || (t.length in 3..5 && perfil != null))
    }
    // só 2 permissões são obrigatórias; as notificações pedem-se ao ligar, com um toque, e não bloqueiam nada
    val tudoPronto = sobre && uso && tagOk

    val pedirNotif = {
        if (Build.VERSION.SDK_INT >= 33 && !pediuNotif &&
            ctx.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            pediuNotif = true
            runCatching { notifLauncher.launch(Manifest.permission.POST_NOTIFICATIONS) }
        } else abrirNotificacoes(ctx)
    }
    EcraVista(
        Vista(tag, encontrados, perfil, perfilErro, ligado, sobre, uso, bateria, notif, tagOk, tudoPronto,
            foraDaLoja && ((tentouSobre && !sobre) || (tentouUso && !uso)), avisosLigados, vozLigada, sonsLigados, autoLigado, avisos, novas,
            melhorias, versao, BuildConfigLite.versao, servidorOk, dadosHa, jogos),
        Acoes(
            tag = { v -> tag = v.replace("\n", "").take(24) },
            escolher = { j -> tag = j.tag; encontrados = emptyList() },
            ligar = {
                if (ligado) {
                    ctx.startService(Intent(ctx, TrunfoService::class.java).setAction(TrunfoService.PARAR))
                    ligado = false
                } else {
                    prefs.ligado = true
                    ctx.startForegroundService(Intent(ctx, TrunfoService::class.java).setAction(TrunfoService.LIGAR))
                    ligado = true
                    // notificações: um toque no aviso do sistema, sem bloquear (o Trunfo funciona sem elas); depois abre
                    // o Brawl Stars
                    if (Build.VERSION.SDK_INT >= 33 && !notif) {
                        abrirBrawlDepois = true
                        if (runCatching { notifLauncher.launch(Manifest.permission.POST_NOTIFICATIONS) }.isFailure) {
                            abrirBrawlDepois = false
                            abrirBrawl(ctx)
                        }
                    } else abrirBrawl(ctx)
                }
            },
            sobre = { tentouSobre = true; abrirDefinicoes(ctx, Settings.ACTION_MANAGE_OVERLAY_PERMISSION, true) },
            uso = { tentouUso = true; abrirDefinicoes(ctx, Settings.ACTION_USAGE_ACCESS_SETTINGS, Build.VERSION.SDK_INT >= 29) },
            bateria = { pedirSemLimiteBateria(ctx) },
            info = { abrirDefinicoes(ctx, Settings.ACTION_APPLICATION_DETAILS_SETTINGS, true) },
            avisos = {
                val v = !avisosLigados
                avisosLigados = v
                prefs.avisos = v
                if (v && !notif) pedirNotif()
                Avisos.agendar(ctx)
            },
            autorizar = { pedirNotif() },
            voz = { vozLigada = !vozLigada; prefs.voz = vozLigada },
            sons = { sonsLigados = !sonsLigados; prefs.sons = sonsLigados },
            auto = { autoLigado = !autoLigado; prefs.autoLigar = autoLigado },
            atualizar = { url -> ctx.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url))) },
            repetir = { versao = EstadoVersao.AVer; verVersao++ },
        ),
    )
}

/** Tudo o que o ecrã mostra, sem ir buscar nada: dá para desenhar e testar qualquer estado. */
internal class Vista(
    val tag: String, val encontrados: List<Encontrado>, val perfil: Perfil?, val perfilErro: String?, val ligado: Boolean,
    val sobre: Boolean, val uso: Boolean, val bateria: Boolean, val notif: Boolean, val tagOk: Boolean, val tudoPronto: Boolean,
    val bloqueada: Boolean, val avisosLigados: Boolean, val voz: Boolean, val sons: Boolean, val auto: Boolean, val avisos: List<Aviso>,
    val novas: List<NovidadeInfo>, val melhorias: Melhorias?, val versao: EstadoVersao, val instalada: String, val servidorOk: Boolean?,
    val dadosHa: Double?, val jogos: Int?,
)

internal class Acoes(
    val tag: (String) -> Unit = {}, val escolher: (Encontrado) -> Unit = {}, val ligar: () -> Unit = {}, val sobre: () -> Unit = {},
    val uso: () -> Unit = {}, val bateria: () -> Unit = {}, val info: () -> Unit = {}, val avisos: () -> Unit = {},
    val autorizar: () -> Unit = {}, val voz: () -> Unit = {}, val sons: () -> Unit = {}, val auto: () -> Unit = {},
    val atualizar: (String) -> Unit = {}, val repetir: () -> Unit = {},
)

/** O ecrã da app. A ação (ligar) em cima; depois o que fazer à conta; no fim as definições. Num tablet, duas colunas. */
@Composable
internal fun EcraVista(v: Vista, a: Acoes) {
    BoxWithConstraints(Modifier.fillMaxSize().background(Cor.Tinta)) {
        val largo = maxWidth >= 760.dp
        Column(
            Modifier.fillMaxSize().verticalScroll(rememberScrollState()).statusBarsPadding().navigationBarsPadding().imePadding()
                .padding(horizontal = if (largo) 32.dp else 16.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            if (largo) Row(Modifier.widthIn(max = 1120.dp).fillMaxWidth()) {
                Column(Modifier.weight(0.46f)) { Comando(v, a); Definicoes(v, a, aberto = true); Rodape(v) }
                Spacer(Modifier.width(36.dp))
                Column(Modifier.weight(0.54f)) { Conselhos(v); Spacer(Modifier.height(32.dp)) }
            } else Column(Modifier.widthIn(max = 560.dp).fillMaxWidth()) {
                Comando(v, a)
                Conselhos(v)
                Definicoes(v, a, aberto = v.perfil == null)
                Rodape(v)
            }
        }
    }
}

@Composable
private fun Comando(v: Vista, a: Acoes) {
    Spacer(Modifier.height(22.dp))
    Row(verticalAlignment = Alignment.CenterVertically) {
        Image(painterResource(R.drawable.marca_solta), null, modifier = Modifier.size(64.dp))
        Spacer(Modifier.width(10.dp))
        Column(Modifier.weight(1f)) {
            Text("TRUNFO", style = Txt.hero, color = Cor.Txt)
            if (v.perfil == null) Text("Bans, picks e plano de jogo em cima do teu draft.", style = Txt.apoio, color = Cor.Txt2)
        }
    }
    Spacer(Modifier.height(14.dp))
    AvisoVersao(v.versao, v.instalada, onAtualizar = a.atualizar, onRepetir = a.repetir)
    Spacer(Modifier.height(10.dp))
    Conta(v, a)
    if (!(v.sobre && v.uso && v.bateria)) Permissoes(v, a)
    Spacer(Modifier.height(14.dp))
    val pode = v.tudoPronto || v.ligado
    Box(
        Modifier.fillMaxWidth().laje(if (!pode) Cor.Sup2 else if (v.ligado) Cor.Sup2 else Cor.Ouro,
            if (!pode) Cor.Labio else if (v.ligado) Cor.Bom else Cor.OuroLabio, Forma.cartao, 5.dp)
            .clickable(enabled = pode, role = androidx.compose.ui.semantics.Role.Button, onClick = a.ligar).heightIn(min = 62.dp)
            .padding(horizontal = 18.dp, vertical = 10.dp),
        contentAlignment = Alignment.Center,
    ) {
        if (v.ligado) Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.size(10.dp).background(Cor.Bom, CircleShape))
            Spacer(Modifier.width(10.dp))
            Column(Modifier.weight(1f)) {
                Text("TRUNFO LIGADO", style = Txt.seccao.copy(fontSize = 21.sp, lineHeight = 22.sp), color = Cor.Txt)
                Text("Abre o Brawl Stars: aparece no canto e acorda no draft.", style = Txt.apoio, color = Cor.Txt2)
            }
            Spacer(Modifier.width(10.dp))
            Text("Desligar", style = Txt.corpoForte, color = Cor.Txt2)
        } else Text(
            when { !v.tagOk -> "FALTA A TUA TAG"; !v.tudoPronto -> "FALTAM AS PERMISSÕES"; else -> "LIGAR E JOGAR" },
            style = Txt.seccao, color = if (pode) Cor.Tinta else Cor.Txt2)
    }
}

/** A conta: quem és, o rank e quantos brawlers tens prontos. O campo da tag só aparece quando faz falta. */
@Composable
private fun Conta(v: Vista, a: Acoes) {
    var mudar by remember(v.perfil?.nome) { mutableStateOf(false) }
    val p = v.perfil
    Column(Modifier.fillMaxWidth().laje(Cor.Sup).padding(14.dp)) {
        if (p != null && !mudar) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                p.icone?.let { ImagemServidor("/api/icone/$it", 58, 10, "Ícone de perfil"); Spacer(Modifier.width(12.dp)) }
                Column(Modifier.weight(1f)) {
                    Text(p.nome, style = Txt.nomeGrande.copy(fontSize = 26.sp, lineHeight = 28.sp), color = Cor.Txt, maxLines = 1,
                        overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis)
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        p.trofeus?.let { tr ->
                            Image(painterResource(R.drawable.ic_trofeu), contentDescription = "Troféus",
                                colorFilter = ColorFilter.tint(Cor.Ouro), modifier = Modifier.size(15.dp))
                            Spacer(Modifier.width(4.dp))
                            Text(milhar(tr), style = Txt.numero, color = Cor.Txt)
                            Spacer(Modifier.width(12.dp))
                        }
                        Text("${p.prontos} no nível 11", style = Txt.apoio, color = Cor.Txt2, maxLines = 1)
                    }
                }
                if (p.rankN != null) Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    ImagemServidor("/api/rank/${p.rankN}", 56, 0, p.rank ?: "Rank")
                    p.rank?.let { Text(it, style = Txt.apoio, color = Cor.Txt, maxLines = 1) }
                } else p.rank?.let { Text(it, style = Txt.apoio, color = Cor.Txt2) }
            }
            // Bronze a Ouro: escolha às cegas, sem bans nem draft (não há ecrã para ler); sem isto, um amigo nesses ranks
            // ligava o Trunfo e achava que estava avariado
            if (p.rankN != null && p.rankN < 10) {
                Spacer(Modifier.height(8.dp))
                Text("No Bronze, Prata e Ouro o Ranked é às cegas, sem bans nem draft: o Trunfo começa a ajudar no Diamante. " +
                    "Até lá, usa os conselhos em baixo.", style = Txt.apoio, color = Cor.Ouro)
            }
            Text("Mudar de conta", style = Txt.apoio, color = Cor.Txt2,
                modifier = Modifier.padding(top = 4.dp).clickable { mudar = true }.padding(vertical = 8.dp))
            return@Column
        }
        Text("A tua tag ou o teu nome no jogo", style = Txt.corpoForte, color = Cor.Txt)
        Spacer(Modifier.height(8.dp))
        Box(Modifier.fillMaxWidth().clip(Forma.carta).background(Cor.Tinta).padding(horizontal = 12.dp, vertical = 6.dp), contentAlignment = Alignment.CenterStart) {
            if (v.tag.isEmpty()) Text("#2PP…", style = Txt.nomeGrande, color = Cor.Txt2.copy(alpha = 0.5f))
            BasicTextField(
                value = v.tag, onValueChange = a.tag, singleLine = true, textStyle = Txt.nomeGrande.copy(color = Cor.Txt),
                cursorBrush = SolidColor(Cor.Ouro),
                keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.None, imeAction = ImeAction.Done),
                modifier = Modifier.fillMaxWidth().heightIn(min = 44.dp),
            )
        }
        Spacer(Modifier.height(10.dp))
        when {
            p != null -> Text("Conta atual: ${p.nome}", style = Txt.apoio, color = Cor.Txt2)
            v.encontrados.isNotEmpty() -> {
                Text("É algum destes?", style = Txt.corpoForte, color = Cor.Txt)
                v.encontrados.take(6).forEach { j ->
                    Row(Modifier.fillMaxWidth().heightIn(min = 48.dp).clickable { a.escolher(j) }.padding(vertical = 6.dp),
                        verticalAlignment = Alignment.CenterVertically) {
                        if (j.rank != null) ImagemServidor("/api/rank/${j.rank}", 32, 0, "Rank") else Spacer(Modifier.size(32.dp))
                        Spacer(Modifier.width(10.dp))
                        Text(j.nome, style = Txt.corpoForte, color = Cor.Txt, maxLines = 1, modifier = Modifier.weight(1f))
                        Text(j.tag, style = Txt.apoio, color = Cor.Txt2)
                    }
                }
                Text("Só aparecem jogadores de Ranked já vistos pelo Trunfo. Não estás? Usa a tag.", style = Txt.apoio, color = Cor.Txt2)
            }
            v.perfilErro != null -> Text(v.perfilErro, style = Txt.apoio, color = Cor.Mau)
            v.tag.trim().length < 3 -> Text("A tag está no teu perfil do jogo, por baixo do nome.", style = Txt.apoio, color = Cor.Txt2)
            else -> Text("A procurar…", style = Txt.apoio, color = Cor.Txt2)
        }
    }
}

@Composable
private fun Permissoes(v: Vista, a: Acoes) {
    Spacer(Modifier.height(10.dp))
    Column(Modifier.fillMaxWidth().laje(Cor.Sup)) {
        // 2 passos obrigatórios; a app volta sozinha depois de cada um
        Permissao("1. Mostrar por cima do jogo", "Na lista, toca em Trunfo e liga. A app volta sozinha.", v.sobre, a.sobre)
        Fio()
        Permissao("2. Acesso de utilização", "Só para saber quando o Brawl Stars está aberto. Liga o Trunfo.", v.uso, a.uso)
        Fio()
        // recomendado (não bloqueia): sem isto, alguns telemóveis (Xiaomi, Samsung…) fecham o Trunfo a meio
        Permissao("3. Bateria sem limites (recomendado)", "Para o Android não fechar o Trunfo enquanto jogas.", v.bateria, a.bateria)
    }
    // Android 13+: apps instaladas fora da Play Store têm de ser desbloqueadas uma vez
    AnimatedVisibility(v.bloqueada, enter = fadeIn(tween(240)) + slideInVertically(tween(240)) { -it / 4 }) {
        Column(Modifier.padding(top = 10.dp).fillMaxWidth().laje(Cor.OuroSuave).padding(14.dp)) {
            Text("O Android não deixou ligar?", style = Txt.corpoForte, color = Cor.Txt)
            Spacer(Modifier.height(4.dp))
            Text("Acontece com apps instaladas fora da Play Store. Faz isto uma vez: abre a Info da app, toca nos 3 pontos no canto " +
                "de cima e escolhe «Permitir definições restritas». Depois volta aqui e toca outra vez no passo.", style = Txt.apoio, color = Cor.Txt)
            Spacer(Modifier.height(10.dp))
            Botao("Abrir a Info da app", Modifier.clickable(onClick = a.info), estilo = Txt.corpoForte)
        }
    }
    Text("O Trunfo nunca toca no jogo: só lê o ecrã do draft, e pede-te isso quando lhe tocares no jogo.", style = Txt.apoio, color = Cor.Txt2,
        modifier = Modifier.padding(top = 10.dp, start = 2.dp, end = 2.dp))
}

@Composable
private fun Conselhos(v: Vista) {
    v.melhorias?.takeIf { !it.vazio }?.let { SeccaoSubir(it) }
    // o de agora (o teu dia, amigos, mapas) e, por baixo, o que já chegou em notificações. "Sobe o X" já está em cima
    val agora = v.novas.filter { it.tipo != "melhoria" }.take(5)
    val titulos = agora.map { it.titulo }.toSet()
    val antes = v.avisos.filter { it.titulo !in titulos && it.tipo != "amigo" }.take(4)
    if (agora.isEmpty() && antes.isEmpty()) return
    Seccao("NOVIDADES")
    Column(Modifier.fillMaxWidth().laje(Cor.Sup)) {
        agora.forEachIndexed { i, n -> if (i > 0) Fio(); LinhaNova(n.titulo, n.texto, n.brawler, n.rank, null) }
        antes.forEachIndexed { i, n -> if (i > 0 || agora.isNotEmpty()) Fio(); LinhaNova(n.titulo, n.texto, n.brawler, n.rank, quando(n.ts)) }
    }
}

@Composable
private fun Definicoes(v: Vista, a: Acoes, aberto: Boolean) {
    var aberta by remember(aberto) { mutableStateOf(aberto) }
    Seccao("DEFINIÇÕES")
    Column(Modifier.fillMaxWidth().laje(Cor.Sup)) {
        if (!aberta) {
            val on = { b: Boolean -> if (b) "ligado" else "desligado" }
            Row(Modifier.fillMaxWidth().clickable { aberta = true }.padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
                Text("Notificações ${if (v.avisosLigados) "ligadas" else "desligadas"}, comentador ${on(v.voz)}, sons ${if (v.sons) "ligados" else "desligados"}.",
                    style = Txt.corpo, color = Cor.Txt2, modifier = Modifier.weight(1f))
                Spacer(Modifier.width(12.dp))
                Text("Mudar", style = Txt.corpoForte, color = Cor.Ouro)
            }
            return@Column
        }
        val semAutorizacao = v.avisosLigados && !v.notif
        Interruptor("Notificações", if (semAutorizacao) "Toca para autorizar as notificações no Android."
            else "O que subir a seguir, hypercharges, mapas novos, buffs e nerfs e subidas dos amigos. No máximo uma dica por dia.",
            v.avisosLigados, a.avisos, if (semAutorizacao) a.autorizar else a.avisos, semAutorizacao)
        Fio()
        Interruptor("Comentador", "Uma voz em inglês diz cada brawler que se tranca, avisa quando é a tua vez e conta 3, 2, 1.", v.voz, a.voz)
        Fio()
        Interruptor("Sons", "Um som curto nos bans, na tua vez (sem o comentador), no plano e no fim do jogo.", v.sons, a.sons)
        Fio()
        Interruptor("Ligar sozinho", if (v.auto) "Pede para ler o ecrã sempre que abres o jogo e continua ligado 10 min depois de saíres. Enquanto lê, o Android esconde o texto das notificações."
            else "Desligado: no jogo aparece só o símbolo do Trunfo. Toca nele para ligar.", v.auto, a.auto)
    }
}

@Composable
private fun Interruptor(titulo: String, texto: String, ligado: Boolean, trocar: () -> Unit, tocar: () -> Unit = trocar, alerta: Boolean = false) {
    Row(Modifier.fillMaxWidth().clickable(onClick = tocar).padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f)) {
            Text(titulo, style = Txt.corpoForte, color = Cor.Txt)
            Text(texto, style = Txt.apoio, color = if (alerta) Cor.Ouro else Cor.Txt2)
        }
        Spacer(Modifier.width(12.dp))
        Switch(checked = ligado, onCheckedChange = { trocar() },
            colors = SwitchDefaults.colors(checkedTrackColor = Cor.Ouro, checkedThumbColor = Cor.Tinta,
                uncheckedTrackColor = Cor.Sup3, uncheckedThumbColor = Cor.Txt2, uncheckedBorderColor = Cor.Sup3))
    }
}

@Composable
private fun Rodape(v: Vista) {
    val velhos = (v.dadosHa ?: 0.0) > 12
    Row(Modifier.padding(top = 22.dp, start = 2.dp), verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.size(8.dp).background(when { v.servidorOk == null -> Cor.Txt2; v.servidorOk == false || velhos -> Cor.Mau; else -> Cor.Bom }, CircleShape))
        Spacer(Modifier.width(8.dp))
        Text(when {
            v.servidorOk == null -> "A verificar o servidor…"
            v.servidorOk == false -> "Servidor sem resposta"
            velhos -> "Dados antigos (${Math.round((v.dadosHa ?: 0.0) / 24)} dias)"
            else -> "Dados em dia" + (v.dadosHa?.let { if (it < 1) ", de há menos de 1 h" else ", de há ${Math.round(it)} h" } ?: "") +
                (v.jogos?.let { ". ${if (it >= 2_000_000) "${it / 1_000_000} milhões de" else milhar(it)} jogos de Ranked das últimas 4 semanas." } ?: "")
        }, style = Txt.apoio, color = Cor.Txt2)
    }
    Text("Feito por dinissousa.pt. Não é uma app oficial da Supercell.", style = Txt.apoio, color = Cor.Txt2,
        modifier = Modifier.padding(top = 8.dp, start = 2.dp, bottom = 28.dp))
}

private fun quando(ts: Long): String {
    val s = System.currentTimeMillis() / 1000 - ts
    return when {
        s < 3600 -> "agora"
        s < 86_400 -> "há ${s / 3600} h"
        s < 2 * 86_400 -> "ontem"
        else -> java.text.SimpleDateFormat("dd/MM", java.util.Locale("pt", "PT")).format(java.util.Date(ts * 1000))
    }
}

@Composable
private fun Permissao(titulo: String, texto: String, ok: Boolean, onClick: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().clickable(enabled = !ok, onClick = onClick).padding(horizontal = 14.dp, vertical = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        // estado: ✓ feito, ✕ ainda falta
        val cor = if (ok) Cor.Bom else Cor.Mau
        Box(Modifier.size(26.dp).background(cor.copy(alpha = 0.16f), CircleShape), contentAlignment = Alignment.Center) {
            Text(if (ok) "✓" else "✕", style = Txt.corpoForte, color = cor)
        }
        Column(Modifier.weight(1f)) {
            Text(titulo, style = Txt.corpoForte, color = Cor.Txt)
            Text(if (ok) "Feito." else texto, style = Txt.apoio, color = Cor.Txt2)
        }
        if (!ok) {
            Botao("Permitir", estilo = Txt.corpoForte)
        }
    }
}
