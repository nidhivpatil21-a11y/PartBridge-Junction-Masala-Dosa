const API_URL = window.PARTBRIDGE_API_URL ||
    (location.pathname.startsWith("/app")
        ? location.origin
        : (["localhost", "127.0.0.1", ""].includes(location.hostname)
            ? "http://127.0.0.1:8000" : location.origin));
const $ = (id) => document.getElementById(id);

/* ---------- small helpers (all user/API text goes through textContent) ---------- */
function el(tag, attrs = {}, ...children) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs)) {
        if (value === undefined || value === null || value === false) continue;
        if (key === "class") node.className = value;
        else if (key === "text") node.textContent = value;
        else if (key === "on") {
            for (const [evt, handler] of Object.entries(value)) node.addEventListener(evt, handler);
        } else node.setAttribute(key, value === true ? "" : value);
    }
    children.flat().forEach((child) => {
        if (child === null || child === undefined || child === false) return;
        node.appendChild(typeof child === "string" || typeof child === "number"
            ? document.createTextNode(String(child)) : child);
    });
    return node;
}

function showMessage(message, error = false, target = "searchMessage") {
    const element = $(target);
    if (!element) return;
    element.textContent = message;
    element.style.color = error ? "#c0392b" : "#18834e";
}

async function requestJson(endpoint, options = {}) {
    const response = await fetch(`${API_URL}${endpoint}`, options);
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
        let detail = data.detail;
        if (Array.isArray(detail)) {
            detail = detail.map((d) => `${(d.loc || []).slice(1).join(".")}: ${d.msg}`).join("; ");
        }
        const error = new Error(detail || `API error: ${response.status}`);
        error.status = response.status;
        throw error;
    }
    return data;
}

const sendJson = (method) => (endpoint, payload) => requestJson(endpoint, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload === undefined ? {} : payload)
});
const postJson = sendJson("POST");
const patchJson = sendJson("PATCH");

const cap = (t) => (t ? String(t).replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase()) : t);
const inr = (n) => `₹${Number(n).toLocaleString("en-IN")}`;
const formatTime = (iso) => {
    if (!iso) return "-";
    const d = new Date(iso);
    return Number.isNaN(d.getTime()) ? "-" : d.toLocaleString();
};

function emptyOption(text) { return el("option", { value: "", text }); }

/* ---------- connection + dashboard ---------- */
async function checkBackend() {
    try {
        await requestJson("/health");
        $("connectionStatus").textContent = "Connected";
        $("connectionStatus").style.color = "#7fca9a";
        return true;
    } catch {
        $("connectionStatus").textContent = "Disconnected";
        $("connectionStatus").style.color = "#ff9b9b";
        showMessage("Cannot reach the backend at " + API_URL +
            ". Start it with: python -m uvicorn app.main:app --reload", true, "globalMessage");
        return false;
    }
}

let suppliersCache = [];

async function loadDashboard() {
    try {
        const [suppliers, inventory, requests] = await Promise.all([
            requestJson("/suppliers"), requestJson("/inventory"), requestJson("/requests")
        ]);
        suppliersCache = suppliers;
        $("supplierCount").textContent = suppliers.length;
        $("inventoryCount").textContent = inventory.length;
        $("requestCount").textContent = requests.length;
        fillSupplierSelects(suppliers);
    } catch (error) {
        console.error("Dashboard loading error:", error);
    }
}

function fillSupplierSelects(suppliers) {
    for (const id of ["uploadSupplier", "portalSupplier"]) {
        const select = $(id);
        const previous = select.value;
        select.replaceChildren(...(suppliers.length
            ? suppliers.map((s) => el("option", { value: s.id, text: `${s.name}${s.location ? " – " + s.location : ""}` }))
            : [emptyOption("Register a supplier first")]));
        if (previous && suppliers.some((s) => String(s.id) === previous)) select.value = previous;
    }
}

/* ---------- inventory table ---------- */
function badge(text, kind) { return el("span", { class: `badge badge-${kind}`, text }); }

