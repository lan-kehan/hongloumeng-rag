const form = document.querySelector("#ask-form");
const questionInput = document.querySelector("#question");
const topKInput = document.querySelector("#top-k");
const episodicInput = document.querySelector("#use-episodic");
const semanticInput = document.querySelector("#use-semantic");
const submitButton = document.querySelector("#submit-button");
const clearButton = document.querySelector("#clear-button");
const sampleButtons = document.querySelectorAll(".samples button");

const emptyState = document.querySelector("#empty-state");
const loadingState = document.querySelector("#loading-state");
const loadingTitle = document.querySelector("#loading-title");
const loadingDetail = document.querySelector("#loading-detail");
const errorState = document.querySelector("#error-state");
const errorMessage = document.querySelector("#error-message");
const result = document.querySelector("#result");
const answerEl = document.querySelector("#answer");
const routePills = document.querySelector("#route-pills");
const citationsEl = document.querySelector("#citations");
const contextsEl = document.querySelector("#contexts");
const citationCount = document.querySelector("#citation-count");
const contextCount = document.querySelector("#context-count");

const STAGE_LABELS = {
  entity: "识别实体",
  retrieve: "检索记忆",
  generate: "生成答案",
};

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const question = questionInput.value.trim();
  if (!question) {
    questionInput.focus();
    return;
  }

  setState("loading");
  updateLoading("准备中...", "正在连接服务");

  try {
    const response = await fetch("/api/ask/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question,
        top_k: Number(topKInput.value || 12),
        use_episodic: episodicInput.checked,
        use_semantic: semanticInput.checked,
      }),
    });

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { done, value } = await reader.read();
      buffer += done ? decoder.decode() : decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop(); // keep incomplete line in buffer

      for (const line of lines) {
        if (!line.trim()) continue;
        try {
          const event = JSON.parse(line);
          if (event.stage === "done") {
            renderResult(event);
            setState("result");
          } else {
            const label = STAGE_LABELS[event.stage] || event.stage;
            updateLoading(label, event.label || "");
          }
        } catch (e) {
          console.warn("Failed to parse stream event:", line);
        }
      }

      if (done) {
        if (buffer.trim()) {
          try {
            const event = JSON.parse(buffer);
            if (event.stage === "done") {
              renderResult(event);
              setState("result");
            }
          } catch (e) {
            console.warn("Failed to parse final stream event:", buffer);
          }
        }
        break;
      }
    }
  } catch (error) {
    errorMessage.textContent = error.message || "Unknown error";
    setState("error");
  }
});

clearButton.addEventListener("click", () => {
  questionInput.value = "";
  questionInput.focus();
  setState("empty");
});

sampleButtons.forEach((button) => {
  button.addEventListener("click", () => {
    questionInput.value = button.textContent.trim();
    questionInput.focus();
  });
});

function updateLoading(title, detail) {
  loadingTitle.textContent = title;
  loadingDetail.textContent = detail;
}

function setState(state) {
  const isLoading = state === "loading";
  emptyState.classList.toggle("hidden", state !== "empty");
  loadingState.classList.toggle("hidden", !isLoading);
  errorState.classList.toggle("hidden", state !== "error");
  result.classList.toggle("hidden", state !== "result");
  submitButton.disabled = isLoading;
  submitButton.querySelector("span").textContent = isLoading ? "检索中..." : "Ask";
}

function renderResult(data) {
  answerEl.textContent = repairText(data.answer || "No answer returned.");
  renderRoute(data.route || {}, data.seed_entities || []);
  renderCitations(data.citations || []);
  renderContexts(data.retrieved_contexts || []);
}

function renderRoute(route, seedEntities) {
  routePills.innerHTML = "";
  const pills = [
    ["route", route.query_type || "unknown", true],
    ["episodic", route.use_episodic ? "episodic on" : "episodic off", route.use_episodic],
    ["semantic", route.use_semantic ? "semantic on" : "semantic off", route.use_semantic],
  ];

  if (seedEntities.length) {
    pills.push(["entities", `${seedEntities.length} entities`, true]);
  }

  pills.forEach(([, label, active]) => {
    const pill = document.createElement("span");
    pill.className = `pill${active ? " on" : ""}`;
    pill.textContent = label;
    routePills.appendChild(pill);
  });
}

