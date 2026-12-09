# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# A second e-diesel plant type for the producer of orders.inc, alike its plant
# but for a CAPEX of 7,500 USD per t/year, 375 USD/t of capital: a new plant of
# it pays at 775 USD/t. It is built in a copy of the plant's region, which
# carries the dearer CAPEX, so the two types share the process and its feeds.
Copy Plant "plant_ediesel" "plant_ediesel_dear"
Copy Region "ediesel_region" "ediesel_region_dear"

Plant "plant_ediesel_dear" {
	Region = Region("ediesel_region_dear")
}

Region "ediesel_region_dear" {
	set_process_capex("ediesel_synthesis", 7500)             # USD/(t/year)
}

Producer "epc_ediesel" {
	Plants = [Plant("plant_ediesel"), Plant("plant_ediesel_dear")]
}