async function loadInventory() {
    try {
        const inventory = await requestJson("/inventory");
        if (!Array.isArray(inventory) || inventory.length === 0) {
            $("inventoryList").textContent = "No inventory available. Upload a file or load sample data.";
            return;
        }
        const head = el("tr", {}, ["Part number", "Part name", "Category", "Qty", "Supplier", "Freshness", "Verification", "Updated", "Action"]
            .map((h) => el("th", { text: h })));
        const rows = inventory.map((item) => el("tr", {},
            el("td", { text: item.part_number }),
            el("td", { text: item.part_name }),
            el("td", { text: item.category || "-" }),
            el("td", { text: item.quantity }),
            el("td", { text: item.supplier_name }),
            el("td", {}, badge(item.stock_freshness, { Fresh: "good", Recent: "warn" }[item.stock_freshness] || "bad")),
            el("td", {}, badge(item.verification_status, item.is_verified ? "good" : "neutral")),
            el("td", { text: formatTime(item.last_updated) }),
            el("td", {}, el("button", {
                class: "small secondary", type: "button",
                text: item.is_verified ? "Re-confirm" : "Confirm stock",
                on: { click: () => confirmStock(item.id) }
            }))
        ));
        $("inventoryList").replaceChildren(el("table", {}, el("thead", {}, head), el("tbody", {}, rows)));
    } catch (error) {
        $("inventoryList").textContent = `Unable to load inventory: ${error.message}`;
    }
}

async function confirmStock(itemId) {
    try {
        await requestJson(`/inventory/${itemId}/confirm`, { method: "POST" });
        await loadInventory();
    } catch (error) {
        showMessage(error.message, true, "globalMessage");
    }
}

/* ---------- requests table ---------- */
const REQUEST_STATUSES = ["pending", "matched", "no_match", "contacted", "fulfilled", "cancelled"];

async function loadRequests() {
    try {
        const requests = await requestJson("/requests");
        if (!Array.isArray(requests) || requests.length === 0) {
            $("requestList").textContent = "No factory requests yet.";
            return;
        }
        const head = el("tr", {}, ["ID", "Factory", "Part", "Part no.", "Qty", "Urgency", "Suppliers found", "Search time", "Status"]
            .map((h) => el("th", { text: h })));
        const rows = requests.map((r) => {
            const select = el("select", { class: "status-select", "aria-label": `Status of request ${r.id}`,
                on: { change: async (event) => {
                    try { await patchJson(`/requests/${r.id}/status`, { status: event.target.value }); }
                    catch (error) { showMessage(error.message, true, "globalMessage"); loadRequests(); }
                } } },
                REQUEST_STATUSES.map((s) => el("option", { value: s, text: cap(s), selected: s === r.status })));
            return el("tr", {},
                el("td", { text: r.id }), el("td", { text: r.factory_name }),
                el("td", { text: r.part_name }), el("td", { text: r.part_number || "-" }),
                el("td", { text: r.quantity }), el("td", { text: cap(r.urgency || "normal") }),
                el("td", { text: r.matched_count ?? "-" }),
                el("td", { text: r.discovery_ms != null ? `${r.discovery_ms} ms` : "-" }),
                el("td", {}, select));
        });
        $("requestList").replaceChildren(el("table", {}, el("thead", {}, head), el("tbody", {}, rows)));
    } catch (error) {
        $("requestList").textContent = `Unable to load requests: ${error.message}`;
    }
}

