from frappe import _


def get_data():
	return {
		"fieldname": "rental_contract",
		"transactions": [
			{"label": _("Operations"), "items": ["Rental Movement", "Rental Service Order"]},
			{"label": _("Billing"), "items": ["Sales Invoice", "Payment Entry"]},
		],
	}
