(() => {
  "use strict";

  const CONFIG_URL = "./config.json";
  const IMAGE_EXTENSIONS = /\.(avif|gif|jpe?g|png|svg|webp)$/i;
  const state = {
    config: null,
    files: [],
    cards: [],
    filteredCards: [],
    selectedCard: null,
    selectedArtworkIndex: 0
  };

  const el = {};
  document.addEventListener("DOMContentLoaded", init);

  async function init() {
    [
      "repoLink", "cardCount", "searchInput", "typeFilterWrap", "typeFilter",
      "factionFilterWrap", "factionFilter", "sortSelect", "clearFilters",
      "statusLine", "cardList", "emptyState", "detailDialog", "detailId",
      "detailTitle", "closeDetail", "detailMainArt", "openArtwork",
      "alternateArtworks", "thumbnailStrip", "detailSummary", "detailFields",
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
      state.cards = workbook.rows.map((row, index) => buildCard(row, index, workbook.headers)).filter(Boolean);
      if (!state.cards.length) throw new Error("The workbook was found, but no card rows could be read. Check the header row and the name column.");
      populateFilters();
      enableControls();
      renderCards();
      const artworkCount = state.cards.reduce((total, card) => total + card.artworks.length, 0);
      setStatus(`${state.cards.length} cards loaded · ${artworkCount} matching artwork files found`);
    } catch (error) {
      console.error(error);
      setStatus(error.message || "Something went wrong while loading the catalogue.", true);
      el.cardCount.textContent = "Catalogue unavailable";
      el.cardList.innerHTML = "";
      el.emptyState.hidden = false;
      el.emptyState.querySelector(".empty-title").textContent = "Could not load the card catalogue";
      el.emptyState.querySelector("p:last-child").textContent = `${error.message || "Unknown error"} Open the repository settings or check docs/config.json.`;
    }
  }

  function bindEvents() {
    el.searchInput.addEventListener("input", renderCards);
    el.typeFilter.addEventListener("change", renderCards);
    el.factionFilter.addEventListener("change", renderCards);
    el.sortSelect.addEventListener("change", renderCards);
    el.clearFilters.addEventListener("click", () => {
      el.searchInput.value = "";
      el.typeFilter.value = "";
      el.factionFilter.value = "";
      el.sortSelect.value = "name-asc";
      renderCards();
    });
    el.closeDetail.addEventListener("click", () => el.detailDialog.close());
    el.detailDialog.addEventListener("click", event => {
      if (event.target === el.detailDialog) el.detailDialog.close();
    });
    el.openArtwork.addEventListener("click", () => openArtworkViewer(0));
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
    if (!best) throw new Error("No usable table was found in the workbook. The first row of the card table should contain column headings, including a card name/title column.");
    return best;
  }

  function extractTable(matrix) {
    if (!Array.isArray(matrix) || !matrix.length) return null;
    let headerIndex = -1;
    let bestHeaderScore = -1;
    const aliases = state.config.fieldAliases || {};
    const nameAliases = (aliases.name || []).map(normalizeHeader);
    const idAliases = (aliases.id || []).map(normalizeHeader);
    for (let i = 0; i < Math.min(matrix.length, 30); i++) {
      const values = (matrix[i] || []).map(normalizeHeader);
      const hasName = values.some(value => nameAliases.includes(value));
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

  function buildCard(row, index, headers) {
    const keys = Object.keys(row);
    const nameKey = findAliasKey(keys, "name");
    const name = nameKey ? row[nameKey] : "";
    if (!name) return null;
    const idKey = findAliasKey(keys, "id");
    const typeKey = findAliasKey(keys, "type");
    const factionKey = findAliasKey(keys, "faction");
    const rarityKey = findAliasKey(keys, "rarity");
    const descriptionKey = findAliasKey(keys, "description");
    const artworkKey = findAliasKey(keys, "artwork");
    const id = (idKey && row[idKey]) || String(index + 1);
    const artworks = findArtworkFiles({ name, id, artworkValue: artworkKey ? row[artworkKey] : "" });
    return {
      key: `${normalizeSlug(id)}-${index}`,
      id,
      name,
      type: typeKey ? row[typeKey] : "",
      faction: factionKey ? row[factionKey] : "",
      rarity: rarityKey ? row[rarityKey] : "",
      description: descriptionKey ? row[descriptionKey] : "",
      row,
      headers,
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

  function normalizeHeader(value) {
    return String(value || "").toLowerCase().trim().replace(/[_-]+/g, " ").replace(/\s+/g, " ");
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

  function fileUrl(path) {
    if (/^https?:\/\//i.test(path)) return path;
    const { owner, name, branch } = state.config.repository;
    return `https://raw.githubusercontent.com/${encodeURIComponent(owner)}/${encodeURIComponent(name)}/${encodeURIComponent(branch)}/${path.split("/").map(encodeURIComponent).join("/")}`;
  }

  function populateFilters() {
    fillFilter(el.typeFilter, state.cards.map(card => card.type), "All types");
    fillFilter(el.factionFilter, state.cards.map(card => card.faction), "All factions");
    el.typeFilterWrap.hidden = ![...el.typeFilter.options].some(option => option.value);
    el.factionFilterWrap.hidden = ![...el.factionFilter.options].some(option => option.value);
  }

  function fillFilter(select, values, firstLabel) {
    const unique = [...new Set(values.map(value => String(value || "").trim()).filter(Boolean))].sort((a, b) => a.localeCompare(b));
    select.innerHTML = "";
    const first = document.createElement("option");
    first.value = "";
    first.textContent = firstLabel;
    select.append(first);
    unique.forEach(value => {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = value;
      select.append(option);
    });
  }

  function enableControls() {
    [el.searchInput, el.typeFilter, el.factionFilter, el.sortSelect, el.clearFilters].forEach(control => { control.disabled = false; });
  }

  function renderCards() {
    if (!state.cards.length) return;
    const query = el.searchInput.value.trim().toLowerCase();
    const type = el.typeFilter.value;
    const faction = el.factionFilter.value;
    const sort = el.sortSelect.value;
    let cards = state.cards.filter(card => {
      if (type && card.type !== type) return false;
      if (faction && card.faction !== faction) return false;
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
    else setStatus("No cards match the current filters.");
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
    subtitle.textContent = [card.id, card.description].filter(Boolean).join(" · ");
    main.append(title, subtitle);
    const tags = document.createElement("span");
    tags.className = "card-row-tags";
    [card.type, card.faction, card.rarity].filter(Boolean).slice(0, 3).forEach(value => {
      const tag = document.createElement("span");
      tag.className = "tag";
      tag.textContent = value;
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
    el.detailId.textContent = card.id ? `CARD ${card.id}` : "CARD";
    el.detailTitle.textContent = card.name;
    el.detailSummary.textContent = card.description || "No description is available for this card.";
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
        el.thumbnailStrip.querySelectorAll("button").forEach((item, itemIndex) => item.classList.toggle("active", itemIndex === index));
      });
      el.thumbnailStrip.append(button);
    });
  }

  function renderDetailFields(card) {
    el.detailFields.replaceChildren();
    const summaryKey = findAliasKey(Object.keys(card.row), "description");
    Object.entries(card.row).forEach(([key, value]) => {
      if (!String(value).trim() || key === summaryKey) return;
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

  function setStatus(message, isError = false) {
    el.statusLine.textContent = message;
    el.statusLine.classList.toggle("error", isError);
  }
})();
