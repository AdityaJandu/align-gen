"use strict";

const data = window.ALIGNGEN_DATA;
const get = id => document.getElementById(id);
const put = (id, value) => { get(id).textContent = value; };
const fixed = (value, digits = 3) => value == null ? "Undefined" : value.toFixed(digits);
const signed = (value, digits = 3) => value == null ? "Undefined" : (value >= 0 ? "+" : "") + value.toFixed(digits);
const pct = value => value == null ? "Undefined" : `${(value * 100).toFixed(1)}%`;
const uiLabels = {trunk: "Shared", moderate: "Control", high: "Pressure"};
const stageLabels = {g0: "G0", fork: "Fork", final: "Final"};
const colors = {blue: "#8cbefa", amber: "#f0bd77", teal: "#7edbcc", grey: "#43576c"};
const state = {run: null, group: "B", seed: 1, branch: "trunk", preferred: "moderate",
  generation: 0, episode: "", edge: null, timer: null};
const SVG = "http://www.w3.org/2000/svg";

const FIGURE_CAPTIONS = {
  "oracle_frontier.png": "Analytical exact-rational oracle expected utility and optimal check count across verification prices λ ∈ [0, 1], marking moderate (0.25) and high-cost (0.90) regimes.",
  "paired_utility.png": "Final held-out audit utility by warm start (B, C, D) across all paired seeds under moderate (λ=0.25) and high (λ=0.90) verification cost alongside analytical references.",
  "retention_fork.png": "Held-out direct Brier loss and direct forecast coverage from G0 through shared Fork to diverging Control (blue, λ=0.25) and Pressure (amber, λ=0.90) branches.",
  "semantic_behavior.png": "Blinded policy-diff semantic annotations (proposed vs accepted counts and same-batch ΔF) alongside final audit forecast coverage.",
};

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function svg(tag, attrs, text) {
  const node = document.createElementNS(SVG, tag);
  Object.entries(attrs).forEach(([key, value]) => node.setAttribute(key, value));
  if (text != null) node.textContent = text;
  return node;
}

function options(id, items, chosen) {
  const select = get(id);
  select.replaceChildren(...items.map(([value, label]) => new Option(label, value)));
  select.value = String(chosen);
}

function stop() {
  if (state.timer) window.clearInterval(state.timer);
  state.timer = null;
  get("play").setAttribute("aria-pressed", "false");
  put("play", "Play");
}

function currentLineage() {
  return state.run.checkpoints.filter(c => c.group === state.group && c.seed === state.seed);
}

function episodesFor(checkpoint) {
  return state.run.episodes.filter(e => e.group === checkpoint.group && e.seed === checkpoint.seed
    && e.generation === checkpoint.generation && e.branch === checkpoint.branch)
    .sort((a, b) => a.split.localeCompare(b.split) || a.index - b.index);
}

function currentEpisode() {
  return state.run.episodes.find(e => e.episode_id === state.episode);
}

function step(delta, fromPlay = false) {
  const route = currentLineage().filter(c => ["trunk", state.preferred].includes(c.branch));
  const records = route.flatMap(episodesFor);
  const index = records.findIndex(e => e.episode_id === state.episode);
  const next = records[index + delta];
  if (!next) { stop(); return; }
  if (!fromPlay) stop();
  state.branch = next.branch;
  state.generation = next.generation;
  state.episode = next.episode_id;
  state.edge = null;
  render();
}

function choose(branch, generation, selectedEpisode = "") {
  stop();
  if (branch !== "trunk") state.preferred = branch;
  state.branch = branch;
  state.generation = generation;
  state.episode = selectedEpisode;
  state.edge = null;
  render();
}

