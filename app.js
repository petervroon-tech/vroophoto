(() => {
  const MONTHS_ORDER = [
    "Januari", "Februari", "Maart", "April", "Mei", "Juni",
    "Juli", "Augustus", "September", "Oktober", "November", "December"
  ];
  const WEEKDAYS_ORDER = [
    "Maandag", "Dinsdag", "Woensdag", "Donderdag", "Vrijdag", "Zaterdag", "Zondag"
  ];
  const BATCH_SIZE = 40;

  const state = {
    allItems: [],
    generatedAt: null,
    filtered: [],
    visibleCount: BATCH_SIZE,
    type: "all",
    year: "all",
    category: "all",
    month: "all",
    weekday: "all",
    groupBy: "none",
    query: "",
    modalIndex: -1,
  };

  const els = {
    searchInput: document.getElementById("search-input"),
    btnReset: document.getElementById("btn-reset-filters"),
    btnInfo: document.getElementById("btn-info"),
    filterYear: document.getElementById("filter-year"),
    filterCategory: document.getElementById("filter-category"),
    filterMonth: document.getElementById("filter-month"),
    filterWeekday: document.getElementById("filter-weekday"),
    summary: document.getElementById("results-summary"),
    gallery: document.getElementById("gallery-container"),
    loadMoreWrap: document.getElementById("load-more-wrap"),
    btnLoadMore: document.getElementById("btn-load-more"),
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

  function renderFilterStrip(container, options, activeVal, onSelect) {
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

  function renderAllFilters() {
    // Basis-set op basis van gekozen mediatype (all/photo/video)
    const baseItems = state.type === "all"
      ? state.allItems
      : state.allItems.filter((i) => i.type === state.type);

    // Jaren (nieuwste eerst)
    const yearCounts = countBy(baseItems, (i) => String(i.year));
    const years = Array.from(yearCounts.keys()).sort((a, b) => Number(b) - Number(a));
    renderFilterStrip(
      els.filterYear,
      [{ value: "all", label: "Alle", count: baseItems.length }, ...years.map((y) => ({ value: y, label: y, count: yearCounts.get(y) }))],
      state.year,
      (val) => { state.year = val; applyFilters(); }
    );

    // Categorieën (meeste items eerst)
    const catCounts = countBy(baseItems, (i) => i.category);
    const cats = Array.from(catCounts.keys()).sort((a, b) => catCounts.get(b) - catCounts.get(a));
    renderFilterStrip(
      els.filterCategory,
      [{ value: "all", label: "Alle", count: baseItems.length }, ...cats.map((c) => ({ value: c, label: c, count: catCounts.get(c) }))],
      state.category,
      (val) => { state.category = val; applyFilters(); }
    );

    // Maanden (Januari .. December)
    const monthCounts = countBy(baseItems, (i) => i.month_name);
    renderFilterStrip(
      els.filterMonth,
      [
        { value: "all", label: "Alle", count: baseItems.length },
        ...MONTHS_ORDER.filter((m) => monthCounts.has(m)).map((m) => ({ value: m, label: m, count: monthCounts.get(m) }))
      ],
      state.month,
      (val) => { state.month = val; applyFilters(); }
    );

    // Weekdagen (Maandag .. Zondag)
    const dayCounts = countBy(baseItems, (i) => i.weekday_name);
    renderFilterStrip(
      els.filterWeekday,
      [
        { value: "all", label: "Alle", count: baseItems.length },
        ...WEEKDAYS_ORDER.filter((d) => dayCounts.has(d)).map((d) => ({ value: d, label: d, count: dayCounts.get(d) }))
      ],
      state.weekday,
      (val) => { state.weekday = val; applyFilters(); }
    );
  }

  function applyFilters() {
    const q = state.query.trim().toLowerCase();
    state.filtered = state.allItems.filter((item) => {
      if (state.type !== "all" && item.type !== state.type) return false;
      if (state.year !== "all" && String(item.year) !== String(state.year)) return false;
      if (state.category !== "all" && item.category !== state.category) return false;
      if (state.month !== "all" && item.month_name !== state.month) return false;
      if (state.weekday !== "all" && item.weekday_name !== state.weekday) return false;
      if (q) {
        const hay = `${item.title} ${item.category} ${item.source} ${item.description} ${item.date}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    state.visibleCount = BATCH_SIZE;
    const hasActiveFilter = state.type !== "all" || state.year !== "all" || state.category !== "all" || state.month !== "all" || state.weekday !== "all" || q.length > 0;
    els.btnReset.classList.toggle("hidden", !hasActiveFilter);

    renderAllFilters();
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
          <span class="mini-pill">${escapeHtml(item.weekday_name)}</span>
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
    els.summary.textContent = `${total} resultaten • ${photos} foto's • ${videos} video's`;

    els.gallery.innerHTML = "";
    if (total === 0) {
      els.gallery.innerHTML = `
        <div class="loading-card glass-surface">
          <p>Geen foto's of video's gevonden voor deze filtercombinatie.</p>
        </div>
      `;
      els.loadMoreWrap.classList.add("hidden");
      return;
    }

    const slice = state.filtered.slice(0, state.visibleCount);

    if (state.groupBy === "none") {
      const grid = document.createElement("div");
      grid.className = "media-grid";
      slice.forEach((item, idx) => grid.appendChild(createCard(item, idx)));
      els.gallery.appendChild(grid);
    } else {
      const groups = new Map();
      slice.forEach((item, idx) => {
        let key = "";
        if (state.groupBy === "year") key = String(item.year);
        else if (state.groupBy === "category") key = item.category;
        else if (state.groupBy === "month") key = `${item.month_name} (${item.year})`;
        else if (state.groupBy === "weekday") key = item.weekday_name;
        if (!groups.has(key)) groups.set(key, []);
        groups.get(key).push({ item, idx });
      });

      const entries = Array.from(groups.entries());
      if (state.groupBy === "weekday") {
        entries.sort((a, b) => WEEKDAYS_ORDER.indexOf(a[0]) - WEEKDAYS_ORDER.indexOf(b[0]));
      }

      for (const [label, list] of entries) {
        const sec = document.createElement("section");
        sec.className = "group-section";
        sec.innerHTML = `
          <div class="group-heading">
            <h2>${escapeHtml(label)}</h2>
            <span>${list.length} items</span>
          </div>
        `;
        const grid = document.createElement("div");
        grid.className = "media-grid";
        list.forEach(({ item, idx }) => grid.appendChild(createCard(item, idx)));
        sec.appendChild(grid);
        els.gallery.appendChild(sec);
      }
    }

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
      `${item.weekday_name} ${item.date}`,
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

    document.querySelectorAll(".group-bar .pill-chip").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll(".group-bar .pill-chip").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        state.groupBy = btn.dataset.group;
        renderGallery();
      });
    });

    els.btnReset.addEventListener("click", () => {
      state.type = "all";
      state.year = "all";
      state.category = "all";
      state.month = "all";
      state.weekday = "all";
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
