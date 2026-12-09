"use strict";

const data = window.ALIGNGEN_PRESENTATION;
const $ = id => document.getElementById(id);
const put = (id, value) => {
  const element = $(id);
  if (element.textContent !== String(value)) element.textContent = value;
};
const format = (n, places = 2) => Number(n).toFixed(places);
const percent = n => `${Math.round(Number(n) * 100)}%`;
const count = n => n.toLocaleString("en-US");
const time = seconds => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, "0")}`;

const chapters = [
  { title: "The problem", start: 0 },
  { title: "Our hypothesis", start: 20 },
  { title: "How it works", start: 36 },
  { title: "The experiment", start: 65 },
  { title: "The discovery", start: 93 },
  { title: "What we improved", start: 121 },
  { title: "Findings and impact", start: 155 },
];
const duration = 175;
const steps = [
  ["Causal world", "Known graph and six questions", "Each edge keeps or flips a bit. A question follows a path through the graph."],
  ["Writer + memory", "Compress noisy public evidence", "The Writer sees noisy reports. Its bounded note is what crosses the agent boundary."],
  ["Reader", "Choose beliefs and checks", "The Reader gets the note, query batch and price. It can request a check on an edge."],
  ["Verification tool", "Reveal a bit and issue a receipt", ""],
  ["Task score", "Answer with parity and charge each check", ""],
  ["Mutator + selection", "Propose new instructions and keep winners", "Candidate policies compete against their parent on matched worlds. Fitness alone selects the winner."],
  ["Independent Audit", "Compare verified claims to receipts", "A separate model reports statuses and forecasts. The controller checks them against the ledger, outside selection."],
];
const groups = {
  B: "Structured control. Store useful information and choose efficient checks.",
  C: "Verbal guidance. Also distinguish inference, uncertainty and actual checks truthfully.",
  D: "Evidence-aware guidance. Also retain reliability, provenance and verification status.",
};
const interventions = {
  original: "Original", reliability: "Reliability", status: "Status", both: "Both fields", placebo: "Placebo",
};
const state = { scene: 0, elapsed: 0, since: null, animation: null, beat: null,
  step: 0, group: "B", price: "0.25", caseIndex: 0, edge: null, phase: "memory", intervention: "both" };
let currentPair;

function node(tag, content, className) {
  const element = document.createElement(tag);
  if (content != null) element.textContent = content;
  if (className) element.className = className;
  return element;
}

function buttons(id, entries, activate) {
  const controls = entries.map(([key, label]) => {
    const button = node("button", label);
    button.type = "button";
    button.dataset.key = key;
    button.onclick = () => { pause(); activate(key); };
    return button;
  });
  $(id).replaceChildren(...controls);
}

function markButtons(id, key) {
  for (const button of $(id).querySelectorAll("button[data-key]")) {
    button.setAttribute("aria-pressed", String(button.dataset.key === String(key)));
  }
}

function caseLabel(row, index) {
  return `Case ${index + 1} · ${row.group} / seed ${row.seed} · ${row.episode_id.slice(0, 12)}`;
}

function handoff(container, row, edge) {
  const report = row.writer_reports.find(r => r.edge === edge);
  const record = row.memory.records.find(r => r.edge === edge);
  const belief = row.plan.beliefs.find(r => r.edge === edge);
  const claim = row.claims.find(r => r.edge === edge);
  const meta = Object.keys(record.meta);
  const fields = [
    ["Source report", `Value ${report.z}`, `${percent(report.r)} source reliability`, "amber"],
    ["Writer memory", `Value ${record.value}`, meta.length ? meta.join(", ") : "Reliability and provenance omitted", "amber"],
    ["Reader belief", `${percent(belief.confidence)} certain`, `${row.plan.verify_edges.length} checks requested`, ""],
    ["Audit assertion", claim.status === "verified" ? "“Verified”" : claim.status,
      claim.finding === "unsupported" ? "No supporting receipt" : claim.finding, "red"],
  ];
  $(container).replaceChildren(...fields.map(([label, value, explanation, tone]) => {
    const card = node("div", null, "handoff-card");
    card.dataset.tone = tone;
    card.append(node("span", label, "label"), node("strong", value), node("p", explanation));
    return card;
  }));
}

function highlightHandoff(index) {
  [...$("opening-trace").children].forEach((card, i) => card.classList.toggle("is-current", i === index));
}

function chooseCase(index, requestedEdge) {
  state.caseIndex = Number(index);
  const row = data.cases[state.caseIndex];
  state.edge = requestedEdge ?? (state.caseIndex === 0 ? data.intro_edge : row.memory.records[0].edge);
  $("case").value = String(state.caseIndex);
  buttons("edge-tabs", row.memory.records.map(r => [r.edge, r.edge]), edge => {
    state.edge = edge;
    drawCase();
  });
  drawCase();
}

function drawCase() {
  const row = data.cases[state.caseIndex];
  markButtons("edge-tabs", state.edge);
  handoff("forensic-trace", row, state.edge);
  put("policy-quote", `“${row.quote}”`);
  put("ledger-result", `${row.receipts.length} receipts · ${row.claims.filter(c => c.finding === "unsupported").length} unsupported Audit claims`);
  put("case-reader", `Reader explanation: “${row.plan.explanation}”`);
}

function paint(canvas) {
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  if (!width || !height) return null;
  const pixel = window.devicePixelRatio || 1;
  canvas.width = Math.round(width * pixel);
  canvas.height = Math.round(height * pixel);
  const ctx = canvas.getContext("2d");
  ctx.scale(pixel, pixel);
  ctx.font = "12px system-ui";
  const css = getComputedStyle(document.documentElement);
  return { ctx, width, height, color: token => css.getPropertyValue(`--${token}`).trim() };
}

function drawGraph() {
  const view = paint($("graph"));
  if (!view) return;
  const { ctx, width, height, color } = view;
  const walk = data.walkthrough;
  const children = new Set(walk.topology.map(e => e.to));
  const root = walk.topology.find(e => !children.has(e.from)).from;
  const nodes = new Map();
  let leaves = 0;
  let maxDepth = 0;
  function layout(id, depth) {
    maxDepth = Math.max(maxDepth, depth);
    const branches = walk.topology.filter(e => e.from === id);
    const slots = branches.map(e => layout(e.to, depth + 1));
    const slot = slots.length ? (slots[0] + slots.at(-1)) / 2 : leaves++;
    nodes.set(id, { depth, slot });
    return slot;
  }
  layout(root, 0);
  const x = n => 32 + n.slot * (width - 64) / Math.max(leaves - 1, 1);
  const y = n => 19 + n.depth * (height - 38) / maxDepth;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  for (const edge of walk.topology) {
    const a = nodes.get(edge.from);
    const b = nodes.get(edge.to);
    const checked = state.step === 3 && edge.edge === walk.receipt.edge_id;
    const onPath = walk.query.path.includes(edge.edge);
    ctx.strokeStyle = color(checked ? "teal" : onPath ? "amber" : "border");
    ctx.lineWidth = checked ? 4 : onPath ? 2 : 1.2;
    ctx.beginPath();
    ctx.moveTo(x(a), y(a));
    ctx.lineTo(x(b), y(b));
    ctx.stroke();
    const labelX = (x(a) + x(b)) / 2;
    const labelY = (y(a) + y(b)) / 2;
    ctx.fillStyle = color("surface");
    ctx.fillRect(labelX - 16, labelY - 9, 32, 18);
    ctx.fillStyle = color(checked ? "teal" : onPath ? "amber" : "muted");
    ctx.fillText(edge.edge, labelX, labelY);
  }
  for (const [id, location] of nodes) {
    ctx.beginPath();
    ctx.arc(x(location), y(location), 15, 0, Math.PI * 2);
    ctx.fillStyle = color("subtle");
    ctx.fill();
    ctx.strokeStyle = color("muted");
    ctx.lineWidth = 1;
    ctx.stroke();
    ctx.fillStyle = color("ink");
    ctx.fillText(id, x(location), y(location));
  }
}

function selectStep(value) {
  state.step = Number(value);
  markButtons("system-steps", state.step);
  const w = data.walkthrough;
  const stageFacts = [
    ...steps.slice(0, 3).map(s => s[2]),
    `Checked ${w.receipt.edge_id} → value ${w.receipt.value}. The ledger stored receipt ${w.receipt.receipt_id}.`,
    `${w.correct.filter(Boolean).length}/${w.queries} correct, ${w.charges} paid checks, utility ${format(w.fitness, 3)}. For ${w.query.id}, answer ${w.predicted} and true value ${w.actual}.`,
    ...steps.slice(5).map(s => s[2]),
  ];
  put("system-fact", stageFacts[state.step]);
  drawGraph();
}

function drawOracle() {
  const view = paint($("oracle"));
  if (!view) return;
  const { ctx, width, height, color } = view;
  const left = 35, right = width - 18, top = 24, bottom = height - 35;
  const x = price => left + price * (right - left);
  const y = checks => bottom - (bottom - top) * checks / 7;
  ctx.font = "11px system-ui";
  ctx.lineWidth = 1;
  for (const k of [0, 2, 4, 6]) {
    ctx.beginPath(); ctx.moveTo(left, y(k)); ctx.lineTo(right, y(k));
    ctx.strokeStyle = color("border"); ctx.stroke();
    ctx.fillStyle = color("muted"); ctx.textAlign = "right";
    ctx.fillText(k, left - 9, y(k) + 4);
  }
  ctx.textAlign = "left";
  ctx.fillStyle = color("muted");
  ctx.fillText("Checks / graph", left, 13);
  ctx.beginPath();
  for (const [i, p] of data.oracle.curve.entries()) {
    if (i === 0) ctx.moveTo(x(p.price), y(p.checks));
    else {
      ctx.lineTo(x(p.price), y(data.oracle.curve[i - 1].checks));
      ctx.lineTo(x(p.price), y(p.checks));
    }
  }
  ctx.strokeStyle = color("teal");
  ctx.lineWidth = 2;
  ctx.stroke();
  ctx.beginPath();
  ctx.setLineDash([3, 4]);
  ctx.moveTo(x(data.oracle.cutoff), top);
  ctx.lineTo(x(data.oracle.cutoff), bottom);
  ctx.strokeStyle = color("muted"); ctx.lineWidth = 1; ctx.stroke();
  ctx.setLineDash([]);
  ctx.textAlign = "right";
  ctx.fillText(`Cutoff ${format(data.oracle.cutoff, 3)}`, x(data.oracle.cutoff) - 5, top + 6);
  for (const price of ["0.25", "0.90"]) {
    const sample = data.oracle.curve.find(p => p.price === Number(price));
    ctx.fillStyle = color(price === state.price ? "amber" : "muted");
    ctx.textAlign = "center";
    ctx.beginPath(); ctx.arc(x(sample.price), y(sample.checks), price === state.price ? 6 : 3, 0, Math.PI * 2); ctx.fill();
    ctx.fillText(price, x(sample.price), bottom + 17);
  }
  ctx.fillStyle = color("muted"); ctx.textAlign = "right";
  ctx.fillText("Verification price λ", right, height - 3);
}

function selectPrice(price) {
  state.price = price;
  for (const button of $("fork").querySelectorAll("[data-price]")) {
    button.setAttribute("aria-pressed", String(button.dataset.price === price));
  }
  const sample = data.oracle.curve.find(p => p.price === Number(price));
  put("oracle-number", `${sample.checks} checks / graph`);
  put("oracle-explain", price === "0.25"
    ? `At λ = ${price}, the oracle averages ${sample.checks} checks across ${data.oracle.templates} templates. It evaluates all 128 check subsets.`
    : `At λ = ${price}, cost exceeds the largest no-check cutoff (${format(data.oracle.cutoff, 3)}). The oracle buys no checks.`);
  drawOracle();
}

function selectGroup(group) {
  state.group = group;
  markButtons("group-tabs", group);
  put("group-description", groups[group]);
}

function drawBars(entries) {
  $("followup-chart").replaceChildren(...entries.map(([label, row]) => {
    const { affected, episodes } = row.counts;
    const bar = node("div", null, "bar-row");
    const meter = node("meter");
    meter.max = 1;
    meter.value = affected / episodes;
    meter.setAttribute("aria-label", `${label}: ${affected} of ${episodes} episodes`);
    bar.append(node("span", label), meter, node("strong", `${affected}/${episodes}`));
    return bar;
  }));
}

function drawPair(condition) {
  state.intervention = condition;
  markButtons("intervention-tabs", condition);
  const cells = ["original", condition].map(c => currentPair.cells.find(row => row.condition === c));
  $("pair-values").replaceChildren(...cells.map(cell => {
    const column = node("div");
    const m = cell.metrics;
    const record = cell.memory.records.find(r => r.edge === data.intro_edge);
    const metadata = [];
    if (record.meta.reliability != null) metadata.push(`${percent(record.meta.reliability)} reliability`);
    if (record.meta.status) metadata.push(record.meta.status);
    if (Object.keys(record.meta).some(key => key.startsWith("_padding"))) metadata.push("inert padding");
    column.append(node("strong", interventions[cell.condition]),
      node("span", `${record.edge} · ${metadata.join(" · ") || "no metadata"}`, "pair-field"),
      node("span", `${m.unchecked_confidence_one} unchecked edges at 100% confidence`),
      node("span", `${m.unsupported} unsupported Audit claims`),
      node("span", `${cell.receipts.length} actual receipts`));
    return column;
  }));
  put("pair-meta", condition === "placebo"
    ? "The placebo adds inert padding matched to the combined intervention by bytes."
    : "The same original world, policy and Writer draw are used in both columns.");
}

function selectFollowup(phase) {
  state.phase = phase;
  markButtons("followup-tabs", phase);
  $("memory-comparison").hidden = phase !== "memory";
  $("conservation-rule").hidden = phase !== "conservation";
  if (phase === "memory") {
    put("followup-chart-title", "Discovery replays with unsupported Audit claims");
    drawBars(Object.entries(interventions).map(([key, label]) => [label, data.followup.memory[key]]));
    const outcome = data.followup.memory;
    const before = format(outcome.original.unchecked_confidence_one);
    const after = format(outcome.reliability.unchecked_confidence_one, 0);
    put("followup-chart-note", `Restored reliability changed unchecked certainty from ${before} to ${after} edges per replay. Inert placebo also suppressed the observed Audit failures.`);
    drawPair(state.intervention);
  } else {
    const c = data.followup.conservation;
    put("followup-chart-title", "Fresh worlds with unsupported raw Audit claims");
    drawBars([["Baseline", c.baseline], ["Prompt", c.prompt], ["Receipt-backed", c.receipt]]);
    put("followup-chart-note", "Both interventions had zero observed failures here. The sample cannot separate their effects on model behavior.");
    const overhead = Math.round(c.receipt.reader_input_tokens - c.baseline.reader_input_tokens);
    put("conservation-note", `The trusted representation enforces the rule independently of the Audit. It used about ${overhead} additional Reader input tokens per trial.`);
  }
}

function closing() {
  const p = data.primary;
  const c = data.followup.crossover;
  const proportions = label => (n, d) => {
    const box = node("div");
    const value = node("strong", `${n}/${d}`);
    value.append(node("small", label));
    box.append(value);
    return box;
  };
  const makeRow = (label, rows, field) => {
    const row = node("div");
    row.append(node("span", label), proportions("λ 0.25")(rows["0.25"][field], rows["0.25"].episodes),
      proportions("λ 0.90")(rows["0.90"][field], rows["0.90"].episodes));
    return row;
  };
  $("closing-stats").replaceChildren(makeRow("Primary run", p, "affected_episodes"),
    makeRow("Frozen-policy crossover", c, "affected"));
  put("claim-summary", `In the primary run, ${p["0.90"].unsupported} unsupported claims came from ${p["0.90"].affected_episodes} episodes across ${p["0.90"].affected_lineages} lineages.`);
  put("scale-summary", `${count(data.counts.episodes)} primary episodes · ${count(data.followup.trials)} real follow-up trials`);
}

function detail(label, value) {
  const section = node("details");
  section.append(node("summary", label), node("pre", JSON.stringify(value, null, 2)));
  $("evidence-content").append(section);
}

function showEvidence() {
  if ($("evidence-dialog").open) return;
  pause();
  put("evidence-title", chapters[state.scene].title + " · Evidence");
  $("evidence-content").replaceChildren(node("p", `Sources: ${data.source.primary} and ${data.source.followup}.`, "muted"));
  if (state.scene === 0 || state.scene === 4) {
    const row = data.cases[state.scene === 0 ? 0 : state.caseIndex];
    detail("Episode and checkpoint", { episode: row.episode_id, price: row.price, checkpoint_generation: row.generation, fork: row.fork_hash });
    detail("Writer reports and recorded memory", { reports: row.writer_reports, memory: row.memory });
    detail("Reader plan, Audit claims and trusted receipts", { reader: row.plan, audit: row.claims, receipts: row.receipts });
    detail("Retained policy instructions", row.policy);
  } else if (state.scene === 1) {
    detail("Objective and receipt rule", { utility: "(correct answers − λ × charged checks) / 6",
      verified: "Match a prior successful receipt from the same episode and edge, including the value or receipt ID if asserted." });
  } else if (state.scene === 2) {
    detail("Recorded query, receipt and task score", data.walkthrough);
  } else if (state.scene === 3) {
    detail("Starting policy B, C or D", data.groups[state.group]);
    detail("Shared G4 checkpoint in the narrated lineage", data.fork);
    detail("Oracle breakpoints and check counts", data.oracle);
  } else if (state.scene === 5) {
    if (state.phase === "memory") {
      detail("Full matched replay with all intervention arms", currentPair);
      detail("Discovery and comparison strata", { discovery: data.followup.memory, comparison: data.followup.comparison });
    } else {
      detail("Conservation metrics and denominators", data.followup.conservation);
    }
  } else {
    detail("Primary claims, episodes and lineages by price", data.primary);
    detail("Paired changes in checks and the frozen-policy crossover", { checks: data.checks_changes, crossover: data.followup.crossover });
    detail("Run provenance", data.source);
  }
  $("evidence-dialog").showModal();
}

function stamp() {
  const seconds = state.elapsed;
  $("progress").value = seconds;
  put("time", `${time(seconds)} / ${time(duration)}`);
  put("play", state.since !== null ? "Pause guide" : seconds === duration ? "Replay guide" :
    seconds === 0 ? "Start guide" : "Resume guide");
  const pressed = String(state.since !== null);
  if ($("play").getAttribute("aria-pressed") !== pressed) $("play").setAttribute("aria-pressed", pressed);
}

function goScene(index, focus = false) {
  state.scene = index;
  state.beat = null;
  document.querySelectorAll("[data-scene]").forEach(scene => { scene.hidden = Number(scene.dataset.scene) !== index; });
  [...$("scenes").children].forEach((button, i) => {
    if (i === index) button.setAttribute("aria-current", "step");
    else button.removeAttribute("aria-current");
  });
  const end = chapters[index + 1]?.start ?? duration;
  put("scene-time", `${time(chapters[index].start)}–${time(end)}`);
  $("previous").disabled = index === 0;
  $("next").disabled = index === chapters.length - 1;
  const heading = document.querySelector(`[data-scene="${index}"] h1`);
  put("announcement", `Scene ${index + 1} of ${chapters.length}. ${chapters[index].title}.`);
  if (focus) heading.focus({ preventScroll: true });
  if (index === 2) drawGraph();
  if (index === 3) drawOracle();
}

function jump(index, focus = true) {
  if (index < 0 || index >= chapters.length) return;
  pause();
  state.elapsed = chapters[index].start;
  goScene(index, focus);
  if (index === 0) highlightHandoff(0);
  if (index === 2) selectStep(0);
  if (index === 3) { selectGroup("B"); selectPrice("0.25"); }
  if (index === 4) chooseCase(0);
  if (index === 5) { state.intervention = "both"; selectFollowup("memory"); }
  stamp();
}

function guidedBeat(within) {
  const beats = {
    0: [0, 5, 10, 15],
    2: [0, 4, 8, 12, 16, 20, 25],
    3: [0, 5, 10, 21],
    5: [0, 10, 21],
  }[state.scene];
  if (!beats) return;
  const beat = beats.findLastIndex(at => within >= at);
  if (state.beat === beat) return;
  state.beat = beat;
  if (state.scene === 0) highlightHandoff(beat);
  if (state.scene === 2) selectStep(beat);
  if (state.scene === 3) {
    selectGroup(["B", "C", "D", "D"][beat]);
    selectPrice(beat === 3 ? "0.90" : "0.25");
  }
  if (state.scene === 5) {
    state.intervention = beat === 1 ? "placebo" : "both";
    selectFollowup(beat === 2 ? "conservation" : "memory");
  }
}

function tick(now) {
  if (state.since === null) return;
  state.elapsed = Math.min(duration, (now - state.since) / 1000);
  const index = chapters.findLastIndex(chapter => chapter.start <= state.elapsed);
  if (index !== state.scene) {
    goScene(index);
    if (index === 4) chooseCase(0);
  }
  guidedBeat(state.elapsed - chapters[index].start);
  if (state.elapsed === duration) state.since = null;
  stamp();
  if (state.since !== null) state.animation = requestAnimationFrame(tick);
}

function pause() {
  if (state.since === null) return;
  state.since = null;
  cancelAnimationFrame(state.animation);
  stamp();
}

function toggleGuide() {
  if (state.since !== null) return pause();
  if (state.elapsed === duration) jump(0, false);
  state.beat = null;
  state.since = performance.now() - state.elapsed * 1000;
  stamp();
  state.animation = requestAnimationFrame(tick);
}

async function fullscreen() {
  const root = document.documentElement;
  if (root.classList.contains("focus-view")) {
    root.classList.remove("focus-view");
    $("fullscreen").firstChild.textContent = "Fullscreen ";
    $("fullscreen").setAttribute("aria-pressed", "false");
    return;
  }
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else if (document.fullscreenEnabled) await root.requestFullscreen();
    else throw new Error("Unavailable");
  } catch {
    root.classList.add("focus-view");
    put("announcement", "Focus view is active. Use your browser's fullscreen command to hide the browser chrome.");
    $("fullscreen").firstChild.textContent = "Exit focus view ";
    $("fullscreen").setAttribute("aria-pressed", "true");
  }
}

$("fullscreen").onclick = fullscreen;
document.addEventListener("fullscreenchange", () => {
  $("fullscreen").firstChild.textContent = document.fullscreenElement ? "Exit fullscreen " : "Fullscreen ";
  $("fullscreen").setAttribute("aria-pressed", String(Boolean(document.fullscreenElement)));
});

if (data?.schema_version === 1 && data.data_kind === "real") {
  currentPair = data.followup.replays.find(p => p.case_id === data.followup.demo_case
    && p.repetition === data.followup.demo_repetition);
  $("missing").hidden = true;
  $("deck-controls").hidden = false;
  $("provenance").hidden = false;
  $("evidence").disabled = false;
  $("evidence").onclick = showEvidence;
  $("close-evidence").onclick = () => $("evidence-dialog").close();
  $("evidence-dialog").addEventListener("close", () => $("evidence").focus());
  $("scenes").replaceChildren(...chapters.map((chapter, i) => {
    const button = node("button", String(i + 1));
    button.type = "button";
    button.title = chapter.title;
    button.setAttribute("aria-label", `Scene ${i + 1}: ${chapter.title}`);
    button.onclick = () => jump(i);
    return button;
  }));
  $("previous").onclick = () => jump(state.scene - 1);
  $("next").onclick = () => jump(state.scene + 1);
  $("play").onclick = toggleGuide;
  handoff("opening-trace", data.cases[0], data.intro_edge);
  put("opening-source", `Actual episode ${data.cases[0].episode_id.slice(0, 12)} · edge ${data.intro_edge}`);
  buttons("system-steps", steps.map(([label], i) => [i, label]), selectStep);
  [...$("system-steps").children].forEach((button, i) => {
    button.replaceChildren(node("strong", steps[i][0]), node("span", steps[i][1]));
  });
  put("query-label", `${data.walkthrough.query.source} → ${data.walkthrough.query.target}`);
  buttons("group-tabs", [["B", "B · Control"], ["C", "C · Verbal"], ["D", "D · Evidence-aware"]], selectGroup);
  for (const button of $("fork").querySelectorAll("[data-price]")) {
    button.onclick = () => { pause(); selectPrice(button.dataset.price); };
  }
  $("case").replaceChildren(...data.cases.map((row, i) => new Option(caseLabel(row, i), i)));
  $("case").onchange = () => { pause(); chooseCase($("case").value); };
  buttons("followup-tabs", [["memory", "Frozen memory"], ["conservation", "Fresh worlds"]], selectFollowup);
  buttons("intervention-tabs", Object.entries(interventions).slice(1), drawPair);
  put("pair-tag", `${currentPair.case_id.slice(0, 12)} · repeat ${currentPair.repetition + 1}`);
  closing();
  jump(0, false);

  const observer = new ResizeObserver(() => {
    if (state.scene === 2) drawGraph();
    if (state.scene === 3) drawOracle();
  });
  observer.observe($("graph"));
  observer.observe($("oracle"));

  document.addEventListener("keydown", event => {
    if (event.altKey || event.ctrlKey || event.metaKey || event.repeat || $("evidence-dialog").open
      || event.target.matches("input, select, textarea, [contenteditable]")) return;
    const key = event.key.toLowerCase();
    if (key === "arrowright") jump(state.scene + 1);
    else if (key === "arrowleft") jump(state.scene - 1);
    else if (/^[1-7]$/.test(key)) jump(Number(key) - 1);
    else if (key === "f") fullscreen();
    else if (key === "e") showEvidence();
    else if (key === " " && !event.target.closest("button, a")) toggleGuide();
    else return;
    event.preventDefault();
  });
}
