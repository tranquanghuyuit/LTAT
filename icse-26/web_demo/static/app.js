const state = {
  cases: [],
  variants: {},
  selectedVariant: "full",
  currentJob: null,
  eventSource: null,
};

const $ = (id) => document.getElementById(id);

const terminal = $("terminal");
const datasetSelect = $("datasetSelect");
const caseSelect = $("caseSelect");
const caseSearch = $("caseSearch");
const caseMeta = $("caseMeta");
const serverStatus = $("serverStatus");
const commandPreview = $("commandPreview");
const modelInput = $("modelInput");

function setServerStatus(text, cls = "") {
  serverStatus.textContent = text;
  serverStatus.className = `status-pill ${cls}`.trim();
}

function appendLine(line) {
  const span = document.createElement("span");
  span.textContent = line + "\n";
  if (line.startsWith("---") || line.includes("FAULTLINE CASE DEMO")) {
    span.className = "line-section";
  } else if (line.includes("Validation passed") || line.includes("[RESULT]") || line.includes("[COVERAGE]") || line.includes("Correct")) {
    span.className = "line-ok";
  } else if (line.includes("failed") || line.includes("Incorrect") || line.includes("[BAD]") || line.includes("Build failed")) {
    span.className = "line-bad";
  } else if (line.includes("disabled") || line.includes("not printed") || line.includes("coverage")) {
    span.className = "line-warn";
  }
  terminal.appendChild(span);
  terminal.scrollTop = terminal.scrollHeight;
  updateEvidence(line);
}

function resetEvidence() {
  for (const [id, value] of Object.entries({
    flowStatus: "waiting",
    branchStatus: "waiting",
    testStatus: "waiting",
    validationStatus: "waiting",
    coverageStatus: "waiting",
  })) {
    const el = $(id);
    el.textContent = value;
    el.className = "";
  }
}

function setEvidence(id, text, cls = "ok") {
  const el = $(id);
  el.textContent = text;
  el.className = cls;
}

function updateEvidence(line) {
  if (line.includes("<FLOW>") || line.includes("source-to-sink FLOW")) {
    setEvidence("flowStatus", "shown");
  }
  if (line.includes("Flow reasoning is disabled")) {
    setEvidence("flowStatus", "disabled", "warn");
  }
  if (line.includes("<SEQUENCE>") || line.includes("<CONDITIONS>") || line.includes("branch sequence")) {
    setEvidence("branchStatus", "shown");
  }
  if (line.includes("Branch reasoning is disabled")) {
    setEvidence("branchStatus", "disabled", "warn");
  }
  if (line.includes("Generated test") || line.includes("Test file:") || line.includes("test_gen: success")) {
    setEvidence("testStatus", "shown");
  }
  if (line.includes("Validation passed") || line.includes("validation: success") || line.includes("[RESULT]")) {
    setEvidence("validationStatus", "passed");
  }
  if (line.includes("Validation incorrect") || line.includes("validation: incorrect")) {
    setEvidence("validationStatus", "incorrect", "bad");
  }
  if (line.includes("Test reached the vulnerable method") || line.includes("METHODS_TO_INSTRUMENT") || line.includes("[COVERAGE]")) {
    setEvidence("coverageStatus", "reached");
  }
  if (line.includes("Test did not reach the vulnerable method")) {
    setEvidence("coverageStatus", "not reached", "bad");
  }
  if (line.includes("coverage: use evaluate.py") || line.includes("not printed by this main.py")) {
    setEvidence("coverageStatus", "use trace", "warn");
  }
}

function selectedCase() {
  const [dataset, project] = caseSelect.value.split("::");
  return state.cases.find((item) => item.dataset === dataset && item.project === project);
}

function filteredCases() {
  const dataset = datasetSelect.value;
  const query = caseSearch.value.trim().toLowerCase();
  return state.cases.filter((item) => {
    if (item.dataset !== dataset) return false;
    if (!query) return true;
    return [item.project, item.cwe, item.summary, item.status]
      .join(" ")
      .toLowerCase()
      .includes(query);
  });
}

