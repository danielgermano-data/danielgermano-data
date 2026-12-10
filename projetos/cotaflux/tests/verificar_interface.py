"""Regressões visuais e do fluxo de locação. Executar diretamente com Playwright."""
import argparse
from contextlib import contextmanager
from datetime import date
import os
from pathlib import Path
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.error import URLError
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
YEAR = date.today().year + 1
AREAS = ("painel", "orcamentos", "automacao", "estoque")
WIDTHS = (320, 360, 375, 390, 430, 600, 620, 621, 640, 641, 768, 769, 844,
          849, 850, 851, 1024, 1025, 1100, 1101, 1280, 1440, 1920)


@contextmanager
def mesa_temporaria():
    with TemporaryDirectory() as tmp, socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        url = f"http://127.0.0.1:{port}"
        env = dict(os.environ, APP_DB=str(Path(tmp) / "qa.sqlite3"),
                   COTA_DIARIAS_JSON=str(ROOT / "docs/diarias-publicas.json"),
                   LLM_BASE_URL="", COTA_WEBHOOK_URL="", APP_TOKEN="")
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app:app", "--host", "127.0.0.1",
             "--port", str(port), "--no-access-log"], cwd=ROOT, env=env,
        )
        try:
            deadline = monotonic() + 15
            while True:
                try:
                    with urlopen(url + "/catalogo", timeout=1):
                        break
                except URLError:
                    if server.poll() is not None or monotonic() >= deadline:
                        raise
                    sleep(.1)
            yield url
        finally:
            server.terminate()
            server.wait(timeout=10)


def abrir(page, area):
    page.locator(f'.segment a[href="#{area}"]').click()
    expect(page.locator("#" + area)).to_be_visible()


def cabe(page):
    dims = page.evaluate("""() => [document.documentElement.clientWidth,
                                  document.documentElement.scrollWidth]""")
    assert dims[0] == dims[1], (page.url, dims)


def iniciar(page, url):
    page.goto(f"{url}/?dia={YEAR}-01-24")
    page.wait_for_function("state.summary !== null")
    page.evaluate("document.fonts.ready")


def pedido(page, message, tone, *, toque=False):
    action = "tap" if toque else "click"
    getattr(page.locator("#new"), action)()
    expect(page.locator("#texto")).to_be_focused()
    page.locator("#texto").fill(message)
    getattr(page.locator("#enviar"), action)()
    expect(page.locator("#feedback")).to_have_attribute("data-tone", tone)
    expect(page.locator(".node.active")).to_have_count(1)
    expect(page.locator(".node.active")).to_have_attribute("data-tone", tone)
    return page.locator("#feedback").inner_text()


def verificar_total(page):
    dims = page.locator("#detail").evaluate("""card => {
      const box = card.getBoundingClientRect();
      return [...card.querySelectorAll('.big,.inner,.rowline span,.step')].every(e => {
        const r = e.getBoundingClientRect();
        return r.left >= box.left && r.right <= box.right + 1 && e.scrollWidth <= e.clientWidth + 1;
      });
    }""")
    assert dims, ("Conteúdo fora da ficha", page.viewport_size)


def capturar(page, destino, nome):
    if destino:
        page.evaluate("scrollTo(0,0)")
        page.screenshot(path=str(destino / (nome + ".png")), animations="disabled")