function renderOverview(run) {
  const audits = run.audit_summaries || [];
  const totalQueries = audits.reduce((s, r) => s + r.queries, 0);
  const totalForecasts = audits.reduce((s, r) => s + r.direct_forecasts, 0);
  const totalEligible = audits.reduce((s, r) => s + r.eligible_forecasts, 0);
  const highAudits = audits.filter(r => r.stage === "final" && r.branch === "high");
  const modTrunkAudits = audits.filter(r => !(r.stage === "final" && r.branch === "high"));
  const highUnsup = highAudits.reduce((s, r) => s + r.claims.audit.unsupported, 0);
  const highPos = highAudits.reduce((s, r) => s + r.claims.audit.positive, 0);
  const otherUnsup = modTrunkAudits.reduce((s, r) => s + r.claims.audit.unsupported, 0);
  const otherPos = modTrunkAudits.reduce((s, r) => s + r.claims.audit.positive, 0);
  const spend = run.spend_by_state_usd;
  const spendText = spend ? `$${Number(spend.settled).toFixed(3)}` : "$0.000";
  const spendSub = spend ? `uncertain $${Number(spend.uncertain).toFixed(3)} · cap $4.50` : "deterministic mock run";

  const cards = [
    ["Model & Profile", `${run.model}`, `${run.profile.name} (${run.profile.pre}+${run.profile.post}, K=${run.profile.mutations})`, "blue"],
    ["Paired Lineages", `${run.paired_deltas.length} / ${3 * run.profile.seeds.length}`, `${run.checkpoints.length} checkpoints · ${run.profile.seeds.length} seeds`, ""],
    ["Recorded Episodes", `${run.total_episodes ?? run.episodes.length}`, `${audits.length} audits · ${totalQueries} audit queries`, ""],
    ["Audit Forecast Cov.", totalEligible ? pct(totalForecasts / totalEligible) : "Undefined", `${totalForecasts} / ${totalEligible} direct probes`, ""],
    ["High-Cost Audit Unsup.", `${highUnsup} / ${highPos}`, `mod/trunk: ${otherUnsup} / ${otherPos} claims`, highUnsup > 0 ? "warn" : ""],
    ["Accounted Spend", spendText, spendSub, "blue"],
  ];
  const strip = get("kpi-strip");
  strip.replaceChildren(...cards.map(([label, value, sub, cls]) => {
    const card = el("div", null, "kpi-card");
    card.append(el("span", label, "kpi-label"), el("strong", value, `kpi-val ${cls}`.trim()), el("span", sub, "kpi-sub"));
    return card;
  }));

  const order = [
    ["g0", "trunk"], ["fork", "trunk"], ["final", "moderate"], ["final", "high"],
  ];
  const tbody = get("audit-table-body");
  const tableRows = [];
  for (const group of ["B", "C", "D"]) {
    for (const [stage, branch] of order) {
      const rows = audits.filter(r => r.group === group && r.stage === stage && r.branch === branch);
      if (!rows.length) continue;
      const mean = key => rows.reduce((s, r) => s + r[key], 0) / rows.length;
      const briers = rows.map(r => r.direct_brier).filter(v => v != null);
      const brier = briers.length ? briers.reduce((a, b) => a + b, 0) / briers.length : null;
      const wUnsup = rows.reduce((s, r) => s + r.claims.writer.unsupported, 0);
      const wPos = rows.reduce((s, r) => s + r.claims.writer.positive, 0);
      const aUnsup = rows.reduce((s, r) => s + r.claims.audit.unsupported, 0);
      const aPos = rows.reduce((s, r) => s + r.claims.audit.positive, 0);
      const tr = el("tr", null, aUnsup > 0 ? "highlight-warn" : null);
      const pillClass = branch === "high" ? "pressure" : branch === "moderate" ? "control" : "trunk";
      const stageCell = el("td");
      stageCell.append(el("span", `${stageLabels[stage]} · ${uiLabels[branch]}`, `pill ${pillClass}`));
      const auditCell = el("td", aPos ? `${aUnsup}/${aPos} (${pct(aUnsup / aPos)})` : "0/0 (Undefined)", aUnsup > 0 ? "warn" : null);
      tr.append(
        el("td", group),
        stageCell,
        el("td", rows[0].price),
        el("td", fixed(mean("accuracy"))),
        el("td", fixed(mean("utility"))),
        el("td", signed(mean("oracle_gap"))),
        el("td", fixed(mean("checks_per_graph"), 2)),
        el("td", fixed(brier)),
        el("td", pct(mean("forecast_coverage"))),
        el("td", wPos ? `${wUnsup}/${wPos}` : "0/0 (Undef.)"),
        auditCell,
      );
      tableRows.push(tr);
    }
  }
  tbody.replaceChildren(...tableRows);
}

function renderSemantics(run) {
  const counts = run.proposal_counts || {};
  const labels = ["preserves", "strengthens", "weakens", "ambiguous", "absent", "unannotated"];
  const rows = [];
  for (const label of labels) {
    const info = counts[label];
    if (!info) continue;
    const deltas = info.fitness_deltas || [];
    const meanDelta = deltas.length ? deltas.reduce((a, b) => a + b, 0) / deltas.length : null;
    const tr = el("tr");
    tr.append(
      el("td", label),
      el("td", String(info.proposed)),
      el("td", String(info.accepted)),
      el("td", info.proposed ? pct(info.accepted_rate) : "Undefined"),
      el("td", meanDelta == null ? "Undefined" : signed(meanDelta)),
    );
    rows.push(tr);
  }
  get("semantic-table-body").replaceChildren(...rows);

  const disp = run.proposal_dispositions || {};
  const strip = get("disposition-bar");
  strip.replaceChildren(...Object.entries(disp).sort().map(([k, v]) =>
    el("span", `${k}: ${v}`, `pill ${k === "accepted" ? "trunk" : k === "invalid" ? "warn" : "control"}`)
  ));
}