function renderCases() {
  const items = filteredCases();
  caseSelect.innerHTML = "";
  for (const item of items) {
    const option = document.createElement("option");
    option.value = `${item.dataset}::${item.project}`;
    const status = item.status ? ` [${item.status}]` : "";
    option.textContent = `${item.project}${status}`;
    caseSelect.appendChild(option);
  }
  if (!items.length) {
    const option = document.createElement("option");
    option.value = "";
    option.textContent = "Không có case phù hợp";
    caseSelect.appendChild(option);
  }
  renderCaseMeta();
}

function renderCaseMeta() {
  const item = selectedCase();
  if (!item) {
    caseMeta.textContent = "";
    $("coverageButton").disabled = true;
    renderModelHint(null);
    return;
  }
  const flags = [
    item.source_exists ? "source: yes" : "source: missing",
    item.patch_exists ? "patch: yes" : "patch: missing",
    item.reached_vuln_method ? `coverage: ${item.reached_vuln_method}` : "",
  ].filter(Boolean).join(" · ");
  caseMeta.innerHTML = `
    <strong>${item.cwe || "CWE unknown"}</strong><br>
    ${escapeHtml(item.summary || "No advisory summary available.").slice(0, 260)}
    ${item.summary && item.summary.length > 260 ? "..." : ""}<br>
    <span>${flags}</span>
  `;
  $("coverageButton").disabled = item.dataset === "demo-java";
  $("coverageButton").title = item.dataset === "demo-java"
    ? "Coverage trace uses benchmark evaluation logs; use Replay log or Run live for demo-java."
    : "Replay paper-style benchmark coverage evidence.";
  if (item.dataset !== "demo-java" && $("modelInput").value === "demo-replay") {
    $("modelInput").title = "demo-replay is only for demo-java live runs. Use Replay/Coverage here, or choose a real API model for Run live.";
  } else {
    $("modelInput").title = "";
  }
  renderModelHint(item);
}

function recommendedModelFor(item) {
  if (!item) return "demo-replay";
  return item.dataset === "demo-java" ? "demo-replay" : "freemodel-openai";
}

function applyRecommendedModel({force = false} = {}) {
  const item = selectedCase();
  if (!item) return;
  const recommended = recommendedModelFor(item);
  const current = modelInput.value.trim();
  const incompatibleDemoReplay = item.dataset !== "demo-java" && current === "demo-replay";
  const empty = current === "";
  if (force || empty || incompatibleDemoReplay) {
    modelInput.value = recommended;
  }
  renderModelHint(item);
}

function renderModelHint(item) {
  const hint = $("modelHint");
  if (!hint) return;
  if (!item) {
    hint.textContent = "";
    return;
  }
  const model = modelInput.value.trim();
  if (item.dataset === "demo-java") {
    hint.textContent = "demo-replay runs offline for this demo case. API models also work if configured.";
  } else if (model === "demo-replay") {
    hint.textContent = "Benchmark live run needs a real API model. Use freemodel-openai/gpt4o, or use Coverage trace.";
  } else {
    hint.textContent = `Run live will call ${model || "the selected API model"} and Docker for this benchmark case.`;
  }
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;");
}

function renderVariantHint() {
  const variant = state.variants[state.selectedVariant];
  $("variantHint").textContent = variant ? variant.description : "";
}

function renderSummary(summary) {
  const paper = $("paperSummary");
  const counts = summary.paper100?.counts || {};
  paper.innerHTML = "";
  const entries = [["cases", summary.paper100?.rows || 0], ...Object.entries(counts)];
  for (const [label, value] of entries) {
    const div = document.createElement("div");
    div.className = "metric";
    div.innerHTML = `<strong>${value}</strong><span>${label}</span>`;
    paper.appendChild(div);
  }

  const ablation = $("ablationSummary");
  ablation.innerHTML = "";
  for (const item of summary.ablation || []) {
    const div = document.createElement("div");
    div.className = "metric";
    div.innerHTML = `<strong>${item.success}/${item.cases}</strong><span>${item.variant_label}</span>`;
    ablation.appendChild(div);
  }
}

async function loadData() {
  const casesResponse = await fetch("/api/cases");
  const casesData = await casesResponse.json();
  state.cases = casesData.cases || [];
  state.variants = casesData.variants || {};
  renderVariantHint();
  renderCases();

  const summaryResponse = await fetch("/api/summary");
  renderSummary(await summaryResponse.json());
}

