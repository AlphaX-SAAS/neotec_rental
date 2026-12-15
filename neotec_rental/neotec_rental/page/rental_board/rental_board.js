// Copyright (c) 2026, Neotec Integrated Solutions and contributors
// Neotec Rental - availability board. Every read and write goes through neotec_rental.api.


// Styles ship with the page so it renders even before a site asset build.
const NRBOARD_CSS_CSS = `/* Neotec Rental - availability board */
.nr-board-wrap { padding: 8px 0; }
.nr-legend { display: flex; flex-wrap: wrap; gap: 14px; align-items: center; font-size: 12px; margin-bottom: 10px; }
.nr-sw { display: inline-block; width: 14px; height: 10px; border-radius: 3px; margin-inline-end: 5px; vertical-align: middle; }
.nr-board { overflow: auto; max-height: calc(100vh - 260px); border: 1px solid var(--border-color); border-radius: 8px; background: var(--card-bg, var(--bg-color)); user-select: none; }
.nr-head, .nr-row, .nr-group { display: flex; min-width: max-content; }
.nr-head { position: sticky; top: 0; z-index: 4; background: var(--subtle-fg, var(--bg-color)); border-bottom: 1px solid var(--border-color); }
.nr-label { position: sticky; inset-inline-start: 0; z-index: 3; width: 210px; min-width: 210px; padding: 6px 10px; background: inherit; border-inline-end: 1px solid var(--border-color); }
.nr-row .nr-label { background: var(--card-bg, var(--bg-color)); }
.nr-head .nr-label { background: var(--subtle-fg, var(--bg-color)); }
.nr-days { display: flex; }
.nr-day { text-align: center; font-size: 11px; line-height: 1.25; padding: 4px 0; border-inline-end: 1px solid var(--border-color); }
.nr-group { background: var(--subtle-accent, var(--control-bg)); font-weight: 600; font-size: 12px; }
.nr-group .nr-label { background: var(--subtle-accent, var(--control-bg)); padding: 4px 10px; }
.nr-row { border-bottom: 1px solid var(--border-color); min-height: 46px; }
.nr-row:hover .nr-label { background: var(--highlight-color, var(--control-bg)); }
.nr-track { position: relative; display: flex; cursor: crosshair; }
.nr-cell { border-inline-end: 1px solid var(--border-color); height: 100%; min-height: 45px; }
.nr-weekend { background: rgba(127, 127, 127, 0.07); }
.nr-today { background: rgba(14, 116, 144, 0.12); }
.nr-dot { padding: 0 !important; width: 8px; height: 8px; display: inline-block; border-radius: 50%; margin-inline-end: 4px; }
.nr-bar { position: absolute; top: 9px; height: 27px; border-radius: 6px; font-size: 11px; line-height: 27px; padding: 0 7px; color: #fff; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; cursor: pointer; box-shadow: 0 1px 2px rgba(0,0,0,.15); z-index: 2; }
.nr-bar.nr-dragging { opacity: .8; outline: 2px dashed #0b3954; cursor: grabbing; }
.nr-reserved, .nr-sw.nr-reserved { background: #2563eb; }
.nr-onhire, .nr-sw.nr-onhire { background: #ea8a0c; }
.nr-overdue, .nr-sw.nr-overdue { background: #dc2626; }
.nr-returned, .nr-sw.nr-returned { background: #16a34a; opacity: .55; }
.nr-repair, .nr-sw.nr-repair { background: repeating-linear-gradient(45deg, #6b7280, #6b7280 6px, #9ca3af 6px, #9ca3af 12px); }
.nr-bar[data-status="Reserved"] { cursor: grab; }
.nr-select { display: none; position: absolute; top: 4px; bottom: 4px; background: rgba(37, 99, 235, 0.18); border: 2px dashed #2563eb; border-radius: 6px; pointer-events: none; z-index: 1; }
.nr-empty { padding: 30px; text-align: center; }
.nr-quote { margin-top: 6px; padding: 10px 12px; border-radius: 8px; background: var(--subtle-accent, var(--control-bg)); }`;
function nrboard_css_styles() {
	if (!document.getElementById("nrboard-css")) $("<style>").attr("id", "nrboard-css").text(NRBOARD_CSS_CSS).appendTo("head");
}

frappe.pages["rental-board"].on_page_load = function (wrapper) {
	nrboard_css_styles();
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Rental Availability Board"), single_column: true });
	wrapper.rental_board = new NeotecRentalBoard(page, wrapper);
};

frappe.pages["rental-board"].on_page_show = function (wrapper) {
	const b = wrapper.rental_board;
	if (b && frappe.route_options) {
		Object.entries(frappe.route_options).forEach(([k, v]) => b.fields[k] && b.fields[k].set_value(v));
		frappe.route_options = null;
	}
};

