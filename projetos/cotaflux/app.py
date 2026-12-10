import hashlib
import json
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Annotated
from urllib.request import Request, urlopen

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from extracao import CATALOGO, extrair

ROOT = Path(__file__).resolve().parent
Ident = Annotated[str, Field(min_length=1, max_length=80, pattern=r"^[a-zA-Z0-9_-]+$")]


class Mensagem(BaseModel):
    evento: Ident
    conversa: Ident
    texto: str = Field(min_length=1, max_length=2000)


def autenticar(authorization: str = Header(default="")):
    chave = os.getenv("APP_TOKEN")
    if chave and not secrets.compare_digest(
        authorization.encode(), ("Bearer " + chave).encode()
    ):
        raise HTTPException(401, "Credencial inválida")


app = FastAPI(title="CotaFlux", version="1.0", dependencies=[Depends(autenticar)])
app.mount("/interface", StaticFiles(directory=ROOT / "interface"), name="interface")


@contextmanager
def banco():
    conn = sqlite3.connect(os.getenv("APP_DB", "cotaflux.sqlite3"), timeout=15)
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS eventos(id TEXT PRIMARY KEY, conversa TEXT, hash TEXT, leitura TEXT, resposta TEXT);
        CREATE TABLE IF NOT EXISTS rascunhos(conversa TEXT PRIMARY KEY, dados TEXT);
        CREATE TABLE IF NOT EXISTS oportunidades(id INTEGER PRIMARY KEY, conversa TEXT, data TEXT, itens TEXT, total INTEGER, status TEXT);
        """)
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.commit()
    finally:
        conn.close()


@app.get("/", include_in_schema=False)
def inicio():
    return FileResponse(ROOT / "demo.html")


@app.get("/catalogo")
def catalogo():
    return [
        {"sku": k, "nome": v[0], "diaria_centavos": v[1], "estoque": v[2]}
        for k, v in CATALOGO.items()
    ]


def checar_hash(row, digest):
    if row and row["hash"] != digest:
        raise HTTPException(409, "ID de evento reutilizado com outra mensagem")


@app.post("/interpretacoes")
def interpretar(m: Mensagem):
    digest = hashlib.sha256(
        json.dumps([m.conversa, m.texto], ensure_ascii=False).encode()
    ).hexdigest()
    with banco() as c:
        old = c.execute("SELECT hash FROM eventos WHERE id=?", (m.evento,)).fetchone()
        checar_hash(old, digest)
    if not old:
        try:
            leitura = extrair(m.texto)
        except (ValueError, RuntimeError) as e:
            raise HTTPException(
                503,
                "Extrator indisponível ou retorno inválido. Reenvie o mesmo evento.",
            ) from e
        with banco() as c:
            c.execute(
                "INSERT OR IGNORE INTO eventos VALUES(?,?,?,?,NULL)",
                (m.evento, m.conversa, digest, json.dumps(leitura)),
            )
            checar_hash(
                c.execute(
                    "SELECT hash FROM eventos WHERE id=?", (m.evento,)
                ).fetchone(),
                digest,
            )
    return {"evento": m.evento}


def livres(c, dia):
    saldo = {sku: v[2] for sku, v in CATALOGO.items()}
    for row in c.execute(
        "SELECT itens FROM oportunidades WHERE data=? AND status='aprovado'", (dia,)
    ):
        for sku, qty in json.loads(row[0]).items():
            saldo[sku] -= qty
    return saldo


@app.post("/eventos/{evento}/processar")
def processar(evento: str):
    with banco() as c:
        row = c.execute("SELECT * FROM eventos WHERE id=?", (evento,)).fetchone()
        if not row:
            raise HTTPException(404, "Evento desconhecido")
        if row["resposta"]:
            return json.loads(row["resposta"])
        conv, leitura = row["conversa"], json.loads(row["leitura"])
        prev = c.execute(
            "SELECT dados FROM rascunhos WHERE conversa=?", (conv,)
        ).fetchone()
        draft = json.loads(prev[0]) if prev else {}
        itens, dia = (
            leitura["itens"] or draft.get("itens", {}),
            leitura["data"] or draft.get("data"),
        )
        out = {"evento": evento, "motor": leitura["motor"], "itens": itens, "data": dia}
        if leitura["revisar"]:
            out.update(
                status="revisao",
                mensagem="Confira a mensagem e reenvie a lista completa dos equipamentos.",
            )
            c.execute("DELETE FROM rascunhos WHERE conversa=?", (conv,))
        elif not dia or not itens or dia < date.today().isoformat():
            pergunta = (
                "Informe a data completa, com dia, mês e ano."
                if not dia or dia < date.today().isoformat()
                else "Informe os equipamentos e as quantidades."
            )
            out.update(status="aguarda_dados", mensagem=pergunta)
            c.execute(
                "INSERT OR REPLACE INTO rascunhos VALUES(?,?)",
                (conv, json.dumps({"itens": itens, "data": dia})),
            )
        else:
            saldo = livres(c, dia)
            faltam = [k for k, q in itens.items() if saldo[k] < q]
            if faltam:
                out.update(
                    status="sem_estoque",
                    mensagem="Quantidade indisponível na data.",
                    disponivel={k: saldo[k] for k in faltam},
                )
            else:
                total = sum(CATALOGO[k][1] * q for k, q in itens.items())
                id_ = c.execute(
                    "INSERT INTO oportunidades(conversa,data,itens,total,status) VALUES(?,?,?,?,?)",
                    (conv, dia, json.dumps(itens), total, "aguarda_aprovacao"),
                ).lastrowid
                out.update(
                    status="aguarda_aprovacao",
                    orcamento=id_,
                    total_centavos=total,
                    mensagem="Orçamento pronto para aprovação.",
                )
            c.execute("DELETE FROM rascunhos WHERE conversa=?", (conv,))
        c.execute("UPDATE eventos SET resposta=? WHERE id=?", (json.dumps(out), evento))
        return out


@app.post("/solicitacoes")
def receber(m: Mensagem):
    interpretar(m)
    return processar(m.evento)


@app.get("/crm")
def crm():
    with banco() as c:
        return [
            dict(r) | {"itens": json.loads(r["itens"])}
            for r in c.execute("SELECT * FROM oportunidades ORDER BY id DESC LIMIT 100")
        ]


@app.get("/mesa")
def mesa(dia: date):
    with banco() as c:
        grupos = c.execute(
            "SELECT status, COUNT(*) AS quantidade, SUM(total) AS total "
            "FROM oportunidades WHERE data=? GROUP BY status", (dia.isoformat(),)
        ).fetchall()
        return {
            "data": dia,
            "livres": livres(c, dia.isoformat()),
            "grupos": {r["status"]: dict(r) for r in grupos},
            "transporte": "n8n" if os.getenv("COTA_WEBHOOK_URL") else "API local",
        }


@app.post("/mesa/solicitar")
def solicitar_pela_mesa(m: Mensagem):
    webhook = os.getenv("COTA_WEBHOOK_URL")
    if not webhook:
        return receber(m)
    try:
        request = Request(
            webhook, m.model_dump_json().encode(), {"Content-Type": "application/json"}
        )
        with urlopen(request, timeout=115) as response:
            result = json.load(response)
        if isinstance(result, list) and len(result) == 1:
            result = result[0]
        if (
            not isinstance(result, dict)
            or result.get("evento") != m.evento
            or not result.get("status")
        ):
            raise ValueError("Resposta do fluxo sem resultado")
        return result
    except (OSError, ValueError) as exc:
        raise HTTPException(502, "O fluxo n8n não respondeu. Reenvie o mesmo evento.") from exc


@app.post("/orcamentos/{id_}/aprovar")
def aprovar(id_: int):
    with banco() as c:
        r = c.execute("SELECT * FROM oportunidades WHERE id=?", (id_,)).fetchone()
        if not r:
            raise HTTPException(404, "Orçamento inexistente")
        if r["status"] != "aprovado":
            saldo = livres(c, r["data"])
            if r["data"] < date.today().isoformat() or any(
                q > saldo[k] for k, q in json.loads(r["itens"]).items()
            ):
                raise HTTPException(409, "Data passada ou estoque insuficiente")
            c.execute("UPDATE oportunidades SET status='aprovado' WHERE id=?", (id_,))
        return {"orcamento": id_, "status": "aprovado"}
