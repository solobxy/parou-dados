package pt.dinissousa.trunfo

import android.graphics.Bitmap
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

internal fun milhar(n: Int) = n.toString().reversed().chunked(3).joinToString(" ").reversed()

/** Título de uma parte do ecrã, com uma linha a dizer de onde vem. */
@Composable
internal fun Seccao(titulo: String, apoio: String? = null, modifier: Modifier = Modifier) {
    Column(modifier.padding(top = 30.dp, bottom = 12.dp)) {
        Text(titulo, style = Txt.seccao, color = Cor.Txt)
        apoio?.let { Text(it, style = Txt.apoio, color = Cor.Txt2, modifier = Modifier.padding(top = 2.dp)) }
    }
}

/** O retrato em cima de um fundo violeta quando o hypercharge já está desbloqueado. */
@Composable
private fun Retrato(id: Int, tamanho: Int, hyper: Boolean) {
    val forma = if (tamanho > 60) Forma.botao else Forma.carta
    Box(Modifier.size(tamanho.dp).laje(if (hyper) Cor.HiperFundo else Cor.Sup3, if (hyper) Cor.HiperLabio else Cor.Labio, forma)
        .padding(if (tamanho > 60) 4.dp else 3.dp), contentAlignment = Alignment.Center) {
        ImagemBrawler(id, tamanho - if (tamanho > 60) 10 else 8, if (tamanho > 60) 9 else 7)
    }
}

@Composable
private fun ImagemPeca(id: Int, tamanho: Int) {
    val ctx = LocalContext.current
    val bm by produceState<Bitmap?>(initialValue = null, id) {
        value = withContext(Dispatchers.IO) { runCatching { Imagens.carregar(ctx, "/api/item/$id?m=1") }.getOrNull() }
    }
    Box(Modifier.size(tamanho.dp)) {
        bm?.let { Image(it.asImageBitmap(), contentDescription = null, contentScale = ContentScale.Fit, modifier = Modifier.size(tamanho.dp)) }
    }
}

private fun estado(s: Subida): String = when {
    s.nivel >= 11 -> "Nível 11, falta o hypercharge"
    s.nivel == 0 -> "Ainda não o tens"
    s.hyper -> "Nível ${s.nivel}, hypercharge pronto"
    else -> "Nível ${s.nivel}, sem hypercharge"
}

