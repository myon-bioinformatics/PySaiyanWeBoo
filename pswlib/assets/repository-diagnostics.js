(function (global) {
  "use strict";

  function esc(value) {
    return String(value).replace(/[&<>"']/g, function (c) {
      return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];
    });
  }

  function bytes(value) {
    if (value === null || value === undefined) return "not measured";
    if (!Number.isInteger(value) || value < 0) throw new Error("invalid byte measurement");
    var units = ["B", "KiB", "MiB", "GiB"], n = value, i = 0;
    while (n >= 1024 && i < units.length - 1) { n /= 1024; i += 1; }
    return (i === 0 ? String(n) : n.toFixed(2)) + " " + units[i];
  }

  function validate(record) {
    if (!record || record.schema_version !== "1.0") throw new Error("unsupported metadata schema");
    if (!record.head || !record.repository || !record.measurements) throw new Error("incomplete metadata");
    if (typeof record.repository.full_name !== "string" || !record.repository.full_name) throw new Error("invalid repository");
    if (record.head.short_sha !== record.head.sha.slice(0, 8)) throw new Error("invalid short sha");
    return record;
  }

  function commitLine(record) {
    validate(record);
    var h = record.head;
    return "Commit " + h.short_sha + " · " + h.branch + " · " + h.timestamp + " · " + h.subject;
  }

  function render(record) {
    validate(record);
    var m = record.measurements;
    return '<section class="repo-diagnostics" data-schema-version="' + esc(record.schema_version) + '">' +
      '<h2>Repository diagnostics</h2>' +
      '<p class="repo-diagnostics__repository">' + esc(record.repository.full_name) + '</p>' +
      '<p class="repo-diagnostics__commit">' + esc(commitLine(record)) + '</p>' +
      '<dl class="repo-diagnostics__measurements">' +
      '<dt>GitHub reported</dt><dd>' + esc(bytes(m.github_reported_size_bytes)) + '</dd>' +
      '<dt>Working tree</dt><dd>' + esc(bytes(m.working_tree_bytes)) + '</dd>' +
      '<dt>Release artifact</dt><dd>' + esc(bytes(m.release_artifact_bytes)) + '</dd>' +
      '</dl></section>';
  }

  function observationCard(item) {
    var status = item && item.http_status != null ? "HTTP: " + esc(item.http_status) : "HTTP: not observed";
    var url = item && typeof item.url === "string" ? item.url : "";
    return '<article class="ui-card"><h3>' + esc(item && item.kind || "resource") + '</h3>' +
      '<p class="ui-tag">' + esc(item && item.status || "unknown") + '</p>' +
      '<p class="ui-muted">' + status + '</p>' +
      // A link only for an https:// address; anything else is shown as text.
      (/^https:\/\//.test(url) ? '<a href="' + esc(url) + '" target="_blank" rel="noopener">' + esc(url) + '</a>' : url ? '<span>' + esc(url) + '</span>' : '') + '</article>';
  }
  function summaryLine(resolver) {
    return "Auth: " + (resolver && resolver.auth || "unknown") + " \u00b7 Status: " + (resolver && resolver.status || "unknown");
  }
  function renderObservations(resolver) {
    var items = resolver && Array.isArray(resolver.observations) ? resolver.observations : [];
    return items.map(observationCard).join("");
  }
  function mount(doc, url) {
    // The diagnostics page: metadata, summary line and observation cards from one JSON next to the page.
    var root = doc.getElementById("metadata"), summary = doc.getElementById("summary"), list = doc.getElementById("observations");
    return fetch(url, {cache: "no-store"}).then(function (response) {
      if (!response.ok) throw new Error("fetch failed");
      return response.json();
    }).then(function (payload) {
      root.innerHTML = render(payload.metadata);
      summary.textContent = summaryLine(payload.resolver);
      list.innerHTML = renderObservations(payload.resolver);
    }).catch(function () {
      summary.textContent = "Diagnostics could not be loaded.";
      list.innerHTML = "";
    });
  }

  var api = {validate: validate, formatBytes: bytes, commitLine: commitLine, render: render,
             observationCard: observationCard, summaryLine: summaryLine, renderObservations: renderObservations, mount: mount};
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  global.RepositoryDiagnostics = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
