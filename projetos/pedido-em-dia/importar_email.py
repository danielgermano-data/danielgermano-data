"""Importa os anexos de um e-mail .eml no mesmo serviço usado pelo Power Automate."""

import argparse
import base64
from email import policy
from email.parser import BytesParser
import hashlib
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen


def anexos(raw):
    mail = BytesParser(policy=policy.default).parsebytes(raw)
    message_id = str(mail.get("Message-ID") or hashlib.sha256(raw).hexdigest())
    for p in mail.walk():
        name = p.get_filename()
        if (
            name
            and name.lower().endswith(".pdf")
            and p.get_content_disposition() != "inline"
        ):
            content = p.get_payload(decode=True)
            if content:
                yield {
                    "mensagem": message_id,
                    "arquivo": name,
                    "conteudo_base64": base64.b64encode(content).decode(),
                }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("eml", type=Path)
    parser.add_argument("--url", default="http://127.0.0.1:8012")
    args = parser.parse_args()
    headers = {"Content-Type": "application/json"}
    if token := os.getenv("APP_TOKEN"):
        headers["Authorization"] = "Bearer " + token
    for a in anexos(args.eml.read_bytes()):
        with urlopen(
            Request(
                args.url.rstrip("/") + "/documentos", json.dumps(a).encode(), headers
            ),
            timeout=120,
        ) as r:
            print(json.dumps(json.load(r), ensure_ascii=False, indent=2))
