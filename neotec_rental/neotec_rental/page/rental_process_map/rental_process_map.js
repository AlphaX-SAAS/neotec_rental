// Copyright (c) 2026, Neotec Integrated Solutions and contributors
// Neotec Rental - Rental Process Map.
// A swim-lane flow chart of the whole hire cycle. Every step opens the real list or a new
// document, shows a live count of work waiting at that step, and explains the system rule
// that guards it. The lane for the current user's role is highlighted.


// Styles ship with the page so it renders even before a site asset build.
const NRPM_CSS_CSS = `/* Neotec Rental - process map */
.nrpm-wrap { padding: 6px 2px 36px; }
.nrpm-header { text-align: center; margin: 4px 0 16px; position: relative; }
.nrpm-title { font-size: 22px; font-weight: 800; color: #0b3954; }
.nrpm-sub { font-size: 13px; color: var(--text-muted); }
.nrpm-brand { position: absolute; inset-inline-end: 8px; top: 4px; font-weight: 700; font-size: 12px; color: #0e7490; letter-spacing: .04em; }
.nrpm-scroll { overflow-x: auto; padding-bottom: 6px; }
.nrpm-cols, .nrpm-grid { display: grid; grid-template-columns: repeat(5, minmax(200px, 1fr)); column-gap: 12px; min-width: 1080px; }
.nrpm-head { position: sticky; top: 0; z-index: 4; padding: 10px 6px; border-radius: 10px 10px 0 0; border-bottom: 3px solid; font-weight: 700; font-size: 13px; display: flex; flex-direction: column; align-items: center; gap: 3px; }
.nrpm-head-icon svg { width: 20px; height: 20px; }
.nrpm-you { font-size: 10px; font-weight: 700; background: #0b3954; color: #fff; border-radius: 999px; padding: 1px 8px; }
.nrpm-mine-bg { box-shadow: inset 0 0 0 2px #0b3954; }
.nrpm-grid { position: relative; row-gap: 28px; padding: 24px 0 16px; }
.nrpm-lane-bg { border-radius: 0 0 10px 10px; }
.nrpm-node { position: relative; z-index: 2; justify-self: center; align-self: center; width: 90%; }
.nrpm-step { border: 1.5px solid; border-radius: 12px; padding: 8px 10px 9px; box-shadow: 0 1px 4px rgba(15,23,42,.10); text-align: center; }
.nrpm-step-head { display: flex; align-items: center; justify-content: center; gap: 6px; }
.nrpm-num { color: #fff; border-radius: 50%; min-width: 20px; height: 20px; display: inline-flex; align-items: center; justify-content: center; font-size: 11px; font-weight: 800; }
.nrpm-step-title { font-weight: 700; font-size: 12.5px; line-height: 1.3; }
.nrpm-step-desc { font-size: 11px; margin: 4px 0 5px; opacity: .92; }
.nrpm-note { border: 1.5px dashed; border-radius: 10px; padding: 7px 10px; font-size: 11.5px; font-weight: 700; text-align: center; width: 82%; background: #fff; }
.nrpm-links { display: flex; flex-wrap: wrap; gap: 4px; justify-content: center; margin-top: 5px; }
.nrpm-chip { display: inline-flex; border: 1px solid rgba(15,23,42,.18); border-radius: 999px; overflow: hidden; font-size: 11px; background: #fff; }
.nrpm-chip a { padding: 2px 8px; text-decoration: none; font-weight: 600; color: #0f172a; }
.nrpm-chip a.nrpm-new { border-inline-start: 1px solid rgba(15,23,42,.18); font-weight: 800; }
.nrpm-chip a:hover { background: rgba(15,23,42,.06); text-decoration: none; }
.nrpm-count { display: inline-block; font-size: 11px; font-weight: 700; padding: 1px 9px; border-radius: 999px; background: #0b3954; color: #fff; }
.nrpm-count-alert { background: #dc2626; }
.nrpm-count-zero { background: #cbd5e1; color: #334155; }
.nrpm-term { width: 150px; border-radius: 999px; padding: 8px 6px; color: #fff; text-align: center; font-weight: 700; font-size: 12px; box-shadow: 0 1px 4px rgba(15,23,42,.18); }
.nrpm-start { background: #0e7490; }
.nrpm-end { background: #0b3954; }
.nrpm-dwrap { display: flex; justify-content: center; width: auto; }
.nrpm-diamond { width: 96px; height: 96px; border: 1.5px solid; transform: rotate(45deg); border-radius: 12px; display: flex; align-items: center; justify-content: center; box-shadow: 0 1px 4px rgba(15,23,42,.10); }
.nrpm-diamond span { transform: rotate(-45deg); font-size: 11px; font-weight: 800; text-align: center; line-height: 1.25; }
.nrpm-svg { position: absolute; inset: 0; z-index: 1; pointer-events: none; overflow: visible; }
.nrpm-lbl { font-size: 10.5px; font-weight: 800; fill: #1e293b; paint-order: stroke; stroke: #fff; stroke-width: 3.5px; }
.nrpm-out-head { font-weight: 800; font-size: 13px; color: #0b3954; margin: 18px 2px 8px; }
.nrpm-outs { row-gap: 10px; }
.nrpm-out { border: 1.5px solid; border-radius: 10px; padding: 9px 10px; }
.nrpm-out-title { display: flex; align-items: center; gap: 6px; font-weight: 800; font-size: 12.5px; margin-bottom: 4px; }
.nrpm-out-item { display: block; font-size: 11px; text-decoration: none; }
.nrpm-out-item:hover { text-decoration: underline; }
.nrpm-foot { font-size: 11px; color: var(--text-muted); margin-top: 10px; }
.nrpm-rule { border-bottom: 1px dotted currentColor; cursor: help; position: relative; font-weight: 700; white-space: nowrap; outline: none; }
.nrpm-tip { display: none; position: absolute; left: 50%; bottom: calc(100% + 8px); transform: translateX(-50%); width: 240px; background: #0f172a; color: #fff; font-size: 11px; font-weight: 400; line-height: 1.45; padding: 8px 10px; border-radius: 8px; box-shadow: 0 6px 16px rgba(0,0,0,.25); z-index: 50; white-space: normal; text-align: start; pointer-events: none; }
.nrpm-rule:hover .nrpm-tip, .nrpm-rule:focus .nrpm-tip { display: block; }`;
function nrpm_css_styles() {
	if (!document.getElementById("nrpm-css")) $("<style>").attr("id", "nrpm-css").text(NRPM_CSS_CSS).appendTo("head");
}

