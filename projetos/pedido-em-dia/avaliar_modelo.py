"""Avaliação mínima com PDFs reais sintéticos, isolada da fila de demonstração."""

import base64
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from app import Anexo, receber

if __name__ == "__main__":
    if not os.getenv("LLM_BASE_URL"):
        raise SystemExit(
            "Configure LLM_BASE_URL e LLM_MODEL para testar inferência real."
        )
    with TemporaryDirectory() as d:
        os.environ["APP_DB"] = str(Path(d) / "teste.db")
        resultados = []
        for name, esperado in [
            ("regular", "registrado"),
            ("divergente", "revisao"),
            ("desconhecido", "revisao"),
            ("rotulos-alternativos", "registrado"),
        ]:
            data = (Path(__file__).parent / "exemplos" / (name + ".pdf")).read_bytes()
            r = receber(
                Anexo(
                    mensagem=name,
                    arquivo=name + ".pdf",
                    conteudo_base64=base64.b64encode(data).decode(),
                )
            )
            resultados.append(
                {
                    "caso": name,
                    "esperado": esperado,
                    "observado": r["status"],
                    "motivos": r["motivos"],
                    "classes_da_ia": [l.get("classe_ia") for l in r["evidencias"]],
                    "acertou": esperado == r["status"],
                }
            )
        print(
            json.dumps(
                {"modelo": os.getenv("LLM_MODEL"), "casos": resultados},
                ensure_ascii=False,
                indent=2,
            )
        )
