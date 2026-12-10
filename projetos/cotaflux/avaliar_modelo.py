"""Roda uma avaliação mínima em banco isolado com o servidor de IA configurado."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from app import Mensagem, receber

CASOS = [
    (
        "datas_e_itens",
        "Preciso de 2 caixas de som e 1 microfone para 20/09/2035",
        "aguarda_aprovacao",
        28500,
    ),
    ("falta_data", "Quero 1 projetor para sábado", "aguarda_dados", None),
    ("excede_estoque", "Preciso de 4 projetores para 20/09/2035", "sem_estoque", None),
    (
        "produto_desconhecido",
        "Preciso de 1 projetor e 2 telescópios para 20/09/2035",
        "revisao",
        None,
    ),
]
if __name__ == "__main__":
    if not os.getenv("LLM_BASE_URL"):
        raise SystemExit(
            "Configure LLM_BASE_URL e LLM_MODEL para testar inferência real."
        )
    with TemporaryDirectory() as d:
        os.environ["APP_DB"] = str(Path(d) / "teste.db")
        resultados = []
        for id_, texto, status, total in CASOS:
            r = receber(Mensagem(evento=id_, conversa=id_, texto=texto))
            resultados.append(
                {
                    "caso": id_,
                    "esperado": status,
                    "observado": r["status"],
                    "total_centavos": r.get("total_centavos"),
                    "acertou": r["status"] == status
                    and r.get("total_centavos") == total,
                }
            )
        print(
            json.dumps(
                {"modelo": os.getenv("LLM_MODEL"), "casos": resultados},
                ensure_ascii=False,
                indent=2,
            )
        )
