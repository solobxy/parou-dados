package pt.dinissousa.trunfo

/** Estados de exemplo do overlay (dados inventados, com textos do mesmo tipo dos que o servidor manda). */
object Exemplos {
    const val MRP = 16000031; const val EDGAR = 16000043; const val OLLIE = 16000090; const val BROCK = 16000003
    const val PEARL = 16000072; const val GENE = 16000021; const val GROM = 16000048; const val NANI = 16000036
    const val AMBER = 16000040; const val BOLT = 16000106; const val LEON = 16000023; const val BIBI = 16000026
    val todos = listOf(MRP, EDGAR, OLLIE, BROCK, PEARL, GENE, GROM, NANI, AMBER, BOLT, LEON, BIBI)

    private fun sug(b: Int, p: Double, vararg rz: Razao, pick: Double? = null, teu: Confronto? = null) =
        Sugestao(b, p, 4200, rz.toList(), pickRate = pick, pior = p - 0.09, melhor = p + 0.1, cenarios = 209934, ganhaAoTeu = teu)

    private val equipa = listOf(
        Membro(0, "Tu", null, null, false),
        Membro(1, "jogador numero 4", GENE, null, true),
        Membro(2, "Marta", null, null, false),
    )

    val ligar = EstadoUi(bsAberto = true, captura = Captura.DESLIGADA)
    val espera = EstadoUi(bsAberto = true, captura = Captura.ATIVA)

    val bans = EstadoUi(
        bsAberto = true, captura = Captura.ATIVA, expandido = true,
        resposta = Resposta(
            leitura = Leitura(draft = true, fase = "ban", tempo = 14, mapa = "Hideout"),
            banir = listOf(sug(MRP, 0.584, pick = 0.21, teu = Confronto(OLLIE, 4.0)), sug(BOLT, 0.563, pick = 0.14), sug(EDGAR, 0.552, pick = 0.19)),
            melhores = listOf(sug(OLLIE, 0.559), sug(PEARL, 0.541), sug(BROCK, 0.532)),
            equipa = listOf(Membro(0, "Tu", null, null, false), Membro(1, "jogador numero 4", null, BOLT, false),
                Membro(2, "Marta", null, null, false)),
            euLinha = 0, batalhas = 21170969, faixa = "mitico", amigos = listOf("jogador numero 4"),
            comentarios = listOf(Comentario("m", "Hideout: mapa fechado. Assassinos e tanques ganham aqui; atiradores sofrem.", "info", null)),
        ),
    )

    val vezDosOutros = EstadoUi(
        bsAberto = true, captura = Captura.ATIVA,
        resposta = Resposta(
            leitura = Leitura(draft = true, fase = "pick", tempo = 11, mapa = "Hideout", nossos = listOf(GENE, null, null), deles = listOf(GROM, null, null),
                somosPrimeiros = true, trancadosNos = listOf(true, false, false), trancadosDeles = listOf(true, false, false)),
            meuSlot = 4, euLinha = 0, batalhas = 21170969, faixa = "mitico",
            comentarios = listOf(
                Comentario("p1", "O Grom deles é forte aqui (56 %), mas o Edgar e o Mortis ganham-lhe.", "mau", GROM),
                Comentario("prev", "Agora eles (3.º pick). Espera ver Nani, Amber ou Bibi.", "prev", NANI),
            ),
        ),
    )

    val minhaVez = EstadoUi(
        bsAberto = true, captura = Captura.ATIVA, expandido = true,
        resposta = Resposta(
            leitura = Leitura(draft = true, fase = "minha_vez", tempo = 9, mapa = "Hideout",
                nossos = listOf(GENE, null, null), deles = listOf(GROM, NANI, null)),
            paraTi = listOf(
                sug(EDGAR, 0.628, Razao("contra Grom", "+7", 1, GROM), Razao("contra Nani", "+1", 1, NANI),
                    Razao("neste mapa", "53%", 0)).copy(planoComum = true, notaDraft = 61, notaMapa = 54, ajustePessoal = 1.2, perigos = listOf(Provavel(AMBER, -4.1, 0.2))),
                sug(LEON, 0.579, Razao("contra Nani", "+3", 1, NANI)).copy(notaDraft = 58), sug(BOLT, 0.571).copy(notaDraft = 56),
            ),
            colegas = listOf(sug(OLLIE, 0.56), sug(PEARL, 0.55)),
            equipa = listOf(Membro(0, "Tu", null, null, false), Membro(1, "jogador numero 4", GENE, null, true),
                Membro(2, "Marta", null, null, false)),
            euLinha = 0, batalhas = 21170969, faixa = "mitico", draftPct = 0.54,
            comentarios = listOf(
                Comentario("p1", "Gene: bom pick para vocês neste mapa.", "bom", GENE),
                Comentario("p2", "O Grom deles é forte aqui (56 %), mas o Edgar e o Mortis ganham-lhe.", "mau", GROM),
                Comentario("p3", "Nani: castiga quem fica parado atrás das paredes.", "info", NANI),
            ),
        ),
    )

