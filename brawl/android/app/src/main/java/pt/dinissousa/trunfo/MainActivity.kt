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
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.slideInVertically
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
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

private fun milhar(n: Int) = n.toString().reversed().chunked(3).joinToString(" ").reversed()

/** Imagem do servidor (ícone de rank, de perfil…), guardada em cache no telemóvel. */
@Composable
private fun ImagemServidor(caminho: String, tamanho: Int, raio: Int = 0, descricao: String? = null) {
    val ctx = LocalContext.current
    val bm by produceState<android.graphics.Bitmap?>(initialValue = null, caminho) {
        value = withContext(Dispatchers.IO) { runCatching { Imagens.carregar(ctx, caminho) }.getOrNull() }
    }
    Box(Modifier.size(tamanho.dp).clip(RoundedCornerShape(raio.dp))) {
        bm?.let { Image(it.asImageBitmap(), contentDescription = descricao, contentScale = ContentScale.Fit, modifier = Modifier.size(tamanho.dp)) }
    }
}
data class Novidade(val codigo: Long, val versao: String, val url: String)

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
    var novidade by remember { mutableStateOf<Novidade?>(null) }
    var avisosLigados by remember { mutableStateOf(prefs.avisos) }
    var sonsLigados by remember { mutableStateOf(prefs.sons) }
    var vozLigada by remember { mutableStateOf(prefs.voz) }
    var autoLigado by remember { mutableStateOf(prefs.autoLigar) }
    var avisos by remember { mutableStateOf(Avisos.guardadas(ctx)) }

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
        val s = withContext(Dispatchers.IO) { runCatching { Api.getJson("/api/saude") as JSONObject }.getOrNull() }
        servidorOk = s?.optBoolean("ok") == true
        dadosHa = s?.takeIf { it.has("dados_ha_h") && !it.isNull("dados_ha_h") }?.optDouble("dados_ha_h")
        jogos = s?.optJSONObject("estatisticas")?.optInt("batalhas")?.takeIf { it > 0 }
        novidade = withContext(Dispatchers.IO) {
            runCatching {
                val c = java.net.URL("https://api.github.com/repos/solobxy/parou-dados/releases/tags/trunfo-android").openConnection() as java.net.HttpURLConnection
                c.connectTimeout = 6000; c.readTimeout = 10000
                c.setRequestProperty("Accept", "application/vnd.github+json")
                val j = try { JSONObject(c.inputStream.bufferedReader().use { it.readText() }) } finally { c.disconnect() }
                val corpo = j.optString("body")
                val codigo = Regex("codigo=(\\d+)").find(corpo)?.groupValues?.get(1)?.toLong() ?: 0L
                val versao = Regex("versao=([0-9.]+)").find(corpo)?.groupValues?.get(1) ?: ""
                val a = j.getJSONArray("assets")
                var url = ""
                for (i in 0 until a.length()) { val o = a.getJSONObject(i); if (o.optString("name").endsWith(".apk")) url = o.optString("browser_download_url") }
                if (codigo > codigoInstalado(ctx) && url.isNotEmpty()) Novidade(codigo, versao, url) else null
            }.getOrNull()
        }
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

    Box(Modifier.fillMaxSize().background(Cor.Tinta)) {
        Column(
            Modifier.fillMaxSize().verticalScroll(rememberScrollState()).statusBarsPadding().navigationBarsPadding().imePadding()
                .padding(horizontal = 20.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Column(Modifier.widthIn(max = 520.dp).fillMaxWidth()) {
                Spacer(Modifier.height(28.dp))
                // cabeçalho
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Image(painterResource(R.drawable.marca), null, modifier = Modifier.size(48.dp).clip(RoundedCornerShape(13.dp)))
                    Spacer(Modifier.width(14.dp))
                    Text("TRUNFO", style = Txt.hero, color = Cor.Txt)
                }
                Spacer(Modifier.height(10.dp))
                Text("Bans, picks e plano de jogo em cima do teu draft, tirados de milhões de jogos de Ranked.",
                    style = Txt.corpo, color = Cor.Txt2)

                AnimatedVisibility(novidade != null, enter = fadeIn(tween(240)) + slideInVertically(tween(240)) { -it / 4 }) {
                    novidade?.let { n ->
                        Row(
                            Modifier.padding(top = 18.dp).fillMaxWidth().background(Cor.OuroSuave, RoundedCornerShape(16.dp))
                                .border(1.dp, Cor.Ouro.copy(alpha = 0.4f), RoundedCornerShape(16.dp))
                                .clickable { ctx.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(n.url))) }.padding(14.dp),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Column(Modifier.weight(1f)) {
                                Text("Há uma versão nova${if (n.versao.isNotEmpty()) " (${n.versao})" else ""}", style = Txt.corpoForte, color = Cor.Txt)
                                Text("Toca para descarregar e instalar.", style = Txt.apoio, color = Cor.Txt2)
                            }
                            Text("Atualizar", style = Txt.corpoForte, color = Cor.Ouro)
                        }
                    }
                }

                // conta
                Rotulo("A tua conta")
                val forma = RoundedCornerShape(16.dp)
                Column(Modifier.fillMaxWidth().background(Cor.Sup, forma).border(1.dp, Cor.Linha, forma).padding(16.dp)) {
                    Text("Tag ou nome no jogo", style = Txt.apoio, color = Cor.Txt2)
                    Spacer(Modifier.height(6.dp))
                    Box {
                        if (tag.isEmpty()) Text("#2PP… ou o teu nome", style = Txt.nomeGrande, color = Cor.Txt2.copy(alpha = 0.45f))
                        BasicTextField(
                            value = tag,
                            onValueChange = { v -> tag = v.replace("\n", "").take(24) },
                            singleLine = true,
                            textStyle = Txt.nomeGrande.copy(color = Cor.Txt),
                            cursorBrush = SolidColor(Cor.Ouro),
                            keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.None, imeAction = ImeAction.Done),
                            modifier = Modifier.fillMaxWidth().heightIn(min = 44.dp),
                        )
                    }
                    Spacer(Modifier.height(10.dp))
                    when {
                        perfil != null -> {
                            val p = perfil!!
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                p.icone?.let { ImagemServidor("/api/icone/$it", 48, 12, "Ícone de perfil"); Spacer(Modifier.width(12.dp)) }
                                Column(Modifier.weight(1f)) {
                                    Text(p.nome, style = Txt.corpoForte, color = Cor.Txt, maxLines = 1)
                                    p.trofeus?.let { tr ->
                                        Row(verticalAlignment = Alignment.CenterVertically) {
                                            Image(painterResource(R.drawable.ic_trofeu), contentDescription = "Troféus",
                                                colorFilter = ColorFilter.tint(Cor.Ouro), modifier = Modifier.size(16.dp))
                                            Spacer(Modifier.width(5.dp))
                                            Text(milhar(tr), style = Txt.numero, color = Cor.Txt)
                                        }
                                    }
                                }
                                if (p.rankN != null) {
                                    Column(horizontalAlignment = Alignment.CenterHorizontally) {
                                        ImagemServidor("/api/rank/${p.rankN}", 44, 0, p.rank ?: "Rank")
                                        p.rank?.let { Text(it, style = Txt.apoio, color = Cor.Txt2, maxLines = 1) }
                                    }
                                } else p.rank?.let { Text(it, style = Txt.apoio, color = Cor.Txt2) }
                            }
                            Spacer(Modifier.height(8.dp))
                            Text("${p.prontos} brawlers prontos para Ranked (nível 11)", style = Txt.apoio, color = Cor.Txt2)
                            // Bronze a Ouro: escolha às cegas, sem bans nem draft (não há ecrã para ler); sem isto, um amigo
                            // nesses ranks ligava o Trunfo e achava que estava avariado
                            if (p.rankN != null && p.rankN < 10) {
                                Spacer(Modifier.height(6.dp))
                                Text("No Bronze, Prata e Ouro o Ranked é às cegas, sem bans nem draft: o Trunfo começa a ajudar " +
                                    "no Diamante. Até lá, as notificações já te dão dicas.", style = Txt.apoio, color = Cor.Ouro)
                            }
                        }
                        encontrados.isNotEmpty() -> {
                            Text("É algum destes?", style = Txt.apoio, color = Cor.Txt2)
                            Spacer(Modifier.height(4.dp))
                            encontrados.take(6).forEach { j ->
                                Row(
                                    Modifier.fillMaxWidth().heightIn(min = 48.dp).clip(RoundedCornerShape(12.dp))
                                        .clickable { tag = j.tag; encontrados = emptyList() }.padding(horizontal = 4.dp, vertical = 6.dp),
                                    verticalAlignment = Alignment.CenterVertically,
                                ) {
                                    if (j.rank != null) ImagemServidor("/api/rank/${j.rank}", 30, 0, "Rank") else Spacer(Modifier.size(30.dp))
                                    Spacer(Modifier.width(10.dp))
                                    Text(j.nome, style = Txt.corpoForte, color = Cor.Txt, maxLines = 1, modifier = Modifier.weight(1f))
                                    Text(j.tag, style = Txt.apoio, color = Cor.Txt2)
                                }
                            }
                            Spacer(Modifier.height(4.dp))
                            Text("Só aparecem jogadores de Ranked já vistos pelo Trunfo. Não estás? Usa a tag.", style = Txt.apoio, color = Cor.Txt2)
                        }
                        perfilErro != null -> Text(perfilErro!!, style = Txt.apoio, color = Cor.Mau)
                        tag.trim().length < 3 -> Text("Escreve a tua tag (está no teu perfil, por baixo do nome) ou o teu nome no jogo.", style = Txt.apoio, color = Cor.Txt2)
                        else -> Text("A procurar…", style = Txt.apoio, color = Cor.Txt2)
                    }
                }

                if (sobre && uso && bateria) {
                    // tudo dado: não é preciso ver isto todos os dias
                    Text("Permissões dadas.", style = Txt.apoio, color = Cor.Txt2, modifier = Modifier.padding(top = 14.dp, start = 4.dp))
                } else {
                // permissões: 2 passos; a app volta sozinha depois de cada um
                val feitos = (if (sobre) 1 else 0) + (if (uso) 1 else 0)
                Rotulo(if (feitos == 2) "Permissões" else "Permissões · ${feitos} de 2")
                Column(Modifier.fillMaxWidth().background(Cor.Sup, forma).border(1.dp, Cor.Linha, forma)) {
                    Permissao("1. Mostrar por cima do jogo", "Na lista, toca em Trunfo e liga. A app volta sozinha.", sobre) {
                        tentouSobre = true
                        abrirDefinicoes(ctx, Settings.ACTION_MANAGE_OVERLAY_PERMISSION, true)
                    }
                    Separador()
                    Permissao("2. Acesso de utilização", "Só para saber quando o Brawl Stars está aberto. Liga o Trunfo.", uso) {
                        tentouUso = true
                        abrirDefinicoes(ctx, Settings.ACTION_USAGE_ACCESS_SETTINGS, Build.VERSION.SDK_INT >= 29)
                    }
                    Separador()
                    // recomendado (não bloqueia): sem isto, alguns telemóveis (Xiaomi, Samsung…) fecham o Trunfo a meio
                    Permissao("3. Bateria sem limites (recomendado)", "Para o Android não fechar o Trunfo enquanto jogas.", bateria) {
                        pedirSemLimiteBateria(ctx)
                    }
                }
                }
                // Android 13+: apps instaladas fora da Play Store têm de ser desbloqueadas uma vez
                AnimatedVisibility(foraDaLoja && ((tentouSobre && !sobre) || (tentouUso && !uso)),
                    enter = fadeIn(tween(240)) + slideInVertically(tween(240)) { -it / 4 }) {
                    Column(Modifier.padding(top = 12.dp).fillMaxWidth().background(Cor.OuroSuave, RoundedCornerShape(16.dp))
                        .border(1.dp, Cor.Ouro.copy(alpha = 0.4f), RoundedCornerShape(16.dp)).padding(14.dp)) {
                        Text("O Android não deixou ligar?", style = Txt.corpoForte, color = Cor.Txt)
                        Spacer(Modifier.height(4.dp))
                        Text("Acontece com apps instaladas fora da Play Store. Faz isto uma vez: abre a Info da app, toca nos 3 pontos " +
                                "no canto de cima e escolhe «Permitir definições restritas». Depois volta aqui e toca outra vez no passo.",
                            style = Txt.apoio, color = Cor.Txt)
                        Spacer(Modifier.height(10.dp))
                        Text("Abrir a Info da app", style = Txt.corpoForte, color = Cor.Tinta,
                            modifier = Modifier.background(Cor.Ouro, RoundedCornerShape(12.dp))
                                .clickable { abrirDefinicoes(ctx, Settings.ACTION_APPLICATION_DETAILS_SETTINGS, true) }
                                .padding(horizontal = 14.dp, vertical = 9.dp))
                    }
                }
                Text("A leitura do ecrã é pedida no jogo, quando tocares no botão do Trunfo. O Trunfo nunca toca no jogo " +
                        "e funciona com o Brawl Stars em qualquer língua.",
                    style = Txt.apoio, color = Cor.Txt2, modifier = Modifier.padding(top = 10.dp, start = 4.dp, end = 4.dp))

                Spacer(Modifier.height(22.dp))
                val corBotao by animateColorAsState(if (!tudoPronto) Cor.Sup3 else if (ligado) Cor.Sup2 else Cor.Ouro, tween(240), label = "botao")
                Box(
                    Modifier.fillMaxWidth().height(56.dp).background(corBotao, RoundedCornerShape(18.dp))
                        .then(if (ligado) Modifier.border(1.dp, Cor.Linha, RoundedCornerShape(18.dp)) else Modifier)
                        .clickable(enabled = tudoPronto || ligado) {
                            if (ligado) {
                                ctx.startService(Intent(ctx, TrunfoService::class.java).setAction(TrunfoService.PARAR))
                                ligado = false
                            } else {
                                prefs.ligado = true
                                ctx.startForegroundService(Intent(ctx, TrunfoService::class.java).setAction(TrunfoService.LIGAR))
                                ligado = true
                                // notificações: um toque no aviso do sistema, sem bloquear (o Trunfo funciona sem elas);
                                // depois abre o Brawl Stars
                                if (Build.VERSION.SDK_INT >= 33 && !notif) {
                                    abrirBrawlDepois = true
                                    if (runCatching { notifLauncher.launch(Manifest.permission.POST_NOTIFICATIONS) }.isFailure) {
                                        abrirBrawlDepois = false
                                        abrirBrawl(ctx)
                                    }
                                } else abrirBrawl(ctx)
                            }
                        },
                    contentAlignment = Alignment.Center,
                ) {
                    Text(
                        when {
                            ligado -> "Desligar o Trunfo"
                            !tagOk -> "Falta a tua tag"
                            !tudoPronto -> "Falta dar as permissões"
                            else -> "Ligar o Trunfo"
                        },
                        style = Txt.titulo, color = if (tudoPronto && !ligado) Cor.Tinta else Cor.Txt,
                    )
                }
                if (ligado) Text("O Trunfo aparece no canto do Brawl Stars e acorda no draft.", style = Txt.apoio, color = Cor.Txt2,
                    modifier = Modifier.padding(top = 10.dp, start = 4.dp))

                // para ti: dicas sobre o teu jogo e buffs/nerfs (também chegam como notificação)
                Rotulo("Para ti")
                Column(Modifier.fillMaxWidth().background(Cor.Sup, forma).border(1.dp, Cor.Linha, forma)) {
                    val alternar = {
                        val v = !avisosLigados
                        avisosLigados = v
                        prefs.avisos = v
                        if (v && Build.VERSION.SDK_INT >= 33 && !notif) { pediuNotif = true; runCatching { notifLauncher.launch(Manifest.permission.POST_NOTIFICATIONS) } }
                        Avisos.agendar(ctx)
                    }
                    // ligadas mas sem autorização: o texto pede um toque para autorizar, e o toque autoriza (antes
                    // desligava-as). 1.º toque: o pedido do Android; depois (recusado ou desligado nas definições):
                    // a página das notificações da app. O interruptor continua a ligar e desligar
                    val autorizar = {
                        if (Build.VERSION.SDK_INT >= 33 && !pediuNotif &&
                            ctx.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
                            pediuNotif = true
                            runCatching { notifLauncher.launch(Manifest.permission.POST_NOTIFICATIONS) }
                        } else abrirNotificacoes(ctx)
                    }
                    Row(Modifier.fillMaxWidth().clickable { if (avisosLigados && !notif) autorizar() else alternar() }
                        .padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text("Notificações", style = Txt.corpoForte, color = Cor.Txt)
                            Text(if (avisosLigados && !notif) "Toca para autorizar as notificações no Android."
                                 else "Dicas sobre o teu jogo, os buffs e nerfs que te tocam e quando um amigo com o Trunfo " +
                                    "sobe ou desce de rank. No máximo uma dica por dia.",
                                style = Txt.apoio, color = if (avisosLigados && !notif) Cor.Ouro else Cor.Txt2)
                        }
                        Spacer(Modifier.width(12.dp))
                        Switch(
                            checked = avisosLigados, onCheckedChange = { alternar() },
                            colors = SwitchDefaults.colors(checkedTrackColor = Cor.Ouro, checkedThumbColor = Cor.Tinta,
                                uncheckedTrackColor = Cor.Sup3, uncheckedThumbColor = Cor.Txt2, uncheckedBorderColor = Cor.Linha),
                        )
                    }
                    Separador()
                    Row(Modifier.fillMaxWidth().clickable { vozLigada = !vozLigada; prefs.voz = vozLigada }
                        .padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text("Comentador", style = Txt.corpoForte, color = Cor.Txt)
                            Text("Uma voz (em inglês) diz cada brawler que se tranca, avisa quando é a tua vez e conta 3, 2, 1. No jogo, toca no Trunfo para tirar o som todo.",
                                style = Txt.apoio, color = Cor.Txt2)
                        }
                        Spacer(Modifier.width(12.dp))
                        Switch(
                            checked = vozLigada, onCheckedChange = { vozLigada = it; prefs.voz = it },
                            colors = SwitchDefaults.colors(checkedTrackColor = Cor.Ouro, checkedThumbColor = Cor.Tinta,
                                uncheckedTrackColor = Cor.Sup3, uncheckedThumbColor = Cor.Txt2, uncheckedBorderColor = Cor.Linha),
                        )
                    }
                    Separador()
                    Row(Modifier.fillMaxWidth().clickable { sonsLigados = !sonsLigados; prefs.sons = sonsLigados }
                        .padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text("Sons", style = Txt.corpoForte, color = Cor.Txt)
                            Text("Um som curto quando começam os bans, quando é a tua vez (sem o comentador), quando o plano está pronto e no fim do jogo.",
                                style = Txt.apoio, color = Cor.Txt2)
                        }
                        Spacer(Modifier.width(12.dp))
                        Switch(
                            checked = sonsLigados, onCheckedChange = { sonsLigados = it; prefs.sons = it },
                            colors = SwitchDefaults.colors(checkedTrackColor = Cor.Ouro, checkedThumbColor = Cor.Tinta,
                                uncheckedTrackColor = Cor.Sup3, uncheckedThumbColor = Cor.Txt2, uncheckedBorderColor = Cor.Linha),
                        )
                    }
                    Separador()
                    Row(Modifier.fillMaxWidth().clickable { autoLigado = !autoLigado; prefs.autoLigar = autoLigado }
                        .padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text("Ligar sozinho", style = Txt.corpoForte, color = Cor.Txt)
                            Text(if (autoLigado) "Pede para ler o ecrã sempre que abres o jogo e continua ligado 10 min depois de saíres. Enquanto lê, o Android esconde o texto das notificações."
                                 else "Desligado: no jogo aparece só o símbolo do Trunfo. Toca nele para ligar. Ao saíres do jogo desliga-se em 20 s e as notificações voltam ao normal.",
                                style = Txt.apoio, color = Cor.Txt2)
                        }
                        Spacer(Modifier.width(12.dp))
                        Switch(
                            checked = autoLigado, onCheckedChange = { autoLigado = it; prefs.autoLigar = it },
                            colors = SwitchDefaults.colors(checkedTrackColor = Cor.Ouro, checkedThumbColor = Cor.Tinta,
                                uncheckedTrackColor = Cor.Sup3, uncheckedThumbColor = Cor.Txt2, uncheckedBorderColor = Cor.Linha),
                        )
                    }
                    Separador()
                    if (avisos.isEmpty()) {
                        Text("Ainda não há nada. Quando houver uma dica para ti ou um buff ou nerf que te toque, aparece aqui.",
                            style = Txt.apoio, color = Cor.Txt2, modifier = Modifier.padding(16.dp))
                    } else {
                        avisos.take(6).forEachIndexed { i, a ->
                            if (i > 0) Separador()
                            LinhaAviso(a)
                        }
                    }
                }

                // dados
                Rotulo("Dados")
                Row(Modifier.fillMaxWidth().background(Cor.Sup, forma).border(1.dp, Cor.Linha, forma).padding(16.dp),
                    verticalAlignment = Alignment.CenterVertically) {
                    val velhos = (dadosHa ?: 0.0) > 12
                    Box(Modifier.size(8.dp).background(when { servidorOk == null -> Cor.Txt2; servidorOk == false || velhos -> Cor.Mau; else -> Cor.Bom }, CircleShape))
                    Spacer(Modifier.width(10.dp))
                    Column(Modifier.weight(1f)) {
                        Text(when {
                            servidorOk == null -> "A verificar o servidor…"
                            servidorOk == false -> "Servidor sem resposta"
                            velhos -> "Dados antigos (${Math.round((dadosHa ?: 0.0) / 24)} dias)"
                            else -> "Dados em dia" + (dadosHa?.let { if (it < 1) ", de há menos de 1 h" else ", de há ${Math.round(it)} h" } ?: "")
                        }, style = Txt.corpoForte, color = Cor.Txt)
                        Text(jogos?.let { "${if (it >= 2_000_000) "${it / 1_000_000} milhões de" else milhar(it)} jogos de Ranked das últimas 4 semanas" } ?: "Recolhe jogos de Ranked todos os dias",
                            style = Txt.apoio, color = Cor.Txt2)
                    }
                }

                Spacer(Modifier.height(28.dp))
                Text("feito por dinissousa.pt", style = Txt.apoio, color = Cor.Txt2, modifier = Modifier.align(Alignment.CenterHorizontally))
                Text("Não é uma app oficial da Supercell.", style = Txt.apoio, color = Cor.Txt2.copy(alpha = 0.7f),
                    modifier = Modifier.align(Alignment.CenterHorizontally).padding(top = 2.dp, bottom = 24.dp))
            }
        }
    }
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
private fun LinhaAviso(a: Aviso) {
    Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 12.dp), verticalAlignment = Alignment.Top) {
        if (a.brawler != null) {
            ImagemBrawler(a.brawler, 36, 10)
        } else if (a.rank != null) {
            ImagemServidor("/api/rank/${a.rank}", 36, 0, "Rank")
        } else {
            Image(painterResource(R.drawable.marca), null, modifier = Modifier.size(36.dp).clip(RoundedCornerShape(10.dp)))
        }
        Spacer(Modifier.width(12.dp))
        Column(Modifier.weight(1f)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(a.titulo, style = Txt.corpoForte, color = Cor.Txt, modifier = Modifier.weight(1f))
                Spacer(Modifier.width(8.dp))
                Text(quando(a.ts), style = Txt.apoio, color = Cor.Txt2)
            }
            Spacer(Modifier.height(2.dp))
            Text(a.texto, style = Txt.apoio, color = Cor.Txt2)
        }
    }
}

@Composable
private fun Rotulo(t: String) {
    Text(t, style = Txt.rotulo, color = Cor.Txt2, modifier = Modifier.padding(top = 26.dp, bottom = 8.dp, start = 4.dp))
}

@Composable
private fun Separador() {
    Box(Modifier.fillMaxWidth().padding(start = 16.dp).height(1.dp).background(Cor.Linha))
}

@Composable
private fun Permissao(titulo: String, texto: String, ok: Boolean, onClick: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().clickable(enabled = !ok, onClick = onClick).padding(horizontal = 16.dp, vertical = 14.dp),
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
            Text("Permitir", style = Txt.corpoForte, color = Cor.Tinta,
                modifier = Modifier.background(Cor.Ouro, RoundedCornerShape(12.dp)).padding(horizontal = 14.dp, vertical = 9.dp))
        }
    }
}
