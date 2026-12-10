import unittest

from ordens_publicas import ler_ordem


def pagina(linha, total):
    return "\n".join(
        [
            "ORDEM DE COMPRA / SERVIÇO 999",
            "Nome/Razão social: Fornecedor de teste",
            "Quantidade Descrição do material ou serviço Valor unitário Valor total",
            linha,
            "DADOS DE FATURAMENTO E COBRANÇA TOTAL",
            "Razão social: Conselho Regional de Contabilidade de Minas Gerais",
            "Endereço de faturamento R$ " + total,
            "CONDIÇÃO DE COMPRA/SERVIÇO:",
        ]
    )


class OrdemPublica(unittest.TestCase):
    def test_subtotal_impresso_diverge_da_multiplicacao(self):
        ordem = ler_ordem(pagina("3 Licenças R$ 25,00 R$ 76,00", "76,00"), 2)
        self.assertEqual(ordem["soma_centavos"], 7500)
        self.assertEqual(ordem["motivos"], ["subtotal_divergente", "total_divergente"])

    def test_linha_sem_quantidade_exige_revisao(self):
        ordem = ler_ordem(pagina("Licença R$ 25,00 R$ 25,00", "25,00"), 2)
        self.assertIn("extracao_incompleta", ordem["motivos"])
        self.assertEqual(ordem["itens"], [])

    def test_descricao_encostada_no_valor(self):
        ordem = ler_ordem(pagina("2 Inscrições&R$ 50,00 R$ 100,00", "100,00"), 5)
        self.assertEqual((ordem["total_centavos"], ordem["motivos"]), (10000, []))
