"""Baixa as fontes, inicia as duas APIs em bases temporárias e compara as respostas."""

import argparse
from contextlib import ExitStack
from datetime import date, timedelta, datetime, timezone
from email.message import EmailMessage
import hashlib
from html.parser import HTMLParser
import io
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import Request, urlopen
from pypdf import PdfReader, PdfWriter

ROOT = Path(__file__).resolve().parent
LOCADORA = "https://eletropecasti.com.br/locacao/"
PRODUTOS = {
    "PROJ": ("Projetor multimídia 2800 a.Lumens", 12000),
    "MIC": ("Microfone s/ Fio UHF de Mão", 11000),
    "CX12": ("Caixa de som Amplificada Multiuso 800w", 12000),
}
# Transcrição dos campos visíveis nos originais, para comparação independente da extração.
PDFS = {
    "processo111.pdf": (
        "https://crcmg.org.br/wp-content/uploads/2025/06/Portal-18.pdf",
        "7291fcc8b921cec849fa7174550d4b0b979ba62489ec176c3aab8286dc840019",
        [
            (4, "12710", 64750, "FUNDAÇÃO BRASILEIRA DE CONTABILIDADE"),
            (5, "12711", 194250, "FUNDAÇÃO BRASILEIRA DE CONTABILIDADE"),
        ],
    ),
    "processo277.pdf": (
        "https://crcmg.org.br/wp-content/uploads/2025/12/Portal-5.pdf",
        "5eace5db927ed837afc8aa080f93037bf89a5ee2577326b499408d480544d5c3",
        [(4, "13896", 22000, "WP Rocket Superior Wordpress Perfomance")],
    ),
    "processo177-p15.pdf": (
        "https://crcmg.org.br/wp-content/uploads/2024/11/PROCESSO-COMPLETO-8.pdf",
        "099e5ecac93f3fc1e89f71f6465d27aa3c3f124a264cfbfecf75b688fdea51f7",
        [(1, "12462", 12000, "PANAMERICANA SUPRIMENTOS PARA INFORMÁTICA LTDA")],
    ),
}
PAGINAS_SELECIONADAS = {"processo177-p15.pdf": 15}
ITENS_ESPERADOS = {
    "12710": (1, 64750),
    "12711": (1, 194250),
    "13896": (1, 22000),
    "12462": (2, 6000),
}


class TextoDaPagina(HTMLParser):
    def __init__(self):
        super().__init__()
        self.partes = []

    def handle_data(self, data):
        self.partes.append(data)


def baixar(url):
    with urlopen(
        Request(url, headers={"User-Agent": "Portfolio-Daniel/1.0"}), timeout=40
    ) as r:
        return r.read()


def obter_diarias():
    pagina = TextoDaPagina()
    pagina.feed(baixar(LOCADORA).decode("utf-8"))
    texto = " ".join(" ".join(pagina.partes).split())
    precos = {}
    for sku, (nome, esperado) in PRODUTOS.items():
        valores = re.findall(
            re.escape(nome) + r"\s+1 diária R\$\s*(\d+),(\d{2})", texto
        )
        if len(valores) != 1:
            raise ValueError(f"Diária ausente ou ambígua na fonte para {nome}")
        reais, centavos = valores[0]
        precos[sku] = int(reais) * 100 + int(centavos)
        if precos[sku] != esperado:
            raise ValueError(
                f"A fonte mudou para {nome}: esperado {esperado}, publicado {precos[sku]}"
            )
    return precos


def api(url, dados=None):
    payload = None if dados is None else json.dumps(dados).encode()
    with urlopen(
        Request(url, payload, {"Content-Type": "application/json"}), timeout=120
    ) as r:
        return json.load(r)