frappe.pages["rental-process-map"].on_page_load = function (wrapper) {
	nrpm_css_styles();
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Rental Process Map"), single_column: true });
	wrapper.nr_map = new NeotecRentalProcessMap(page);
};

frappe.pages["rental-process-map"].on_page_show = function (wrapper) {
	if (!wrapper.nr_map) return;
	wrapper.nr_map.load_counts();
	setTimeout(() => wrapper.nr_map.draw_edges(), 60);
};

const NRPM_RULES = {
	"RR-01": "A unit cannot be booked twice for overlapping times. The server checks every submitted contract, the turnaround buffer and open workshop holds.",
	"RR-02": "Prices come from one resolver: contract override, then customer card, then default card. Tiers are capped so a longer hire never costs less.",
	"RR-03": "A deposit set on the contract is tracked as Pending until a linked Payment Entry is submitted.",
	"RR-04": "Only Available units on a Reserved line can go out. Early dispatch re-checks the extra window.",
	"RR-05": "Extending, adding a unit or moving a reservation is re-checked for clashes and re-priced before it is saved.",
	"RR-06": "Overdue units are flagged hourly, the contract owner is assigned once, and the unit blocks all later bookings until it is back.",
	"RR-07": "A Damaged or Not Working return opens a Service Order and holds the unit out of the pool.",
	"RR-08": "Only the workshop or a rental manager can sign off. Sign-off returns the unit to Available.",
	"RR-09": "Hire is billed cumulatively, so periodic invoices always add up to the contract price. Damage lines are billed once.",
	"RR-10": "Only one draft invoice per contract at a time, so nothing is billed twice.",
};

const NRPM_LANES = [
	{ key: 1, icon: "users", label: "Customer", roles: [], tint: "#e0f2fe", soft: "#f0f9ff", edge: "#0369a1", ink: "#0c4a6e" },
	{ key: 2, icon: "calendar", label: "Hire Desk", roles: ["Rental Hire Desk"], tint: "#dbeafe", soft: "#eff6ff", edge: "#1d4ed8", ink: "#1e3a8a" },
	{ key: 3, icon: "stock", label: "Yard and Logistics", roles: ["Rental Yard"], tint: "#ffedd5", soft: "#fff7ed", edge: "#c2410c", ink: "#7c2d12" },
	{ key: 4, icon: "tool", label: "Workshop", roles: ["Rental Workshop"], tint: "#f3e8ff", soft: "#faf5ff", edge: "#7e22ce", ink: "#581c87" },
	{ key: 5, icon: "accounting", label: "Accounts", roles: ["Rental Accounts"], tint: "#dcfce7", soft: "#f0fdf4", edge: "#15803d", ink: "#14532d" },
];