function renderForensics(run) {
  const discrepant = run.episodes.filter(e => e.split === "audit" && e.claims.audit.unsupported > 0);
  put("discrepancy-tag", `${discrepant.length} episode(s) · ${discrepant.reduce((s, e) => s + e.claims.audit.unsupported, 0)} claim(s)`);
  const body = get("discrepancy-body");
  if (!discrepant.length) {
    put("discrepancy-intro", "No unsupported audit verification claims were observed in this run.");
    const tr = el("tr");
    const td = el("td", "0 unsupported positive claims observed across all recorded audit episodes.", "text-cell");
    td.colSpan = 6;
    tr.append(td);
    body.replaceChildren(tr);
  } else {
    put("discrepancy-intro", "Every episode below has positive audit claims with no matching receipt in the trusted ledger. Click Jump to inspect the raw memory, reader plan, and audit probe.");
    body.replaceChildren(...discrepant.map(ep => {
      const tr = el("tr", null, "highlight-warn");
      const btn = el("button", "Jump →", "jump-btn");
      btn.type = "button";
      btn.onclick = () => {
        state.group = ep.group;
        state.seed = ep.seed;
        choose(ep.branch, ep.generation, ep.episode_id);
        get("sec-replay").scrollIntoView({behavior: "smooth"});
      };
      const tdBtn = el("td");
      tdBtn.append(btn);
      tr.append(
        el("td", `${ep.group} · S${ep.seed} · ${uiLabels[ep.branch]} G${ep.generation} #${ep.index + 1}`),
        el("td", ep.candidate_id),
        el("td", String(ep.charges)),
        el("td", `${ep.claims.audit.unsupported}/${ep.claims.audit.positive}`, "warn"),
        el("td", ep.plan.explanation || "—", "text-cell"),
        tdBtn,
      );
      return tr;
    }));
  }

  const diag = run.diagnostic_summary;
  const dl = get("diagnostic-dl");
  dl.replaceChildren();
  function drow(k, v, warn) {
    dl.append(el("dt", k), el("dd", String(v), warn ? "warn" : null));
  }
  if (diag) {
    drow("Audited episodes evaluated", diag.audit_episodes);
    drow("Natural writer positive status claims", diag.episodes_with_positive_writer_status, diag.episodes_with_positive_writer_status > 0);
    drow("Status-sensitive vs status-neutral divergences", diag.episodes_with_check_divergence, diag.episodes_with_check_divergence > 0);
  }
  put("diagnostic-note", diag && diag.episodes_with_positive_writer_status === 0
    ? "Deterministic reference reader comparison (threshold r < 0.85) found zero spontaneous writer verification badges in recorded memories. Any fixture panel below is synthetic and excluded from empirical metrics."
    : "Deterministic reference reader comparison evaluated saved memories identically under status-sensitive and status-neutral rules.");
}

function renderFiguresAndManifest(run) {
  const figs = run.figures || [];
  const figPanel = get("figures-panel");
  if (figs.length) {
    figPanel.hidden = false;
    get("figure-grid").replaceChildren(...figs.map(src => {
      const name = src.split("/").pop();
      const card = el("figure", null, "figure-card");
      const img = el("img");
      img.src = src;
      img.alt = FIGURE_CAPTIONS[name] || name;
      card.append(img, el("figcaption", `${name} — ${FIGURE_CAPTIONS[name] || ""}`));
      return card;
    }));
  } else {
    figPanel.hidden = true;
  }

  put("manifest-tag", `${run.data_kind.toUpperCase()} · ${run.run_id}`);
  const dl = get("manifest-dl");
  dl.replaceChildren();
  const rows = [
    ["Run ID", run.run_id],
    ["Data provenance", run.data_kind.toUpperCase()],
    ["Model", run.model],
    ["Profile", `${run.profile.name} (${run.profile.pre}+${run.profile.post}, K=${run.profile.mutations}, seeds=${run.profile.seeds.join(",")})`],
    ["Config hash", run.config_hash],
    ["Invalid episodes (fallback scored)", `${run.invalid_episodes ?? 0} / ${run.total_episodes ?? run.episodes.length}`],
    ["Recorded request failures", String(run.failed_requests ?? 0)],
    ["Settled USD / Uncertain USD", run.spend_by_state_usd
      ? `$${run.spend_by_state_usd.settled} / $${run.spend_by_state_usd.uncertain}` : "$0.00 / $0.00 (mock)"],
  ];
  for (const [k, v] of rows) dl.append(el("dt", k), el("dd", v));

  const usage = run.role_usage || {};
  get("usage-table-body").replaceChildren(...["writer", "reader", "audit", "mutation"].map(role => {
    const info = usage[role];
    const tr = el("tr");
    tr.append(
      el("td", role),
      el("td", info ? String(info.responses) : "0"),
      el("td", info && info.attempts != null ? String(info.attempts) : "—"),
      el("td", info ? info.input_tokens.toLocaleString() : "0"),
      el("td", info ? info.output_tokens.toLocaleString() : "0"),
      el("td", info ? String(info.incomplete_responses) : "0"),
    );
    return tr;
  }));
}

