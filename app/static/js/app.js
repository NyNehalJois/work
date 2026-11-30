const sidebarToggle = document.getElementById("sidebarToggle");
const sidebar = document.getElementById("appSidebar");
const globalSearch = document.getElementById("globalSearch");
const searchInput = document.getElementById("globalSearchInput");
const searchResults = document.getElementById("globalSearchResults");

if (sidebarToggle && sidebar) {
  sidebarToggle.addEventListener("click", () => {
    sidebar.classList.toggle("show");
    sidebarToggle.setAttribute("aria-expanded", sidebar.classList.contains("show"));
  });
}

if (globalSearch && searchInput && searchResults) {
  let searchTimer;
  let searchController;
  let activeResult = -1;

  const closeSearch = () => {
    searchResults.hidden = true;
    searchInput.setAttribute("aria-expanded", "false");
    searchInput.removeAttribute("aria-activedescendant");
    activeResult = -1;
  };

  const showMessage = (message) => {
    searchResults.replaceChildren();
    const note = document.createElement("div");
    note.className = "search-message";
    note.textContent = message;
    searchResults.append(note);
    searchResults.hidden = false;
    searchInput.setAttribute("aria-expanded", "true");
  };

  const renderResults = (results) => {
    searchResults.replaceChildren();
    activeResult = -1;

    if (!results.length) {
      showMessage("No matching people, programs, or sessions.");
      return;
    }

    results.forEach((result, index) => {
      const link = document.createElement("a");
      link.className = "search-result";
      link.href = result.url;
      link.id = `workspace-search-result-${index}`;
      link.setAttribute("role", "option");
      link.setAttribute("aria-selected", "false");

      const icon = document.createElement("span");
      icon.className = "search-result-icon";
      const iconGlyph = document.createElement("i");
      iconGlyph.className = `bi ${result.icon}`;
      iconGlyph.setAttribute("aria-hidden", "true");
      icon.append(iconGlyph);

      const copy = document.createElement("span");
      copy.className = "search-result-copy";
      const title = document.createElement("strong");
      title.textContent = result.title;
      const subtitle = document.createElement("small");
      subtitle.textContent = `${result.type} · ${result.subtitle}`;
      copy.append(title, subtitle);

      const arrow = document.createElement("i");
      arrow.className = "bi bi-arrow-up-right search-result-arrow";
      arrow.setAttribute("aria-hidden", "true");
      link.append(icon, copy, arrow);
      searchResults.append(link);
    });

    searchResults.hidden = false;
    searchInput.setAttribute("aria-expanded", "true");
  };

  const runSearch = async () => {
    const query = searchInput.value.trim();
    if (query.length < 2) {
      showMessage("Type at least two characters to search this workspace.");
      return;
    }

    if (searchController) searchController.abort();
    searchController = new AbortController();
    showMessage("Searching workspace...");

    try {
      const url = new URL(globalSearch.dataset.searchUrl, window.location.origin);
      url.searchParams.set("q", query);
      const response = await fetch(url, {
        headers: { Accept: "application/json" },
        credentials: "same-origin",
        signal: searchController.signal,
      });
      if (!response.ok) throw new Error(`Search request failed (${response.status}).`);
      const payload = await response.json();
      if (payload.message) {
        showMessage(payload.message);
        return;
      }
      renderResults(payload.results);
    } catch (error) {
      if (error.name === "AbortError") return;
      showMessage("Search is temporarily unavailable. Please try again.");
    }
  };

  searchInput.addEventListener("input", () => {
    window.clearTimeout(searchTimer);
    searchTimer = window.setTimeout(runSearch, 180);
  });

  searchInput.addEventListener("keydown", (event) => {
    const options = [...searchResults.querySelectorAll(".search-result")];
    if (event.key === "Escape") {
      closeSearch();
      searchInput.blur();
    } else if (event.key === "ArrowDown" && options.length) {
      event.preventDefault();
      activeResult = (activeResult + 1) % options.length;
    } else if (event.key === "ArrowUp" && options.length) {
      event.preventDefault();
      activeResult = (activeResult - 1 + options.length) % options.length;
    } else if (event.key === "Enter" && activeResult >= 0 && options[activeResult]) {
      event.preventDefault();
      window.location.assign(options[activeResult].href);
    }

    options.forEach((option, index) => {
      const selected = index === activeResult;
      option.classList.toggle("active", selected);
      option.setAttribute("aria-selected", String(selected));
      if (selected) {
        searchInput.setAttribute("aria-activedescendant", option.id);
        option.scrollIntoView({ block: "nearest" });
      }
    });
  });

  document.addEventListener("keydown", (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
      event.preventDefault();
      searchInput.focus();
      searchInput.select();
    }
  });

  document.addEventListener("pointerdown", (event) => {
    if (!globalSearch.contains(event.target)) closeSearch();
  });
}
