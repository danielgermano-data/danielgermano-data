"use strict";
const $ = (s) => document.querySelector(s);
const icons = {
  brand: '<path d="M3 6h16l-4 5H6l-3 4h10l3-4h5l-7 9H2"/>',
  home: '<path d="m3 10 9-7 9 7-2 10H5z"/><path d="M11 15h2"/>',
  cards:
    '<rect x="3" y="4" width="6" height="16" rx="2"/><rect x="13" y="4" width="8" height="10" rx="2"/>',
  flow: '<circle cx="5" cy="12" r="2.7"/><circle cx="18" cy="5" r="2.7"/><circle cx="18" cy="19" r="2.7"/><path d="M8 12h2c3 0 1-7 5-7m-5 7c3 0 1 7 5 7"/>',
  box: '<path d="m12 2 9 5v10l-9 5-9-5V7zM3 7l9 5 9-5m-9 5v10"/>',
  code: '<path d="m8 7-5 5 5 5m8-10 5 5-5 5m-3-14-3 18"/>',
  calendar:
    '<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 3v4m10-4v4M3 10h18"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  ne: '<path d="M6 18 18 6M8 6h10v10"/>',
  message: '<path d="M4 4h16v13H9l-5 4z"/><path d="M8 8h8m-8 4h5"/>',
  arrow: '<path d="M4 12h16m-6-6 6 6-6 6"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 6v6l4 2"/>',
  search: '<circle cx="10" cy="10" r="6"/><path d="m15 15 6 6"/>',
  spark:
    '<path d="m12 3 2.4 6.6L21 12l-6.6 2.4L12 21l-2.4-6.6L3 12l6.6-2.4z"/>',
  check: '<path d="m4 12 5 5L20 6"/>',
  repeat: '<path d="M20 10a8 8 0 1 0 0 6m0-12v6h-6"/>',
  doc: '<path d="M6 3h8l4 4v14H6zM14 3v5h4M9 12h6m-6 4h6"/>',
};
function icon(k) {
  return (
    '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round">' +
    icons[k] +
    "</svg>"
  );
}
document
  .querySelectorAll("[data-icon]")
  .forEach((i) => (i.innerHTML = icon(i.dataset.icon)));