function payloadFor(action) {
  const item = selectedCase();
  if (!item) throw new Error("No case selected.");
  return {
    action,
    variant: state.selectedVariant,
    dataset: item.dataset,
    project: item.project,
    model: modelInput.value || "demo-replay",
    budget: Number($("budgetInput").value || 2),
    timeout: Number($("timeoutInput").value || 900),
    use_patch: $("usePatchInput").checked,
  };
}

async function startJob(action) {
  if (state.eventSource) {
    state.eventSource.close();
    state.eventSource = null;
  }
  terminal.textContent = "";
  resetEvidence();
  setServerStatus("Running", "running");
  $("stopButton").disabled = false;
  $("replayButton").disabled = true;
  $("liveButton").disabled = true;
  $("coverageButton").disabled = true;

  const payload = payloadFor(action);
  const response = await fetch("/api/run", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(payload),
  });
  const data = await response.json();
  if (!response.ok) {
    setServerStatus("Error", "error");
    appendLine(data.error || "Failed to start job.");
    $("stopButton").disabled = true;
    $("replayButton").disabled = false;
    $("liveButton").disabled = false;
    renderCaseMeta();
    return;
  }

  state.currentJob = data.job_id;
  commandPreview.textContent = data.command.join(" ");
  appendLine(`Started job ${data.job_id}`);
  connectEvents(data.job_id);
}

function connectEvents(jobId) {
  const source = new EventSource(`/api/jobs/${jobId}/events`);
  state.eventSource = source;
  source.addEventListener("line", (event) => {
    appendLine(JSON.parse(event.data));
  });
  source.addEventListener("done", (event) => {
    const data = JSON.parse(event.data);
    appendLine(`Process finished with exit code ${data.exit_code}`);
    setServerStatus(data.exit_code === 0 ? "Done" : "Exited", data.exit_code === 0 ? "done" : "error");
    $("stopButton").disabled = true;
    $("replayButton").disabled = false;
    $("liveButton").disabled = false;
    renderCaseMeta();
    source.close();
    state.eventSource = null;
  });
  source.onerror = () => {
    if (state.eventSource) {
      setServerStatus("Connection issue", "error");
    }
  };
}

async function stopJob() {
  if (!state.currentJob) return;
  await fetch(`/api/jobs/${state.currentJob}/stop`, {method: "POST"});
  appendLine("Stop requested.");
  $("stopButton").disabled = true;
  $("replayButton").disabled = false;
  $("liveButton").disabled = false;
  renderCaseMeta();
}

function bindEvents() {
  $("variantGroup").addEventListener("click", (event) => {
    const button = event.target.closest("[data-variant]");
    if (!button) return;
    state.selectedVariant = button.dataset.variant;
    document.querySelectorAll(".segment").forEach((item) => item.classList.toggle("active", item === button));
    renderVariantHint();
  });
  datasetSelect.addEventListener("change", () => {
    renderCases();
    applyRecommendedModel({force: false});
  });
  caseSearch.addEventListener("input", renderCases);
  caseSelect.addEventListener("change", () => {
    renderCaseMeta();
    applyRecommendedModel({force: false});
  });
  modelInput.addEventListener("input", () => renderModelHint(selectedCase()));
  $("replayButton").addEventListener("click", () => startJob("replay-agent"));
  $("liveButton").addEventListener("click", () => startJob("live-agent"));
  $("coverageButton").addEventListener("click", () => startJob("coverage-replay"));
  $("stopButton").addEventListener("click", stopJob);
  $("clearButton").addEventListener("click", () => {
    terminal.textContent = "";
    resetEvidence();
  });
  $("copyButton").addEventListener("click", async () => {
    await navigator.clipboard.writeText(terminal.innerText);
    setServerStatus("Copied", "done");
    setTimeout(() => setServerStatus("Ready"), 1200);
  });
}

bindEvents();
loadData()
  .then(() => setServerStatus("Ready"))
  .catch((error) => {
    setServerStatus("Error", "error");
    appendLine(error.message);
  });
