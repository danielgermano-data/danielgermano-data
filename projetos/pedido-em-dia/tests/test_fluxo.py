import base64
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from fastapi import HTTPException
from app import Anexo, Decisao, listar, receber, revisar
from importar_email import anexos

ROOT = Path(__file__).resolve().parents[1]


class Fluxo(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        env = patch.dict(
            os.environ, {"APP_DB": str(Path(t.name) / "teste.db"), "LLM_BASE_URL": ""}
        )
        env.start()
        self.addCleanup(env.stop)

    def envio(self, n):
        raw = (ROOT / "exemplos" / (n + ".pdf")).read_bytes()
        return receber(
            Anexo(
                mensagem="id",
                arquivo=n + ".pdf",
                conteudo_base64=base64.b64encode(raw).decode(),
            )
        )

    def test_regular(self):
        r = self.envio("regular")
        self.assertEqual((r["status"], r["soma_centavos"]), ("registrado", 12480))
        self.assertTrue(all(l["pagina"] == 1 for l in r["evidencias"]))

    def test_divergencia_e_revisao(self):
        r = self.envio("divergente")
        self.assertIn("total_divergente", r["motivos"])
        self.assertEqual((r["campos"]["total"], r["soma_centavos"]), (11150, 9150))
        d = Decisao(acao="rejeitar", observacao="Total divergente confirmado.")
        self.assertEqual(revisar(r["id"], d)["status"], "rejeitado")
        self.assertEqual(revisar(r["id"], d)["observacao"], d.observacao)
        with self.assertRaises(HTTPException):
            revisar(r["id"], Decisao(acao="conferido", observacao="outra decisão"))

    def test_fornecedor_desconhecido(self):
        self.assertIn("fornecedor_desconhecido", self.envio("desconhecido")["motivos"])

    def test_sem_texto(self):
        self.assertIn("sem_texto_ocr_necessario", self.envio("sem-texto")["motivos"])

    def test_duplicata_e_reentrega(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            a = list(pool.map(lambda _: self.envio("regular"), range(5)))
        self.assertEqual(sum(not d["reentrega"] for d in a), 1)
        r = self.envio("duplicado")
        self.assertIn("possivel_duplicidade", r["motivos"])
        self.assertEqual(len(listar(None)), 2)
        self.assertEqual(len(listar("revisao")), 1)

    def test_mime_real(self):
        xs = list(anexos((ROOT / "exemplos" / "entrada.eml").read_bytes()))
        self.assertEqual(
            [receber(Anexo(**a))["status"] for a in xs], ["registrado", "revisao"]
        )

    def test_malformado(self):
        with self.assertRaises(HTTPException):
            receber(Anexo(mensagem="a", arquivo="a.pdf", conteudo_base64="!!!!"))
        self.assertEqual(
            receber(
                Anexo(
                    mensagem="b",
                    arquivo="b.pdf",
                    conteudo_base64=base64.b64encode(b"%PDF-1.4\nbroken").decode(),
                )
            )["status"],
            "revisao",
        )

    def test_rotulos_alternativos_exigem_evidencia(self):
        sem_modelo = self.envio("rotulos-alternativos")
        self.assertEqual(sem_modelo["status"], "revisao")
        labels = {"L2": "fornecedor", "L3": "pedido", "L4": "item", "L5": "total"}
        with (
            patch.dict(
                os.environ,
                {
                    "APP_DB": os.environ["APP_DB"] + ".modelo",
                    "LLM_BASE_URL": "http://invalid",
                },
            ),
            patch("llm.completar", return_value=labels),
        ):
            com_modelo = self.envio("rotulos-alternativos")
        self.assertEqual(
            (com_modelo["status"], com_modelo["campos"]["total"]), ("registrado", 4990)
        )
        self.assertEqual(
            com_modelo["evidencias"][2]["texto"],
            "Número da solicitação de compra: PC-1003",
        )

    def test_modelo_omite_linha(self):
        with (
            patch.dict(os.environ, {"LLM_BASE_URL": "http://invalid"}),
            patch("llm.completar", return_value={"tipos": ["outro"]}),
        ):
            r = self.envio("regular")
        self.assertIn("extracao_ia_divergente", r["motivos"])

    def test_modelo_indisponivel(self):
        with (
            patch.dict(os.environ, {"LLM_BASE_URL": "http://invalid"}),
            patch("llm.completar", side_effect=RuntimeError()),
        ):
            with self.assertRaises(HTTPException) as e:
                self.envio("regular")
        self.assertEqual(e.exception.status_code, 503)
        self.assertFalse(listar(None))
