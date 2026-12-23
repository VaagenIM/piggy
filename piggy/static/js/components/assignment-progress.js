(function () {
  const STORAGE_KEY = "piggy:assignment-progress";

  function readState(pageKey) {
    const all = window.PiggyStorage?.readLocalMap(STORAGE_KEY) || {};
    const entry = all[pageKey];
    return entry && typeof entry === "object" && !Array.isArray(entry)
      ? { ...entry }
      : {};
  }

  function writeState(pageKey, pageState) {
    const all = window.PiggyStorage?.readLocalMap(STORAGE_KEY) || {};
    if (Object.keys(pageState).length === 0) {
      delete all[pageKey];
    } else {
      all[pageKey] = pageState;
    }
    window.PiggyStorage?.writeLocalMap(STORAGE_KEY, all);
  }

  function findOwningHeading(box, article) {
    let cursor = box;
    while (cursor && cursor !== article) {
      let prev = cursor.previousElementSibling;
      while (prev) {
        if (prev.tagName === "H2") return prev;
        prev = prev.previousElementSibling;
      }
      cursor = cursor.parentElement;
    }
    return null;
  }

  function makeStepKey(heading, index) {
    const id = heading?.id?.trim();
    return id ? `h2:${id}` : `check:${index}`;
  }

  function initAssignmentProgress() {
    const root = document.querySelector(
      '.assignment-page[data-page-type="assignment"]',
    );
    if (!root) return;

    const article = root.querySelector(".md-content__inner");
    const contentHost = root.querySelector(".md-content");
    if (!article || !contentHost) return;

    const checkBoxes = Array.from(
      article.querySelectorAll(
        ".admonition.check, details.check, .admonition.success, details.success",
      ),
    );
    if (checkBoxes.length === 0) return;

    const pageKey =
      root.dataset.assignmentProgressKey ||
      window.location.pathname.replace(/\/lang\/[^/]+\/?$/, "");

    const labels = {
      progress: root.dataset.labelProgress || "Framdrift på denne siden",
      localNote:
        root.dataset.labelLocalNote || "Lagres bare i denne nettleseren",
      reset: root.dataset.labelReset || "Nullstill",
      markDone: root.dataset.labelMarkDone || "Merk delen som ferdig",
      markedDone: root.dataset.labelMarkedDone || "Ferdig",
      doneSuffix: root.dataset.labelDoneSuffix || "ferdig",
      ofWord: root.dataset.labelOf || "av",
    };

    let state = readState(pageKey);
    const items = [];
    const seenKeys = new Map();

    checkBoxes.forEach((box, index) => {
      const heading = findOwningHeading(box, article);
      const baseKey = makeStepKey(heading, index);
      const count = seenKeys.get(baseKey) || 0;
      seenKeys.set(baseKey, count + 1);
      const itemKey = count === 0 ? baseKey : `${baseKey}#${count + 1}`;

      const footer = document.createElement("div");
      footer.className = "assignment-check-footer";

      const label = document.createElement("label");
      label.className = "assignment-check-toggle";

      const input = document.createElement("input");
      input.type = "checkbox";
      input.className = "assignment-check-toggle__input";
      input.checked = state[itemKey] === true;

      const text = document.createElement("span");
      text.className = "assignment-check-toggle__text";

      label.append(input, text);
      footer.append(label);
      box.append(footer);

      items.push({ key: itemKey, box, input, text, heading });
    });

    // Build compact progress bar above the markdown article
    const bar = document.createElement("div");
    bar.className = "assignment-progress";
    bar.setAttribute("role", "region");
    bar.setAttribute("aria-label", labels.progress);

    const topRow = document.createElement("div");
    topRow.className = "assignment-progress__header";

    const status = document.createElement("p");
    status.className = "assignment-progress__status";
    status.setAttribute("aria-live", "polite");

    const meta = document.createElement("div");
    meta.className = "assignment-progress__meta";

    const note = document.createElement("span");
    note.className = "assignment-progress__note";
    note.textContent = labels.localNote;

    const resetBtn = document.createElement("button");
    resetBtn.type = "button";
    resetBtn.className = "assignment-progress__reset";
    resetBtn.textContent = labels.reset;

    meta.append(note, resetBtn);
    topRow.append(status, meta);

    const track = document.createElement("div");
    track.className = "assignment-progress__track";
    track.setAttribute("aria-hidden", "true");

    const fill = document.createElement("div");
    fill.className = "assignment-progress__fill";
    track.append(fill);

    bar.append(topRow, track);
    contentHost.insertBefore(bar, article);

    const tocLinksByHash = new Map();
    root.querySelectorAll("[data-toc-link]").forEach((link) => {
      const href = link.getAttribute("href") || "";
      if (href.startsWith("#") && href.length > 1) {
        tocLinksByHash.set(decodeURIComponent(href.slice(1)), link);
      }
    });

    function syncUi() {
      let doneCount = 0;
      const headingCompletion = new Map();

      items.forEach((item) => {
        const checked = item.input.checked;
        if (checked) doneCount += 1;
        item.box.classList.toggle("is-completed", checked);
        item.text.textContent = checked ? labels.markedDone : labels.markDone;

        const headingId = item.heading?.id;
        if (headingId) {
          const prev = headingCompletion.get(headingId);
          headingCompletion.set(
            headingId,
            prev === undefined ? checked : prev && checked,
          );
        }
      });

      const total = items.length;
      const pct = total > 0 ? Math.round((doneCount / total) * 100) : 0;
      status.textContent = `${labels.progress}: ${doneCount} ${labels.ofWord} ${total} ${labels.doneSuffix}`;
      fill.style.width = `${pct}%`;
      bar.classList.toggle("is-complete", total > 0 && doneCount === total);
      resetBtn.disabled = doneCount === 0;

      headingCompletion.forEach((allDone, headingId) => {
        const tocLink = tocLinksByHash.get(headingId);
        if (tocLink) {
          tocLink.toggleAttribute("data-toc-done", allDone);
        }
      });
    }

    items.forEach((item) => {
      item.input.addEventListener("change", () => {
        if (item.input.checked) {
          state[item.key] = true;
        } else {
          delete state[item.key];
        }
        writeState(pageKey, state);
        syncUi();
      });
    });

    resetBtn.addEventListener("click", () => {
      state = {};
      items.forEach((item) => {
        item.input.checked = false;
      });
      writeState(pageKey, state);
      syncUi();
    });

    syncUi();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initAssignmentProgress);
  } else {
    initAssignmentProgress();
  }
})();