def iniciar(stack, projeto, tmp, extra=None, porta=None):
    if porta is None:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            porta = sock.getsockname()[1]
    url = f"http://127.0.0.1:{porta}"
    env = {
        k: v
        for k, v in os.environ.items()
        if k
        not in {
            "APP_TOKEN",
            "LLM_BASE_URL",
            "LLM_MODEL",
            "LLM_API_KEY",
            "COTA_DIARIAS_JSON",
        }
    }
    env.update(APP_DB=str(tmp / (projeto + ".sqlite")), **(extra or {}))
    log = stack.enter_context((tmp / (projeto + ".log")).open("w"))
    # O processo fecha o SQLite e os logs antes de remover a pasta temporária.
    servidor = """
import sys
import threading
import uvicorn
server = uvicorn.Server(uvicorn.Config('app:app', host='127.0.0.1', port=int(sys.argv[1])))
def aguardar_encerramento():
    sys.stdin.readline()
    server.should_exit = True
threading.Thread(target=aguardar_encerramento, daemon=True).start()
server.run()
"""
    proc = subprocess.Popen(
        [sys.executable, "-c", servidor, str(porta)],
        cwd=ROOT / projeto,
        env=env,
        stdin=subprocess.PIPE,
        stdout=log,
        stderr=subprocess.STDOUT,
    )

    def encerrar():
        proc.stdin.close()
        proc.wait(timeout=15)

    stack.callback(encerrar)
    for _ in range(60):
        if proc.poll() is not None:
            raise RuntimeError(f"{projeto} não iniciou na porta {porta}")
        try:
            api(url + "/openapi.json")
            return url
        except OSError:
            time.sleep(0.2)
    raise RuntimeError(f"{projeto} excedeu o tempo de inicialização")


def testar_cotacao(stack, tmp, args):
    precos = obter_diarias()
    arquivo = tmp / "diarias.json"
    arquivo.write_text(json.dumps(precos))
    config = {"COTA_DIARIAS_JSON": str(arquivo)}
    if args.ia:
        config.update(
            LLM_BASE_URL=os.environ["LLM_BASE_URL"], LLM_MODEL=os.environ["LLM_MODEL"]
        )
        if "LLM_API_KEY" in os.environ:
            config["LLM_API_KEY"] = os.environ["LLM_API_KEY"]
    url = iniciar(stack, "cotaflux", tmp, config, 8011 if args.webhook else None)
    assert {v["sku"]: v["diaria_centavos"] for v in api(url + "/catalogo")} == precos
    dia = (date.today() + timedelta(days=45)).strftime("%d/%m/%Y")
    mensagem = {
        "evento": "publico-1",
        "conversa": "prova",
        "texto": f"1 projetor e 1 microfone para {dia}",
    }
    entrada = args.webhook or url + "/solicitacoes"

    def enviar(dados):
        r = api(entrada, dados)
        return r[0] if isinstance(r, list) else r

    primeira = enviar(mensagem)
    assert (
        primeira.get("total_centavos") == 23000
        and primeira["status"] == "aguarda_aprovacao"
    ), primeira
    assert primeira["itens"] == {"PROJ": 1, "MIC": 1} and primeira[
        "motor"
    ] == config.get("LLM_MODEL", "regras")
    assert enviar(mensagem) == primeira
    aprovado = api(url + f"/orcamentos/{primeira['orcamento']}/aprovar", {})
    segunda = enviar(
        dict(evento="publico-2", conversa="outra", texto=f"1 projetor para {dia}")
    )
    terceira = enviar(
        dict(evento="publico-3", conversa="som", texto=f"2 caixas de som para {dia}")
    )
    assert aprovado["status"] == "aprovado" and segunda["status"] == "sem_estoque", (
        segunda
    )
    assert terceira.get("total_centavos") == 24000 and terceira["itens"] == {
        "CX12": 2
    }, terceira
    assert len(api(url + "/crm")) == 2
    return dict(
        fonte=LOCADORA,
        diarias_centavos=precos,
        transporte="webhook n8n" if args.webhook else "API HTTP",
        estoque="local de teste",
        primeira=primeira,
        reentrega_identica=True,
        aprovacao=aprovado,
        nova_tentativa_na_data=segunda,
        proposta_de_som=terceira,
    )