/* ---------- search + matching ---------- */
$("searchForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = $("searchButton");
    button.disabled = true;
    button.textContent = "Searching...";
    showMessage("");

    const specifications = {};
    const numericFields = { bore_mm: "bore", outer_diameter_mm: "outerDiameter", width_mm: "width" };
    for (const [key, id] of Object.entries(numericFields)) {
        const value = $(id).value.trim();
        if (value !== "") specifications[key] = Number(value);
    }
    if ($("sealType").value.trim()) specifications.seal_type = $("sealType").value.trim();
    if ($("category").value.trim()) specifications.category = $("category").value.trim();

    const payload = {
        factory_name: $("factoryName").value.trim(),
        part_name: $("productName").value.trim(),
        quantity: Number($("quantity").value),
        urgency: $("urgency").value,
        specifications
    };
    if ($("partNumber").value.trim()) payload.part_number = $("partNumber").value.trim();
    if ($("factoryLocation").value.trim()) payload.factory_location = $("factoryLocation").value.trim();

    try {
        const data = await postJson("/match", payload);
        displayResults(data, payload);
        showMessage(`${data.count} supplier option(s) found in ${data.elapsed_ms} ms.`, false);
        loadDashboard();
        loadRequests();
        $("results").scrollIntoView({ behavior: "smooth" });
    } catch (error) {
        $("recommendation").replaceChildren();
        $("resultList").textContent = error.status === 404
            ? "No supplier inventory yet. Upload an inventory file or click 'Load sample data'."
            : error.message;
        showMessage(error.message, true);
    } finally {
        button.disabled = false;
        button.textContent = "Find Suppliers";
    }
});

const MATCH_LABELS = {
    exact: ["Exact match", "good"],
    compatible: ["Compatible specs", "info"],
    possible: ["Possible alternative – confirm first", "warn"]
};

function displayResults(data, searchPayload) {
    const rec = data.recommendation;
    $("recommendation").replaceChildren();
    if (rec) {
        $("recommendation").appendChild(el("div", { class: "recommendation" },
            el("h3", { text: rec.headline }),
            el("p", { text: rec.explanation }),
            rec.disclaimer ? el("p", { class: "muted", text: rec.disclaimer }) : null,
            data.distance_note ? el("p", { class: "muted", text: data.distance_note }) : null,
            data.distance_is_approximate ? el("p", { class: "muted", text: "Distances are estimated from area locations (straight line × 1.3), not exact road routing." }) : null));
    }
    const suppliers = data.suppliers || [];
    if (!suppliers.length) {
        $("resultList").replaceChildren(el("div", { class: "empty-state" },
            el("h3", { text: "No matching suppliers found" }),
            el("p", { text: "Try the Emergency Broadcast to ask every supplier directly." }),
            el("button", { type: "button", text: "Broadcast this requirement",
                on: { click: () => prefillBroadcast(searchPayload) } })));
        return;
    }
    $("resultList").replaceChildren(...suppliers.map((s, index) => supplierCard(s, index, searchPayload)));
}

function supplierCard(s, index, searchPayload) {
    const [label, kind] = MATCH_LABELS[s.match_type] || [s.match_type, "neutral"];
    const reasons = s.ranking_reasons || [];
    const warnings = s.warnings || [];
    return el("div", { class: "supplier-card" + (index === 0 ? " best" : "") },
        el("div", { class: "card-title-row" },
            el("h3", { text: `${index === 0 ? "★ " : ""}${s.supplier_name}` }),
            badge(label, kind)),
        el("p", { class: "muted", text: `${s.part_name} (${s.part_number})${s.supplier_location ? " · " + s.supplier_location : ""}` }),
        el("div", { class: "supplier-details" },
            detail("Available stock", s.available_stock),
            detail("Distance", s.distance_km != null ? `${s.distance_km} km` : "-"),
            detail("Compatibility", `${s.compatibility_score}/100`),
            detail("Overall rank score", `${s.supplier_score}/100`),
            detail("Stock freshness", s.stock_freshness || "-"),
            detail("Verification", s.verification_status || "-")),
        el("div", { class: "score-bar", role: "img", "aria-label": `Compatibility ${s.compatibility_score} out of 100` },
            el("div", { class: `score-fill score-${kind}`, style: `width:${Math.max(2, Math.min(100, s.compatibility_score))}%` })),
        reasons.length ? el("ul", { class: "reason-list" }, reasons.map((r) => el("li", { text: r }))) : null,
        warnings.length ? el("ul", { class: "warning-list" }, warnings.map((w) => el("li", { text: w }))) : null,
        el("div", { class: "button-row" },
            el("button", { type: "button", class: "small secondary", text: "Confirm this stock",
                on: { click: async () => { await confirmStock(s.inventory_id); showMessage("Stock confirmed and timestamp refreshed.", false); } } }),
            el("button", { type: "button", class: "small secondary", text: "Broadcast this part",
                on: { click: () => prefillBroadcast(searchPayload) } })));
}