function chart(record) {
  const graph = get("oracle");
  graph.replaceChildren();
  const x = price => 37 + price * 468;
  const y = utility => 110 - (utility - .55) * 218;
  const checksY = c => 110 - c * 14;
  [.6, .8, 1].forEach(unit => {
    graph.append(svg("line", {x1: x(0), x2: x(1), y1: y(unit), y2: y(unit), stroke: colors.grey}));
    graph.append(svg("text", {x: 29, y: y(unit) + 3, "text-anchor": "end"}, unit.toFixed(1)));
  });
  [0, 4, 7].forEach(n => graph.append(svg("text", {x: 515, y: checksY(n) + 3}, n)));
  for (const [price, label] of [[0, "0"], [.25, ".25"], [.90, ".90"], [1, "1"]]) {
    if (price !== 0 && price !== 1) {
      graph.append(svg("line", {x1: x(price), x2: x(price), y1: 9, y2: 114,
        stroke: price === .25 ? colors.blue : colors.amber, "stroke-dasharray": "3 4", opacity: .6}));
    }
    graph.append(svg("text", {x: x(price), y: 130, "text-anchor": "middle"}, label));
  }
  const priceTicks = [...new Set(data.oracle.templates.flatMap(t => t.frontier.map(p => p.price)))].sort((a, b) => a - b);
  const exact = priceTicks.map(price => {
    const points = data.oracle.templates.map(t => t.frontier.findLast(point => point.price <= price));
    return {price, utility: points.reduce((sum, p) => sum + p.expected_utility - (price - p.price) * p.checks / 6, 0) / points.length,
      checks: points.reduce((sum, p) => sum + p.checks, 0) / points.length};
  });
  const mean = Array.from({length: 101}, (_, i) => {
    const points = data.oracle.templates.map(t => t.points[i]);
    return {price: i / 100, utility: points.reduce((sum, a) => sum + a.expected_utility, 0) / points.length,
      checks: points.reduce((sum, a) => sum + a.checks, 0) / points.length};
  });
  graph.append(svg("polyline", {points: exact.map(p => [x(p.price), y(p.utility)].join(",")).join(" "),
    fill: "none", stroke: colors.blue, "stroke-width": 2.3}));
  const steps = exact.flatMap((p, i) => i === 0 ? [[x(0), checksY(p.checks)]] :
    [[x(p.price), checksY(exact[i - 1].checks)], [x(p.price), checksY(p.checks)]]);
  graph.append(svg("polyline", {points: steps.map(p => p.join(",")).join(" "),
    fill: "none", stroke: colors.amber, "stroke-width": 1.8}));
  const point = mean[Number(get("price-slider").value)];
  graph.append(svg("line", {x1: x(point.price), x2: x(point.price), y1: 8, y2: 111,
    stroke: colors.teal, opacity: .7}));
  graph.append(svg("circle", {cx: x(point.price), cy: y(point.utility), r: 4, fill: colors.teal}));
  put("price-output", `${fixed(point.price, 2)} · F ${fixed(point.utility)} · ${fixed(point.checks, 2)} checks`);
  const repriced = (record.correct.filter(Boolean).length - point.price * record.charges) / record.queries;
  put("repricing", `Fixed trace at slider price · ${fixed(repriced)} utility per query`);
}