    /** 23/12: Layer Cake, com a pílula encostada à direita num tablet e 3 segundos no relógio. */
    val ultimosSegundos = minhaVez.copy(expandido = false, resposta = minhaVez.resposta!!.copy(
        leitura = minhaVez.resposta!!.leitura.copy(tempo = 3)))
    val amigoEscolhe = vezDosOutros.copy(resposta = vezDosOutros.resposta!!.copy(amigoAgora = AmigoAgora("jogador numero 4", listOf(MRP, EDGAR, BOLT)),
        leitura = vezDosOutros.resposta!!.leitura.copy(trancadosDeles = listOf(true, true, false), deles = listOf(GROM, NANI, null))))
    /** 24/12: com 2 amigos, um ban para cada um com o nome no jogo; com 1 amigo, a 3.ª carta é a reserva. */
    val bansTrio = bans.copy(resposta = bans.resposta!!.copy(trio = listOf(Guardado(OLLIE, "tu"), Guardado(PEARL, "Rui"), Guardado(BIBI, "Ana")), bansEquipa = listOf(sug(EDGAR, 0.584, pick = 0.21, teu = Confronto(OLLIE, 4.0)).copy(dono = "Dinis", ban = 63, ganhaA = BIBI),
        sug(MRP, 0.563, pick = 0.14).copy(dono = "jogador numero 4", ban = 100), sug(LEON, 0.552, pick = 0.19).copy(dono = "Marta", ban = 58, ganhaA = PEARL))))
    val bansTrioFechado = bansTrio.copy(expandido = false)
    val bansDuoFechado = bansTrioFechado.copy(resposta = bansTrio.resposta!!.let { r -> r.copy(bansEquipa = r.bansEquipa.take(2) + r.bansEquipa[2].copy(dono = null, reserva = true)) })
    /** 24/12: enquanto não leu tudo, diz que está a escolher e não mostra brawlers. */
    val aPensarBans = bans.copy(expandido = false, resposta = bans.resposta!!.copy(pronto = false, falta = "mapa"))
    val aPensarPick = minhaVez.copy(resposta = minhaVez.resposta!!.copy(local = true))
    val bansFechado = bans.copy(expandido = false, mudo = true)

    private val plano = Plano(
        previsao = 0.57,
        linhas = listOf(
            LinhaPlano(EDGAR, true, "Assassin", "lado", "agressivo", "entra pelos arbustos e sai depressa",
                "", GROM, listOf(Confronto(GROM, 6.6)), procura = Confronto(GROM, 6.6), evita = Confronto(AMBER, -4.1),
                ajuda = GENE, faz = "Força as trocas com Grom: ganhas esse confronto. Gadget: Boost para chegar a ele.",
                evitar = "Não lutes sozinho com Amber. Deixa-o para Gene."),
            LinhaPlano(GENE, false, "Support", "meio", "equilibrado", "", "puxa a Amber para o Edgar", AMBER, emptyList(), nome = "jogador numero 4"),
            LinhaPlano(BOLT, false, "Controller", "lado", "recuado", "", "segura o lado da Nani", NANI, emptyList(), nome = "Marta"),
        ),
        objetivo = "Chave do jogo: a Amber deles. Vocês têm mais alcance no meio: joguem as gemas com o Gene no centro.",
        foco = Confronto(AMBER, 4.1),
        build = Build(
            listOf(ItemBuild(23000255, "Boost", 0.58, 900)), 2.4,
            listOf(ItemBuild(23000253, "Hard Landing", 0.57, 800)), 1.2,
            listOf(ItemBuild(62000002, "Shield", 0.56, 700), ItemBuild(62000000, "Speed", 0.55, 600)), null,
            "Fighting Spirit",
        ),
    )