function detail(label, value) {
    return el("div", { text: label }, el("strong", { text: value ?? "-" }));
}

function prefillBroadcast(payload) {
    $("broadcastFactory").value = payload.factory_name || "";
    $("broadcastPart").value = payload.part_number || payload.part_name || "";
    $("broadcastQuantity").value = payload.quantity || 1;
    $("broadcastUrgency").value = payload.urgency === "normal" ? "urgent" : (payload.urgency || "urgent");
    location.hash = "broadcast"; window.scrollTo(0, 0);
}

/* ---------- supplier registration + inventory upload ---------- */
$("supplierForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const payload = {
        name: $("supplierName").value.trim(),
        location: $("supplierLocation").value.trim(),
        supplier_type: $("supplierType").value
    };
    if ($("supplierPhone").value.trim()) payload.phone = $("supplierPhone").value.trim();
    if ($("supplierLat").value !== "") payload.latitude = Number($("supplierLat").value);
    if ($("supplierLng").value !== "") payload.longitude = Number($("supplierLng").value);
    try {
        await postJson("/suppliers", payload);
        showMessage("Supplier registered.", false, "supplierMessage");
        $("supplierForm").reset();
        await loadDashboard();
    } catch (error) {
        showMessage(error.message, true, "supplierMessage");
    }
});

function readFileAsBase64(file) {
    return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result).split(",")[1] || "");
        reader.onerror = () => reject(new Error("Could not read the selected file."));
        reader.readAsDataURL(file);
    });
}

async function uploadInventory(previewOnly) {
    const file = $("uploadFile").files[0];
    const supplierId = Number($("uploadSupplier").value);
    if (!supplierId) { renderUploadError("Select a supplier first (register one if the list is empty)."); return; }
    if (!file) { renderUploadError("Choose an Excel or CSV file first."); return; }
    if (file.size > 5 * 1024 * 1024) { renderUploadError("File is larger than 5 MB."); return; }
    $("uploadReport").replaceChildren(el("p", { class: "muted", text: previewOnly ? "Analysing file..." : "Importing..." }));
    try {
        const result = await postJson("/inventory/upload", {
            supplier_id: supplierId,
            filename: file.name,
            content_base64: await readFileAsBase64(file),
            replace: $("replaceStock").checked,
            preview_only: previewOnly
        });
        renderUploadReport(result);
        if (!previewOnly) { await loadDashboard(); await loadInventory(); }
    } catch (error) {
        renderUploadError(error.message);
    }
}

function renderUploadError(message) {
    $("uploadReport").replaceChildren(el("p", { class: "error-text", text: message }));
}

function renderUploadReport(result) {
    const s = result.summary;
    const parts = [
        el("div", { class: "report-summary" },
            el("strong", { text: result.preview_only ? "Preview (nothing saved yet)" : "Import complete" }),
            el("p", { text: `${s.rows_read} rows read · ${s.rows_imported} usable · ${s.rows_rejected} rejected · ${s.rows_cleaned} cleaned/merged` }),
            result.preview_only ? null : el("p", { text: `Added ${result.database.created}, updated ${result.database.updated}, removed ${result.database.removed}.` }),
            el("p", { class: "muted", text: `Columns recognised: ${s.columns_recognised.join(", ")}` }))
    ];
    if (result.items.length) {
        const head = el("tr", {}, ["Part number", "Part name", "Category", "Qty", "Price"].map((h) => el("th", { text: h })));
        const rows = result.items.slice(0, 15).map((i) => el("tr", {},
            el("td", { text: i.part_number }), el("td", { text: i.part_name }),
            el("td", { text: i.category || "-" }), el("td", { text: i.quantity }),
            el("td", { text: i.unit_price != null ? inr(i.unit_price) : "-" })));
        parts.push(el("div", { class: "table-wrap" }, el("table", {}, el("thead", {}, head), el("tbody", {}, rows))));
        if (result.items.length > 15) parts.push(el("p", { class: "muted", text: `Showing the first 15 of ${result.items.length} cleaned items.` }));
    }
    if (result.changes.length) {
        parts.push(el("details", {}, el("summary", { text: `${result.changes.length} automatic clean-ups` }),
            el("ul", { class: "reason-list" }, result.changes.slice(0, 30).map((c) => el("li", { text: `Row ${c.row}: ${c.note}` })))));
    }
    if (result.rejected.length) {
        parts.push(el("details", { open: true }, el("summary", { text: `${result.rejected.length} rejected rows` }),
            el("ul", { class: "warning-list" }, result.rejected.slice(0, 30).map((c) => el("li", { text: `Row ${c.row}: ${c.reason}` })))));
    }
    $("uploadReport").replaceChildren(...parts);
}

