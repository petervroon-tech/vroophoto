(() => {
  const MONTHS_ORDER = [
    "Januari", "Februari", "Maart", "April", "Mei", "Juni",
    "Juli", "Augustus", "September", "Oktober", "November", "December"
  ];
  const BATCH_SIZE = 40;

  const state = {
    allItems: [],
    generatedAt: null,
    filtered: [],
    visibleCount: BATCH_SIZE,
    type: "all",
    year: "all",
    month: "all",
    category: "all",
    query: "",
    modalIndex: -1,
  };

  const els = {
    searchInput: document.getElementById("search-input"),
    btnReset: document.getElementById("btn-reset-filters"),
    btnInfo: document.getElementById("btn-info"),
    btnOpenYears: document.getElementById("btn-open-years"),
    btnOpenCategories: document.getElementById("btn-open-categories"),
    labelYears: document.getElementById("label-years"),
    labelCategory: document.getElementById("label-category"),
    summary: document.getElementById("results-summary"),
    gallery: document.getElementById("gallery-container"),
    loadMoreWrap: document.getElementById("load-more-wrap"),
    btnLoadMore: document.getElementById("btn-load-more"),
    yearsModal: document.getElementById("years-modal"),
    yearsClose: document.getElementById("years-close"),
    pickerYears: document.getElementById("picker-years"),
    pickerMonths: document.getElementById("picker-months"),
    categoriesModal: document.getElementById("categories-modal"),
    categoriesClose: document.getElementById("categories-close"),
    pickerCategories: document.getElementById("picker-categories"),
    mediaModal: document.getElementById("media-modal"),
    modalClose: document.getElementById("modal-close"),
    modalTypeBadge: document.getElementById("modal-type-badge"),
    modalStage: document.getElementById("modal-media-stage"),
    modalTitle: document.getElementById("modal-title"),
    modalMeta: document.getElementById("modal-meta"),
    modalDesc: document.getElementById("modal-desc"),
    modalSourceLink: document.getElementById("modal-source-link"),
    modalPrev: document.getElementById("modal-prev"),
    modalNext: document.getElementById("modal-next"),
    infoModal: document.getElementById("info-modal"),
    infoClose: document.getElementById("info-close"),
    versionDetails: document.getElementById("version-details"),
    versionFeatures: document.getElementById("version-features"),
  };

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function countBy(items, keyFn) {
    const map = new Map();
    for (const item of items) {
      const k = keyFn(item);
      map.set(k, (map.get(k) || 0) + 1);
    }
    return map;
  }

  function renderPickerButtons(container, options, activeVal, onSelect) {
    container.innerHTML = "";
    for (const opt of options) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "pill-chip" + (String(activeVal) === String(opt.value) ? " active" : "");
      btn.innerHTML = `${escapeHtml(opt.label)} <span class="chip-count">${opt.count}</span>`;
      btn.addEventListener("click", () => onSelect(opt.value));
      container.appendChild(btn);
    }
  }

  function renderYearsAndMonthsPicker() {
    const baseItems = state.type === "all"
      ? state.allItems
      : state.allItems.filter((i) => i.type === state.type);

    // Jaren
    const yearCounts = countBy(baseItems, (i) => String(i.year));
    const years = Array.from(yearCounts.keys()).sort((a, b) => Number(b) - Number(a));
    renderPickerButtons(
      els.pickerYears,
      [{ value: "all", label: "Alle jaren", count: baseItems.length }, ...years.map((y) => ({ value: y, label: y, count: yearCounts.get(y) }))],
      state.year,
      (val) => {
        state.year = val;
        applyFilters();
        renderYearsAndMonthsPicker();
      }
    );

    // Maanden (afgestemd op gekozen jaar!)
    const yearItems = state.year === "all"
      ? baseItems
      : baseItems.filter((i) => String(i.year) === String(state.year));
    const monthCounts = countBy(yearItems, (i) => i.month_name);
    renderPickerButtons(
      els.pickerMonths,
      [
        { value: "all", label: "Alle maanden", count: yearItems.length },
        ...MONTHS_ORDER.filter((m) => monthCounts.has(m)).map((m) => ({ value: m, label: m, count: monthCounts.get(m) }))
      ],
      state.month,
      (val) => {
        state.month = val;
        applyFilters();
        renderYearsAndMonthsPicker();
      }
    );
  }

  function renderCategoriesPicker() {
    const baseItems = state.type === "all"
      ? state.allItems
      : state.allItems.filter((i) => i.type === state.type);

    const catCounts = countBy(baseItems, (i) => i.category);
    const cats = Array.from(catCounts.keys()).sort((a, b) => catCounts.get(b) - catCounts.get(a));
    renderPickerButtons(
      els.pickerCategories,
      [{ value: "all", label: "Alle categorieën", count: baseItems.length }, ...cats.map((c) => ({ value: c, label: c, count: catCounts.get(c) }))],
      state.category,
      (val) => {
        state.category = val;
        applyFilters();
        els.categoriesModal.classList.add("hidden");
      }
    );
  }

  function updateTriggerLabels() {
    // Jaren & Maanden knop
    if (state.year === "all" && state.month === "all") {
      els.labelYears.textContent = "Jaren";
      els.btnOpenYears.classList.remove("active");
    } else {
      const parts = [];
      if (state.year !== "all") parts.push(state.year);
      if (state.month !== "all") parts.push(state.month);
      els.labelYears.textContent = parts.join(" • ");
      els.btnOpenYears.classList.add("active");
    }

    // Categorie knop
    if (state.category === "all") {
      els.labelCategory.textContent = "Categorie";
      els.btnOpenCategories.classList.remove("active");
    } else {
      els.labelCategory.textContent = state.category;
      els.btnOpenCategories.classList.add("active");
    }
  }

  function applyFilters() {
    const q = state.query.trim().toLowerCase();
    state.filtered = state.allItems.filter((item) => {
      if (state.type !== "all" && item.type !== state.type) return false;
      if (state.year !== "all" && String(item.year) !== String(state.year)) return false;
      if (state.month !== "all" && item.month_name !== state.month) return false;
      if (state.category !== "all" && item.category !== state.category) return false;
      if (q) {
        const hay = `${item.title} ${item.category} ${item.source} ${item.description} ${item.date}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    state.visibleCount = BATCH_SIZE;
    const hasActiveFilter = state.type !== "all" || state.year !== "all" || state.month !== "all" || state.category !== "all" || q.length > 0;
    els.btnReset.classList.toggle("hidden", !hasActiveFilter);

    updateTriggerLabels();
    renderGallery();
  }

  function createCard(item, indexInFiltered) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "media-card";
    const isVideo = item.type === "video";
    btn.innerHTML = `
      <div class="thumb-wrap">
        <img src="${escapeHtml(item.thumb_url)}" alt="${escapeHtml(item.title)}" loading="lazy" />
        <span class="type-pill ${isVideo ? "video" : ""}">${isVideo ? "▶ Video" : "📷 Foto"}</span>
      </div>
      <div class="card-body">
        <h3 class="card-title">${escapeHtml(item.title)}</h3>
        <div class="card-meta">
          <span class="mini-pill">${escapeHtml(item.date)}</span>
          <span class="mini-pill">${escapeHtml(item.category)}</span>
        </div>
      </div>
    `;
    btn.addEventListener("click", () => openMediaModal(indexInFiltered));
    return btn;
  }

  function renderGallery() {
    const total = state.filtered.length;
    const photos = state.filtered.filter((i) => i.type === "photo").length;
    const videos = total - photos;
    els.summary.textContent = `${total} items • ${photos} foto's • ${videos} video's`;

    els.gallery.innerHTML = "";
    if (total === 0) {
      els.gallery.innerHTML = `
        <div class="loading-card glass-surface">
          <p>Geen foto's of video's gevonden voor deze selectie.</p>
        </div>
      `;
      els.loadMoreWrap.classList.add("hidden");
      return;
    }

    const slice = state.filtered.slice(0, state.visibleCount);
    const grid = document.createElement("div");
    grid.className = "media-grid";
    slice.forEach((item, idx) => grid.appendChild(createCard(item, idx)));
    els.gallery.appendChild(grid);

    els.loadMoreWrap.classList.toggle("hidden", state.visibleCount >= total);
    if (state.visibleCount < total) {
      els.btnLoadMore.textContent = `Toon meer (${total - state.visibleCount} over)`;
    }
  }

  function openMediaModal(idx) {
    if (idx < 0 || idx >= state.filtered.length) return;
    state.modalIndex = idx;
    const item = state.filtered[idx];
    const isVideo = item.type === "video";

    els.modalTypeBadge.textContent = isVideo ? "▶ Video" : "📷 Foto";
    els.modalTitle.textContent = item.title;
    els.modalDesc.textContent = item.description || "Gearchiveerd uit het publieke werk van Peter Vroon.";
    els.modalSourceLink.href = item.post_url || item.full_url;

    els.modalMeta.innerHTML = [
      item.date,
      item.month_name,
      String(item.year),
      item.category,
      item.source,
    ]
      .map((t) => `<span class="mini-pill">${escapeHtml(t)}</span>`)
      .join("");

    els.modalStage.innerHTML = "";
    if (isVideo && item.embed_id) {
      els.modalStage.innerHTML = `
        <div class="video-frame-wrap">
          <iframe
            src="https://www.youtube-nocookie.com/embed/${escapeHtml(item.embed_id)}?autoplay=1&rel=0"
            title="${escapeHtml(item.title)}"
            allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
            allowfullscreen>
          </iframe>
        </div>
      `;
    } else {
      els.modalStage.innerHTML = `<img src="${escapeHtml(item.full_url)}" alt="${escapeHtml(item.title)}" />`;
    }

    els.modalPrev.disabled = idx === 0;
    els.modalNext.disabled = idx >= state.filtered.length - 1;
    els.mediaModal.classList.remove("hidden");
  }

  function closeMediaModal() {
    els.mediaModal.classList.add("hidden");
    els.modalStage.innerHTML = "";
  }

  async function openInfoModal() {
    els.infoModal.classList.remove("hidden");
    try {
      const res = await fetch(`version.json?t=${Date.now()}`);
      const v = await res.json();
      els.versionDetails.innerHTML = `
        <p><strong>App:</strong> ${escapeHtml(v.app_name)} v${escapeHtml(v.version)} (Build ${escapeHtml(v.build)})</p>
        <p><strong>Git Commit:</strong> <code>${escapeHtml(v.git_hash)}</code></p>
        <p><strong>Bijgewerkt:</strong> ${escapeHtml(new Date(v.timestamp).toLocaleString("nl-NL"))}</p>
        <p><strong>Laatste archiefscan:</strong> ${state.generatedAt ? escapeHtml(new Date(state.generatedAt).toLocaleString("nl-NL")) : "Onbekend"} (${state.allItems.length} items)</p>
      `;
      els.versionFeatures.innerHTML = (v.features || [])
        .map((f) => `<li>${escapeHtml(f)}</li>`)
        .join("");
    } catch {
      els.versionDetails.innerHTML = "<p>Versie-informatie kon niet worden geladen.</p>";
    }
  }

  function bindEvents() {
    els.searchInput.addEventListener("input", (e) => {
      state.query = e.target.value;
      applyFilters();
    });

    document.querySelectorAll(".seg-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll(".seg-btn").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        state.type = btn.dataset.type;
        applyFilters();
      });
    });

    els.btnOpenYears.addEventListener("click", () => {
      renderYearsAndMonthsPicker();
      els.yearsModal.classList.remove("hidden");
    });
    els.yearsClose.addEventListener("click", () => els.yearsModal.classList.add("hidden"));
    els.yearsModal.addEventListener("click", (e) => {
      if (e.target === els.yearsModal) els.yearsModal.classList.add("hidden");
    });

    els.btnOpenCategories.addEventListener("click", () => {
      renderCategoriesPicker();
      els.categoriesModal.classList.remove("hidden");
    });
    els.categoriesClose.addEventListener("click", () => els.categoriesModal.classList.add("hidden"));
    els.categoriesModal.addEventListener("click", (e) => {
      if (e.target === els.categoriesModal) els.categoriesModal.classList.add("hidden");
    });

    els.btnReset.addEventListener("click", () => {
      state.type = "all";
      state.year = "all";
      state.month = "all";
      state.category = "all";
      state.query = "";
      els.searchInput.value = "";
      document.querySelectorAll(".seg-btn").forEach((b) => b.classList.toggle("active", b.dataset.type === "all"));
      applyFilters();
    });

    els.btnLoadMore.addEventListener("click", () => {
      state.visibleCount += BATCH_SIZE;
      renderGallery();
    });

    els.modalClose.addEventListener("click", closeMediaModal);
    els.mediaModal.addEventListener("click", (e) => {
      if (e.target === els.mediaModal) closeMediaModal();
    });
    els.modalPrev.addEventListener("click", () => openMediaModal(state.modalIndex - 1));
    els.modalNext.addEventListener("click", () => openMediaModal(state.modalIndex + 1));

    els.btnInfo.addEventListener("click", openInfoModal);
    els.infoClose.addEventListener("click", () => els.infoModal.classList.add("hidden"));
    els.infoModal.addEventListener("click", (e) => {
      if (e.target === els.infoModal) els.infoModal.classList.add("hidden");
    });

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        closeMediaModal();
        els.yearsModal.classList.add("hidden");
        els.categoriesModal.classList.add("hidden");
        els.infoModal.classList.add("hidden");
      } else if (!els.mediaModal.classList.contains("hidden")) {
        if (e.key === "ArrowLeft") openMediaModal(state.modalIndex - 1);
        if (e.key === "ArrowRight") openMediaModal(state.modalIndex + 1);
      }
    });
  }

  async function init() {
    bindEvents();
    try {
      const res = await fetch(`data/archive.json?t=${Date.now()}`);
      const data = await res.json();
      state.allItems = data.items || [];
      state.generatedAt = data.generated_at || null;
      applyFilters();
    } catch (err) {
      els.gallery.innerHTML = `
        <div class="loading-card glass-surface">
          <p>Kon het archief niet laden: ${escapeHtml(err.message)}</p>
        </div>
      `;
    }
  }

  init();
})();
