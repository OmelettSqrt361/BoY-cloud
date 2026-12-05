(() => {
  "use strict";

  const CONFIG_URL = "./config.json";
  const IMAGE_EXTENSIONS = /\.(avif|gif|jpe?g|png|svg|webp)$/i;
  const state = {
    config: null,
    files: [],
    cards: [],
    filteredCards: [],
    headers: [],
    filterDefinitions: [],
    selectedCard: null,
    selectedArtworkIndex: 0
  };

  const el = {};
  document.addEventListener("DOMContentLoaded", init);

  async function init() {
    [
      "repoLink", "cardCount", "searchInput", "dynamicFilters", "sortSelect", "clearFilters",
      "statusLine", "cardList", "emptyState", "detailDialog", "detailId",
      "detailTitle", "closeDetail", "detailMainArt", "openArtwork",
      "alternateArtworks", "thumbnailStrip", "detailFields",
      "artworkDialog", "artworkCaption", "closeArtwork", "openOriginal",
      "largeArtwork", "previousArtwork", "nextArtwork", "artworkIndex"
    ].forEach(id => { el[id] = document.getElementById(id); });

    bindEvents();
    try {
      state.config = await fetchJson(CONFIG_URL);
      setRepositoryLink();
      setStatus("Reading the repository file list…");
      const tree = await fetchRepositoryTree();
      state.files = tree.filter(item => item.type === "blob").map(item => item.path);
      const workbookPath = findWorkbookPath(state.files);
      if (!workbookPath) {
        throw new Error(`Could not find ${state.config.workbook.filename}. Set workbook.path in docs/config.json if the file is in a known location.`);
      }
      setStatus(`Loading ${workbookPath}…`);
      const workbook = await loadWorkbook(workbookPath);
      state.headers = workbook.headers;
      state.cards = workbook.rows.map((row, index) => buildCard(row, index, workbook.headers)).filter(Boolean);
      if (!state.cards.length) throw new Error("The workbook was found, but no card rows could be read. Check the header row and the card-name column.");
      populateFilters();
      enableControls();
      renderCards();
      const artworkCount = state.cards.reduce((total, card) => total + card.artworks.length, 0);
      setStatus(`${state.cards.length} cards loaded from “${workbook.sheetName}” · ${state.filterDefinitions.length} filters from the spreadsheet · ${artworkCount} matching artwork files found`);
    } catch (error) {
      console.error(error);
      setStatus(error.message || "Something went wrong while loading the catalogue.", true);
      el.cardCount.textContent = "Catalogue unavailable";
      el.cardList.replaceChildren();
      el.emptyState.hidden = false;
      el.emptyState.querySelector(".empty-title").textContent = "Could not load the card catalogue";
      el.emptyState.querySelector("p:last-child").textContent = `${error.message || "Unknown error"} Check the repository settings or docs/config.json.`;
    }
  }

  function bindEvents() {
    el.searchInput.addEventListener("input", renderCards);
    el.dynamicFilters.addEventListener("change", renderCards);
    el.dynamicFilters.addEventListener("input", event => {
      if (event.target.matches("input[type=number]")) renderCards();
    });
    el.sortSelect.addEventListener("change", renderCards);
    el.clearFilters.addEventListener("click", () => {
      el.searchInput.value = "";
      el.sortSelect.value = "name-asc";
      el.dynamicFilters.querySelectorAll("select, input").forEach(control => { control.value = ""; });
      renderCards();
    });
    el.closeDetail.addEventListener("click", () => el.detailDialog.close());
    el.detailDialog.addEventListener("click", event => {
      if (event.target === el.detailDialog) el.detailDialog.close();
    });
    el.openArtwork.addEventListener("click", () => openArtworkViewer(state.selectedArtworkIndex));
    el.closeArtwork.addEventListener("click", () => el.artworkDialog.close());
    el.artworkDialog.addEventListener("click", event => {
      if (event.target === el.artworkDialog) el.artworkDialog.close();
    });
    el.previousArtwork.addEventListener("click", () => changeArtwork(-1));
    el.nextArtwork.addEventListener("click", () => changeArtwork(1));
    document.addEventListener("keydown", event => {
      if (!el.artworkDialog.open) return;
      if (event.key === "ArrowLeft") changeArtwork(-1);
      if (event.key === "ArrowRight") changeArtwork(1);
    });
  }

  async function fetchJson(url) {
    const response = await fetch(url, { cache: "no-store" });
    if (!response.ok) throw new Error(`Could not load ${url} (${response.status}).`);
    return response.json();
  }

  function setRepositoryLink() {
    const { owner, name, branch } = state.config.repository;
    el.repoLink.href = `https://github.com/${owner}/${name}/tree/${encodeURIComponent(branch)}`;
  }

  async function fetchRepositoryTree() {
    const { owner, name, branch } = state.config.repository;
    const url = `https://api.github.com/repos/${encodeURIComponent(owner)}/${encodeURIComponent(name)}/git/trees/${encodeURIComponent(branch)}?recursive=1`;
    const response = await fetch(url, { headers: { Accept: "application/vnd.github+json" } });
    if (!response.ok) {
      if (response.status === 403 || response.status === 429) {
        throw new Error("GitHub's unauthenticated API rate limit has been reached. Try again later, or set a generated file list in docs/config.json.");
      }
      if (response.status === 404) throw new Error("GitHub could not find this repository or branch. Check that the repository is public and the owner, repository name, and branch in docs/config.json are correct.");
      throw new Error(`GitHub could not return the repository file list (${response.status}). Check the repository name and branch in docs/config.json.`);
    }
    const data = await response.json();
    if (!Array.isArray(data.tree)) throw new Error("GitHub returned an unexpected repository file list.");
    if (data.truncated) console.warn("The GitHub repository tree was truncated; some files may be omitted.");
    return data.tree;
  }

  function findWorkbookPath(paths) {
    const workbookConfig = state.config.workbook || {};
    if (workbookConfig.path) return workbookConfig.path.replace(/^\//, "");
    const filename = String(workbookConfig.filename || "MainTable.xlsx").toLowerCase();
    return paths.find(path => path.split("/").pop().toLowerCase() === filename) || null;
  }

  async function loadWorkbook(path) {
    if (!window.XLSX) throw new Error("The spreadsheet reader did not load. Check your internet connection and reload the page.");
    const { owner, name, branch } = state.config.repository;
    const url = `https://raw.githubusercontent.com/${encodeURIComponent(owner)}/${encodeURIComponent(name)}/${encodeURIComponent(branch)}/${path.split("/").map(encodeURIComponent).join("/")}`;
    const response = await fetch(url);
    if (!response.ok) throw new Error(`Could not download ${path} (${response.status}).`);
    const bytes = await response.arrayBuffer();
    const workbook = window.XLSX.read(bytes, { type: "array", cellDates: true });
    const preferred = String(state.config.workbook.preferredSheet || "").toLowerCase();
    const sheets = workbook.SheetNames.map(sheetName => {
      const sheet = workbook.Sheets[sheetName];
      const matrix = window.XLSX.utils.sheet_to_json(sheet, { header: 1, defval: "", raw: false });
      return { sheetName, matrix, preferred: sheetName.toLowerCase() === preferred };
    }).sort((a, b) => Number(b.preferred) - Number(a.preferred));

    let best = null;
    for (const sheet of sheets) {
      const result = extractTable(sheet.matrix);
      if (!result) continue;
      const score = result.rows.length + (sheet.preferred ? 100000 : 0);
      if (!best || score > best.score) best = { ...result, sheetName: sheet.sheetName, score };
    }
    if (!best) throw new Error("No usable card table was found. The table needs a header row and a column identifying each card by name or title.");
    return best;
  }

  function extractTable(matrix) {
    if (!Array.isArray(matrix) || !matrix.length) return null;
    let headerIndex = -1;
    let bestHeaderScore = -1;
    const aliases = state.config.fieldAliases || {};
    const nameAliases = (aliases.name || []).map(normalizeHeader);
    const idAliases = (aliases.id || []).map(normalizeHeader);
    for (let i = 0; i < Math.min(matrix.length, 40); i++) {
      const values = (matrix[i] || []).map(normalizeHeader);
      const hasName = values.some(value => nameAliases.includes(value) || looksLikeNameHeader(value));
      const hasId = values.some(value => idAliases.includes(value));
      const nonEmpty = values.filter(Boolean).length;
      const score = (hasName ? 100 : 0) + (hasId ? 12 : 0) + Math.min(nonEmpty, 12);
      if (hasName && score > bestHeaderScore) {
        bestHeaderScore = score;
        headerIndex = i;
      }
    }
    if (headerIndex < 0) return null;
    const headers = (matrix[headerIndex] || []).map((value, index) => String(value || "").trim() || `Column ${index + 1}`);
    const rows = [];
    for (let i = headerIndex + 1; i < matrix.length; i++) {
      const values = matrix[i] || [];
      if (!values.some(value => String(value ?? "").trim())) continue;
      const row = {};
      headers.forEach((header, index) => {
        const value = values[index];
        if (value !== undefined && value !== null && String(value).trim() !== "") row[header] = String(value).trim();
      });
      rows.push(row);
    }
    return { headers, rows };
  }

  function buildCard(row, index) {
    const keys = Object.keys(row);
    const nameKey = findAliasKey(keys, "name") || keys.find(looksLikeNameHeader) || "";
    const name = nameKey ? row[nameKey] : "";
    if (!name) return null;
    const idKey = findAliasKey(keys, "id");
    const id = (idKey && row[idKey]) || String(index + 1);
    const artworkKey = findAliasKey(keys, "artwork");
    const artworks = findArtworkFiles({ name, id, artworkValue: artworkKey ? row[artworkKey] : "" });
    return {
      key: `${normalizeSlug(id)}-${index}`,
      id,
      idKey,
      name,
      nameKey,
      row,
      artworks
    };
  }

  function findAliasKey(keys, aliasGroup) {
    const aliases = (state.config.fieldAliases?.[aliasGroup] || []).map(normalizeHeader);
    return keys.find(key => aliases.includes(normalizeHeader(key))) || null;
  }

  function findArtworkFiles({ name, id, artworkValue }) {
    const roots = (state.config.assetRoots || []).map(root => root.toLowerCase().replace(/^\//, ""));
    const candidates = state.files.filter(path => IMAGE_EXTENSIONS.test(path) && roots.some(root => path.toLowerCase().startsWith(root)));
    const byPath = new Map(candidates.map(path => [path, { path, score: 0 }]));

    for (const item of parseArtworkField(artworkValue)) {
      const explicit = /^https?:\/\//i.test(item) ? item : resolveRepoPath(item, candidates);
      if (explicit) byPath.set(explicit, { path: explicit, score: 1000 });
    }

    const nameSlug = normalizeSlug(name);
    const idSlug = normalizeSlug(id);
    candidates.forEach(path => {
      const filename = path.split("/").pop().replace(IMAGE_EXTENSIONS, "");
      const stem = normalizeSlug(filename);
      const pathSlug = normalizeSlug(path);
      let score = 0;
      if (nameSlug.length >= 3 && stem === nameSlug) score = Math.max(score, 120);
      else if (nameSlug.length >= 4 && (stem.startsWith(nameSlug) || pathSlug.includes(`-${nameSlug}-`))) score = Math.max(score, 85);
      else if (nameSlug.length >= 5 && containsWholeSlug(stem, nameSlug)) score = Math.max(score, 68);
      if (idSlug.length >= 2 && stem === idSlug) score = Math.max(score, 115);
      else if (idSlug.length >= 3 && new RegExp(`(^|-)${escapeRegExp(idSlug)}(-|$)`).test(stem)) score = Math.max(score, 72);
      if (score > 0) {
        const existing = byPath.get(path);
        byPath.set(path, { path, score: Math.max(score, existing?.score || 0) });
      }
    });

    return [...byPath.values()]
      .filter(item => item.score >= 50)
      .sort((a, b) => b.score - a.score || a.path.localeCompare(b.path))
      .map(item => item.path);
  }

  function parseArtworkField(value) {
    if (!value) return [];
    return String(value).split(/[\n;|]/).map(part => part.trim()).filter(Boolean);
  }

  function resolveRepoPath(value, candidates) {
    const cleaned = decodeURIComponent(value).replace(/\\/g, "/").replace(/^\.\//, "").replace(/^\//, "");
    if (/^https?:\/\//i.test(cleaned)) return cleaned;
    const exact = candidates.find(path => path.toLowerCase() === cleaned.toLowerCase());
    if (exact) return exact;
    return candidates.find(path => path.toLowerCase().endsWith(`/${cleaned.toLowerCase()}`)) || null;
  }

  function populateFilters() {
    el.dynamicFilters.replaceChildren();
    state.filterDefinitions = buildFilterDefinitions();
    state.filterDefinitions.forEach((definition, index) => {
      const label = document.createElement("label");
      label.className = "filter-field dynamic-filter";
      const caption = document.createElement("span");
      caption.textContent = definition.label;
      label.append(caption);

      if (definition.type === "select") {
        const select = document.createElement("select");
        select.dataset.filterKey = definition.key;
        select.setAttribute("aria-label", `Filter by ${definition.label}`);
        const all = document.createElement("option");
        all.value = "";
        all.textContent = `All ${definition.label.toLowerCase()}`;
        select.append(all);
        definition.values.forEach(value => {
          const option = document.createElement("option");
          option.value = value;
          option.textContent = value;
          select.append(option);
        });
        label.append(select);
      } else {
        const range = document.createElement("span");
        range.className = "number-range";
        const min = document.createElement("input");
        min.type = "number";
        min.step = "any";
        min.placeholder = String(definition.min);
        min.dataset.filterKey = definition.key;
        min.dataset.rangeEnd = "min";
        min.setAttribute("aria-label", `${definition.label} minimum`);
        const max = document.createElement("input");
        max.type = "number";
        max.step = "any";
        max.placeholder = String(definition.max);
        max.dataset.filterKey = definition.key;
        max.dataset.rangeEnd = "max";
        max.setAttribute("aria-label", `${definition.label} maximum`);
        range.append(min, max);
        label.append(range);
      }
      el.dynamicFilters.append(label);
    });
  }

  function buildFilterDefinitions() {
    const skipKeys = new Set([
      findAliasKey(state.headers, "name") || state.headers.find(looksLikeNameHeader),
      findAliasKey(state.headers, "id"),
      findAliasKey(state.headers, "artwork")
    ].filter(Boolean));
    const definitions = [];
    for (const header of state.headers) {
      if (skipKeys.has(header)) continue;
      const values = state.cards.map(card => card.row[header]).filter(value => value !== undefined && value !== "");
      if (values.length < 2) continue;
      const numericValues = values.map(parseNumericValue);
      const numericCount = numericValues.filter(value => value !== null).length;
      const unique = [...new Set(values)];
      if (numericCount >= 5 && numericCount / values.length >= 0.82 && new Set(numericValues.filter(value => value !== null)).size >= 5) {
        const nums = numericValues.filter(value => value !== null);
        definitions.push({ key: header, label: header, type: "range", min: Math.min(...nums), max: Math.max(...nums) });
      } else if (unique.length >= 2 && unique.length <= 32 && unique.every(value => value.length <= 65)) {
        definitions.push({ key: header, label: header, type: "select", values: unique.sort((a, b) => a.localeCompare(b, undefined, { numeric: true, sensitivity: "base" })) });
      }
    }
    return definitions;
  }

  function parseNumericValue(value) {
    if (value === null || value === undefined || String(value).trim() === "") return null;
    const cleaned = String(value).trim().replace(/,/g, "");
    if (!/^-?\d+(?:\.\d+)?$/.test(cleaned)) return null;
    const number = Number(cleaned);
    return Number.isFinite(number) ? number : null;
  }

  function enableControls() {
    [el.searchInput, el.sortSelect, el.clearFilters].forEach(control => { control.disabled = false; });
    el.dynamicFilters.querySelectorAll("select, input").forEach(control => { control.disabled = false; });
  }

  function renderCards() {
    if (!state.cards.length) return;
    const query = el.searchInput.value.trim().toLowerCase();
    const sort = el.sortSelect.value;
    let cards = state.cards.filter(card => {
      for (const definition of state.filterDefinitions) {
        if (definition.type === "select") {
          const control = [...el.dynamicFilters.querySelectorAll("select[data-filter-key]")].find(item => item.dataset.filterKey === definition.key);
          const selected = control?.value || "";
          if (selected && card.row[definition.key] !== selected) return false;
        } else {
          const rangeControls = [...el.dynamicFilters.querySelectorAll("input[data-filter-key]")].filter(item => item.dataset.filterKey === definition.key);
          const minControl = rangeControls.find(item => item.dataset.rangeEnd === "min");
          const maxControl = rangeControls.find(item => item.dataset.rangeEnd === "max");
          const value = parseNumericValue(card.row[definition.key]);
          const min = minControl?.value === "" ? null : Number(minControl?.value);
          const max = maxControl?.value === "" ? null : Number(maxControl?.value);
          if (min !== null && Number.isFinite(min) && (value === null || value < min)) return false;
          if (max !== null && Number.isFinite(max) && (value === null || value > max)) return false;
        }
      }
      if (!query) return true;
      return Object.values(card.row).some(value => String(value).toLowerCase().includes(query));
    });
    cards.sort((a, b) => {
      if (sort === "name-desc") return b.name.localeCompare(a.name);
      if (sort === "id-asc") return compareIds(a.id, b.id);
      if (sort === "id-desc") return compareIds(b.id, a.id);
      return a.name.localeCompare(b.name);
    });
    state.filteredCards = cards;
    el.cardList.replaceChildren(...cards.map(createCardRow));
    el.emptyState.hidden = cards.length > 0;
    el.cardCount.textContent = `${cards.length.toLocaleString()} of ${state.cards.length.toLocaleString()} cards`;
    if (cards.length) setStatus(`${cards.length.toLocaleString()} cards shown`);
    else setStatus("No cards match the current search and filters.");
  }

  function compareIds(a, b) {
    return String(a).localeCompare(String(b), undefined, { numeric: true, sensitivity: "base" });
  }

  function createCardRow(card) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "card-row";
    button.setAttribute("aria-label", `View ${card.name}`);
    const thumb = document.createElement("span");
    thumb.className = "card-thumb";
    if (card.artworks.length) {
      const image = document.createElement("img");
      image.src = fileUrl(card.artworks[0]);
      image.alt = "";
      image.loading = "lazy";
      image.onerror = () => { thumb.textContent = "No image"; };
      thumb.append(image);
    } else {
      thumb.textContent = "No image";
    }
    const main = document.createElement("span");
    main.className = "card-row-main";
    const title = document.createElement("span");
    title.className = "card-row-title";
    title.textContent = card.name;
    const subtitle = document.createElement("span");
    subtitle.className = "card-row-subtitle";
    subtitle.textContent = card.idKey ? `${card.idKey}: ${card.id}` : "";
    main.append(title, subtitle);
    const tags = document.createElement("span");
    tags.className = "card-row-tags";
    state.filterDefinitions.filter(item => item.type === "select" && card.row[item.key]).slice(0, 3).forEach(definition => {
      const tag = document.createElement("span");
      tag.className = "tag";
      tag.textContent = `${definition.label}: ${card.row[definition.key]}`;
      tags.append(tag);
    });
    const arrow = document.createElement("span");
    arrow.className = "row-arrow";
    arrow.setAttribute("aria-hidden", "true");
    arrow.textContent = "›";
    button.append(thumb, main, tags, arrow);
    button.addEventListener("click", () => openCardDetails(card));
    return button;
  }

  function openCardDetails(card) {
    state.selectedCard = card;
    state.selectedArtworkIndex = 0;
    el.detailId.textContent = card.idKey ? `${card.idKey}: ${card.id}` : `CARD ${card.id}`;
    el.detailTitle.textContent = card.name;
    renderDetailArtwork(card);
    renderDetailFields(card);
    if (!el.detailDialog.open) el.detailDialog.showModal();
  }

  function renderDetailArtwork(card) {
    el.detailMainArt.replaceChildren();
    el.thumbnailStrip.replaceChildren();
    if (!card.artworks.length) {
      const placeholder = document.createElement("div");
      placeholder.className = "art-placeholder";
      placeholder.textContent = "No matching artwork found in the configured asset folders.";
      el.detailMainArt.append(placeholder);
      el.openArtwork.hidden = true;
      el.alternateArtworks.hidden = true;
      return;
    }
    const mainImage = document.createElement("img");
    mainImage.src = fileUrl(card.artworks[0]);
    mainImage.alt = `${card.name} artwork`;
    mainImage.onerror = () => {
      el.detailMainArt.replaceChildren();
      const placeholder = document.createElement("div");
      placeholder.className = "art-placeholder";
      placeholder.textContent = "The artwork file could not be loaded.";
      el.detailMainArt.append(placeholder);
    };
    el.detailMainArt.append(mainImage);
    el.openArtwork.hidden = false;
    el.alternateArtworks.hidden = card.artworks.length < 2;
    card.artworks.forEach((path, index) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = `art-thumb-button${index === 0 ? " active" : ""}`;
      button.setAttribute("aria-label", `View artwork ${index + 1}`);
      const image = document.createElement("img");
      image.src = fileUrl(path);
      image.alt = "";
      image.loading = "lazy";
      button.append(image);
      button.addEventListener("click", () => {
        state.selectedArtworkIndex = index;
        mainImage.src = fileUrl(path);
        mainImage.alt = `${card.name} artwork ${index + 1}`;
        el.thumbnailStrip.querySelectorAll("button").forEach((item, itemIndex) => item.classList.toggle("active", itemIndex === index));
      });
      el.thumbnailStrip.append(button);
    });
  }

  function renderDetailFields(card) {
    el.detailFields.replaceChildren();
    state.headers.forEach(key => {
      const value = card.row[key];
      if (value === undefined || value === "" || key === card.nameKey) return;
      const row = document.createElement("div");
      row.className = "detail-field";
      const label = document.createElement("div");
      label.className = "detail-field-name";
      label.textContent = key;
      const content = document.createElement("div");
      content.className = "detail-field-value";
      content.textContent = value;
      row.append(label, content);
      el.detailFields.append(row);
    });
  }

  function openArtworkViewer(index) {
    const card = state.selectedCard;
    if (!card || !card.artworks.length) return;
    state.selectedArtworkIndex = Math.max(0, Math.min(index, card.artworks.length - 1));
    renderArtworkViewer();
    if (!el.artworkDialog.open) el.artworkDialog.showModal();
  }

  function changeArtwork(direction) {
    const card = state.selectedCard;
    if (!card || card.artworks.length < 2) return;
    state.selectedArtworkIndex = (state.selectedArtworkIndex + direction + card.artworks.length) % card.artworks.length;
    renderArtworkViewer();
  }

  function renderArtworkViewer() {
    const card = state.selectedCard;
    const path = card.artworks[state.selectedArtworkIndex];
    const url = fileUrl(path);
    el.largeArtwork.src = url;
    el.largeArtwork.alt = `${card.name} artwork ${state.selectedArtworkIndex + 1}`;
    el.artworkCaption.textContent = `${card.name} · ${path.split("/").pop()}`;
    el.openOriginal.href = url;
    el.artworkIndex.textContent = `${state.selectedArtworkIndex + 1} / ${card.artworks.length}`;
    el.previousArtwork.disabled = card.artworks.length < 2;
    el.nextArtwork.disabled = card.artworks.length < 2;
  }

  function fileUrl(path) {
    if (/^https?:\/\//i.test(path)) return path;
    const { owner, name, branch } = state.config.repository;
    return `https://raw.githubusercontent.com/${encodeURIComponent(owner)}/${encodeURIComponent(name)}/${encodeURIComponent(branch)}/${path.split("/").map(encodeURIComponent).join("/")}`;
  }

  function normalizeHeader(value) {
    return String(value || "").toLowerCase().trim().replace(/[_-]+/g, " ").replace(/\s+/g, " ");
  }

  function looksLikeNameHeader(value) {
    const header = normalizeHeader(value);
    return /(^|\b)(card\s*)?(name|title)(\b|$)/.test(header) || /^(card|character|unit)\s*(name|title)?$/i.test(header);
  }

  function normalizeSlug(value) {
    return String(value || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  }

  function containsWholeSlug(haystack, needle) {
    return (`-${haystack}-`).includes(`-${needle}-`);
  }

  function escapeRegExp(value) {
    return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  }

  function setStatus(message, isError = false) {
    el.statusLine.textContent = message;
    el.statusLine.classList.toggle("error", isError);
  }
})();