$("previewUpload").addEventListener("click", () => uploadInventory(true));
$("uploadForm").addEventListener("submit", (event) => { event.preventDefault(); uploadInventory(false); });

/* ---------- analytics ---------- */
$("avoidedForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    showMessage("Calculating...", false, "avoidedResult");
    try {
        const r = await postJson("/analytics/downtime-avoided", {
            hourly_loss: Number($("avoidedLoss").value),
            hours_without_local: Number($("avoidedWithout").value),
            hours_with_local: Number($("avoidedWith").value),
            part_cost: Number($("avoidedPartCost").value || 0)
        });
        showMessage(`Your factory could avoid an estimated ${inr(r.estimated_downtime_cost_avoided)} in downtime losses ` +
            `(${r.hours_saved} h saved; est. net benefit ${inr(r.estimated_net_benefit)} after part cost). ${r.disclaimer}`,
            false, "avoidedResult");
    } catch (error) { showMessage(error.message, true, "avoidedResult"); }
});

$("downtimeForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    showMessage("Calculating...", false, "downtimeResult");
    try {
        const result = await postJson("/analytics/downtime", {
            hourly_loss: Number($("hourlyLoss").value),
            downtime_hours: Number($("downtimeHours").value)
        });
        showMessage(`Estimated downtime cost: ${inr(result.total_downtime_cost)}`, false, "downtimeResult");
    } catch (error) { showMessage(error.message, true, "downtimeResult"); }
});

$("savingsForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    showMessage("Calculating...", false, "savingsResult");
    try {
        const result = await postJson("/analytics/savings", {
            original_price: Number($("originalPrice").value),
            alternative_price: Number($("alternativePrice").value),
            quantity: Number($("savingsQuantity").value)
        });
        showMessage(`Savings per unit: ${inr(result.savings_per_unit)} · Total savings: ${inr(result.total_savings)}`, false, "savingsResult");
    } catch (error) { showMessage(error.message, true, "savingsResult"); }
});

async function loadMetrics() {
    try {
        const m = await requestJson("/analytics/pilot-metrics");
        const cards = [
            ["Suppliers in network", m.suppliers],
            ["Inventory records", m.inventory_items],
            ["Searches run", m.requests_searched],
            ["Searches with a suitable supplier", m.match_rate_percent != null ? `${m.match_rate_percent}%` : "-"],
            ["Avg. discovery time", m.avg_discovery_ms != null ? `${m.avg_discovery_ms} ms` : "-"],
            ["Emergency broadcasts", m.broadcasts_total],
            ["Broadcasts with an accepting supplier", m.broadcasts_with_accepted_response]
        ];
        $("pilotMetrics").replaceChildren(...cards.map(([label, value]) =>
            el("div", { class: "metric" }, el("span", { text: label }), el("strong", { text: value }))));
    } catch (error) {
        $("pilotMetrics").textContent = `Unable to load metrics: ${error.message}`;
    }
}

/* ---------- emergency broadcast (factory side) ---------- */
let pollTimer = null;
let currentBroadcastId = null;