    /** Até ao Diamante: todos escolhem ao mesmo tempo, sem amigos com o Trunfo. */
    val minhaVezCega = EstadoUi(
        bsAberto = true, captura = Captura.ATIVA, expandido = true,
        resposta = Resposta(
            leitura = Leitura(draft = true, fase = "minha_vez", tempo = 12, mapa = "Sneaky Fields"), simultaneo = true,
            paraTi = listOf(
                sug(BIBI, 0.607, Razao("neste mapa", "61%", 0)).copy(solo = true, notaDraft = 65, notaMapa = 61, ajustePessoal = 1.0,
                    motivo = Motivo("Salta com apoio", "O vosso anti-tanque protege-o.", "Cuidado: ficam com dois atiradores."), presas = listOf(Provavel(BROCK, 4.2, 0.25)),
                    perigos = listOf(Provavel(GROM, -4.1, 0.22), Provavel(AMBER, -3.0, 0.11))),
                sug(OLLIE, 0.591).copy(solo = true, notaDraft = 60, motivo = Motivo("Eles sem anti-tanque", "Eles não têm anti-tanque.", null)), sug(PEARL, 0.585).copy(solo = true, notaDraft = 59, motivo = Motivo("Ninguém lhe chega", null, null)), sug(LEON, 0.571).copy(solo = true, notaDraft = 56)),
            pedirClasse = "controlador", euLinha = 1, batalhas = 21170969, faixa = "todos",
            comentarios = listOf(Comentario("bans", "Bans deles: Edgar, Mr. P. Bibi ficou livre: é o mais forte que sobra (61% aqui).", "info", BIBI)),
        ),
    )
    val minhaVezMotivo = minhaVezCega.copy(expandido = false)
    val planoCego = EstadoUi(
        bsAberto = true, captura = Captura.ATIVA,
        resposta = Resposta(
            leitura = Leitura(draft = true, fase = "pick", tempo = 6, mapa = "Sneaky Fields", nossos = listOf(null, BIBI, PEARL)), simultaneo = true,
            euLinha = 1, batalhas = 21170969, faixa = "todos",
            plano = plano.copy(previsao = 0.62, pior = 0.51, melhor = 0.73, cenarios = 187460, cego = true, foco = null,
                linhas = listOf(LinhaPlano(BIBI, true, "tanque", "meio", "agressivo", "", "", null, emptyList(),
                        faz = "Se aparecer Brock ou Leon, força a troca: ganhas esse confronto.",
                        evitar = "Não lutes sozinho com Grom ou Amber. Deixa-o para Pearl."),
                    LinhaPlano(PEARL, false, "dano", "lado", "equilibrado", "", "vai lutar pela lane dele: ajuda quando ele ganhar vantagem", null, emptyList())),
                provaveis = listOf(Provavel(BROCK, 6.0, 0.34), Provavel(GROM, -5.0, 0.22), Provavel(AMBER, -3.1, 0.14), Provavel(NANI, 0.1, 0.13)),
                piorEquipa = listOf(GROM, AMBER, EDGAR), melhorEquipa = listOf(BROCK, LEON, NANI),
                objetivo = "Bola: avancem juntos por um lado. Quem tiver o super de partir paredes guarda-o para abrir a baliza."),
        ),
    )

    val planoFim = EstadoUi(
        bsAberto = true, captura = Captura.ATIVA,
        resposta = Resposta(
            leitura = Leitura(draft = true, fase = "pick", mapa = "Hideout", nossos = listOf(GENE, EDGAR, BOLT), deles = listOf(GROM, NANI, AMBER)),
            plano = plano, euLinha = 0, batalhas = 21170969, faixa = "mitico",
        ),
    )

    val resumo = EstadoUi(
        bsAberto = true, captura = Captura.ATIVA, posJogo = 2, plano = plano,
        resposta = Resposta(leitura = Leitura(draft = false)),
        resumo = Resumo(
            resultado = "vitoria", modo = "Gem Grab", mapa = "Hideout",
            nossos = listOf(JogadorResumo("Tu", EDGAR, 9, 3, 41200, true), JogadorResumo("jogador numero 4", GENE, 2, 2, 18000, false),
                JogadorResumo("Marta", BOLT, 5, 4, 32800, false)),
            deles = listOf(JogadorResumo("Jogador 4", GROM, 4, 6, 29000, false), JogadorResumo("Jogador 5", NANI, 3, 5, 25000, false),
                JogadorResumo("Jogador 6", AMBER, 5, 5, 35000, false)),
            bem = listOf(FraseResumo("Ganhaste as trocas com o Grom (6 eliminações).", 1, GROM)),
            mal = listOf(FraseResumo("A Amber apanhou-te 3 vezes sozinho.", -1, AMBER)),
            serieV = 1, serieD = 0, jogos = listOf("vitoria"), fim = false, melhorDe = 3, serieResultado = null,
            proxima = "Próxima ronda: mantém o Edgar longe da Amber até ela gastar o super.", estrela = "Tu", estrelaNossa = true,
        ),
    )

