"""Regenera os PDFs e a mensagem MIME sintéticos. Requer ReportLab."""

from email.message import EmailMessage
from email import policy
from pathlib import Path
from reportlab.pdfgen import canvas

ROOT = Path(__file__).parent


def pdf(nome, lines):
    out = canvas.Canvas(str(ROOT / (nome + ".pdf")), invariant=1)
    out.setTitle("Pedido sintético para demonstração")
    for i, line in enumerate(lines):
        out.setFont("Helvetica-Bold" if i == 0 else "Helvetica", 18 if i == 0 else 12)
        out.drawString(62, 755 - i * 35, line)
    out.showPage()
    out.save()


if __name__ == "__main__":
    base = [
        "Pedido de compra",
        "Fornecedor: AURORA-01",
        "Pedido: PC-1001",
        "SKU | Quantidade | Preço unitário",
        "CAB-10 | 2 | 49,90",
        "ADP-02 | 1 | 25,00",
        "Total: R$ 124,80",
    ]
    pdf("regular", base)
    pdf("duplicado", ["Ordem de fornecimento", *base[1:]])
    pdf(
        "divergente",
        [
            "Pedido de compra",
            "Emissor: NORTE-02",
            "Ordem de compra: PC-1002",
            "SUP-01 | 3 | 30,50",
            "Valor final: R$ 111,50",
        ],
    )
    pdf(
        "desconhecido",
        [
            "Pedido de compra",
            "Fornecedor: ILHA-99",
            "Pedido: PC-7777",
            "SUP-01 | 1 | 30,50",
            "Total: R$ 30,50",
        ],
    )
    pdf("sem-texto", [])
    pdf(
        "rotulos-alternativos",
        [
            "Ordem de fornecimento",
            "Empresa fornecedora: AURORA-01",
            "Número da solicitação de compra: PC-1003",
            "CAB-10 | 1 | 49,90",
            "Montante a faturar: R$ 49,90",
        ],
    )
    m = EmailMessage(policy=policy.SMTP)
    m["From"] = "compras@example.invalid"
    m["To"] = "caixa@example.invalid"
    m["Subject"] = "Conferência dos pedidos de demonstração"
    m["Message-ID"] = "<demo-001@example.invalid>"
    m.set_content("Lote de exemplo com um pedido regular e um com divergência.")
    for n in ("regular", "divergente"):
        m.add_attachment(
            (ROOT / (n + ".pdf")).read_bytes(),
            maintype="application",
            subtype="pdf",
            filename=n + ".pdf",
        )
    m.set_boundary("pedido-em-dia-exemplo-01")
    (ROOT / "entrada.eml").write_bytes(m.as_bytes())