$("broadcastForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const output = $("broadcastResult");
    output.style.color = "#18834e";
    output.textContent = "Sending emergency request...";
    try {
        const result = await postJson("/broadcast/emergency", {
            factory_name: $("broadcastFactory").value.trim(),
            part_name: $("broadcastPart").value.trim(),
            quantity: Number($("broadcastQuantity").value),
            urgency: $("broadcastUrgency").value
        });
        if (result.status !== "prepared") {
            output.textContent = result.message;
            $("broadcastLive").replaceChildren();
            return;
        }
        output.textContent = `Emergency request sent to ${result.total_recipients} supplier(s). ` +
            `${result.recipients.filter((r) => r.has_matching_stock).length} of them have matching stock listed.`;
        startPolling(result.broadcast_id);
        loadMetrics();
        loadPortal();
    } catch (error) {
        output.textContent = error.message;
        output.style.color = "#c0392b";
    }
});

function startPolling(broadcastId) {
    currentBroadcastId = broadcastId;
    if (pollTimer) clearInterval(pollTimer);
    refreshBroadcast();
    pollTimer = setInterval(refreshBroadcast, 3000);
}

async function refreshBroadcast() {
    if (currentBroadcastId === null) return;
    try {
        const b = await requestJson(`/broadcast/${currentBroadcastId}`);
        renderBroadcast(b);
        if (b.status !== "open" && pollTimer) { clearInterval(pollTimer); pollTimer = null; }
    } catch (error) {
        $("broadcastLive").textContent = `Unable to refresh broadcast: ${error.message}`;
    }
}

function renderBroadcast(b) {
    const s = b.summary;
    const head = el("tr", {}, ["Supplier", "Location", "Status", "Price / unit", "Qty available", "ETA", "Note"].map((h) => el("th", { text: h })));
    const rows = b.responses.map((r) => el("tr", {},
        el("td", { text: r.supplier_name }), el("td", { text: r.location || "-" }),
        el("td", {}, badge(cap(r.status), { accepted: "good", rejected: "bad", pending: "neutral" }[r.status])),
        el("td", { text: r.price != null ? inr(r.price) : "-" }),
        el("td", { text: r.quantity_available ?? "-" }),
        el("td", { text: r.eta_hours != null ? `${r.eta_hours} h` : "-" }),
        el("td", { text: r.note || "-" })));
    const accepted = b.responses.filter((r) => r.status === "accepted" && r.price != null)
        .sort((x, y) => x.price - y.price);
    $("broadcastLive").replaceChildren(
        el("div", { class: "live-header" },
            el("strong", { text: `Request #${b.id}: ${b.quantity} × ${b.part_name} for ${b.factory_name}` }),
            badge(b.status === "open" ? "OPEN" : "CLOSED", b.status === "open" ? "good" : "neutral")),
        el("p", { text: `${s.accepted} accepted · ${s.rejected} rejected · ${s.pending} waiting` + (b.status === "open" ? " (updates every 3 s)" : "") }),
        accepted.length ? el("p", { class: "best-offer", text: `Lowest accepted price: ${accepted[0].supplier_name} at ${inr(accepted[0].price)} per unit` }) : null,
        el("div", { class: "table-wrap" }, el("table", {}, el("thead", {}, head), el("tbody", {}, rows))),
        b.status === "open" ? el("button", { type: "button", class: "secondary", text: "Close request",
            on: { click: async () => { try { await postJson(`/broadcast/${b.id}/close`); refreshBroadcast(); loadPortal(); }
                catch (error) { showMessage(error.message, true, "globalMessage"); } } } }) : null);
}

/* ---------- supplier portal ---------- */
async function loadPortal() {
    const supplierId = Number($("portalSupplier").value);
    const box = $("portalInbox");
    if (!supplierId) { box.textContent = "No suppliers registered yet."; return; }
    try {
        const inbox = await requestJson(`/broadcast/supplier/${supplierId}`);
        if (!inbox.length) { box.textContent = "No emergency requests for this supplier."; return; }
        box.replaceChildren(...inbox.map((b) => portalCard(supplierId, b)));
    } catch (error) {
        box.textContent = `Unable to load requests: ${error.message}`;
    }
}

