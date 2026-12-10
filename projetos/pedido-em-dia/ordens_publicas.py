"""Conferência aritmética de uma página de ordem publicada no formato do CRCMG."""

import re

MOEDA = r"R\$\s*(\d{1,3}(?:\.\d{3})*,\d{2}|\d+,\d{2})"
TITULO = re.compile(r"ORDEM DE COMPRA\s*/\s*SERVIÇO\s+(\d+)", re.I)
CABECALHO = "Quantidade Descrição do material ou serviço Valor unitário Valor total"


def centavos(valor):
    return int(valor.replace(".", "").replace(",", ""))


def ler_ordem(layout, pagina):
    linhas = [" ".join(x.split()) for x in layout.splitlines() if x.strip()]
    titulo = next((m for s in linhas if (m := TITULO.fullmatch(s))), None)
    if (
        not titulo
        or CABECALHO not in linhas
        or not any(
            "Conselho Regional de Contabilidade de Minas Gerais" in s for s in linhas
        )
    ):
        return None
    inicio = linhas.index(CABECALHO)
    fim = next(
        (
            i
            for i in range(inicio + 1, len(linhas))
            if linhas[i].startswith("DADOS DE FATURAMENTO E COBRANÇA")
        ),
        None,
    )
    if fim is None:
        return None
    fornecedor = next(
        (
            s.partition(":")[2].strip()
            for s in linhas[:inicio]
            if s.startswith("Nome/Razão social:")
        ),
        "",
    )
    itens = []
    motivos = []
    for linha in linhas[inicio + 1 : fim]:
        if "R$" not in linha:
            continue
        item = re.fullmatch(r"(\d+)\s+[^$]+?" + MOEDA + r"\s*" + MOEDA, linha)
        if not item:
            motivos.append("linha_monetaria_nao_reconhecida")
            continue
        q, unit, subtotal = int(item[1]), centavos(item[2]), centavos(item[3])
        itens.append(
            dict(quantidade=q, unitario_centavos=unit, subtotal_centavos=subtotal)
        )
        if q < 1 or q * unit != subtotal:
            motivos.append("subtotal_divergente")
    bloco_total = []
    for linha in linhas[fim:]:
        if linha.startswith("CONDIÇÃO DE COMPRA"):
            break
        bloco_total.extend(re.findall(MOEDA, linha))
    total = centavos(bloco_total[0]) if len(bloco_total) == 1 else None
    soma = sum(i["quantidade"] * i["unitario_centavos"] for i in itens)
    if not itens or not fornecedor or total is None:
        motivos.append("extracao_incompleta")
    if soma != total:
        motivos.append("total_divergente")
    return dict(
        pagina=pagina,
        pedido=titulo[1],
        fornecedor=fornecedor,
        itens=itens,
        total_centavos=total,
        soma_centavos=soma,
        motivos=list(dict.fromkeys(motivos)),
    )
