const $ = (id) => document.getElementById(id);

const EXAMPLES = [
  "How many PTO days do full-time employees get?",
  "What is the SEV-1 acknowledgment time?",
  "Where must production secrets be stored?",
  "When does the 401k match begin?",
  "What is the Growth plan API rate limit?",
];

let lastTrace = null;
let activeTab = "reranked";

function pill(ok) {
  const el = $("grounded-pill");
  el.textContent = ok ? "grounded" : "needs review";
  el.className = "pill " + (ok ? "ok" : "bad");
}

function renderDocs(documents) {
  $("docs").innerHTML = documents
    .map(
      (doc) =>
        `<li><b>${doc.title}</b><small>${doc.doc_id} · ${doc.chunks} chunks</small></li>`
    )
    .join("");
}

function renderCitations(citations) {
  if (!citations.length) {
    $("citations").innerHTML = "<p class='meta'>No citations returned.</p>";
    return;
  }
  $("citations").innerHTML = citations
    .map(
      (c) => `
      <article class="cite ${c.verified ? "" : "fail"}">
        <div class="meta">[${c.cite_id}] ${c.title} · ${c.section}</div>
        <q>${c.quote || "(no quote)"}</q>
        <div class="meta">${c.verified ? "Verified against source chunk" : c.verification_note}</div>
      </article>`
    )
    .join("");
}

function renderTrace() {
  if (!lastTrace) {
    $("trace").innerHTML = "";
    return;
  }
  const hits = lastTrace[activeTab] || [];
  $("trace").innerHTML = hits
    .map(
      (hit) => `
      <article class="hit">
        <div class="meta">#${hit.rank || "–"} · ${hit.chunk.doc_id} · score ${Number(hit.score).toFixed(3)}</div>
        <b>${hit.chunk.section}</b>
        <p>${hit.chunk.text.slice(0, 280)}${hit.chunk.text.length > 280 ? "…" : ""}</p>
      </article>`
    )
    .join("") || "<p class='meta'>No hits in this channel.</p>";
}

async function refreshMeta() {
  const [health, docs] = await Promise.all([
    fetch("/api/health").then((r) => r.json()),
    fetch("/api/documents").then((r) => r.json()),
  ]);
  $("stat-docs").textContent = health.documents;
  $("stat-chunks").textContent = health.chunks;
  $("stat-store").textContent = health.vector_store;
  $("stat-gen").textContent = health.generator;
  $("backend-hint").textContent =
    `Embeddings: ${health.embedding_backend}. Reranker: ${health.rerank_backend}.`;
  renderDocs(docs.documents || []);
}

async function ask(question) {
  $("result").classList.remove("hidden");
  $("answer").textContent = "Retrieving and verifying…";
  const response = await fetch("/api/query", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, include_trace: true }),
  });
  const data = await response.json();
  if (!response.ok) {
    $("answer").textContent = data.detail || "Query failed";
    return;
  }
  $("answer").textContent = data.answer;
  pill(data.grounded);
  $("latency").textContent =
    `${data.generator} · groundedness ${data.groundedness} · ${data.latency_ms.total_ms} ms`;
  renderCitations(data.citations || []);
  lastTrace = data.retrieval;
  renderTrace();
}

function boot() {
  $("chips").innerHTML = EXAMPLES.map(
    (q) => `<button type="button" data-q="${q}">${q}</button>`
  ).join("");
  $("chips").addEventListener("click", (event) => {
    const btn = event.target.closest("button[data-q]");
    if (!btn) return;
    $("question").value = btn.dataset.q;
    ask(btn.dataset.q);
  });
  $("ask").addEventListener("submit", (event) => {
    event.preventDefault();
    ask($("question").value.trim());
  });
  $("trace-tabs").addEventListener("click", (event) => {
    const btn = event.target.closest("button[data-tab]");
    if (!btn) return;
    activeTab = btn.dataset.tab;
    for (const other of $("trace-tabs").querySelectorAll("button")) {
      other.classList.toggle("active", other === btn);
    }
    renderTrace();
  });
  $("reingest").addEventListener("click", async () => {
    $("reingest").textContent = "Rebuilding…";
    await fetch("/api/ingest", { method: "POST" });
    await refreshMeta();
    $("reingest").textContent = "Rebuild index";
  });
  $("run-eval").addEventListener("click", async () => {
    $("run-eval").textContent = "Evaluating…";
    const data = await fetch("/api/eval", { method: "POST" }).then((r) => r.json());
    $("eval").classList.remove("hidden");
    $("eval-summary").textContent =
      `${data.n} questions · retrieval hit ${data.retrieval_hit_rate} · citation verification ${data.citation_verification_rate} · fact hit ${data.fact_hit_rate}`;
    $("eval-rows").innerHTML = data.rows
      .map(
        (row) => `
        <article class="eval-row">
          <b>${row.question}</b>
          <div class="meta">retrieval ${row.retrieval_hit} · citations ${row.citations_verified} · facts ${row.facts_present}</div>
          <p>${row.answer}</p>
        </article>`
      )
      .join("");
    $("run-eval").textContent = "Run eval set";
  });
  refreshMeta().catch((err) => {
    $("backend-hint").textContent = String(err);
  });
}

boot();
