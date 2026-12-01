"use strict";

const fields = { screw_count: "Vida sayısı", label: "Etiket" };
const reviewLabels = { approve: "Bulgu onaylandı", reject: "Bulgu reddedildi", correct: "Uzman düzeltmesi" };
const get = (id) => document.getElementById(id);
const caseSelect = get("case");
let loadVersion = 0;

function node(tag, text, classes = "") {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  element.className = classes;
  return element;
}

function showValue(value) {
  return value === null ? "Belirsiz" : String(value);
}

async function request(url, body) {
  const options = body === undefined ? {} : {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
  const reply = await fetch(url, options);
  const result = await reply.json();
  if (!reply.ok) throw new Error(result.error || "İstek tamamlanamadı.");
  return result;
}

function renderPhoto(photo, query) {
  const stage = get("photo-stage");
  const status = get("photo-status");
  const oldImage = get("photo");
  const overlay = get("regions");
  const img = node("img");
  img.id = "photo";
  img.alt = "İncelenen montaj parçası";
  stage.hidden = true;
  overlay.replaceChildren();
  oldImage.replaceWith(img);
  get("photo-name").textContent = photo.image;
  status.textContent = "Fotoğraf yükleniyor…";

  img.addEventListener("load", () => {
    if (!img.isConnected) return;
    const boxes = photo.screw_regions.map((coords) => [coords, "screw"]);
    if (photo.label_region) boxes.push([photo.label_region, "label"]);
    for (const [[x, y, width, height], type] of boxes) {
      const region = node("span", undefined, "region " + type);
      region.style.left = 100 * x / img.naturalWidth + "%";
      region.style.top = 100 * y / img.naturalHeight + "%";
      region.style.width = 100 * width / img.naturalWidth + "%";
      region.style.height = 100 * height / img.naturalHeight + "%";
      overlay.append(region);
    }
    const labelStatus = photo.label_region ? "1 etiket bölgesi" : "Etiket bölgesi yok";
    status.textContent = photo.screw_regions.length + " vida bölgesi · " + labelStatus;
    stage.hidden = false;
  });
  img.addEventListener("error", () => {
    if (img.isConnected) status.textContent = "Fotoğraf dosyası yüklenemedi.";
  });
  img.src = "/api/image?" + query;
}

function renderFinding(finding, existing, comparisonId, query) {
  const field = fields[finding.id];
  const card = node("article", undefined, "finding");
  const heading = node("div", undefined, "finding-heading");
  heading.append(
    node("h3", field),
    node("span", finding.status === "mismatch" ? "Çelişki" : "Belirsiz", "badge " + finding.status),
  );
  const actions = node("div", undefined, "actions");
  const correction = node("form", undefined, "correction");
  correction.hidden = true;
  const feedback = node("p", "", "feedback meta saved");
  feedback.setAttribute("role", "status");

  function showReview(review) {
    feedback.classList.remove("error");
    feedback.textContent = review.action === "correct"
      ? reviewLabels.correct + " · " + showValue(review.corrected_observed)
      : reviewLabels[review.action];
  }
  if (existing) showReview(existing);

  async function save(action, value) {
    const controls = card.querySelectorAll("button, input");
    controls.forEach((control) => { control.disabled = true; });
    try {
      const result = await request("/api/review?" + query, {
        comparison_id: comparisonId,
        finding_id: finding.id,
        action,
        ...(action === "correct" ? { corrected_observed: value } : {}),
      });
      showReview(result);
      if (!correction.hidden) {
        correction.hidden = true;
        toggle.setAttribute("aria-expanded", "false");
        toggle.focus();
      }
    } catch (error) {
      feedback.classList.add("error");
      feedback.textContent = error.message;
    } finally {
      controls.forEach((control) => { control.disabled = false; });
      if (action === "correct" && correction.hidden) toggle.focus();
    }
  }

  for (const [action, text] of [["approve", "Bulguyu onayla"], ["reject", "Bulguyu reddet"]]) {
    const button = node("button", text);
    button.type = "button";
    button.addEventListener("click", () => save(action));
    actions.append(button);
  }

  const toggle = node("button", "Değeri düzelt", "primary");
  toggle.type = "button";
  correction.id = "correct-" + finding.id;
  toggle.setAttribute("aria-controls", correction.id);
  toggle.setAttribute("aria-expanded", "false");
  actions.append(toggle);
  const input = node("input");
  input.id = "value-" + finding.id;
  const isCount = finding.id === "screw_count";
  input.type = isCount ? "number" : "text";
  if (isCount) {
    input.min = "0";
    input.step = "1";
    input.max = String(Number.MAX_SAFE_INTEGER);
  }
  input.required = true;
  input.value = existing?.corrected_observed ?? finding.observed ?? "";
  const label = node("label", "Düzeltilmiş " + field.toLocaleLowerCase("tr"));
  label.htmlFor = input.id;
  const submit = node("button", "Kaydet", "primary");
  submit.type = "submit";
  const row = node("div", undefined, "correction-row");
  row.append(input, submit);
  correction.append(label, row);
  toggle.addEventListener("click", () => {
    correction.hidden = !correction.hidden;
    toggle.setAttribute("aria-expanded", String(!correction.hidden));
    if (!correction.hidden) input.focus();
  });
  correction.addEventListener("submit", (event) => {
    event.preventDefault();
    save("correct", isCount ? input.valueAsNumber : input.value);
  });

  card.append(heading, node("p", finding.message, "finding-message"));
  if (finding.status === "needs_review") {
    card.append(node("p",
      "Beklenen " + showValue(finding.expected) + " · Gözlenen " + showValue(finding.observed), "field-values"));
  }
  const formDecision = finding.form_decision ?? "Belirtilmemiş";
  card.append(node("p", "Form kararı · " + formDecision, "field-values"), actions, correction, feedback);
  return card;
}

function render(result, query) {
  get("product").textContent = result.product_code;
  get("revision").textContent = "Revizyon " + (result.revision ?? "bilinmiyor");
  const { spec, form, photo } = result.evidence;
  get("spec-source").textContent = spec.file + " · Sayfa " + spec.page;
  get("form-source").textContent = form.file + " · Satır " + form.row;
  get("spec-quote").textContent = "“" + spec.quote + "”";
  get("form-quote").textContent = "“" + form.quote + "”";
  get("form-decision").textContent = result.form_decision ?? "Belirtilmemiş";

  const list = get("finding-list");
  list.replaceChildren();
  const mismatches = result.findings.filter((finding) => finding.status === "mismatch").length;
  const uncertain = result.findings.length - mismatches;
  get("summary").textContent = mismatches + " çelişki" + (uncertain ? " · " + uncertain + " inceleme" : "");
  if (!result.findings.length) {
    const match = node("article", undefined, "finding");
    match.append(node("h3", "Çelişki bulunmadı"));
    list.append(match);
  }
  for (const [key, field] of Object.entries(fields)) {
    const finding = result.findings.find((item) => item.id === key);
    if (finding) {
      list.append(renderFinding(finding, result.reviews[key], result.comparison_id, query));
    } else {
      const parent = result.findings.length ? node("article", undefined, "finding") : list.firstElementChild;
      parent.append(node("p", field + " · Beklenen " + showValue(result.expected[key]) +
        " · Gözlenen " + showValue(result.observed[key]), "field-values"));
      if (result.findings.length) list.append(parent);
    }
  }
  renderPhoto(photo, query);
}

function showError(error) {
  get("error").textContent = error.message;
  get("error").hidden = false;
}

async function loadCase() {
  const current = ++loadVersion;
  const query = new URLSearchParams({ case: caseSelect.value });
  get("content").hidden = true;
  get("error").hidden = true;
  get("product").textContent = "Montaj incelemesi";
  get("revision").textContent = "";
  try {
    const result = await request("/api/case?" + query);
    if (current !== loadVersion) return;
    render(result, query);
    get("content").hidden = false;
  } catch (error) {
    if (current === loadVersion) showError(error);
  }
}

async function start() {
  try {
    const settings = await request("/api/cases");
    get("mode").hidden = !settings.demo;
    get("sample-controls").hidden = !settings.demo;
    if (!settings.demo) caseSelect.replaceChildren(new Option("Dosyadan", settings.cases[0]));
    caseSelect.addEventListener("change", loadCase);
    await loadCase();
  } catch (error) {
    showError(error);
  }
}

start();