function renderCitations(citations) {
  citationCount.textContent = String(citations.length);
  citationsEl.innerHTML = "";

  if (!citations.length) {
    citationsEl.appendChild(emptyLine("No citations returned."));
    return;
  }

  citations.forEach((citation) => {
    const item = document.createElement("div");
    item.className = "citation";
    item.innerHTML = `
      <div class="citation-ref">
        <strong>${escapeHtml(repairText(citation.source_ref || "Unknown source"))}</strong>
      </div>
      <p>${escapeHtml(repairText(citation.evidence || ""))}</p>
    `;
    citationsEl.appendChild(item);
  });
}

function renderContexts(contexts) {
  contextCount.textContent = String(contexts.length);
  contextsEl.innerHTML = "";

  if (!contexts.length) {
    contextsEl.appendChild(emptyLine("No contexts returned."));
    return;
  }

  contexts.forEach((context, index) => {
    const isSemantic = context.memory_type === "semantic";
    const isRaw = context.memory_type === "raw";
    const title = isSemantic
      ? `${context.subject || ""} --${context.predicate || ""}--> ${context.object || ""}`
      : isRaw
        ? context.id || "raw chunk"
        : context.unit_id || "episodic unit";
    const ref = isSemantic ? normalizeRefs(context.source_refs) : context.source_ref;
    const body = isSemantic ? context.evidence : context.text;
    const typeClass = isSemantic ? "semantic" : isRaw ? "raw" : "episodic";

    const item = document.createElement("div");
    item.className = "context";
    item.innerHTML = `
      <div class="context-head">
        <div>
          <strong>${index + 1}. ${escapeHtml(repairText(title))}</strong>
          <div class="context-meta">${escapeHtml(repairText(ref || "No source"))} · score ${formatScore(context.score)}</div>
        </div>
        <span class="context-type ${typeClass}">${escapeHtml(context.memory_type || "unknown")}</span>
      </div>
      <p>${escapeHtml(compact(repairText(body || "No evidence text."), 520))}</p>
    `;
    contextsEl.appendChild(item);
  });
}

function emptyLine(text) {
  const item = document.createElement("div");
  item.className = "citation";
  item.innerHTML = `<p>${escapeHtml(text)}</p>`;
  return item;
}

function normalizeRefs(value) {
  if (!value) return "";
  if (Array.isArray(value)) return value.join("、");
  if (typeof value !== "string") return String(value);
  try {
    const parsed = JSON.parse(value);
    return Array.isArray(parsed) ? parsed.join("、") : String(parsed);
  } catch {
    return value;
  }
}

function formatScore(score) {
  if (typeof score !== "number") return "0.000";
  return score.toFixed(3);
}

function compact(value, limit) {
  const text = String(value).replace(/\s+/g, " ").trim();
  if (text.length <= limit) return text;
  return `${text.slice(0, limit)}...`;
}

function repairText(value) {
  const text = String(value ?? "");
  const unicodeFixed = text.replace(/\\u([0-9a-fA-F]{4})/g, (_, hex) =>
    String.fromCharCode(parseInt(hex, 16))
  );
  const latinFixed = repairLatin1Mojibake(unicodeFixed);
  return scoreText(latinFixed) > scoreText(unicodeFixed) ? latinFixed : unicodeFixed;
}

function repairLatin1Mojibake(text) {
  try {
    const bytes = Uint8Array.from(text, (char) => char.charCodeAt(0));
    return new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    return text;
  }
}

function scoreText(text) {
  const cjk = [...text].filter((char) => char >= "\u4e00" && char <= "\u9fff").length;
  const bad = [...text].filter((char) => "ÃÂâåæçèéêäöüï½¾¼‰".includes(char)).length;
  return cjk - bad * 4;
}

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}
