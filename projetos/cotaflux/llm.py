"""Cliente para servidores compatíveis com Chat Completions e JSON Schema."""

import json
import os
from urllib.request import Request, urlopen


def completar(instrucoes, texto, esquema):
    base = os.environ["LLM_BASE_URL"].rstrip("/")
    body = {
        "model": os.getenv("LLM_MODEL", "local"),
        "temperature": 0,
        "messages": [
            {"role": "system", "content": instrucoes},
            {"role": "user", "content": texto},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "extracao", "strict": True, "schema": esquema},
        },
    }
    headers = {"Content-Type": "application/json"}
    if token := os.getenv("LLM_API_KEY"):
        headers["Authorization"] = "Bearer " + token
    try:
        with urlopen(
            Request(base + "/chat/completions", json.dumps(body).encode(), headers),
            timeout=90,
        ) as response:
            answer = json.load(response)["choices"][0]["message"]["content"]
        return json.loads(answer)
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("Falha ao consultar o extrator de IA") from exc