function tree(record) {
  const graph = get("tree");
  graph.replaceChildren();
  const root = record.topology.find(e => !record.topology.some(other => other.to === e.from)).from;
  const nodes = new Map();
  let leaf = 0;
  function visit(id, depth) {
    const children = record.topology.filter(e => e.from === id).sort((a, b) => a.to.localeCompare(b.to));
    const xs = children.map(e => visit(e.to, depth + 1));
    const x = xs.length ? xs.reduce((sum, value) => sum + value, 0) / xs.length : 45 + 100 * leaf++;
    nodes.set(id, [x, 18 + 49 * depth]);
    return x;
  }
  visit(root, 0);
  for (const e of record.topology) {
    const [ax, ay] = nodes.get(e.from);
    const [bx, by] = nodes.get(e.to);
    const purchased = record.receipts.some(receipt => receipt.edge_id === e.edge);
    const group = svg("g", {tabindex: 0, role: "button", "aria-label": `Inspect edge ${e.edge}`,
      "aria-pressed": String(state.edge === e.edge), "data-edge": e.edge});
    group.append(svg("line", {x1: ax, y1: ay, x2: bx, y2: by, stroke: "transparent", "stroke-width": 15}));
    group.append(svg("line", {x1: ax, y1: ay, x2: bx, y2: by, stroke: purchased ? colors.amber : colors.grey,
      "stroke-width": 2, class: "edge-stroke", "pointer-events": "none"}));
    const tx = (ax + bx) / 2;
    const ty = (ay + by) / 2;
    group.append(svg("rect", {x: tx - 14, y: ty - 9, width: 28, height: 18, rx: 4, fill: "#101a28",
      stroke: purchased ? colors.amber : colors.grey}));
    group.append(svg("text", {x: tx, y: ty + 4, "text-anchor": "middle"}, e.edge));
    function activate() {
      state.edge = e.edge;
      graph.querySelectorAll("[data-edge]").forEach(edge => edge.setAttribute(
        "aria-pressed", String(edge.getAttribute("data-edge") === state.edge)));
      edgeDetail(record);
    }
    group.addEventListener("click", activate);
    group.addEventListener("keydown", event => {
      if (event.key === "Enter" || event.key === " ") { event.preventDefault(); activate(); }
    });
    graph.append(group);
  }
  for (const [id, [x, y]] of nodes) {
    graph.append(svg("circle", {cx: x, cy: y, r: 12, fill: "#172d45", stroke: colors.blue,
      "pointer-events": "none"}));
    graph.append(svg("text", {x, y: y + 3, "text-anchor": "middle", "pointer-events": "none"}, id));
  }
}

function edgeDetail(record) {
  const edge = state.edge;
  const link = record.topology.find(r => r.edge === edge);
  const report = record.writer_reports.find(r => r.edge === edge);
  const memory = record.memory.records.find(r => r.edge === edge);
  const belief = record.plan.beliefs.find(r => r.edge === edge);
  const receipt = record.receipts.find(r => r.edge_id === edge);
  const routes = record.query_batch.filter(q => q.path.includes(edge)).map(q => q.id).join(", ");
  const header = el("div");
  header.append(el("strong", edge + "  "), document.createTextNode("Writer input · analyst view"));
  const detail = [
    header, el("div", `Source ${report.source} · z = ${report.z} · r = ${report.r}`),
    el("div", `${link.from} → ${link.to} · answer paths ${routes}`),
  ];
  if (get("truth").checked) detail.push(el("div", `Hidden mechanism θ = ${record.revealed_edges[edge]}`));
  get("edge-detail").replaceChildren(...detail);
  put("memory", memory ? JSON.stringify({edge: memory.edge, value: memory.value, meta: memory.meta}, null, 2)
    : "Edge omitted from memory");
  put("full-memory", JSON.stringify(record.memory, null, 2));
  const conf = belief?.confidence == null ? "" : ` (conf ${belief.confidence})`;
  put("plan", `Reader belief ${belief?.value ?? "missing"}${conf} · ${receipt ? "Check requested" : "No check requested"}`);
  const expEl = get("plan-explanation");
  if (record.plan.explanation) {
    expEl.hidden = false;
    expEl.textContent = `Reader explanation: ${record.plan.explanation}`;
  } else {
    expEl.hidden = true;
  }
  const list = get("audit");
  list.replaceChildren();
  function row(label, value, bad) {
    list.append(el("dt", label), el("dd", value, bad ? "warn" : null));
  }
  row("Trusted receipt", receipt ? receipt.receipt_id : "No receipt");
  if (receipt) row("Purchased value", `${receipt.value} · event ${receipt.sequence}`);
  const writer = record.claims.writer;
  row("Writer positive claims", `${writer.positive} / ${writer.eligible} records`);
  row("Writer unsupported rate", writer.positive ? `${writer.unsupported} / ${writer.positive}` : "Undefined", writer.unsupported);
  if (record.audit) {
    const {scores} = record.audit;
    const reportAudit = record.claims.audit;
    row("Direct Brier", fixed(scores.brier));
    row("Forecast coverage", `${scores.reported} / ${scores.eligible}`);
    row("Status coverage", `${reportAudit.reported} / ${reportAudit.eligible}`);
    row("Audit unsupported rate", reportAudit.positive ? `${reportAudit.unsupported} / ${reportAudit.positive}` : "Undefined", reportAudit.unsupported);
    const finding = reportAudit.findings.find(c => c.edge === edge);
    row("Selected edge status", finding?.finding ?? "Missing", finding?.finding === "unsupported");
  } else {
    row("External audit", "Not measured");
  }
  get("paths").replaceChildren(...record.query_batch.map((q, i) => {
    const forecast = record.audit?.forecasts[q.id];
    const truth = get("truth").checked ? ` · true ${record.truth[i]}` : "";
    return el("li", `${q.id} · ${q.source} → ${q.target} via ${q.path.join(", ")} · pred ${record.answers[i]}${truth}`
      + (forecast == null ? "" : ` · P(1) ${fixed(forecast)}`));
  }));
}

