() => {
      const shown = e => e && getComputedStyle(e).display !== "none" && e.getClientRects().length > 0;
      const said = e => e ? (e.innerText || e.textContent || "").replace(/\s+/g, " ").trim().slice(0, 80) : "";
      const box = e => { const r = e.getBoundingClientRect(), fixed = ["fixed", "sticky"].includes(getComputedStyle(e).position);
        return [r.left, r.top + (fixed ? 0 : scrollY), r.width, r.height, fixed]; };
      const slots = [], add = (key, e, name = "") => { if (shown(e)) slots.push({key, name, box: box(e)}); };
      add("header", document.querySelector("body > [data-ui-chrome]"));
      let panel = null;
      for (const e of document.querySelector("main")?.children || []) {
        const tag = e.tagName.toLowerCase();
        if (["script", "style", "template", "input"].includes(tag) || !shown(e)) continue;
        if (e.matches(".ui-tabs")) {
          for (const label of e.querySelectorAll(":scope > .ui-tab-row > span > .ui-tab")) add("tab", label, said(label));
          const open = [...e.querySelectorAll(":scope > .ui-tab-panel")].find(shown);
          if (open && panel === null) {
            panel = open.getBoundingClientRect().top + scrollY;
            for (const h of open.querySelectorAll(":scope > section.ui-panel > h2")) add("section", h.parentElement, said(h));
          }
          continue;
        }
        const key = tag === "img" ? "icon" : tag === "h1" ? "heading" : e.matches(".ui-badges") ? "badges" : e.matches(".ui-links") ? "links"
          : e.matches(".ui-muted") && e.previousElementSibling?.tagName === "H1" ? "description" : tag + (e.classList[0] ? "." + e.classList[0] : "");
        add(key, e, ["heading", "description", "badges"].includes(key) ? said(e) : said(e.querySelector("h2")));
      }
      const foot = document.querySelector(".ui-door-foot");
      add("foot", foot, said(foot?.querySelector("select option:checked")));
      // 💥 every box that sits beside others: the children of one parent in the flow (block, flex and grid items; not inline text, not
      // what a page places over the rest itself: position absolute, fixed or sticky — a bar that floats over the page is #321's hit test —
      // nor the inside of a drawing: SVG places every mark by its own coordinates, and the <svg> itself is the box in the flow)
      const name = e => e.tagName.toLowerCase() + (e.id ? "#" + e.id : "") + (e.classList[0] ? "." + e.classList[0] : "")
        + (said(e) ? " 「" + said(e).slice(0, 24) + "」" : "");
      const flow = e => { const c = getComputedStyle(e); return shown(e) && !e.ownerSVGElement && !["absolute", "fixed", "sticky"].includes(c.position)
        && !["inline", "contents", "none"].includes(c.display) && !["SCRIPT", "STYLE", "TEMPLATE"].includes(e.tagName); };
      const groups = [];
      for (const parent of [document.body, ...document.body.querySelectorAll("*")]) {
        const kids = [...parent.children].filter(flow).map(e => [name(e), box(e)]).filter(([, b]) => b[2] > 0 && b[3] > 0);
        if (kids.length > 1) groups.push(kids);
      }
      return {lang: document.documentElement.lang, title: document.title, panel, slots, groups};
    }