const html = (s) =>
  String(s ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const money = (n) =>
  (n / 100).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const dateBR = (s) => (s ? s.split("-").reverse().join("/") : "—");
const names = {
  painel: "Painel de locações",
  orcamentos: "Mesa de orçamentos",
  automacao: "Automações",
  estoque: "Disponibilidade na data",
};
const statuses = {
  aguarda_aprovacao: "Aguardando aprovação",
  aprovado: "Reserva aprovada",
  aguarda_dados: "Aguardando dados",
  revisao: "Revisão necessária",
  sem_estoque: "Sem estoque",
};
const msgs = [
  "Preciso de 2 caixas de som e 1 microfone para 20/09/2035",
  "Preciso de 2 caixas de som para sábado",
  "20/09/2035",
  "Quero 4 projetores para 20/09/2035",
];
const now = new Date();
$("#dia").value = [
  now.getFullYear(),
  String(now.getMonth() + 1).padStart(2, "0"),
  String(now.getDate()).padStart(2, "0"),
].join("-");
const requestedDay = new URLSearchParams(location.search).get("dia");
if (requestedDay && /^\d{4}-\d{2}-\d{2}$/.test(requestedDay)) {
  const previous = $("#dia").value;
  $("#dia").value = requestedDay;
  if (!$("#dia").value) $("#dia").value = previous;
}
$("#texto").value = msgs[0];
const state = {
  catalog: [],
  rows: [],
  summary: null,
  selected: null,
  last: null,
  result: null,
  busy: false,
  failed: false,
  version: 0,
  conversation: crypto.randomUUID(),
};
function announce(s) {
  $("#feedback").textContent = s;
}
async function api(url, body) {
  const options =
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        };
  const res = await fetch(url, options);
  const data = await res.json();
  if (!res.ok)
    throw Error(
      typeof data.detail === "string"
        ? data.detail
        : "Confira a mensagem e tente novamente.",
    );
  return data;
}
function view() {
  const key = Object.hasOwn(names, location.hash.slice(1))
    ? location.hash.slice(1)
    : "painel";
  document.querySelectorAll(".view").forEach((v) => (v.hidden = v.id !== key));
  document.querySelectorAll("nav a").forEach((a) => {
    if (a.hash === "#" + key) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  $("#title").textContent = names[key];
  $("#context").textContent =
    key === "automacao"
      ? "Operação de locações / Fluxos"
      : "Operação de locações";
  return key;
}
function go(key) {
  if (location.hash !== "#" + key) location.hash = key;
  view();
  window.scrollTo(0, 0);
}
window.addEventListener("hashchange", view);
function line(left, right) {
  return (
    '<div class="rowline"><span>' +
    left +
    "</span><span>" +
    right +
    "</span></div>"
  );
}
const numberId = (id) => "#" + String(id).padStart(3, "0");
function track(cap, free, max) {
  return (
    '<div class="track"><div style="width:' +
    (100 * cap) / max +
    '%"><i class="free" style="width:' +
    (100 * free) / cap +
    '%"></i><i class="occupied" style="flex:1"></i></div></div>'
  );
}
async function refresh() {
  const version = ++state.version;
  const day = $("#dia").value;
  if (!day) return;
  const [rows, summary] = await Promise.all([
    api("/crm"),
    api("/mesa?dia=" + encodeURIComponent(day)),
  ]);
  if (version !== state.version) return;
  state.rows = rows;
  state.summary = summary;
  if (!rows.some((q) => q.id === state.selected))
    state.selected = rows[0]?.id ?? null;
  draw();
}
function draw() {
  const s = state.summary;
  if (!s) return;
  const items = state.catalog,
    max = Math.max(1, ...items.map((i) => i.estoque)),
    total = items.reduce((v, i) => v + i.estoque, 0);
  const free = Object.values(s.livres).reduce((v, i) => v + i, 0);
  $("#available").textContent = free;
  $("#reserved").textContent = total - free;
  $("#chart").innerHTML = items
    .map(
      (i) =>
        '<div><div class="barlabel"><span>' +
        html(i.nome) +
        "</span><span>" +
        s.livres[i.sku] +
        " / " +
        i.estoque +
        "</span></div>" +
        track(i.estoque, s.livres[i.sku], max) +
        "</div>",
    )
    .join("");
  const pending = s.grupos.aguarda_aprovacao ?? { total: 0, quantidade: 0 },
    approved = s.grupos.aprovado ?? { total: 0, quantidade: 0 };
  for (const [key, g] of [
    ["pending", pending],
    ["approved", approved],
  ]) {
    $("#" + key + "Value").textContent = money(g.total);
    $("#" + key + "Meter").style.width =
      (100 * g.total) / (pending.total + approved.total || 1) + "%";
    $("#" + key + "Count").textContent =
      g.quantidade +
      (g.quantidade === 1 ? " orçamento na data" : " orçamentos na data");
  }
  $("#recent").innerHTML =
    state.rows
      .slice(0, 4)
      .map((q) =>
        line(
          '<a href="#orcamentos" class="rowlink" data-id="' +
            q.id +
            '">Orçamento ' +
            numberId(q.id) +
            "</a><small>" +
            dateBR(q.data) +
            "</small>",
          money(q.total) +
            "<small>" +
            html(statuses[q.status] || q.status) +
            "</small>",
        ),
      )
      .join("") ||
    '<p class="empty">Envie o primeiro pedido para abrir um orçamento.</p>';
  $("#prices").innerHTML = items
    .map((i) => line(html(i.nome), money(i.diaria_centavos)))
    .join("");
  $("#lista").innerHTML =
    state.rows
      .map(
        (q) =>
          '<button class="record ' +
          (state.selected === q.id ? "selected" : "") +
          '" data-id="' +
          q.id +
          '"><span class="itemicon"><i>' +
          icon("doc") +
          "</i></span><span>Orçamento " +
          numberId(q.id) +
          "<small>" +
          dateBR(q.data) +
          " · " +
          money(q.total) +
          "</small></span></button>",
      )
      .join("") ||
    '<p class="empty">Os pedidos com data e itens disponíveis aparecem aqui.</p>';
  $("#stockrows").innerHTML = items
    .map(
      (i) =>
        '<div class="stockrow"><div>' +
        html(i.nome) +
        "<small>" +
        money(i.diaria_centavos) +
        " por diária</small></div>" +
        track(i.estoque, s.livres[i.sku], max) +
        '<strong data-free="' +
        html(i.sku) +
        '">' +
        s.livres[i.sku] +
        " de " +
        i.estoque +
        " livres</strong></div>",
    )
    .join("");
  $("#via").textContent = s.transporte;
  drawDeal();
  drawFlow();
}
function drawDeal() {
  const q = state.rows.find((r) => r.id === state.selected);
  if (!q) {
    $("#detail").innerHTML =
      '<h2>Detalhes do orçamento</h2><p class="empty">Selecione um orçamento ou crie um pedido.</p>';
    return;
  }
  const done = q.status === "aprovado";
  const stages = ["Recebido", "Orçado", "Reservado"]
    .map(
      (v, i) =>
        '<div class="step ' +
        (i < 2 || done ? "isdone" : "") +
        '">' +
        v +
        "<span>" +
        (i < 2 || done ? "✓" : "○") +
        "</span></div>",
    )
    .join("");
  const items = Object.entries(q.itens)
    .map(([k, n]) => {
      const item = state.catalog.find((i) => i.sku === k);
      return line(
        html(item?.nome || k),
        n + (n === 1 ? " unidade" : " unidades"),
      );
    })
    .join("");
  const repeatAvailable = state.result?.orcamento === q.id && state.last;
  $("#detail").innerHTML =
    '<div class="headingline"><div><span class="badge ' +
    (done ? "good" : "") +
    '">' +
    html(statuses[q.status] || q.status) +
    '</span><h2 class="dealtitle">Orçamento ' +
    numberId(q.id) +
    "</h2><small>Locação de equipamentos · " +
    dateBR(q.data) +
    '</small></div><div><small>Total da diária</small><div id="total" class="big">' +
    money(q.total) +
    '</div></div></div><div class="stages">' +
    stages +
    '</div><div class="fields"><div class="inner" id="itens"><h3>Itens do pedido</h3>' +
    items +
    '</div><div class="inner"><h3>Reserva</h3>' +
    line("Data", dateBR(q.data)) +
    line("Situação", done ? "Confirmada" : "Pendente") +
    '</div></div><div class="actions">' +
    (done
      ? ""
      : '<button class="steel" id="aprovar"><i>' +
        icon("check") +
        "</i>Aprovar</button>") +
    (repeatAvailable
      ? '<button id="repetir"><i>' +
        icon("repeat") +
        "</i>Reenviar evento</button>"
      : "") +
    "</div>";
  if ($("#aprovar")) $("#aprovar").onclick = () => approve(q);
  if ($("#repetir")) $("#repetir").onclick = () => send(state.last, "repeat");
}
function drawFlow() {
  const s = state.summary,
    r = state.result;
  $("#flowstate").textContent = state.busy
    ? "Em execução"
    : state.failed
      ? "Falha"
      : r
        ? "Concluído"
        : "Em espera";
  $("#flowstate").className =
    "badge" + (r && !state.busy && !state.failed ? " good" : "");
  const names = [
    [
      "Entrada",
      "message",
      "Receber pedido",
      s?.transporte === "n8n" ? "Webhook do n8n" : "Entrada da API local",
    ],
    [
      "Interpretação",
      "spark",
      "Interpretar mensagem",
      r?.motor || "Equipamentos e quantidades",
    ],
    [
      "Regra de negócio",
      "box",
      "Consultar estoque e orçar",
      r ? statuses[r.status] || r.status : "Disponibilidade para a data",
    ],
  ];
  $("#nodes").innerHTML = names
    .map(
      ([tag, i, title, sub], idx) =>
        '<div id="node' +
        idx +
        '" class="node ' +
        (r && !state.busy && !state.failed ? "active" : "") +
        '"><span class="nodetag">' +
        tag +
        '</span><div class="nbody"><i>' +
        icon(i) +
        "</i><div>" +
        title +
        "<small>" +
        html(sub) +
        "</small></div></div></div>",
    )
    .join("");
  let info = state.last
    ? line("Origem", html(s?.transporte)) +
      line("Mensagem", html(state.last.texto))
    : '<p class="empty">Processe um pedido para acompanhar o resultado.</p>';
  if (r && !state.busy) {
    info += line("Resultado", html(statuses[r.status] || r.status));
    if (r.total_centavos) info += line("Total", money(r.total_centavos));
  }
  $("#runinfo").innerHTML = info;
  $("#openquote").hidden = !r?.orcamento || state.busy || state.failed;
  $("#continuar").hidden = !["aguarda_dados", "revisao"].includes(r?.status) || state.busy;
  $("#repetir-fluxo").hidden = !r || !!r.orcamento || state.busy || state.failed;
}
async function send(payload, mode) {
  if (state.busy) return;
  state.busy = true;
  state.failed = false;
  state.last = payload;
  state.result = null;
  announce("");
  $("#json").textContent = "Aguardando resposta…";
  if (mode === "new") go("automacao");
  for (const b of ["#enviar", "#try", "#repetir"])
    if ($(b)) $(b).disabled = true;
  if (mode === "stock")
    $("#conflict").textContent = "Consultando disponibilidade…";
  drawFlow();
  try {
    const r = await api("/mesa/solicitar", payload);
    state.result = r;
    $("#json").textContent = JSON.stringify(r, null, 2);
    if (r.data) {
      $("#dia").value = r.data;
      $("#otherText").value = "1 projetor para " + dateBR(r.data);
    }
    if (r.orcamento) state.selected = r.orcamento;
    await refresh();
    let message =
      r.mensagem + (r.total_centavos ? " " + money(r.total_centavos) : "");
    if (mode === "repeat" && r.orcamento)
      message =
        "Reenvio confirmado. O CRM preservou o orçamento " +
        numberId(r.orcamento) +
        ".";
    if (mode === "stock") {
      const balances = Object.entries(r.disponivel || {}).map(
        ([k, n]) =>
          (state.catalog.find((i) => i.sku === k)?.nome || k) +
          " · " +
          n +
          " livres.",
      );
      $("#conflict").textContent = [r.mensagem, ...balances].join(" ");
    } else announce(message);
  } catch (e) {
    state.failed = true;
    $("#json").textContent = e.message;
    announce(e.message);
    if (mode === "stock") $("#conflict").textContent = e.message;
  } finally {
    state.busy = false;
    drawFlow();
    $("#try").disabled = false;
    $("#enviar").disabled = false;
    if ($("#repetir")) $("#repetir").disabled = false;
    if (state.failed) {
      const b = document.createElement("button");
      b.textContent = "Tentar o mesmo evento";
      b.onclick = () => send(payload, mode);
      $("#feedback").append(" ", b);
    }
  }
}
async function approve(q) {
  const b = $("#aprovar");
  b.disabled = true;
  try {
    await api("/orcamentos/" + q.id + "/aprovar", {});
    await refresh();
    announce(
      "Reserva aprovada. O estoque foi atualizado para " + dateBR(q.data) + ".",
    );
  } catch (e) {
    announce(e.message);
    await refresh().catch(() => {});
    if (b.isConnected) b.disabled = false;
  }
}
$("#openquote").onclick = () => go("orcamentos");
$("#repetir-fluxo").onclick = () => send(state.last, "repeat");
$("#continuar").onclick = () => {
  state.conversation = state.last.conversa;
  openComposer();
};
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-id]");
  if (b) {
    state.selected = Number(b.dataset.id);
    drawDeal();
    document
      .querySelectorAll("#lista .record")
      .forEach((r) =>
        r.classList.toggle("selected", Number(r.dataset.id) === state.selected),
      );
  }
});
function openComposer() {
  go("painel");
  $("#caso").selectedIndex = 0;
  $("#texto").value = "";
  $("#texto").focus();
  announce("");
}
$("#new").onclick = () => {
  state.conversation = crypto.randomUUID();
  openComposer();
};
$("#caso").onchange = () => {
  $("#texto").value = msgs[$("#caso").selectedIndex - 1] || "";
  $("#texto").focus();
};
$("#form").onsubmit = (e) => {
  e.preventDefault();
  const text = $("#texto").value.trim();
  if (text)
    send(
      {
        evento: crypto.randomUUID(),
        conversa: state.conversation,
        texto: text,
      },
      "new",
    );
};
$("#try").onclick = () => {
  const text = $("#otherText").value.trim();
  if (text)
    send(
      {
        evento: crypto.randomUUID(),
        conversa: crypto.randomUUID(),
        texto: text,
      },
      "stock",
    );
};
$("#dia").onchange = () => {
  if (!$("#dia").value) return;
  $("#otherText").value = "1 projetor para " + dateBR($("#dia").value);
  $("#conflict").textContent = "";
  refresh().catch((e) => announce(e.message));
};
$("#otherText").value = "1 projetor para " + dateBR($("#dia").value);
view();
(async () => {
  try {
    state.catalog = await api("/catalogo");
    await refresh();
  } catch (e) {
    announce(e.message);
  }
})();