function portalCard(supplierId, b) {
    const answered = b.my_status !== "pending";
    const price = el("input", { type: "number", min: "0", step: "0.01", placeholder: "Price per unit (₹)", "aria-label": "Price per unit" });
    const qty = el("input", { type: "number", min: "0", step: "1", placeholder: "Qty available", "aria-label": "Quantity available", value: String(b.quantity) });
    const eta = el("input", { type: "number", min: "0", step: "0.1", placeholder: "Delivery ETA (hours)", "aria-label": "Delivery ETA in hours" });
    const note = el("input", { type: "text", placeholder: "Note (optional)", "aria-label": "Note" });
    const msg = el("p", { class: "message", "aria-live": "polite" });

    const respond = async (status) => {
        if (status === "accepted" && price.value === "") { msg.textContent = "Enter a price to accept."; msg.style.color = "#c0392b"; return; }
        try {
            await postJson(`/broadcast/${b.id}/respond`, {
                supplier_id: supplierId, status,
                price: price.value === "" ? null : Number(price.value),
                quantity_available: qty.value === "" ? null : Number(qty.value),
                eta_hours: eta.value === "" ? null : Number(eta.value),
                note: note.value.trim() || null
            });
            await loadPortal();
            if (currentBroadcastId === b.id) refreshBroadcast();
            loadMetrics();
        } catch (error) { msg.textContent = error.message; msg.style.color = "#c0392b"; }
    };

    return el("div", { class: "supplier-card" },
        el("div", { class: "card-title-row" },
            el("h3", { text: `#${b.id}: ${b.quantity} × ${b.part_name}` }),
            badge(answered ? cap(b.my_status) : "Needs response", answered ? (b.my_status === "accepted" ? "good" : "bad") : "warn")),
        el("p", { class: "muted", text: `From ${b.factory_name} · ${cap(b.urgency)} · ${formatTime(b.created_at)}${b.status !== "open" ? " · CLOSED" : ""}` }),
        answered
            ? el("p", { text: b.my_status === "accepted"
                ? `You offered ${b.my_quantity ?? "?"} unit(s) at ${b.my_price != null ? inr(b.my_price) : "?"}${b.my_eta_hours != null ? `, ETA ${b.my_eta_hours} h` : ""}.`
                : "You declined this request." })
            : (b.status === "open"
                ? el("div", {},
                    el("div", { class: "form-grid portal-form" }, price, qty, eta, note),
                    el("div", { class: "button-row" },
                        el("button", { type: "button", text: "Accept", on: { click: () => respond("accepted") } }),
                        el("button", { type: "button", class: "secondary", text: "Reject", on: { click: () => respond("rejected") } })),
                    msg)
                : el("p", { class: "muted", text: "This request is closed." })));
}

$("portalSupplier").addEventListener("change", loadPortal);
$("refreshPortal").addEventListener("click", loadPortal);

/* ---------- demo data ---------- */
$("demoButton").addEventListener("click", async () => {
    const button = $("demoButton");
    button.disabled = true;
    try {
        let result;
        try {
            result = await postJson("/demo/seed", {});
        } catch (error) {
            if (error.status !== 409) throw error;
            if (!window.confirm("Data already exists. Replace ALL suppliers, inventory, requests and broadcasts with sample data?")) return;
            result = await postJson("/demo/seed?reset=true", {});
        }
        showMessage(`Loaded ${result.suppliers} sample suppliers and ${result.inventory_items} inventory items. ${result.note}`, false, "globalMessage");
        await refreshAll();
    } catch (error) {
        showMessage(error.message, true, "globalMessage");
    } finally { button.disabled = false; }
});

$("refreshInventory").addEventListener("click", loadInventory);
$("refreshRequests").addEventListener("click", loadRequests);
$("refreshMetrics").addEventListener("click", loadMetrics);

async function refreshAll() {
    await loadDashboard();
    await Promise.all([loadInventory(), loadRequests(), loadMetrics(), loadPortal()]);
}

async function initialize() {
    if (await checkBackend()) await refreshAll();
}
initialize();
