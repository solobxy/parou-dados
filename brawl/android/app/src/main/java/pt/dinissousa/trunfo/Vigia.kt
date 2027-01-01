package pt.dinissousa.trunfo

/**
 * O jogo está à vista? Conta cada ecrã (atividade) do jogo à parte. Quando o jogo abre outro ecrã seu (o Supercell ID, a loja,
 * um vídeo), o Android avisa primeiro que o novo apareceu e só depois que o antigo parou: com uma variável só, esse "parou"
 * chegava em último e o Trunfo deixava de ler com o jogo à vista, até se sair e voltar a entrar.
 */
internal class JogoVisivel(private val semParagem: Boolean = false) {
    private val abertos = HashSet<String>()
    /** Quando o jogo passou de fechado (ou minimizado) a aberto. */
    var abriuEm = 0L
        private set

    val visivel: Boolean get() = abertos.isNotEmpty()

    fun evento(tipo: Int, ecra: String?, quando: Long) {
        val e = ecra ?: ""
        when (tipo) {
            RETOMADO -> { if (abertos.isEmpty()) abriuEm = quando; abertos.add(e) }
            EM_PAUSA -> if (semParagem) abertos.remove(e)            // antes do Android 10 não há o evento de parar
            PARADO -> abertos.remove(e)
            DESLIGAR, REINICIO -> abertos.clear()
        }
    }

    companion object {
        const val RETOMADO = 1
        const val EM_PAUSA = 2
        const val PARADO = 23
        const val DESLIGAR = 26
        const val REINICIO = 27
    }
}

/**
 * Até quando o plano fica à vista depois do draft: enquanto a preparação final ou o ecrã de carregar estiverem mesmo no ecrã
 * (o servidor confirma-o em cada captura), e nem mais um segundo. Antes ficava 25 s certos, e entrava pela partida dentro.
 */
internal class JanelaPlano {
    private var fim = 0L
    private var visto = 0L
    private var viuAlguma = false

    @Synchronized fun comecar(agora: Long, folga: Long) { fim = agora; visto = agora + folga; viuAlguma = false }
    @Synchronized fun acabar() { fim = 0L }
    /** Uma captura tirada em [t]: a preparação está à vista? */
    @Synchronized fun captura(t: Long, aVista: Boolean) { if (fim > 0 && aVista) { viuAlguma = true; if (t > visto) visto = t } }
    /** Ainda vale a pena ir vendo se a preparação continua? */
    @Synchronized fun aVer(agora: Long) = fim > 0 && agora - fim < MAXIMO && mostra(agora)
    @Synchronized fun mostra(agora: Long): Boolean = when {
        fim == 0L || agora - fim > MAXIMO -> false
        // (noutra língua o título pode não se ler: aí conta o tempo normal da preparação)
        else -> agora - visto < if (viuAlguma) TOLERANCIA else SEM_PROVA
    }

    companion object {
        const val MAXIMO = 40_000L
        const val TOLERANCIA = 2_600L
        const val SEM_PROVA = 9_000L
    }
}

/** Capturas a caminho do servidor: no máximo duas (a segunda só se a primeira encravou) e uma resposta antiga nunca manda. */
internal class Caminho {
    private var ultimaResposta = Long.MIN_VALUE
    /** A última vez que o servidor respondeu com uma leitura a sério (relógio do aparelho). */
    @Volatile var boa = 0L
        private set

    fun pode(aCaminho: Int, ultimoEnvio: Long, agora: Long): Boolean =
        aCaminho == 0 || aCaminho == 1 && agora - ultimoEnvio >= ENCRAVOU

    /** A resposta a uma captura tirada em [t] ainda serve? */
    @Synchronized fun aceita(t: Long, agora: Long): Boolean {
        if (t < ultimaResposta) return false
        ultimaResposta = t; boa = agora
        return true
    }
    @Synchronized fun recomecar(agora: Long) { ultimaResposta = Long.MIN_VALUE; boa = agora }

    companion object { const val ENCRAVOU = 1_300L }
}

/** O draft que está no cartão ainda pode estar no ecrã, mesmo sem o servidor responder? */
internal fun draftEsquecido(agora: Long, ultimaBoa: Long, vistoAqui: Long): Boolean {
    val semServidor = agora - ultimaBoa
    val semVer = agora - vistoAqui
    return semServidor > 7_000 && semVer > 5_000 || semServidor > 45_000
}
