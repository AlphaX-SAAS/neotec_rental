from frappe import _


def get_data():
	return {
		"fieldname": "rental_unit",
		"transactions": [
			{"label": _("Workshop"), "items": ["Rental Service Order"]},
		],
	}