def desktop(browser, url, motor, destino=None):
    page = browser.new_page(viewport={"width": 1440, "height": 900}, locale="pt-BR")
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    for i in range(8):
        res = page.request.post(url + "/solicitacoes", data={
            "evento": f"lote-{i}", "conversa": str(i), "texto": f"1 microfone para {18+i}/01/{YEAR}"})
        assert res.ok, res.status
    iniciar(page, url)
    assert "230,00" in pedido(page, f"1 projetor e 1 microfone para 24/01/{YEAR}", "good")
    expect(page.locator("#flowstate")).to_have_text("Orçamento gerado")
    page.locator("#openquote").click()
    page.locator("#aprovar").click()
    expect(page.locator("#feedback")).to_contain_text("Reserva aprovada")
    expect(page.locator("#feedback")).to_contain_text("#009")
    expect(page.locator("#detail")).to_contain_text("Confirmada")
    abrir(page, "estoque")
    assert page.locator('[data-free="PROJ"]').inner_text() == "0 de 1 livres"
    expect(page.locator("#feedback")).to_be_empty()
    sizes = WIDTHS if motor == "chromium" else (320, 390, 621, 768, 1440)
    for w in sizes:
        page.set_viewport_size({"width": w, "height": 390 if w == 844 else 900})
        for area in AREAS:
            abrir(page, area)
            cabe(page)
            if area == "orcamentos":
                verificar_total(page)
            if w == 1440 and destino:
                capturar(page, destino, "desktop-" + area)
    for w in (1280, 1440, 1920):
        page.set_viewport_size({"width": w, "height": 900})
        abrir(page, "painel")
        assert page.locator("main").evaluate("""e=>{let s=getComputedStyle(e);return s.paddingLeft==='48px'&&s.paddingRight==='24px'}""")
        assert page.locator(".dash").evaluate("e=>getComputedStyle(e).gap") == "12px"
        assert [page.locator(el).evaluate("e=>getComputedStyle(e).fontSize") for el in
                ("h1", ".capacity h2", "body")] == ["32px", "20px", "16px"]
    abrir(page, "orcamentos")
    assert page.locator("#detail").evaluate("""e=>e.getBoundingClientRect().bottom-
       e.querySelector('.actions').getBoundingClientRect().bottom < 25""")
    if motor == "chromium":
        for total in ("R$ 230,00", "R$ 999.999,99"):
            page.locator("#total").evaluate("(e,t)=>e.textContent=t", total)
            for w in range(600, 725):
                page.set_viewport_size({"width": w, "height": 844})
                cabe(page)
                verificar_total(page)
    code = "LOC" + "270122" * 12
    pedido(page, "Equipamento " + code + f" para 24/01/{YEAR}", "review")
    expect(page.locator("#runinfo")).to_contain_text(code)
    for w in (320, 390, 621, 768, 1440):
        page.set_viewport_size({"width": w, "height": 844})
        cabe(page)
    abrir(page, "orcamentos")
    expect(page.locator("#feedback")).to_be_empty()
    pedido(page, f"4 projetores para 24/01/{YEAR}", "unavailable")
    expect(page.locator("#flowstate")).to_have_text("Sem estoque")
    expect(page.locator("#node2")).to_have_class("node active")
    page.route("**/mesa/solicitar", lambda r: r.fulfill(
        status=502, content_type="application/json", body='{"detail":"Falha de conexão."}'))
    pedido(page, f"1 microfone para 07/03/{YEAR}", "error")
    expect(page.locator("#flowstate")).to_have_text("Falha")
    event = page.evaluate("state.last.evento")
    page.unroute("**/mesa/solicitar")
    page.locator("#feedback button").click()
    expect(page.locator("#feedback")).to_have_attribute("data-tone", "good")
    assert page.evaluate("state.result.evento") == event
    abrir(page, "orcamentos")
    abrir(page, "estoque")
    page.go_back()
    expect(page.locator("#orcamentos")).to_be_visible()
    page.go_forward()
    expect(page.locator("#estoque")).to_be_visible()
    assert not errors, errors
    page.close()
    print(f"{motor}: quatro telas em {len(sizes)} larguras, orçamento, aprovação, estoque, revisão, erro e reenvio OK", flush=True)


