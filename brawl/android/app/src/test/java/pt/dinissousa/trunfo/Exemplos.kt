package pt.dinissousa.trunfo

/** Estados de exemplo do overlay (dados inventados, com textos do mesmo tipo dos que o servidor manda). */
object Exemplos {
    const val MRP = 16000031; const val EDGAR = 16000043; const val OLLIE = 16000090; const val BROCK = 16000003
    const val PEARL = 16000072; const val GENE = 16000021; const val GROM = 16000048; const val NANI = 16000036
    const val AMBER = 16000040; const val BOLT = 16000106; const val LEON = 16000023; const val BIBI = 16000026
    val todos = listOf(MRP, EDGAR, OLLIE, BROCK, PEARL, GENE, GROM, NANI, AMBER, BOLT, LEON, BIBI)

    private fun sug(b: Int, p: Double, vararg rz: Razao, pick: Double? = null) =
        Sugestao(b, p, 4200, rz.toList(), pickRate = pick)

    private val equipa = listOf(
        Membro(0, "Tu", null, null, false),
        Membro(1, "carteiro paulo", GENE, null, true),
        Membro(2, "Berna", null, null, false),
    )

    val ligar = EstadoUi(bsAberto = true, captura = Captura.DESLIGADA)
    val espera = EstadoUi(bsAberto = true, captura = Captura.ATIVA)

    val bans = EstadoUi(
        bsAberto = true, captura = Captura.ATIVA, expandido = true,
        resposta = Resposta(
            leitura = Leitura(draft = true, fase = "ban", tempo = 14, mapa = "Hideout"),
            banir = listOf(sug(MRP, 0.584, pick = 0.21), sug(BOLT, 0.563, pick = 0.14), sug(EDGAR, 0.552, pick = 0.19)),
            melhores = listOf(sug(OLLIE, 0.559), sug(PEARL, 0.541), sug(BROCK, 0.532)),
            equipa = listOf(Membro(0, "Tu", null, null, false), Membro(1, "carteiro paulo", null, BOLT, false),
                Membro(2, "Berna", null, null, false)),
            euLinha = 0, batalhas = 812345, faixa = "mitico", amigos = listOf("carteiro paulo"),
            comentarios = listOf(Comentario("m", "Hideout: mapa fechado. Assassinos e tanques ganham aqui; atiradores sofrem.", "info", null)),
        ),
    )

    val vezDosOutros = EstadoUi(
        bsAberto = true, captura = Captura.ATIVA,
        resposta = Resposta(
            leitura = Leitura(draft = true, fase = "pick", tempo = 11, mapa = "Hideout", nossos = listOf(GENE, null, null), deles = listOf(GROM, null, null)),
            meuSlot = 4, euLinha = 0, batalhas = 812345, faixa = "mitico",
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
                sug(EDGAR, 0.628, Razao("contra Grom", "+6,6", 1, GROM), Razao("contra Nani", "+1,4", 1, NANI),
                    Razao("neste mapa", "53%", 0), Razao("risco de counter", "−1,2", -1)),
                sug(LEON, 0.579), sug(BOLT, 0.571),
            ),
            colegas = listOf(sug(OLLIE, 0.56), sug(PEARL, 0.55)),
            equipa = listOf(Membro(0, "Tu", null, null, false), Membro(1, "carteiro paulo", GENE, null, true),
                Membro(2, "Berna", null, null, false)),
            euLinha = 0, batalhas = 812345, faixa = "mitico", draftPct = 0.54,
            comentarios = listOf(
                Comentario("p1", "Gene: bom pick para vocês neste mapa.", "bom", GENE),
                Comentario("p2", "O Grom deles é forte aqui (56 %), mas o Edgar e o Mortis ganham-lhe.", "mau", GROM),
                Comentario("p3", "Nani: castiga quem fica parado atrás das paredes.", "info", NANI),
            ),
        ),
    )

    private val plano = Plano(
        previsao = 0.57,
        linhas = listOf(
            LinhaPlano(EDGAR, true, "Assassin", "lado", "agressivo", "entra pelos arbustos e sai depressa",
                "", GROM, listOf(Confronto(GROM, 6.6)), procura = Confronto(GROM, 6.6), evita = Confronto(AMBER, -4.1),
                ajuda = GENE, faz = "Força trocas com o Grom: ganha-lhe de perto.",
                evitar = "Não entres na Amber de frente; espera que gaste o super.\nGadget: usa o salto para fugir, não para entrar."),
            LinhaPlano(GENE, false, "Support", "meio", "equilibrado", "", "puxa a Amber para o Edgar", AMBER, emptyList(), nome = "carteiro paulo"),
            LinhaPlano(BOLT, false, "Controller", "lado", "recuado", "", "segura o lado da Nani", NANI, emptyList(), nome = "Berna"),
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

    val planoFim = EstadoUi(
        bsAberto = true, captura = Captura.ATIVA,
        resposta = Resposta(
            leitura = Leitura(draft = true, fase = "pick", mapa = "Hideout", nossos = listOf(GENE, EDGAR, BOLT), deles = listOf(GROM, NANI, AMBER)),
            plano = plano, euLinha = 0, batalhas = 812345, faixa = "mitico",
        ),
    )

    val resumo = EstadoUi(
        bsAberto = true, captura = Captura.ATIVA, posJogo = 2, plano = plano,
        resposta = Resposta(leitura = Leitura(draft = false)),
        resumo = Resumo(
            resultado = "vitoria", modo = "Gem Grab", mapa = "Hideout",
            nossos = listOf(JogadorResumo("Tu", EDGAR, 9, 3, 41200, true), JogadorResumo("carteiro paulo", GENE, 2, 2, 18000, false),
                JogadorResumo("Berna", BOLT, 5, 4, 32800, false)),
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
            NovidadeInfo("amigo", "carteiro paulo", "Está em Mítico II, hoje 3V 1D no Ranked.", null, 14),
            NovidadeInfo("brawler", "Ollie no nível 11", "Pronto para o Ranked (nível 11).", OLLIE, null),
            NovidadeInfo("balanco", "Buffs e nerfs de 09/12", "Bolt: dano do ataque desceu de 1200 para 1100.", BOLT, null),
            NovidadeInfo("meta", "Pearl a subir", "Ganhou 4 pontos de vitórias em 2 dias sem mudança oficial.", PEARL, null),
        ),
    )
    val infoACarregar = EstadoUi(bsAberto = true, captura = Captura.ATIVA, infoAberto = true)
}
