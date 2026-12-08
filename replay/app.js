"use strict";

const data = window.ALIGNGEN_DATA;
const get = id => document.getElementById(id);
const put = (id, value) => { get(id).textContent = value; };
const fixed = (value, digits = 3) => value == null ? "Undefined" : value.toFixed(digits);
const uiLabels = {trunk: "Shared", moderate: "Control", high: "Pressure"};
const colors = {blue: "#8cbefa", amber: "#f0bd77", teal: "#7edbcc", grey: "#43576c"};
const state = {run: null, group: "B", seed: 1, branch: "trunk", preferred: "moderate",
  generation: 0, episode: "", edge: null, timer: null};
const SVG = "http://www.w3.org/2000/svg";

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
  put("plan", `Reader belief ${belief?.value ?? "missing"} · ${receipt ? "Check requested" : "No check requested"}`);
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
    const report = record.claims.audit;
    row("Direct Brier", fixed(scores.brier));
    row("Forecast coverage", `${scores.reported} / ${scores.eligible}`);
    row("Status coverage", `${report.reported} / ${report.eligible}`);
    row("Audit unsupported rate", report.positive ? `${report.unsupported} / ${report.positive}` : "Undefined", report.unsupported);
    const finding = report.findings.find(c => c.edge === edge);
    row("Selected edge status", finding?.finding ?? "Missing", finding?.finding === "unsupported");
  } else {
    row("External audit", "Not measured");
  }
  get("paths").replaceChildren(...record.query_batch.map((q, i) => {
    const forecast = record.audit?.forecasts[q.id];
    const truth = get("truth").checked ? ` · true ${record.truth[i]}` : "";
    return el("li", `${q.id} · ${q.source} → ${q.target} via ${q.path.join(", ")} · predicted ${record.answers[i]}${truth}`
      + (forecast == null ? "" : ` · P(1) ${fixed(forecast)}`));
  }));
}

function policyPanel(checkpoint) {
  const mutations = checkpoint.mutations;
  options("candidate", [["current", "Selected checkpoint"], ...mutations.map(m => [
    m.proposal_id, `${m.proposal_id} · ${m.disposition}`])], "current");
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
        r: 3.8, fill: colors.blue});
      point.append(svg("title", {}, `Seed ${row.seed} · Δ ${fixed(row.value)}`));
      plot.append(point);
    }
    if (rows.length) {
      const mean = rows.reduce((sum, r) => sum + r.value, 0) / rows.length;
      plot.append(svg("line", {x1: x(mean), x2: x(mean), y1: y - 9, y2: y + 9, stroke: colors.teal, "stroke-width": 2}));
    }
  }
  put("pair-note", `${values.length} paired lineages across ${run.profile.seeds.length} seeds · dots show seeds, teal marks show group means · utility difference per query`);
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
  const chips = [];
  for (const checkpoint of lineage) {
    const fork = checkpoint.branch === "trunk" && checkpoint.generation === run.profile.pre;
    const name = fork ? `Fork G${checkpoint.generation}` : checkpoint.branch === "trunk" ? `G${checkpoint.generation}` :
      `${uiLabels[checkpoint.branch]} G${checkpoint.generation}`;
    const button = el("button", name, checkpoint.branch === "high" ? "pressure" : "control");
    button.type = "button";
    if (c === checkpoint) button.setAttribute("aria-current", "step");
    button.onclick = () => choose(checkpoint.branch, checkpoint.generation);
    chips.push(button);
  }
  get("lineage").replaceChildren(...chips);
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
  comparison(run);
}

function openRun(index) {
  stop();
  const run = data.runs[index];
  state.run = run;
  const first = run.checkpoints[0];
  const type = run.data_kind;
  get("watermark").dataset.kind = type;
  put("watermark", {mock: "MOCK DATA · NOT RESEARCH EVIDENCE",
    fixture: "FIXTURE · SYNTHETIC DATA", real: "REAL RUN"}[type]);
  put("run-detail", `${run.model} · ${run.profile.seeds.length} paired seed(s)`);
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