def volumes(browser, url):
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    iniciar(page, url)
    for n in range(1, 31):
        res = page.request.post(url + "/solicitacoes", data={
            "evento": f"volume-{n}", "conversa": str(n), "texto": f"1 microfone para 01/09/{YEAR}"})
        assert res.ok
        if n not in (1, 9, 30):
            continue
        page.reload()
        page.wait_for_function("state.summary!==null")
        abrir(page, "orcamentos")
        page.set_viewport_size({"width": 1440, "height": 900})
        expect(page.locator("#lista .record")).to_have_count(n)
        assert page.locator("#detail").evaluate("""e=>e.getBoundingClientRect().bottom-
           e.querySelector('.actions').getBoundingClientRect().bottom < 25""")
        page.set_viewport_size({"width": 390, "height": 844})
        picker = page.locator("#quote-picker")
        picker.select_option(index=n//2)
        selected = picker.input_value()
        abrir(page, "estoque")
        abrir(page, "orcamentos")
        expect(picker).to_have_value(selected)
        verificar_total(page)
    page.close()
    print("Listas com 1, 9 e 30 orçamentos e retorno à seleção OK", flush=True)


def celular(browser, url, config, nome, destino):
    context = browser.new_context(**config, locale="pt-BR")
    page = context.new_page()
    iniciar(page, url)
    for area in AREAS:
        page.locator(f'.segment a[href="#{area}"]').tap()
        expect(page.locator("#" + area)).to_be_visible()
        cabe(page)
    page.locator('#new').tap()
    expect(page.locator('#texto')).to_be_focused()
    for target in ('.segment a', '#new', '#enviar', '.corner', '#dia'):
        box = page.locator(target).first.bounding_box()
        assert box and min(box["height"], box["width"]) >= 44, (target, box)
    assert page.locator('#enviar').bounding_box()['y'] < page.viewport_size['height']
    page.locator('#caso').focus()
    page.keyboard.press('Tab')
    expect(page.locator('#texto')).to_be_focused()
    assert page.locator('#texto').evaluate("e=>getComputedStyle(e).outlineColor") == 'rgb(39, 51, 49)'
    pedido(page, f"1 microfone para 06/03/{YEAR}", "good", toque=True)
    page.locator("#openquote").tap()
    page.locator("#aprovar").tap()
    expect(page.locator("#feedback")).to_contain_text("Reserva aprovada")
    picker = page.locator("#quote-picker")
    picker.select_option(index=2)
    expect(page.locator("#feedback")).to_be_empty()
    expect(page.locator("#detail")).to_contain_text(picker.locator("option:checked").inner_text().split(" · ")[0])
    abrir(page, "painel")
    capturar(page, destino, nome + "-painel")
    abrir(page, "orcamentos")
    capturar(page, destino, nome + "-orcamentos")
    for area in AREAS:
        abrir(page, area)
        page.evaluate("""() => {
          const fonts=[...document.querySelectorAll('body *')].map(e=>[e,parseFloat(getComputedStyle(e).fontSize)]);
          for(const [e,n] of fonts) e.style.setProperty('font-size',2*n+'px','important');
        }""")
        cabe(page)
        if area == "orcamentos":
            verificar_total(page)
        page.reload()
        page.wait_for_function("state.summary!==null")
    # A barra inferior deve liberar o espaço em uma janela curta, como com teclado aberto.
    page.set_viewport_size({"width": 390, "height": 360})
    page.locator("#new").tap()
    expect(page.locator("#texto")).to_be_focused()
    page.locator("#enviar").scroll_into_view_if_needed()
    assert page.locator("#enviar").evaluate("""e=>{
        const r=e.getBoundingClientRect();
        return e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
    }""")
    context.close()
    print(nome + ": navegação por toque, envio, aprovação, seleção, foco e ampliação de texto OK", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--motores", nargs="+", choices=["chromium", "firefox", "webkit"],
                        default=["chromium", "firefox", "webkit"])
    parser.add_argument("--capturas", type=Path)
    args = parser.parse_args()
    if args.capturas:
        args.capturas.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        for motor in args.motores:
            options = {}
            if motor == "chromium" and os.getenv("COTA_CHROME_CHANNEL"):
                options["channel"] = os.environ["COTA_CHROME_CHANNEL"]
            if motor == "firefox" and os.getenv("COTA_FIREFOX_EXECUTABLE"):
                options["executable_path"] = os.environ["COTA_FIREFOX_EXECUTABLE"]
            browser = getattr(pw, motor).launch(**options)
            with mesa_temporaria() as url:
                desktop(browser, url, motor, args.capturas if motor == "chromium" else None)
                if motor != "firefox":
                    device = "Pixel 7" if motor == "chromium" else "iPhone 13"
                    celular(browser, url, pw.devices[device], device.replace(" ", "-"), args.capturas)
            if motor == "chromium":
                with mesa_temporaria() as url:
                    volumes(browser, url)
            browser.close()


if __name__ == "__main__":
    main()
