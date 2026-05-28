let sessionId = null;
let analysisData = null;
let selectedFile = null;

const pdfInput = document.getElementById("pdfInput");
const dropzone = document.getElementById("dropzone");
const fileName = document.getElementById("fileName");
const analyzeBtn = document.getElementById("analyzeBtn");
const analysisSection = document.getElementById("analysisSection");
const resultsSection = document.getElementById("resultsSection");
const summary = document.getElementById("summary");
const imageTable = document.getElementById("imageTable");
const selectAll = document.getElementById("selectAll");
const formatSelect = document.getElementById("formatSelect");
const maxSizeSelect = document.getElementById("maxSizeSelect");
const extractBtn = document.getElementById("extractBtn");
const extractAllBtn = document.getElementById("extractAllBtn");
const resultsMessage = document.getElementById("resultsMessage");
const zipLink = document.getElementById("zipLink");
const downloadList = document.getElementById("downloadList");
const statusEl = document.getElementById("status");

function showStatus(msg, type = "ok") {
  statusEl.textContent = msg;
  statusEl.className = `status ${type}`;
  statusEl.classList.remove("hidden");
  clearTimeout(showStatus._t);
  showStatus._t = setTimeout(() => statusEl.classList.add("hidden"), 4000);
}

function formatBytes(n) {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / (1024 * 1024)).toFixed(2)} MB`;
}

function setFile(file) {
  if (!file || !file.name.toLowerCase().endsWith(".pdf")) {
    showStatus("Please choose a PDF file.", "error");
    return;
  }
  selectedFile = file;
  fileName.textContent = file.name;
  analyzeBtn.disabled = false;
  analysisSection.classList.add("hidden");
  resultsSection.classList.add("hidden");
}

pdfInput.addEventListener("change", (e) => {
  if (e.target.files[0]) setFile(e.target.files[0]);
});

dropzone.addEventListener("dragover", (e) => {
  e.preventDefault();
  dropzone.classList.add("dragover");
});

dropzone.addEventListener("dragleave", () => {
  dropzone.classList.remove("dragover");
});

dropzone.addEventListener("drop", (e) => {
  e.preventDefault();
  dropzone.classList.remove("dragover");
  const file = e.dataTransfer.files[0];
  if (file) setFile(file);
});

async function analyze() {
  if (!selectedFile) return;

  analyzeBtn.disabled = true;
  analyzeBtn.textContent = "Analyzing…";
  showStatus("Analyzing PDF…");

  const form = new FormData();
  form.append("file", selectedFile);

  try {
    const res = await fetch("/api/analyze", { method: "POST", body: form });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Analysis failed");

    sessionId = data.session_id;
    analysisData = data;
    renderAnalysis(data);
    analysisSection.classList.remove("hidden");
    resultsSection.classList.add("hidden");
    showStatus(`Found ${data.image_count} image(s) in ${data.page_count} page(s).`);
  } catch (err) {
    showStatus(err.message, "error");
  } finally {
    analyzeBtn.disabled = false;
    analyzeBtn.textContent = "Analyze PDF";
  }
}

function renderAnalysis(data) {
  summary.innerHTML = `
    <div class="stat"><div class="stat-label">File</div><div class="stat-value" style="font-size:0.95rem">${escapeHtml(data.filename)}</div></div>
    <div class="stat"><div class="stat-label">Pages</div><div class="stat-value">${data.page_count}</div></div>
    <div class="stat"><div class="stat-label">Images found</div><div class="stat-value">${data.image_count}</div></div>
  `;

  imageTable.innerHTML = "";
  if (!data.images.length) {
    imageTable.innerHTML = `<tr><td colspan="7" style="color:var(--muted)">No embedded images detected in this PDF.</td></tr>`;
    return;
  }

  data.images.forEach((img) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td><input type="checkbox" class="img-check" data-id="${img.id}" checked /></td>
      <td>${img.id}</td>
      <td>${img.page}</td>
      <td>${img.width} × ${img.height}</td>
      <td>${escapeHtml(img.detected_format)}</td>
      <td>${escapeHtml(String(img.colorspace))}</td>
      <td>${formatBytes(img.size_bytes)}</td>
    `;
    imageTable.appendChild(tr);
  });

  selectAll.checked = true;
}

function escapeHtml(s) {
  const d = document.createElement("div");
  d.textContent = s;
  return d.innerHTML;
}

selectAll.addEventListener("change", () => {
  document.querySelectorAll(".img-check").forEach((cb) => {
    cb.checked = selectAll.checked;
  });
});

function getSelectedIds() {
  return [...document.querySelectorAll(".img-check:checked")].map((cb) =>
    parseInt(cb.dataset.id, 10)
  );
}

async function extract(all) {
  if (!sessionId) {
    showStatus("Analyze a PDF first.", "error");
    return;
  }

  const ids = all ? [] : getSelectedIds();
  if (!all && ids.length === 0) {
    showStatus("Select at least one image.", "error");
    return;
  }

  showStatus("Extracting images…");

  const form = new FormData();
  form.append("session_id", sessionId);
  form.append("format", formatSelect.value);
  form.append("max_size", maxSizeSelect.value);
  if (!all) form.append("image_ids", ids.join(","));

  try {
    const res = await fetch("/api/extract", { method: "POST", body: form });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "Extraction failed");

    resultsSection.classList.remove("hidden");
    const limitLabel =
      data.max_size_mb && data.max_size_mb !== "none"
        ? ` (max ${data.max_size_mb} MB per file)`
        : "";
    const compressNote =
      data.compressed_count > 0
        ? ` ${data.compressed_count} image(s) were compressed to fit the limit.`
        : "";

    resultsMessage.textContent =
      data.count === 0
        ? data.message || "Nothing to download."
        : `Extracted ${data.count} image(s) as ${data.format.toUpperCase()}${limitLabel}.${compressNote}`;

    downloadList.innerHTML = "";
    data.images.forEach((img) => {
      const li = document.createElement("li");
      const sizeNote = img.compressed
        ? `${formatBytes(img.size_bytes)} (was ${formatBytes(img.original_size_bytes)}, compressed)`
        : formatBytes(img.size_bytes);
      li.innerHTML = `<a href="${img.url}" download="${img.filename}">Page ${img.page} — ${escapeHtml(img.filename)} (${sizeNote})</a>`;
      downloadList.appendChild(li);
    });

    if (data.zip_url) {
      zipLink.href = data.zip_url;
      zipLink.classList.remove("hidden");
    } else {
      zipLink.classList.add("hidden");
    }

    showStatus("Extraction complete.");
  } catch (err) {
    showStatus(err.message, "error");
  }
}

analyzeBtn.addEventListener("click", analyze);
extractBtn.addEventListener("click", () => extract(false));
extractAllBtn.addEventListener("click", () => extract(true));