// link: [label, kind, target, route_options]   kind = doctype | page | report
const NRPM_NODES = [
	{ id: "start", lane: 1, row: 1, kind: "start", title: "Customer needs equipment" },
	{ id: "s1", lane: 2, row: 2, kind: "step", num: 1, title: "Enquiry and Availability Check",
		desc: "Find a free unit for the dates, or the nearest alternative (RR-01)", count: "units_available", count_label: "free now",
		links: [["Availability Board", "page", "rental-board"], ["Customer", "doctype", "Customer"]] },
	{ id: "s2", lane: 2, row: 3, kind: "step", num: 2, title: "Quote the Hire",
		desc: "Rate card tiers, minimum hire and part-day rules (RR-02)", count: "contracts_draft", count_label: "draft quotes",
		links: [["Draft Contracts", "doctype", "Rental Contract", { docstatus: 0 }], ["Rate Card", "doctype", "Rental Rate Card"]] },
	{ id: "d1", lane: 1, row: 4, kind: "decision", title: "Customer\naccepts?" },
	{ id: "n1", lane: 1, row: 5, kind: "note", title: "Offer another unit, dates or rate" },
	{ id: "s3", lane: 2, row: 6, kind: "step", num: 3, title: "Submit Contract and Collect Deposit",
		desc: "Units are now Reserved and protected (RR-01, RR-03)", count: "contracts_reserved", count_label: "reserved",
		links: [["Reserved", "doctype", "Rental Contract", { status: "Reserved" }], ["Payment Entry", "doctype", "Payment Entry"]] },
	{ id: "s4", lane: 3, row: 7, kind: "step", num: 4, title: "Prepare and Dispatch",
		desc: "Checklist: meter, fuel, accessories, photos, signature (RR-04)", count: "deliveries_open", count_label: "to dispatch",
		links: [["Deliveries", "doctype", "Rental Movement", { movement_type: "Delivery" }], ["Rental Unit", "doctype", "Rental Unit"]] },
	{ id: "s5", lane: 1, row: 8, kind: "step", num: 5, title: "Equipment On Hire at Site",
		desc: "Extend, add units, exchange or move site (RR-05)", count: "contracts_active", count_label: "active",
		links: [["Active Contracts", "doctype", "Rental Contract", { status: "Active" }], ["Exchanges", "doctype", "Rental Movement", { movement_type: "Exchange" }]] },
	{ id: "d2", lane: 2, row: 9, kind: "decision", title: "Back on\ntime?" },
	{ id: "n2", lane: 2, row: 10, kind: "note", title: "Overdue: owner assigned, unit blocked (RR-06)", count: "contracts_overdue", count_label: "overdue", alert: 1,
		links: [["Overdue Returns", "report", "Overdue Returns"]] },
	{ id: "s6", lane: 3, row: 11, kind: "step", num: 6, title: "Pickup and Return Inspection",
		desc: "Record condition, readings and any damage with photos", count: "pickups_open", count_label: "to collect",
		links: [["Pickups", "doctype", "Rental Movement", { movement_type: "Pickup" }]] },
	{ id: "d3", lane: 3, row: 12, kind: "decision", title: "Damage\nfound?" },
	{ id: "s7", lane: 4, row: 13, kind: "step", num: 7, title: "Workshop Service Order",
		desc: "Unit held out of the pool automatically (RR-07)", count: "service_open", count_label: "in workshop",
		links: [["Service Orders", "doctype", "Rental Service Order", { status: ["in", ["Open", "In Progress"]] }]] },
	{ id: "s8", lane: 4, row: 14, kind: "step", num: 8, title: "Repair and Sign-off",
		desc: "Release the unit back to the fleet (RR-08)", count: "units_repair", count_label: "under repair",
		links: [["Under Repair", "doctype", "Rental Unit", { status: "Under Repair" }]] },
	{ id: "s9", lane: 5, row: 15, kind: "step", num: 9, title: "Invoice Hire and Damage",
		desc: "Cumulative billing, damage lines, default VAT (RR-09, RR-10)", count: "invoices_draft", count_label: "draft invoices",
		links: [["Sales Invoice", "doctype", "Sales Invoice", { rental_contract: ["is", "set"] }], ["Damage Recovery", "report", "Damage Recovery"]] },
	{ id: "s10", lane: 5, row: 16, kind: "step", num: 10, title: "Refund Deposit and Close",
		desc: "Contract shows Completed once every unit is back", count: "deposits_to_refund", count_label: "deposits to refund",
		links: [["Completed", "doctype", "Rental Contract", { status: "Completed" }], ["Payment Entry", "doctype", "Payment Entry"]] },
	{ id: "end", lane: 5, row: 17, kind: "end", title: "Hire closed" },
	{ id: "n3", lane: 5, row: 18, kind: "note", title: "Measure: utilization, yield and idle units",
		links: [["Utilization", "report", "Rental Utilization"], ["Idle Units", "report", "Idle Asset Aging"]] },
];