def testar_documentos(stack, tmp):
    url = iniciar(stack, "pedido-em-dia", tmp)
    email = EmailMessage()
    email["Message-ID"] = "<verificacao-local@example.invalid>"
    email.set_content("Entrega local de teste com documentos públicos.")
    for nome, (link, digest, _) in PDFS.items():
        pdf = baixar(link)
        assert hashlib.sha256(pdf).hexdigest() == digest, f"Fonte alterada: {nome}"
        if pagina := PAGINAS_SELECIONADAS.get(nome):
            writer = PdfWriter()
            writer.add_page(PdfReader(io.BytesIO(pdf)).pages[pagina - 1])
            anexo = io.BytesIO()
            writer.write(anexo)
            pdf = anexo.getvalue()
        email.add_attachment(pdf, maintype="application", subtype="pdf", filename=nome)
    path = tmp / "processos.eml"
    path.write_bytes(email.as_bytes())
    resultados = {}
    for entrega in range(2):
        proc = subprocess.run(
            [sys.executable, "importar_email.py", str(path), "--url", url],
            cwd=ROOT / "pedido-em-dia",
            env=os.environ | {"APP_TOKEN": "", "PYTHONIOENCODING": "utf-8"},
            check=True,
            capture_output=True,
        )
        saida = proc.stdout.decode().strip()
        for _ in PDFS:
            r, fim = json.JSONDecoder().raw_decode(saida)
            saida = saida[fim:].lstrip()
            nome = r["arquivo"]
            link, digest, esperado = PDFS[nome]
            ordens = r["ordens_publicas"]
            assert [
                (o["pagina"], o["pedido"], o["total_centavos"], o["fornecedor"])
                for o in ordens
            ] == esperado
            for o in ordens:
                assert not o["motivos"] and o["soma_centavos"] == o["total_centavos"]
                assert o["itens"] == [
                    dict(
                        quantidade=ITENS_ESPERADOS[o["pedido"]][0],
                        unitario_centavos=ITENS_ESPERADOS[o["pedido"]][1],
                        subtotal_centavos=o["total_centavos"],
                    )
                ]
            assert r["status"] == "revisao" and r["motivos"] == [
                "conferir_com_cadastro_interno"
            ]
            assert r["reentrega"] == bool(entrega) and (
                not entrega or resultados[nome]["id"] == r["id"]
            )
            resultados[nome] = dict(
                fonte=link,
                sha256_do_original=digest,
                pagina_recortada_do_original=PAGINAS_SELECIONADAS.get(nome),
                id=r["id"],
                ordens=ordens,
                status=r["status"],
                motivos=r["motivos"],
            )
        assert not saida
    assert len(api(url + "/documentos")) == len(resultados) == len(PDFS)
    return dict(
        motor="tabela_crcmg",
        origem_email="MIME de teste local",
        entregas=2,
        registros_finais=len(resultados),
        documentos=resultados,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--ia", action="store_true", help="Usar LLM_BASE_URL e LLM_MODEL no CotaFlux."
    )
    parser.add_argument(
        "--webhook",
        help="Webhook do fluxo n8n configurado para a API local na porta 8011.",
    )
    parser.add_argument("--saida", type=Path, help="Salvar a evidência JSON.")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as d, ExitStack() as stack:
        tmp = Path(d)
        cota = testar_cotacao(stack, tmp, args)
        pedidos = testar_documentos(stack, tmp)
    evidencia = dict(
        executado_utc=datetime.now(timezone.utc).isoformat(),
        cotaflux=cota,
        pedido_em_dia=pedidos,
    )
    texto = json.dumps(evidencia, ensure_ascii=False, indent=2)
    if args.saida:
        args.saida.write_text(texto + "\n", encoding="utf-8")
    print(texto)