/** O que subir a seguir: o primeiro em grande, os outros em lista. Cada linha abre para dizer porquê. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun SeccaoSubir(m: Melhorias, modifier: Modifier = Modifier) {
    val abas = listOfNotNull(
        if (m.subir.isNotEmpty()) "Nível" to 0 else null,
        if (m.hyper.isNotEmpty()) "Hypercharge" to 1 else null,
        if (m.pecas.isNotEmpty()) "Peças" to 2 else null,
        if (m.novos.isNotEmpty()) "Não tens" to 3 else null,
    )
    if (abas.isEmpty()) return
    var aba by remember(m) { mutableIntStateOf(abas.first().second) }
    Column(modifier) {
        Seccao("SOBE A SEGUIR", "Testado em ${milhar(m.drafts)} drafts de ontem e hoje, no teu rank, com os brawlers que tens.")
        if (abas.size > 1) FlowRow(Modifier.padding(bottom = 12.dp), horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)) {
            abas.forEach { (nome, i) ->
                val eu = i == aba
                Box(Modifier.laje(if (eu) Cor.Ouro else Cor.Sup2, if (eu) Cor.OuroLabio else Cor.Labio, Forma.carta)
                    .clickable(role = Role.Tab) { aba = i }.heightIn(min = 40.dp).padding(horizontal = 14.dp), contentAlignment = Alignment.Center) {
                    Text(nome, style = Txt.corpoForte, color = if (eu) Cor.Tinta else Cor.Txt)
                }
            }
        }
        when (aba) {
            0 -> {
                CartaSubir(m.subir.first())
                ListaSubidas(m.subir.drop(1), 3)
            }
            1 -> ListaSubidas(m.hyper, 5)
            2 -> Column(Modifier.laje(Cor.Sup)) { m.pecas.forEachIndexed { i, p -> if (i > 0) Fio(); LinhaPeca(p) } }
            else -> ListaSubidas(m.novos, 3)
        }
        m.fraco?.let { CartaFraco(it) }
    }
}

@Composable
internal fun Fio() {
    Box(Modifier.fillMaxWidth().padding(horizontal = 14.dp).height(1.dp).background(Cor.Linha))
}

/** O próximo a subir, em grande. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun CartaSubir(s: Subida) {
    Column(Modifier.fillMaxWidth().laje(Cor.Sup2, if (s.hyper) Cor.HiperFundo else Cor.Labio, altura = 5.dp).padding(14.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Retrato(s.brawler, 92, s.hyper)
            Spacer(Modifier.width(14.dp))
            Column(Modifier.weight(1f)) {
                Text(s.nome.uppercase(), style = Txt.nomeGrande, color = Cor.Txt, maxLines = 1, overflow = TextOverflow.Ellipsis)
                Spacer(Modifier.height(8.dp))
                FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Placa("NÍVEL ${s.nivel} → 11", Cor.Tinta, Cor.Txt)
                    if (s.hyper) Placa("HYPERCHARGE PRONTO", Cor.HiperFundo, Cor.Txt)
                }
            }
        }
        Spacer(Modifier.height(12.dp))
        Text(s.porque, style = Txt.corpo, color = Cor.Txt)
        Spacer(Modifier.height(10.dp))
        Row(verticalAlignment = Alignment.Bottom) {
            Text(milhar(s.moedas), style = Txt.numeroGrande.copy(fontSize = 26.sp, lineHeight = 26.sp), color = Cor.Ouro)
            Spacer(Modifier.width(6.dp))
            Text("moedas" + if (s.hyper || s.nivel >= 11) "" else ", com o hypercharge", style = Txt.apoio, color = Cor.Txt2,
                modifier = Modifier.padding(bottom = 2.dp))
            if (s.pontos > 0) {
                Spacer(Modifier.width(14.dp))
                Text(milhar(s.pontos), style = Txt.numeroGrande.copy(fontSize = 26.sp, lineHeight = 26.sp), color = Cor.Txt)
                Spacer(Modifier.width(6.dp))
                Text("pontos", style = Txt.apoio, color = Cor.Txt2, modifier = Modifier.padding(bottom = 2.dp))
            }
        }
    }
}

@Composable
private fun ListaSubidas(l: List<Subida>, aVista: Int) {
    if (l.isEmpty()) return
    var todos by remember(l) { mutableStateOf(false) }
    Column(Modifier.padding(top = 10.dp).fillMaxWidth().laje(Cor.Sup)) {
        (if (todos) l else l.take(aVista)).forEachIndexed { i, s ->
            if (i > 0) Fio()
            LinhaSubida(s)
        }
        if (l.size > aVista) {
            Fio()
            Text(if (todos) "Mostrar menos" else "Ver mais ${l.size - aVista}", style = Txt.corpoForte, color = Cor.Ouro,
                modifier = Modifier.fillMaxWidth().clickable(role = Role.Button) { todos = !todos }.padding(horizontal = 14.dp, vertical = 13.dp))
        }
    }
}

@Composable
private fun LinhaSubida(s: Subida) {
    var aberta by remember(s) { mutableStateOf(false) }
    Column(Modifier.fillMaxWidth().clickable(role = Role.Button) { aberta = !aberta }.padding(horizontal = 14.dp, vertical = 11.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Retrato(s.brawler, 50, s.hyper)
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Text(s.nome, style = Txt.numero.copy(fontSize = 20.sp, lineHeight = 22.sp), color = Cor.Txt, maxLines = 1, overflow = TextOverflow.Ellipsis)
                Text(estado(s), style = Txt.apoio, color = if (s.hyper && s.nivel < 11) Cor.Hiper else Cor.Txt2, maxLines = 1)
            }
            Spacer(Modifier.width(8.dp))
            Column(horizontalAlignment = Alignment.End) {
                Text(milhar(s.moedas), style = Txt.numero, color = Cor.Ouro)
                Text("moedas", style = Txt.apoio, color = Cor.Txt2)
            }
        }
        AnimatedVisibility(aberta) { Text(s.porque, style = Txt.corpo, color = Cor.Txt, modifier = Modifier.padding(top = 10.dp)) }
    }
}

@Composable
private fun LinhaPeca(p: Peca) {
    Row(Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 11.dp), verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.size(54.dp)) {
            ImagemBrawler(p.brawler, 46, 8)
            Box(Modifier.align(Alignment.BottomEnd)) { ImagemPeca(p.item, 28) }
        }
        Spacer(Modifier.width(12.dp))
        Column(Modifier.weight(1f)) {
            Text("${p.nome}: ${p.itemNome}", style = Txt.corpoForte, color = Cor.Txt)
            Text(p.porque, style = Txt.apoio, color = Cor.Txt2)
        }
        Spacer(Modifier.width(8.dp))
        Column(horizontalAlignment = Alignment.End) {
            Text(milhar(p.moedas), style = Txt.numero, color = Cor.Ouro)
            Text("moedas", style = Txt.apoio, color = Cor.Txt2)
        }
    }
}

@Composable
private fun CartaFraco(f: Fraco) {
    Row(Modifier.padding(top = 10.dp).fillMaxWidth().laje(Cor.Sup).padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.weight(1f)) {
            Text("Onde te falta mais: ${f.modo}", style = Txt.corpoForte, color = Cor.Txt)
            Text("O melhor que tens fica ${f.pontos.toString().replace('.', ',')} pontos abaixo da melhor escolha possível." +
                (f.brawlerNome?.let { " Quem mais ajuda lá é o $it." } ?: ""), style = Txt.apoio, color = Cor.Txt2)
        }
        f.brawler?.let { Spacer(Modifier.width(12.dp)); ImagemBrawler(it, 44, 8) }
    }
}

/** Uma novidade: o que é, em duas linhas, com a cara do brawler ou o símbolo do rank. */
@Composable
internal fun LinhaNova(titulo: String, texto: String, brawler: Int?, rank: Int?, quando: String?) {
    Row(Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 11.dp), verticalAlignment = Alignment.Top) {
        when {
            brawler != null -> ImagemBrawler(brawler, 42, 8)
            rank != null -> ImagemServidor("/api/rank/$rank", 42, 0, "Rank")
            else -> Image(painterResource(R.drawable.marca_solta), null, modifier = Modifier.size(42.dp))
        }
        Spacer(Modifier.width(12.dp))
        Column(Modifier.weight(1f)) {
            Row {
                Text(titulo, style = Txt.corpoForte, color = Cor.Txt, modifier = Modifier.weight(1f))
                quando?.let { Spacer(Modifier.width(8.dp)); Text(it, style = Txt.apoio, color = Cor.Txt2, modifier = Modifier.padding(top = 2.dp)) }
            }
            if (texto.isNotBlank()) Text(texto, style = Txt.apoio, color = Cor.Txt2, modifier = Modifier.padding(top = 1.dp))
        }
    }
}