class NeotecRentalBoard {
	constructor(page, wrapper) {
		this.page = page;
		this.wrapper = $(wrapper);
		this.day_px = 44;
		this.fields = {};
		this.make_filters();
		this.$root = $(`<div class="nr-board-wrap">
			<div class="nr-legend">
				<span><i class="nr-sw nr-reserved"></i>${__("Reserved")}</span>
				<span><i class="nr-sw nr-onhire"></i>${__("On Hire")}</span>
				<span><i class="nr-sw nr-overdue"></i>${__("Overdue")}</span>
				<span><i class="nr-sw nr-returned"></i>${__("Returned")}</span>
				<span><i class="nr-sw nr-repair"></i>${__("Workshop")}</span>
				<span class="text-muted">${__("Drag across empty days to reserve. Drag a blue bar to move it. Click a bar to open the contract.")}</span>
			</div>
			<div class="nr-board"></div>
		</div>`).appendTo(page.main);
		this.$board = this.$root.find(".nr-board");
		page.set_primary_action(__("Refresh"), () => this.load(), "refresh");
		page.add_inner_button(__("Today"), () => this.fields.start_date.set_value(frappe.datetime.get_today()));
		page.add_inner_button(__("Previous"), () => this.shift(-1));
		page.add_inner_button(__("Next"), () => this.shift(1));
		$(document).on("mouseup.nrboard", (e) => this.end_drag(e));
		this.load();
	}