    val info = EstadoUi(
        bsAberto = true, captura = Captura.ATIVA, infoAberto = true, plano = plano,
        resumo = resumo.resumo,
        novidades = listOf(
            NovidadeInfo("hoje", "Hoje: 5 vitórias, 2 derrotas", "Bom dia de Ranked. O Edgar deu-te 3 das vitórias.", EDGAR, null),
            NovidadeInfo("amigo", "jogador numero 4", "Está em Mítico II, hoje 3V 1D no Ranked.", null, 14),
            NovidadeInfo("brawler", "Ollie no nível 11", "Pronto para o Ranked (nível 11).", OLLIE, null),
            NovidadeInfo("balanco", "Buffs e nerfs de 09/12", "Bolt: dano do ataque desceu de 1200 para 1100.", BOLT, null),
            NovidadeInfo("meta", "Pearl a subir", "Ganhou 4 pontos de vitórias em 2 dias sem mudança oficial.", PEARL, null),
        ),
    )
    val infoACarregar = EstadoUi(bsAberto = true, captura = Captura.ATIVA, infoAberto = true)

    private const val JUJU = 16000087; private const val TARA = 16000017; private const val JACKY = 16000034
    private const val BO = 16000014; private const val NITA = 16000008
    val melhorias = Melhorias(
        subir = listOf(
            Subida(BOLT, "Bolt", 2, true, 24, 7745, 3720, "Entrava nas tuas 3 sugestões em 24 de cada 100 drafts, mais em Hideout e Dry Season. Só tens 3 tanques no nível 11."),
            Subida(PEARL, "Pearl", 3, true, 28, 7710, 3690, "Entrava nas tuas 3 sugestões em 28 de cada 100 drafts, mais em Flaring Phoenix e Out in the Open."),
            Subida(JUJU, "Juju", 3, true, 6, 7710, 3690, "Entrava nas tuas 3 sugestões em 6 de cada 100 drafts, mais em Parallel Plays."),
            Subida(TARA, "Tara", 6, true, 14, 7205, 3430, "Entrava nas tuas 3 sugestões em 14 de cada 100 drafts, mais em Gem Fort."),
            Subida(GROM, "Grom", 1, false, 10, 12765, 3740, "Entrava nas tuas 3 sugestões em 10 de cada 100 drafts, mais em Belle's Rock."),
        ),
        hyper = listOf(Subida(MRP, "Mr. P", 11, false, 38, 5000, 0, "Já está no nível 11 e é das tuas 3 sugestões em 38 de cada 100 drafts."),
            Subida(BO, "Bo", 11, false, 25, 5000, 0, "Já está no nível 11."), Subida(NITA, "Nita", 11, false, 14, 5000, 0, "Já está no nível 11.")),
        pecas = listOf(Peca(BROCK, "Brock", 23000245, "Rocket Laces", "gadget", 1000, "Quem usa este gadget ganha mais 2,1 pontos do que com o que tens.")),
        novos = emptyList(), fraco = Fraco("Knockout", 2.4, PEARL, "Pearl"), prontos = 55, drafts = 1200)

    internal fun vista(ligado: Boolean) = Vista(
        "#2PP", emptyList(), Perfil("jogador numero 1", "Mítico II", 14, 55, 61234, 28000000), null, ligado, true, true, true, true, true, true, false,
        true, true, true, false,
        listOf(Aviso("a", "dica", "No Knockout ganhas 38%", "Em 16 jogos de Knockout no Ranked ganhaste 6. Os que mais ganham lá e tu tens: Mr. P, Gene.", MRP,
            System.currentTimeMillis() / 1000 - 2 * 86400)),
        listOf(NovidadeInfo("hoje", "Hoje: 5 vitórias, 2 derrotas", "Bom dia de Ranked. O Edgar deu-te 3 das vitórias.", EDGAR, null),
            NovidadeInfo("mapa", "Mapa novo: Out in the Open", "Os teus melhores lá: Mr. P, Gene, Brock.", MRP, null),
            NovidadeInfo("amigo", "jogador numero 4", "Está em Mítico II, hoje 3V 1D no Ranked.", null, 14)),
        melhorias, EstadoVersao.Recente, "1.0.64", true, 0.6, 51_000_000)
}
