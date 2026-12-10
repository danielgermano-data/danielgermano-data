import json
from pathlib import Path
from unittest import TestCase
from zipfile import ZipFile


class Pacote(TestCase):
    def test_conteudo_e_contrato(self):
        root = Path(__file__).resolve().parents[1] / "power-automate"
        with ZipFile(root / "pedido-em-dia.zip") as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(
                set(z.namelist()),
                {
                    p.relative_to(root / "fonte").as_posix()
                    for p in (root / "fonte").rglob("*.json")
                },
            )
            for n in z.namelist():
                self.assertEqual(
                    json.loads(z.read(n)),
                    json.loads((root / "fonte" / n).read_text(encoding="utf-8")),
                )
            fid = json.loads(z.read("Microsoft.Flow/flows/manifest.json"))[
                "flowAssets"
            ]["assetPaths"][0]
            f = json.loads(z.read("Microsoft.Flow/flows/" + fid + "/definition.json"))[
                "properties"
            ]["definition"]
            t = f["triggers"]["Ao_receber_email"]["inputs"]
            self.assertEqual(t["host"]["operationId"], "OnNewEmailV3")
            self.assertTrue(t["parameters"]["includeAttachments"])
            h = f["actions"]["Para_cada_anexo"]["actions"]["Somente_PDF"]["actions"][
                "Conferir_documento"
            ]["inputs"]
            self.assertEqual(set(h["body"]), {"arquivo", "mensagem", "conteudo_base64"})
            self.assertEqual(h["uri"], "https://example.invalid/documentos")