	make_filters() {
		const add = (df) => {
			this.fields[df.fieldname] = this.page.add_field({ ...df, change: () => this.load() });
		};
		add({ fieldname: "start_date", label: __("From"), fieldtype: "Date", default: frappe.datetime.add_days(frappe.datetime.get_today(), -2) });
		add({ fieldname: "days", label: __("Days"), fieldtype: "Select", options: "7\n14\n30\n60\n90", default: "14" });
		add({ fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company") });
		add({ fieldname: "depot", label: __("Depot"), fieldtype: "Link", options: "Warehouse" });
		add({ fieldname: "item_group", label: __("Category"), fieldtype: "Link", options: "Item Group" });
		add({ fieldname: "item", label: __("Item"), fieldtype: "Link", options: "Item" });
	}

	args() {
		const a = {};
		Object.entries(this.fields).forEach(([k, f]) => (a[k] = f.get_value()));
		return a;
	}

	shift(dir) {
		const days = parseInt(this.fields.days.get_value() || 14);
		this.fields.start_date.set_value(frappe.datetime.add_days(this.fields.start_date.get_value(), dir * days));
	}

	load() {
		if (this._loading) return;
		this._loading = true;
		frappe.xcall("neotec_rental.api.get_board_data", this.args())
			.then((d) => { this.data = d; this.render(); })
			.finally(() => (this._loading = false));
	}

	// ------------------------------------------------------------------ geometry
	day_index(dt) {
		const start = moment(this.data.start);
		return moment(dt).diff(start, "minutes") / 1440;
	}

	date_at(i) {
		return moment(this.data.start).add(i, "days");
	}

	render() {
		const d = this.data;
		const days = d.days;
		const width = days * this.day_px;
		const today = moment().format("YYYY-MM-DD");
		let head = "";
		for (let i = 0; i < days; i++) {
			const m = this.date_at(i);
			const cls = [m.day() === 5 || m.day() === 6 ? "nr-weekend" : "", m.format("YYYY-MM-DD") === today ? "nr-today" : ""].join(" ");
			head += `<div class="nr-day ${cls}" style="width:${this.day_px}px"><div>${m.format("dd")}</div><b>${m.format("D")}</b><div class="text-muted">${m.format("MMM")}</div></div>`;
		}

		const by_unit = {};
		d.bookings.forEach((b) => (by_unit[b.rental_unit] = by_unit[b.rental_unit] || []).push(b));
		const rep_unit = {};
		d.repairs.forEach((r) => (rep_unit[r.rental_unit] = rep_unit[r.rental_unit] || []).push(r));

		let rows = "", group = null;
		d.units.forEach((u) => {
			if (u.item_group !== group) {
				group = u.item_group;
				rows += `<div class="nr-group"><div class="nr-label">${frappe.utils.escape_html(group || __("Uncategorised"))}</div><div style="width:${width}px"></div></div>`;
			}
			let bars = "";
			(by_unit[u.name] || []).forEach((b) => (bars += this.bar_html(b, days)));
			(rep_unit[u.name] || []).forEach((r) => {
				const s = Math.max(this.day_index(r.reported_on), 0);
				const e = r.expected_ready ? Math.min(this.day_index(moment(r.expected_ready).add(1, "day")), days) : days;
				if (e > 0 && s < days)
					bars += `<div class="nr-bar nr-repair" style="left:${s * this.day_px}px;width:${Math.max((e - s) * this.day_px, 4)}px" data-so="${r.name}" title="${__("Workshop")} ${r.name}">${r.name}</div>`;
			});
			const status_cls = { Available: "green", "On Hire": "orange", "Under Repair": "red", "Off Fleet": "gray" }[u.status];
			let grid = "";
			for (let i = 0; i < days; i++) {
				const m = this.date_at(i);
				grid += `<div class="nr-cell ${m.day() === 5 || m.day() === 6 ? "nr-weekend" : ""} ${m.format("YYYY-MM-DD") === today ? "nr-today" : ""}" style="width:${this.day_px}px"></div>`;
			}
			rows += `<div class="nr-row" data-unit="${frappe.utils.escape_html(u.name)}">
				<div class="nr-label" title="${frappe.utils.escape_html(u.item_name || "")}">
					<span class="indicator-pill no-indicator-dot ${status_cls} nr-dot"></span>
					<a href="/app/rental-unit/${encodeURIComponent(u.name)}">${frappe.utils.escape_html(u.name)}</a>
					<div class="text-muted small ellipsis">${frappe.utils.escape_html(u.item_name || u.item)}${u.depot ? " &middot; " + frappe.utils.escape_html(u.depot) : ""}</div>
				</div>
				<div class="nr-track" style="width:${width}px">${grid}${bars}<div class="nr-select"></div></div>
			</div>`;
		});

		if (!d.units.length) rows = `<div class="nr-empty text-muted">${__("No rental units match these filters.")}</div>`;
		this.$board.html(`<div class="nr-head"><div class="nr-label"><b>${__("Unit")}</b></div><div class="nr-days" style="width:${width}px">${head}</div></div>${rows}`);
		this.bind();
	}

	bar_html(b, days) {
		const end = b.actual_return || (b.overdue ? moment().format("YYYY-MM-DD HH:mm:ss") : b.hire_end);
		const start = b.actual_out || b.hire_start;
		const s = Math.max(this.day_index(start), 0);
		const e = Math.min(this.day_index(end), days);
		if (e <= 0 || s >= days) return "";
		const cls = b.overdue ? "nr-overdue" : { Reserved: "nr-reserved", "On Hire": "nr-onhire", Returned: "nr-returned" }[b.line_status];
		const tip = `${b.contract} - ${b.customer_name}\n${frappe.datetime.str_to_user(b.hire_start)} → ${frappe.datetime.str_to_user(b.hire_end)}\n${__(b.line_status)}${b.overdue ? " (" + __("Overdue") + ")" : ""}`;
		return `<div class="nr-bar ${cls}" style="left:${s * this.day_px}px;width:${Math.max((e - s) * this.day_px, 4)}px"
			data-row="${b.row}" data-contract="${b.contract}" data-status="${b.line_status}"
			data-start="${b.hire_start}" data-end="${b.hire_end}" title="${frappe.utils.escape_html(tip)}">${frappe.utils.escape_html(b.customer_name || b.contract)}</div>`;
	}

	// ------------------------------------------------------------------ interaction
	bind() {
		const me = this;
		this.$board.find(".nr-track").on("mousedown", function (e) {
			if (e.button !== 0 || $(e.target).closest(".nr-bar").length) return;
			if (!me.data.can_book) return;
			const x = e.pageX - $(this).offset().left;
			me.drag = { kind: "select", $track: $(this), unit: $(this).closest(".nr-row").data("unit"), from: Math.floor(x / me.day_px), to: Math.floor(x / me.day_px) };
			me.paint_select();
			$(document).on("mousemove.nrsel", (ev) => {
				const x2 = ev.pageX - me.drag.$track.offset().left;
				me.drag.to = Math.max(0, Math.min(me.data.days - 1, Math.floor(x2 / me.day_px)));
				me.paint_select();
			});
			e.preventDefault();
		});

		this.$board.find(".nr-bar[data-row]").on("mousedown", function (e) {
			if (e.button !== 0) return;
			const $bar = $(this);
			me.drag = { kind: "bar", $bar, x0: e.pageX, left0: parseFloat($bar.css("left")), moved: false };
			if ($bar.data("status") === "Reserved") {
				$(document).on("mousemove.nrbar", (ev) => {
					const dx = ev.pageX - me.drag.x0;
					if (Math.abs(dx) > 4) me.drag.moved = true;
					const snap = Math.round(dx / me.day_px) * me.day_px;
					$bar.css("left", me.drag.left0 + snap).addClass("nr-dragging");
				});
			}
			e.preventDefault();
			e.stopPropagation();
		});

		this.$board.find(".nr-bar[data-so]").on("click", function () {
			frappe.set_route("Form", "Rental Service Order", $(this).data("so"));
		});
	}

	paint_select() {
		const a = Math.min(this.drag.from, this.drag.to), b = Math.max(this.drag.from, this.drag.to);
		this.drag.$track.find(".nr-select").css({ display: "block", left: a * this.day_px, width: (b - a + 1) * this.day_px });
	}

	end_drag() {
		const d = this.drag;
		if (!d) return;
		this.drag = null;
		$(document).off("mousemove.nrsel mousemove.nrbar");
		if (d.kind === "select") {
			const a = Math.min(d.from, d.to), b = Math.max(d.from, d.to);
			d.$track.find(".nr-select").hide();
			this.reserve_dialog(d.unit, this.date_at(a), this.date_at(b + 1));
		} else if (d.kind === "bar") {
			const shift = Math.round((parseFloat(d.$bar.css("left")) - d.left0) / this.day_px);
			if (!d.moved || !shift) {
				d.$bar.css("left", d.left0).removeClass("nr-dragging");
				if (!d.moved) frappe.set_route("Form", "Rental Contract", d.$bar.data("contract"));
				return;
			}
			const start = moment(d.$bar.data("start")).add(shift, "days").format("YYYY-MM-DD HH:mm:ss");
			const end = moment(d.$bar.data("end")).add(shift, "days").format("YYYY-MM-DD HH:mm:ss");
			frappe.confirm(__("Move this reservation by {0} day(s) to {1} → {2}?", [shift, frappe.datetime.str_to_user(start), frappe.datetime.str_to_user(end)]),
				() => frappe.xcall("neotec_rental.api.reschedule_line", { row: d.$bar.data("row"), hire_start: start, hire_end: end })
					.then(() => { frappe.show_alert({ message: __("Reservation moved"), indicator: "green" }); this.load(); })
					.catch(() => this.load()),
				() => this.load());
		}
	}

	reserve_dialog(unit, from, to) {
		const start = from.clone().hour(8).minute(0).second(0);
		const end = to.clone().hour(8).minute(0).second(0);
		const dlg = new frappe.ui.Dialog({
			title: __("Reserve {0}", [unit]),
			fields: [
				{ fieldname: "hire_start", label: __("Hire Start"), fieldtype: "Datetime", reqd: 1, default: start.format("YYYY-MM-DD HH:mm:ss") },
				{ fieldname: "hire_end", label: __("Hire End"), fieldtype: "Datetime", reqd: 1, default: end.format("YYYY-MM-DD HH:mm:ss") },
				{ fieldtype: "Section Break" },
				{ fieldname: "contract", label: __("Add to Contract"), fieldtype: "Link", options: "Rental Contract",
					description: __("Optional: a draft or live contract. Leave empty to start a new draft."),
					get_query: () => ({ filters: { docstatus: ["<", 2], status: ["not in", ["Completed", "Cancelled"]] } }) },
				{ fieldname: "customer", label: __("Customer"), fieldtype: "Link", options: "Customer", depends_on: "eval:!doc.contract", mandatory_depends_on: "eval:!doc.contract" },
				{ fieldtype: "HTML", fieldname: "quote_html" },
			],
			primary_action_label: __("Reserve"),
			primary_action: (v) => {
				frappe.xcall("neotec_rental.api.create_reservation", { rental_unit: unit, ...v }).then((name) => {
					dlg.hide();
					frappe.show_alert({ message: __("Added to {0}", [name]), indicator: "green" });
					frappe.set_route("Form", "Rental Contract", name);
				});
			},
		});
		const refresh_quote = () => {
			const v = dlg.get_values(true);
			if (!v.hire_start || !v.hire_end) return;
			frappe.xcall("neotec_rental.api.quote", { rental_unit: unit, hire_start: v.hire_start, hire_end: v.hire_end, customer: v.customer || null })
				.then((q) => dlg.fields_dict.quote_html.$wrapper.html(
					`<div class="nr-quote"><b>${format_currency(q.amount)}</b> &middot; ${q.charge_days} ${__("day(s)")}<div class="text-muted small">${frappe.utils.escape_html(q.pricing_note || "")}</div></div>`))
				.catch(() => dlg.fields_dict.quote_html.$wrapper.html(""));
		};
		["hire_start", "hire_end", "customer"].forEach((f) => (dlg.fields_dict[f].df.onchange = refresh_quote));
		dlg.show();
		refresh_quote();
	}
}