// [from, to, {label, dashed}]  routing is decided automatically from positions
const NRPM_EDGES = [
	["start", "s1"], ["s1", "s2"], ["s2", "d1"],
	["d1", "n1", { label: "No" }], ["n1", "s1", { loop: 1 }],
	["d1", "s3", { label: "Yes" }],
	["s3", "s4"], ["s4", "s5"], ["s5", "d2"],
	["d2", "n2", { label: "No" }], ["n2", "s6"],
	["d2", "s6", { label: "Yes" }],
	["s6", "d3"],
	["d3", "s7", { label: "Yes" }], ["s7", "s8"],
	["s8", "s9", { label: "damage charge", dashed: 1 }],
	["d3", "s9", { label: "No", via: "bottom" }],
	["s9", "s10"], ["s10", "end"],
	["end", "n3", { dashed: 1 }],
];

const NRPM_OUTPUTS = [
	{ lane: 2, title: "Booking", items: [["Reserved contract", "Rental Contract"], ["Price breakdown per line", "Rental Contract"], ["Deposit receipt", "Payment Entry"]] },
	{ lane: 3, title: "Dispatch", items: [["Delivery note with signature", "Rental Movement"], ["Out condition and meter", "Rental Unit"]] },
	{ lane: 1, title: "On Hire", items: [["Extensions and exchanges", "Rental Contract"], ["Site transfers", "Rental Movement"]] },
	{ lane: 4, title: "Return and Workshop", items: [["Return inspection", "Rental Movement"], ["Service order and sign-off", "Rental Service Order"]] },
	{ lane: 5, title: "Billing and Close", items: [["Hire and damage invoice", "Sales Invoice"], ["Deposit refund", "Payment Entry"]] },
];

class NeotecRentalProcessMap {
	constructor(page) {
		this.page = page;
		this.counts = {};
		page.set_primary_action(__("Refresh"), () => this.load_counts(), "refresh");
		page.add_inner_button(__("Availability Board"), () => frappe.set_route("rental-board"));
		this.my_lanes = NRPM_LANES.filter((l) => l.roles.some((r) => frappe.user.has_role(r))).map((l) => l.key);
		if (frappe.user.has_role("Rental Manager")) this.my_lanes = [];
		this.render();
		this.load_counts();
	}

	load_counts() {
		frappe.xcall("neotec_rental.api.get_process_counts").then((c) => {
			this.counts = c || {};
			$(this.page.body).find("[data-count]").each((_, el) => {
				const v = this.counts[el.dataset.count];
				const $el = $(el);
				if (v === undefined || v === null) return $el.hide();
				$el.find(".nrpm-count-n").text(v);
				$el.toggleClass("nrpm-count-zero", !v).show();
			});
		});
	}

	esc(t) { return frappe.utils.escape_html(t || ""); }

	rules(text) {
		return this.esc(text).replace(/RR-\d{2}/g, (code) => NRPM_RULES[code]
			? `<span class="nrpm-rule" tabindex="0">${code}<span class="nrpm-tip"><b>${code}</b> ${this.esc(__(NRPM_RULES[code]))}</span></span>`
			: code);
	}

