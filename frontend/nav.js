// Shows one screen at a time, driven by the sidebar menu (URL hash).
(function () {
  const TITLES = {
    dashboard: ["Home", "Find compatible industrial spare parts and suppliers, and decide faster."],
    search: ["Find Spare Parts", "Describe the part you need. PartBridge ranks suppliers and explains each match."],
    inventory: ["Supplier Inventory", "Register suppliers, upload their stock lists, and review what they hold."],
    requests: ["Factory Requests", "Track every part request and update its status."],
    broadcast: ["Emergency Broadcast", "Send one urgent request to all suppliers and watch replies arrive live."],
    portal: ["Supplier Portal", "Switch to a supplier's view to accept or reject urgent requests."],
    analytics: ["Impact & Analytics", "See downtime cost avoided, supplier savings and pilot results."]
  };
  const views = Array.from(document.querySelectorAll("[data-view]"));
  const links = Array.from(document.querySelectorAll("[data-nav]"));

  function show() {
    let name = location.hash.replace("#", "");
    if (!TITLES[name]) name = "dashboard";
    views.forEach(el => { el.hidden = el.dataset.view !== name; });
    links.forEach(a => a.classList.toggle("active", a.dataset.nav === name));
    document.getElementById("pageTitle").textContent = TITLES[name][0];
    document.getElementById("pageSubtitle").textContent = TITLES[name][1];
    document.title = TITLES[name][0] + " | PartBridge";
    window.scrollTo(0, 0);
  }

  document.querySelectorAll("[data-goto]").forEach(b =>
    b.addEventListener("click", () => { location.hash = b.dataset.goto; }));
  window.addEventListener("hashchange", show);
  show();
})();
