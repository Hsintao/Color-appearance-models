(function () {
  function getSiteBase() {
    var scripts = document.querySelectorAll('script[src*="js/sidebar-toc.js"]');
    if (scripts.length > 0) {
      try {
        var scriptUrl = new URL(scripts[scripts.length - 1].src, window.location.href);
        return new URL("../", scriptUrl).href;
      } catch (e) {
        // fall through
      }
    }
    return new URL("./", window.location.href).href;
  }

  function pageKeyFromHref(href, siteBase) {
    try {
      var abs = new URL(href, window.location.href);
      var base = new URL(siteBase);
      if (abs.origin !== base.origin || !abs.pathname.startsWith(base.pathname)) {
        return null;
      }
      var rel = abs.pathname.slice(base.pathname.length);
      rel = rel.replace(/index\.html$/, "");
      return decodeURIComponent(rel);
    } catch (e) {
      return null;
    }
  }

  function enhanceSidebar(tocMap, siteBase) {
    var primaryList = document.querySelector(".md-nav--primary > .md-nav__list");
    if (!primaryList || primaryList.dataset.camTocEnhanced === "1") {
      return;
    }
    primaryList.dataset.camTocEnhanced = "1";

    var items = primaryList.querySelectorAll(":scope > .md-nav__item");
    items.forEach(function (li) {
      // Active page already has Material's native integrated TOC (.md-nav--secondary)
      if (li.classList.contains("md-nav__item--active") || li.querySelector(".md-nav--secondary")) {
        return;
      }
      var link = li.querySelector(":scope > a.md-nav__link");
      if (!link) {
        return;
      }
      var key = pageKeyFromHref(link.getAttribute("href"), siteBase);
      // Skip homepage ("") and pages without H2 headings
      if (!key || !tocMap[key] || tocMap[key].length === 0) {
        return;
      }

      var h2List = tocMap[key];
      var row = document.createElement("div");
      row.className = "cam-nav-row";

      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "cam-toc-toggle";
      btn.setAttribute("aria-expanded", "false");
      btn.setAttribute("aria-label", "展开二级标题");
      btn.innerHTML =
        '<svg viewBox="0 0 24 24" width="14" height="14" aria-hidden="true">' +
        '<path fill="currentColor" d="M8.59 16.59L13.17 12 8.59 7.41 10 6l6 6-6 6z"/>' +
        "</svg>";

      li.insertBefore(row, link);
      row.appendChild(link);
      row.appendChild(btn);

      var subList = document.createElement("ul");
      subList.className = "md-nav__list cam-subtoc";
      subList.hidden = true;

      var baseHref = new URL(link.getAttribute("href"), window.location.href).href.split("#")[0];
      h2List.forEach(function (entry) {
        var subLi = document.createElement("li");
        subLi.className = "md-nav__item";
        var subA = document.createElement("a");
        subA.className = "md-nav__link";
        subA.href = baseHref + "#" + entry.id;
        var span = document.createElement("span");
        span.className = "md-ellipsis";
        span.textContent = entry.title;
        subA.appendChild(span);
        subLi.appendChild(subA);
        subList.appendChild(subLi);
      });

      li.appendChild(subList);

      btn.addEventListener("click", function (ev) {
        ev.preventDefault();
        ev.stopPropagation();
        var expanded = btn.getAttribute("aria-expanded") === "true";
        btn.setAttribute("aria-expanded", expanded ? "false" : "true");
        subList.hidden = expanded;
      });
    });
  }

  function init() {
    var siteBase = getSiteBase();
    fetch(siteBase + "assets/book-toc.json")
      .then(function (resp) {
        if (!resp.ok) {
          throw new Error("Failed to load book-toc.json");
        }
        return resp.json();
      })
      .then(function (tocMap) {
        enhanceSidebar(tocMap, siteBase);
      })
      .catch(function () {
        // Gracefully degrade to Material's native integrated TOC
      });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