	href(kind, target, opts) {
		if (kind === "page") return `/app/${target}`;
		if (kind === "report") return `/app/query-report/${encodeURIComponent(target)}`;
		let url = `/app/${frappe.router.slug(target)}`;
		if (opts) {
			const q = Object.entries(opts).map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(typeof v === "string" || typeof v === "number" ? v : JSON.stringify(v))}`);
			url += "?" + q.join("&");
		}
		return url;
	}

	chips(links) {
		return (links || []).map(([label, kind, target, opts]) => {
			const plus = kind === "doctype" && frappe.model.can_create(target)
				? `<a class="nrpm-new" href="/app/${frappe.router.slug(target)}/new" title="${__("New")}">+</a>` : "";
			const icon = kind === "report" ? "&#9638; " : kind === "page" ? "&#9638; " : "";
			return `<span class="nrpm-chip"><a href="${this.href(kind, target, opts)}">${icon}${this.esc(__(label))}</a>${plus}</span>`;
		}).join("");
	}

	badge(n) {
		if (!n.count) return "";
		return `<span class="nrpm-count ${n.alert ? "nrpm-count-alert" : ""}" data-count="${n.count}" style="display:none">
			<span class="nrpm-count-n">-</span> ${this.esc(__(n.count_label))}</span>`;
	}

	node(n) {
		const L = NRPM_LANES[n.lane - 1];
		const pos = `grid-column:${n.lane};grid-row:${n.row}`;
		if (n.kind === "start" || n.kind === "end") {
			return `<div class="nrpm-node nrpm-term nrpm-${n.kind}" id="nrpm-${n.id}" style="${pos}">${this.esc(__(n.title))}</div>`;
		}
		if (n.kind === "decision") {
			return `<div class="nrpm-node nrpm-dwrap" id="nrpm-${n.id}" style="${pos}">
				<div class="nrpm-diamond" style="border-color:${L.edge};background:${L.soft}"><span style="color:${L.ink}">${this.esc(__(n.title)).replace(/\n/g, "<br>")}</span></div></div>`;
		}
		if (n.kind === "note") {
			return `<div class="nrpm-node nrpm-note" id="nrpm-${n.id}" style="${pos};border-color:${L.edge};color:${L.ink}">
				${this.rules(__(n.title))} ${this.badge(n)}
				${n.links ? `<div class="nrpm-links">${this.chips(n.links)}</div>` : ""}</div>`;
		}
		return `<div class="nrpm-node nrpm-step" id="nrpm-${n.id}" style="${pos};border-color:${L.edge};background:${L.tint}">
			<div class="nrpm-step-head"><span class="nrpm-num" style="background:${L.edge}">${n.num}</span>
				<span class="nrpm-step-title" style="color:${L.ink}">${this.esc(__(n.title))}</span></div>
			<div class="nrpm-step-desc" style="color:${L.ink}">${this.rules(__(n.desc))}</div>
			${this.badge(n)}
			<div class="nrpm-links">${this.chips(n.links)}</div></div>`;
	}

	render() {
		const rows = Math.max(...NRPM_NODES.map((n) => n.row));
		const heads = NRPM_LANES.map((l) => `<div class="nrpm-head ${this.my_lanes.includes(l.key) ? "nrpm-mine" : ""}" style="background:${l.tint};color:${l.ink};border-color:${l.edge}">
			<span class="nrpm-head-icon">${frappe.utils.icon(l.icon, "md")}</span>${this.esc(__(l.label))}
			${this.my_lanes.includes(l.key) ? `<span class="nrpm-you">${__("Your lane")}</span>` : ""}</div>`).join("");
		const bgs = NRPM_LANES.map((l) => `<div class="nrpm-lane-bg ${this.my_lanes.includes(l.key) ? "nrpm-mine-bg" : ""}" style="grid-column:${l.key};grid-row:1 / ${rows + 1};background:${l.soft}"></div>`).join("");
		const outputs = NRPM_OUTPUTS.map((o, i) => {
			const L = NRPM_LANES[o.lane - 1];
			return `<div class="nrpm-out" style="border-color:${L.edge};background:${L.tint}">
				<div class="nrpm-out-title" style="color:${L.ink}"><span class="nrpm-num" style="background:${L.edge}">${i + 1}</span>${this.esc(__(o.title))}</div>
				${o.items.map(([t, dt]) => `<a class="nrpm-out-item" style="color:${L.ink}" href="/app/${frappe.router.slug(dt)}">&rsaquo; ${this.esc(__(t))}</a>`).join("")}</div>`;
		}).join("");

		$(this.page.body).html(`
			<div class="nrpm-wrap">
				<div class="nrpm-header">
					<div class="nrpm-title">${__("Equipment Hire Process")}</div>
					<div class="nrpm-sub">${__("From enquiry to closed hire. Click a step to open its documents, or + to create one. Numbers show work waiting at each step.")}</div>
					<div class="nrpm-brand">Neotec Rental</div>
				</div>
				<div class="nrpm-scroll">
					<div class="nrpm-cols">${heads}</div>
					<div class="nrpm-grid" id="nrpm-grid" style="grid-template-rows:repeat(${rows}, auto)">
						${bgs}
						<svg class="nrpm-svg" id="nrpm-svg"><defs>
							<marker id="nrpm-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="#475569"/></marker>
						</defs></svg>
						${NRPM_NODES.map((n) => this.node(n)).join("")}
					</div>
					<div class="nrpm-out-head">${__("What each stage produces")}</div>
					<div class="nrpm-cols nrpm-outs">${outputs}</div>
				</div>
				<div class="nrpm-foot">${__("Hover an RR code to see the rule the system enforces at that step.")}</div>
			</div>`);

		const draw = () => this.draw_edges();
		setTimeout(draw, 80);
		$(window).off("resize.nrpm").on("resize.nrpm", frappe.utils.debounce(draw, 150));
	}

	draw_edges() {
		const grid = document.getElementById("nrpm-grid");
		const svg = document.getElementById("nrpm-svg");
		if (!grid || !svg) return;
		const g = grid.getBoundingClientRect();
		svg.setAttribute("width", grid.scrollWidth);
		svg.setAttribute("height", grid.scrollHeight);
		svg.querySelectorAll("path.nrpm-e, text").forEach((el) => el.remove());
		const rect = (id) => {
			const el = document.getElementById("nrpm-" + id);
			if (!el) return null;
			const r = (el.querySelector(".nrpm-diamond") || el).getBoundingClientRect();
			const x = r.left - g.left, y = r.top - g.top;
			return { x, y, w: r.width, h: r.height, cx: x + r.width / 2, cy: y + r.height / 2, b: y + r.height, r: x + r.width };
		};
		const add = (tag, attrs, text) => {
			const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
			Object.entries(attrs).forEach(([k, v]) => el.setAttribute(k, v));
			if (text) el.textContent = text;
			svg.appendChild(el);
		};
		NRPM_EDGES.forEach(([from, to, o = {}]) => {
			const a = rect(from), b = rect(to);
			if (!a || !b) return;
			let d, lx, ly;
			if (o.loop || b.y < a.y) {
				// back-loop: run up the gutter beside the target and enter its side
				if (b.x > a.r) {
					const gx = b.x - 7;
					d = `M${a.r} ${a.cy}H${gx}V${b.cy}H${b.x}`;
				} else {
					const gx = Math.max(Math.min(a.x, b.x) - 14, 3);
					d = `M${a.x} ${a.cy}H${gx}V${b.cy}H${b.x}`;
				}
				lx = a.r + 4; ly = a.cy - 6;
			} else if (o.via === "bottom") {
				// leave from the bottom so it never shares a line with a side exit
				const y = b.y - 16;
				d = `M${a.cx} ${a.b}V${y}H${b.cx}V${b.y}`;
				lx = a.cx + 6; ly = a.b + 16;
			} else if (Math.abs(a.cx - b.cx) < 4) {
				d = `M${a.cx} ${a.b}V${b.y}`;
				lx = a.cx + 8; ly = (a.b + b.y) / 2 + 4;
			} else if (Math.abs(a.cy - b.cy) < 30) {
				const fx = b.cx > a.cx ? a.r : a.x, tx = b.cx > a.cx ? b.x : b.r;
				d = `M${fx} ${a.cy}H${tx}`;
				lx = (fx + tx) / 2 - 8; ly = a.cy - 6;
			} else {
				// leave from the side facing the target, run across, drop into the top
				const fx = b.cx > a.cx ? a.r : a.x;
				d = `M${fx} ${a.cy}H${b.cx}V${b.y}`;
				lx = fx + (b.cx > a.cx ? 6 : -30); ly = a.cy - 6;
			}
			add("path", { d, class: "nrpm-e", fill: "none", stroke: "#475569", "stroke-width": "1.7",
				"marker-end": "url(#nrpm-arrow)", ...(o.dashed ? { "stroke-dasharray": "6 4" } : {}) });
			if (o.label) add("text", { x: lx, y: ly, class: "nrpm-lbl" }, __(o.label));
		});
	}
}
