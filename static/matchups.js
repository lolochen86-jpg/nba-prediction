/* Real hash navigation; server-rendered panels are visible when JS is unavailable. */
(() => {
  const wrap = document.querySelector(".matchup-panels");
  if (!wrap) return;
  const panels = [...wrap.querySelectorAll("[data-panel]")];
  const links = [...document.querySelectorAll(".game-tab")];
  if (!panels.length) return;
  const show = (focus = false) => {
    const parsed = location.hash.startsWith("#game-") ? location.hash.slice(6) : "";
    const id = panels.some(p => p.dataset.panel === parsed) ? parsed : wrap.dataset.featured || panels[0].dataset.panel;
    for (const panel of panels) panel.hidden = panel.dataset.panel !== id;
    for (const link of links) {
      if (link.dataset.game === id) link.setAttribute("aria-current", "true");
      else link.removeAttribute("aria-current");
    }
    for (const lang of [document.getElementById("langZh"), document.getElementById("langEn")]) {
      if (lang) lang.setAttribute("href", lang.getAttribute("href").split("#")[0] + (parsed ? "#game-" + id : ""));
    }
    if (focus) panels.find(p => p.dataset.panel === id)?.focus({preventScroll: true});
  };
  links.forEach(link => link.addEventListener("click", e => {
    if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    history.pushState(null, "", link.getAttribute("href"));
    show(true);
  }));
  addEventListener("popstate", () => show());
  addEventListener("hashchange", () => show());
  show();
})();
