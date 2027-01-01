package pt.dinissousa.trunfo

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class VigiaTest {
    @Test fun outro_ecra_do_jogo_nao_para_a_leitura() {
        val j = JogoVisivel()
        j.evento(JogoVisivel.RETOMADO, "Jogo", 100)
        assertTrue(j.visivel); assertEquals(100, j.abriuEm)
        // o jogo abre a loja: o "parou" do primeiro ecrã chega depois do "apareceu" do segundo
        j.evento(JogoVisivel.EM_PAUSA, "Jogo", 200)
        j.evento(JogoVisivel.RETOMADO, "Loja", 201)
        j.evento(JogoVisivel.PARADO, "Jogo", 230)
        assertTrue(j.visivel); assertEquals(100, j.abriuEm)
        j.evento(JogoVisivel.RETOMADO, "Jogo", 300)
        j.evento(JogoVisivel.PARADO, "Loja", 330)
        assertTrue(j.visivel)
        j.evento(JogoVisivel.PARADO, "Jogo", 400)
        assertFalse(j.visivel)
        j.evento(JogoVisivel.RETOMADO, "Jogo", 500)
        assertEquals(500, j.abriuEm)
    }

    @Test fun plano_so_enquanto_a_preparacao_esta_no_ecra() {
        val p = JanelaPlano()
        assertFalse(p.mostra(0))
        p.comecar(1_000, 0)
        for (t in 1_000L..14_000L step 1_000L) { p.captura(t, true); assertTrue(p.mostra(t)) }
        p.captura(15_000, false); assertTrue(p.mostra(15_000))           // uma captura falhada não o esconde
        p.captura(16_700, false); assertFalse(p.mostra(16_700))          // começou a partida: fora, em menos de 3 s
        assertFalse(p.aVer(17_000))
    }

    @Test fun plano_sem_prova_nao_fica_para_sempre() {
        val p = JanelaPlano()
        p.comecar(0L + 1, 0)
        assertTrue(p.mostra(8_000)); assertFalse(p.mostra(9_500))
        p.comecar(1, 0)
        for (t in 1L..60_000L step 1_000L) p.captura(t, true)
        assertFalse(p.mostra(41_000))
    }

    @Test fun rede_encravada_manda_outra_e_a_velha_nao_conta() {
        val c = Caminho()
        assertTrue(c.pode(0, 0, 10)); assertFalse(c.pode(1, 1_000, 1_500)); assertTrue(c.pode(1, 1_000, 2_400)); assertFalse(c.pode(2, 0, 90_000))
        assertTrue(c.aceita(2_400, 2_600)); assertFalse(c.aceita(1_000, 2_700)); assertEquals(2_600, c.boa)
    }

    @Test fun draft_sem_servidor_nao_fica_por_cima_da_partida() {
        assertFalse(draftEsquecido(20_000, 15_000, 10_000))       // o servidor respondeu há pouco (o draft está só tapado)
        assertFalse(draftEsquecido(20_000, 5_000, 19_000))        // sem servidor, mas o draft ainda se vê aqui
        assertTrue(draftEsquecido(20_000, 12_000, 14_000))        // sem servidor e sem draft no ecrã
        assertTrue(draftEsquecido(60_000, 10_000, 59_900))
    }
}
