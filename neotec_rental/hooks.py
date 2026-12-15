app_name = "neotec_rental"
app_title = "Neotec Rental"
app_publisher = "Neotec Integrated Solutions"
app_description = "Equipment hire management: availability board, priced contracts, deliveries, damage, servicing and utilization"
app_email = "support@neotec.ai"
app_license = "Proprietary"
app_logo_url = "/assets/neotec_rental/images/neotec_rental_logo.svg"

required_apps = ["frappe", "erpnext"]

add_to_apps_screen = [
	{
		"name": "neotec_rental",
		"logo": "/assets/neotec_rental/images/neotec_rental_logo.svg",
		"title": "Neotec Rental",
		"route": "/app/neotec-rental",
		"has_permission": "neotec_rental.api.has_app_permission",
	}
]

# Page styles are injected by each page script, so no global asset bundle is required.

# ------------------------------------------------------------------ install / migrate
after_install = "neotec_rental.install.after_install"
after_migrate = "neotec_rental.install.after_migrate"
before_uninstall = "neotec_rental.install.before_uninstall"

# ------------------------------------------------------------------ document events
doc_events = {
	"Sales Invoice": {
		"on_submit": "neotec_rental.engine.billing.on_sales_invoice_submit",
		"on_cancel": "neotec_rental.engine.billing.on_sales_invoice_cancel",
	},
	"Payment Entry": {
		"on_submit": "neotec_rental.engine.deposits.on_payment_entry_submit",
		"on_cancel": "neotec_rental.engine.deposits.on_payment_entry_cancel",
	},
}

# ------------------------------------------------------------------ scheduler
scheduler_events = {
	"hourly": [
		"neotec_rental.engine.tasks.sweep_overdue_returns",
	],
	"daily": [
		"neotec_rental.engine.tasks.run_periodic_invoicing",
	],
	"cron": {
		"25 1 * * *": [
			"neotec_rental.engine.tasks.refresh_utilization_snapshot",
		],
	},
}

# ------------------------------------------------------------------ misc
override_doctype_dashboards = {}

export_python_type_annotations = False
