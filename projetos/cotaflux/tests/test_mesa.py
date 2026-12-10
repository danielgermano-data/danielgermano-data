import io
import json
import os
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from app import Mensagem, aprovar, mesa, solicitar_pela_mesa


class MesaDeLocacoes(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, {
            "APP_DB": str(Path(tmp.name) / "teste.sqlite3"),
            "COTA_WEBHOOK_URL": "",
            "LLM_BASE_URL": "",
        })
        env.start()
        self.addCleanup(env.stop)
        self.dia = date(2035, 9, 20)
        self.pedido = Mensagem(evento="evt1", conversa="locacao", texto="1 projetor para 20/09/2035")

    def test_painel_reflete_aprovacao_e_isola_data(self):
        antes = mesa(self.dia)
        orcamento = solicitar_pela_mesa(self.pedido)
        self.assertEqual(solicitar_pela_mesa(self.pedido), orcamento)
        self.assertEqual(mesa(self.dia)["grupos"]["aguarda_aprovacao"]["quantidade"], 1)
        self.assertEqual(mesa(self.dia)["livres"], antes["livres"])
        aprovar(orcamento["orcamento"])
        depois = mesa(self.dia)
        self.assertEqual(depois["grupos"]["aprovado"]["total"], orcamento["total_centavos"])
        self.assertEqual(depois["livres"]["PROJ"], 0)
        self.assertEqual(mesa(date(2035, 9, 21))["livres"]["PROJ"], 1)

    def test_fluxo_n8n_preserva_evento_e_resultado(self):
        resultado = {"evento": "evt1", "status": "aguarda_dados"}
        with patch.dict(os.environ, {"COTA_WEBHOOK_URL": "http://localhost:5678/webhook/cotaflux"}):
            with patch("app.urlopen", return_value=io.BytesIO(json.dumps([resultado]).encode())) as call:
                self.assertEqual(solicitar_pela_mesa(self.pedido), resultado)
                self.assertEqual(json.loads(call.call_args.args[0].data), self.pedido.model_dump())
            self.assertEqual(mesa(self.dia)["transporte"], "n8n")

    def test_resposta_de_outro_evento_e_rejeitada(self):
        with patch.dict(os.environ, {"COTA_WEBHOOK_URL": "http://localhost:5678/webhook/cotaflux"}):
            with patch("app.urlopen", return_value=io.BytesIO(b'{"evento":"outro","status":"aprovado"}')):
                with self.assertRaises(HTTPException) as erro:
                    solicitar_pela_mesa(self.pedido)
                self.assertEqual(erro.exception.status_code, 502)
