import json
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from fastapi import HTTPException
from app import Mensagem, aprovar, crm, receber


class Fluxo(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        env = patch.dict(
            os.environ, {"APP_DB": str(Path(t.name) / "teste.db"), "LLM_BASE_URL": ""}
        )
        env.start()
        self.addCleanup(env.stop)

    def envio(self, texto, evento="a", conv="c"):
        return receber(Mensagem(evento=evento, conversa=conv, texto=texto))

    def test_preco_e_aprovacao(self):
        r = self.envio("Preciso de 2 caixas de som e 1 microfone para 20/09/2035")
        self.assertEqual(r["total_centavos"], 28500)
        self.assertEqual(aprovar(r["orcamento"])["status"], "aprovado")
        self.assertEqual(aprovar(r["orcamento"])["status"], "aprovado")

    def test_followup_isolado(self):
        self.assertEqual(
            self.envio("2 caixas de som para sábado")["status"], "aguarda_dados"
        )
        self.assertEqual(
            self.envio("20/09/2035", "b", "outra")["status"], "aguarda_dados"
        )
        self.assertEqual(self.envio("20/09/2035", "c")["total_centavos"], 24000)

    def test_sem_estoque(self):
        self.assertEqual(
            self.envio("2 projetores para 20/09/2035")["status"], "sem_estoque"
        )
        self.assertFalse(crm())

    def test_item_desconhecido_ou_negado(self):
        for i, t in enumerate(
            ["1 projetor e 2 mesas", "1 projetor e bateria", "não quero 1 microfone"]
        ):
            self.assertEqual(
                self.envio(t + " para 20/09/2035", str(i))["status"], "revisao"
            )

    def test_reentrega_concorrente(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            respostas = list(
                pool.map(lambda _: self.envio("1 projetor para 20/09/2035"), range(6))
            )
        self.assertEqual(len(crm()), 1)
        self.assertTrue(all(r == respostas[0] for r in respostas))
        with self.assertRaises(HTTPException) as e:
            self.envio("2 projetores para 20/09/2035")
        self.assertEqual(e.exception.status_code, 409)

    def test_confirmacoes_disputam_estoque(self):
        a = self.envio("1 projetor para 20/09/2035", "a")
        b = self.envio("1 projetor para 20/09/2035", "b")
        aprovar(a["orcamento"])
        with self.assertRaises(HTTPException) as e:
            aprovar(b["orcamento"])
        self.assertEqual(e.exception.status_code, 409)

    def test_modelo_sem_evidencia(self):
        resposta = {
            "itens": [{"sku": "PROJ", "quantidade": 1, "trecho": "um projetor"}],
            "revisar": False,
        }
        with (
            patch.dict(os.environ, {"LLM_BASE_URL": "http://invalid"}),
            patch("llm.completar", return_value=resposta),
        ):
            self.assertEqual(
                self.envio("1 microfone para 20/09/2035")["status"], "revisao"
            )

    def test_modelo_falha_preserva_retentativa(self):
        with (
            patch.dict(os.environ, {"LLM_BASE_URL": "http://invalid"}),
            patch("llm.completar", side_effect=RuntimeError()),
        ):
            with self.assertRaises(HTTPException) as e:
                self.envio("1 microfone para 20/09/2035")
        self.assertEqual(e.exception.status_code, 503)
        self.assertEqual(
            self.envio("1 microfone para 20/09/2035")["status"], "aguarda_aprovacao"
        )

    def test_datas_ambiguas(self):
        self.assertEqual(
            self.envio("1 projetor 01/01/2035 e 02/01/2035")["status"], "revisao"
        )

    def test_modelo_do_catalogo_e_quantidades_invalidas(self):
        self.assertEqual(
            self.envio("2 microfones sem fio para 20/09/2035")["total_centavos"], 9000
        )
        for n, msg in enumerate(["-1 projetor", "1,5 microfone"]):
            self.assertEqual(
                self.envio(msg + " para 20/09/2035", "neg" + str(n))["status"],
                "revisao",
            )

    def test_ia_repete_mesma_evidencia(self):
        item = {"sku": "CX12", "quantidade": 2, "trecho": "2 caixas de som"}
        with (
            patch.dict(os.environ, {"LLM_BASE_URL": "http://invalid"}),
            patch(
                "llm.completar", return_value={"itens": [item, item], "revisar": False}
            ),
        ):
            r = self.envio("2 caixas de som para sábado")
        self.assertEqual((r["itens"], r["status"]), ({"CX12": 2}, "aguarda_dados"))

    def test_workflow(self):
        f = Path(__file__).resolve().parents[1] / "n8n" / "cotaflux.json"
        w = json.loads(f.read_text(encoding="utf-8"))
        self.assertEqual(w["nodes"][0]["parameters"]["path"], "cotaflux")
        for a in w["nodes"][:-1]:
            self.assertIn(a["name"], w["connections"])