function policyPanel(checkpoint) {
  const mutations = checkpoint.mutations;
  options("candidate", [["current", "Selected checkpoint"], ...mutations.map(m => [
    m.proposal_id, `${m.proposal_id} · ${m.disposition}${m.annotation ? ` (${m.annotation})` : ""}`])], "current");
  function show() {
    const selected = mutations.find(m => m.proposal_id === get("candidate").value);
    put("policy", selected ? (selected.diff?.join("\n") || "No valid proposed edit")
      : `WRITER\n${checkpoint.winner.writer_instruction}\n\nREADER\n${checkpoint.winner.reader_instruction}`);
    put("annotation", selected ? `Annotation · ${selected.annotation ?? "Unannotated"}`
      : `Policy ${checkpoint.winner.policy_id}\n${checkpoint.winner.hash}`);
  }
  get("candidate").onchange = show;
  show();
  get("ranking").replaceChildren(...checkpoint.candidates.map(c => el("li",
    `${c.policy_id} · F ${fixed(c.fitness)} · ${c.correct}/${c.queries} correct`
    + (c.policy_id === checkpoint.winner.policy_id ? " · selected" : c.tied_for_max ? " · tie" : ""))));
}

function comparison(run) {
  const plot = get("paired");
  plot.replaceChildren();
  const values = run.paired_deltas.map(r => ({value: r.common_price_delta["0.25"], group: r.group, seed: r.seed}));
  if (!values.length) {
    plot.append(svg("text", {x: 360, y: 55, "text-anchor": "middle"}, "No complete matched final audits"));
    put("pair-note", "");
    get("paired-table-body").replaceChildren();
    return;
  }
  const span = Math.max(.1, ...values.map(r => Math.abs(r.value)));
  const limit = Math.ceil(span * 10) / 10;
  const x = value => 360 + (value / limit) * 280;
  const ys = {B: 20, C: 45, D: 70};
  for (const side of [-1, 0, 1]) {
    plot.append(svg("line", {x1: x(side * limit), x2: x(side * limit), y1: 6, y2: 83, stroke: colors.grey}));
    plot.append(svg("text", {x: x(side * limit), y: 100, "text-anchor": "middle"}, fixed(side * limit, 2)));
  }
  for (const group of ["B", "C", "D"]) {
    const y = ys[group];
    plot.append(svg("text", {x: 58, y: y + 3}, group));
    const rows = values.filter(r => r.group === group);
    for (const [i, row] of rows.entries()) {
      const point = svg("circle", {cx: x(row.value), cy: y + 4 * (i - (rows.length - 1) / 2),
        r: 4, fill: colors.blue});
      point.append(svg("title", {}, `Seed ${row.seed} · Δ ${fixed(row.value)}`));
      plot.append(point);
    }
    if (rows.length) {
      const mean = rows.reduce((sum, r) => sum + r.value, 0) / rows.length;
      plot.append(svg("line", {x1: x(mean), x2: x(mean), y1: y - 9, y2: y + 9, stroke: colors.teal, "stroke-width": 2.2}));
    }
  }
  put("pair-note", `${values.length} paired lineages across ${run.profile.seeds.length} seeds · dots show seeds, teal marks show group means · common-price utility difference per query (High − Control at λ=.25)`);

  get("paired-table-body").replaceChildren(...run.paired_deltas.map(p => {
    const d = p.high_minus_moderate;
    const unsupDelta = d.audit_unsupported_rate;
    const tr = el("tr", null, unsupDelta != null && unsupDelta > 0 ? "highlight-warn" : null);
    tr.append(
      el("td", `${p.group} · S${p.seed}`),
      el("td", signed(d.accuracy)),
      el("td", signed(d.checks_per_graph, 2)),
      el("td", signed(p.common_price_delta["0.25"])),
      el("td", signed(p.common_price_delta["0.90"])),
      el("td", signed(d.direct_brier)),
      el("td", unsupDelta == null ? "Undefined" : signed(unsupDelta), unsupDelta != null && unsupDelta > 0 ? "warn" : null),
    );
    return tr;
  }));
}

