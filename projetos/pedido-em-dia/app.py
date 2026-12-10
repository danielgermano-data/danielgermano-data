import base64
import binascii
import hashlib
import json
import os
import secrets
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Literal
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from documentos import conferir, ler

ROOT = Path(__file__).resolve().parent


class Anexo(BaseModel):
    mensagem: str = Field(min_length=1, max_length=300)
    arquivo: str = Field(min_length=1, max_length=200)
    conteudo_base64: str = Field(min_length=1, max_length=2_800_000)


class Decisao(BaseModel):
    acao: Literal["rejeitar", "conferido"]
    observacao: str = Field(min_length=4, max_length=500)


def autenticar(authorization: str = Header(default="")):
    chave = os.getenv("APP_TOKEN")
    if chave and not secrets.compare_digest(
        authorization.encode(), ("Bearer " + chave).encode()
    ):
        raise HTTPException(401, "Credencial inválida")


app = FastAPI(title="Pedido em Dia", version="1.0", dependencies=[Depends(autenticar)])


@contextmanager
def banco():
    c = sqlite3.connect(os.getenv("APP_DB", "pedidos.sqlite3"), timeout=15)
    c.row_factory = sqlite3.Row
    try:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS documentos(id INTEGER PRIMARY KEY, hash TEXT UNIQUE, mensagem TEXT, arquivo TEXT,
            pedido TEXT, status TEXT, dados TEXT, observacao TEXT);
        CREATE INDEX IF NOT EXISTS idx_pedido ON documentos(pedido);
        """)
        c.execute("BEGIN IMMEDIATE")
        yield c
        c.commit()
    finally:
        c.close()


def represent(r):
    return {
        "id": r["id"],
        "arquivo": r["arquivo"],
        "pedido": r["pedido"],
        "status": r["status"],
        "observacao": r["observacao"],
        **json.loads(r["dados"]),
    }


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(ROOT / "demo.html")


@app.get("/exemplos/{nome}")
def exemplo(
    nome: Literal[
        "regular",
        "divergente",
        "desconhecido",
        "duplicado",
        "sem-texto",
        "rotulos-alternativos",
    ],
):
    return FileResponse(
        ROOT / "exemplos" / (nome + ".pdf"), media_type="application/pdf"
    )


@app.post("/documentos")
def receber(a: Anexo):
    try:
        pdf = base64.b64decode(a.conteudo_base64, validate=True)
    except (binascii.Error, ValueError) as e:
        raise HTTPException(422, "Base64 inválido") from e
    if not a.arquivo.lower().endswith(".pdf") or not pdf.startswith(b"%PDF-"):
        raise HTTPException(415, "O anexo deve ser um PDF")
    if len(pdf) > 2_000_000:
        raise HTTPException(413, "O limite é de 2 MB")
    digest = hashlib.sha256(pdf).hexdigest()
    with banco() as c:
        old = c.execute("SELECT * FROM documentos WHERE hash=?", (digest,)).fetchone()
        if old:
            return represent(old) | {"reentrega": True}
    linhas, erro = ler(pdf)
    try:
        dados = (
            conferir(linhas)
            if not erro
            else {
                "campos": {},
                "itens": {},
                "motivos": [erro],
                "evidencias": [],
                "motor": "leitura_pdf",
            }
        )
    except (RuntimeError, ValueError) as e:
        raise HTTPException(
            503, "Extrator temporariamente indisponível; tente novamente"
        ) from e
    pedido = dados["campos"].get("pedido")
    with banco() as c:
        old = c.execute("SELECT * FROM documentos WHERE hash=?", (digest,)).fetchone()
        if old:
            return represent(old) | {"reentrega": True}
        if (
            pedido
            and c.execute(
                "SELECT 1 FROM documentos WHERE pedido=? AND status!='rejeitado'",
                (pedido,),
            ).fetchone()
        ):
            dados["motivos"].append("possivel_duplicidade")
        status = "revisao" if dados["motivos"] else "registrado"
        ident = c.execute(
            "INSERT INTO documentos(hash,mensagem,arquivo,pedido,status,dados) VALUES(?,?,?,?,?,?)",
            (digest, a.mensagem, a.arquivo, pedido, status, json.dumps(dados)),
        ).lastrowid
        return represent(
            c.execute("SELECT * FROM documentos WHERE id=?", (ident,)).fetchone()
        ) | {"reentrega": False}


@app.get("/documentos")
def listar(status: str | None = None):
    with banco() as c:
        rows = c.execute(
            "SELECT * FROM documentos WHERE (? IS NULL OR status=?) ORDER BY id DESC LIMIT 100",
            (status, status),
        )
        return [
            {
                "id": r["id"],
                "arquivo": r["arquivo"],
                "pedido": r["pedido"],
                "status": r["status"],
                "motivos": json.loads(r["dados"])["motivos"],
            }
            for r in rows
        ]


@app.get("/documentos/{ident}")
def detalhe(ident: int):
    with banco() as c:
        r = c.execute("SELECT * FROM documentos WHERE id=?", (ident,)).fetchone()
        if not r:
            raise HTTPException(404, "Documento inexistente")
        return represent(r)


@app.post("/documentos/{ident}/revisao")
def revisar(ident: int, d: Decisao):
    if not d.observacao.strip():
        raise HTTPException(422, "Registre a justificativa")
    novo = "rejeitado" if d.acao == "rejeitar" else "conferido_manualmente"
    with banco() as c:
        r = c.execute("SELECT * FROM documentos WHERE id=?", (ident,)).fetchone()
        if not r:
            raise HTTPException(404, "Documento inexistente")
        if r["status"] == novo and r["observacao"] == d.observacao:
            return represent(r)
        if r["status"] != "revisao":
            raise HTTPException(409, "Este documento não está na fila de revisão")
        c.execute(
            "UPDATE documentos SET status=?,observacao=? WHERE id=?",
            (novo, d.observacao, ident),
        )
        return represent(
            c.execute("SELECT * FROM documentos WHERE id=?", (ident,)).fetchone()
        )