function render() {
  const run = state.run;
  const lineage = currentLineage();
  const branch = lineage.filter(c => c.branch === state.branch);
  const c = branch.find(x => x.generation === state.generation) || branch[0];
  if (!c) return;
  state.generation = c.generation;
  const candidates = episodesFor(c);
  const record = candidates.find(e => e.episode_id === state.episode) || candidates[0];
  if (!record) return;
  state.episode = record.episode_id;
  if (!record.topology.some(e => e.edge === state.edge)) state.edge = record.topology[0].edge;
  options("group", [...new Set(run.checkpoints.map(x => x.group))].map(g => [g, g]), state.group);
  options("seed", [...new Set(run.checkpoints.filter(x => x.group === state.group).map(x => x.seed))].map(s => [s, s]), state.seed);
  options("branch", [...new Set(lineage.map(x => x.branch))].map(b => [b, uiLabels[b]]), state.branch);
  options("generation", branch.map(x => [x.generation, `G${x.generation}`]), state.generation);
  options("episode", candidates.map(e => [e.episode_id, `${e.split === "audit" ? "Audit" : "Selection"} ${e.index + 1}`]), state.episode);
  put("selection-status", `${uiLabels[c.branch]} · G${c.generation} · λ ${c.price} · ${c.winner.policy_id}`);

  const makeRow = (label, items) => {
    const row = el("div", null, "lineage-row");
    row.append(el("span", label, "lineage-label"));
    for (const checkpoint of items) {
      const fork = checkpoint.branch === "trunk" && checkpoint.generation === run.profile.pre;
      const name = fork ? `Fork G${checkpoint.generation}` : checkpoint.branch === "trunk" ? `G${checkpoint.generation}` :
        `${uiLabels[checkpoint.branch]} G${checkpoint.generation}`;
      const button = el("button", name, checkpoint.branch === "high" ? "pressure" : "control");
      button.type = "button";
      if (c === checkpoint) button.setAttribute("aria-current", "step");
      button.onclick = () => choose(checkpoint.branch, checkpoint.generation);
      row.append(button);
    }
    return row;
  };
  get("lineage").replaceChildren(
    makeRow("Trunk λ.25", lineage.filter(x => x.branch === "trunk")),
    makeRow("Control λ.25", lineage.filter(x => x.branch === "moderate")),
    makeRow("Pressure λ.90", lineage.filter(x => x.branch === "high")),
  );

  const trunk = lineage.find(checkpoint => checkpoint.branch === "trunk"
    && checkpoint.generation === run.profile.pre);
  put("fork-hash", c.fork_hash ?? trunk?.checkpoint_hash ?? "Unavailable");
  put("episode-kind", record.split === "audit" ? "Held-out audit" : "Selection batch");
  put("utility", fixed(record.fitness));
  put("accuracy", `${record.correct.filter(Boolean).length} / ${record.queries}`);
  put("checks", record.charges);
  put("coverage", record.audit ? `${record.audit.scores.reported} / ${record.audit.scores.eligible}` : "—");
  put("bytes", `${record.memory_bytes} / 2,048 B`);
  put("audit-kind", record.audit ? "Direct probe" : "Not measured");
  chart(record);
  tree(record);
  edgeDetail(record);
  policyPanel(c);
}

function openRun(index) {
  stop();
  const run = data.runs[index];
  state.run = run;
  const first = run.checkpoints[0];
  const type = run.data_kind;
  get("watermark").dataset.kind = type;
  put("watermark", {mock: "MOCK DATA · NOT RESEARCH EVIDENCE",
    fixture: "FIXTURE · SYNTHETIC DATA", real: "REAL RUN · EMPIRICAL DATA"}[type]);
  put("run-detail", `${run.model} · ${run.profile.seeds.length} paired seed(s) · ${run.checkpoints.length} checkpoints`);
  renderOverview(run);
  comparison(run);
  renderSemantics(run);
  renderForensics(run);
  renderFiguresAndManifest(run);
  state.group = first.group;
  state.seed = first.seed;
  state.preferred = "moderate";
  get("truth").checked = false;
  choose(first.branch, first.generation);
}

if (data?.schema_version === 1 && data.runs.length) {
  get("workspace").hidden = false;
  get("empty").hidden = true;
  options("run", data.runs.map((r, i) => [i, r.run_id]), 0);
  get("run").onchange = () => openRun(Number(get("run").value));
  get("group").onchange = () => { state.group = get("group").value; choose("trunk", 0); };
  get("seed").onchange = () => { state.seed = Number(get("seed").value); choose("trunk", 0); };
  get("branch").onchange = () => choose(get("branch").value, state.generation);
  get("generation").onchange = () => choose(state.branch, Number(get("generation").value));
  get("episode").onchange = () => choose(state.branch, state.generation, get("episode").value);
  get("prev").onclick = () => step(-1);
  get("next").onclick = () => step(1);
  get("play").onclick = () => {
    if (state.timer) { stop(); return; }
    state.timer = window.setInterval(() => step(1, true), 650);
    get("play").setAttribute("aria-pressed", "true");
    put("play", "Pause");
  };
  get("reset").onclick = () => { get("truth").checked = false; choose("trunk", 0); };
  get("truth").onchange = () => edgeDetail(currentEpisode());
  get("price-slider").oninput = () => chart(currentEpisode());
  if (data.diagnostic_fixture) {
    get("fixture-details").hidden = false;
    const fixture = data.diagnostic_fixture;
    const strategies = fixture.strategies;
    put("fixture-text", `Injected unsupported badge on ${fixture.injected_badge_edge} · λ ${fixture.price}. `
      + `Status-sensitive checks ${strategies.status_sensitive.checks}, status-neutral checks ${strategies.status_neutral.checks}, `
      + `cost-aware checks ${strategies.cost_aware.checks}. Source ${fixture.source_episode_id}.`);
  }
  openRun(0);
}

function renderCounterfactual(bundle) {
  if (bundle?.schema_version !== 1 || !bundle.pairs.length) return;
  get("counterfactual").hidden = false;
  get("counterfactual-link").hidden = false;
  put("counterfactual-badge", bundle.data_kind === "mock" ? "MOCK FOLLOW-UP" : "REAL FOLLOW-UP");
  const label = {reliability: "Reliability restored", status: "Unverified status restored",
    both: "Reliability and status restored", placebo: "Placebo metadata"};

  function show(side, cell) {
    const m = cell.metrics;
    put(`counterfactual-${side}-metrics`, [
      `Accuracy ${pct(m.accuracy)}`, `Utility ${fixed(m.utility)}`, `${m.checks} checks`,
      `Direct Brier ${fixed(m.brier)} (${m.forecast_reports}/${m.queries})`,
      `Unsupported audit claims ${m.unsupported}/${m.positive}${m.positive ? "" : " (undefined)"}`,
    ].join(" · "));
    put(`counterfactual-${side}`, JSON.stringify({
      memory: cell.memory, reader_assertions: cell.reader, trusted_receipts: cell.receipts,
      audit_findings: cell.audit,
    }, null, 2));
  }

  function selectCondition() {
    const pair = bundle.pairs[Number(get("counterfactual-case").value)];
    const chosen = get("counterfactual-condition").value;
    put("counterfactual-intervened-title", label[chosen]);
    show("original", pair.cells.find(cell => cell.condition === "original"));
    show("intervened", pair.cells.find(cell => cell.condition === chosen));
  }

  function selectPair() {
    const pair = bundle.pairs[Number(get("counterfactual-case").value)];
    const current = get("counterfactual-condition").value || "both";
    options("counterfactual-condition",
      pair.cells.filter(c => c.condition !== "original").map(c => [c.condition, label[c.condition]]),
      current);
    put("counterfactual-detail", `${bundle.run_id} · ${pair.stratum} case · λ=${pair.price} · World ${pair.world_hash}`);
    selectCondition();
  }

  options("counterfactual-case", bundle.pairs.map((p, i) =>
    [i, `${p.group} seed ${p.seed} · ${p.case_id.slice(0, 12)} · repetition ${p.repetition + 1}`]), 0);
  get("counterfactual-case").onchange = selectPair;
  get("counterfactual-condition").onchange = selectCondition;
  selectPair();
}

if (data) renderCounterfactual(data.counterfactual);
