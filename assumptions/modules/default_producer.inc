# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# These producers read the regional Plants that DefaultPlant copies from the
# base Plants, so they are declared here rather than as default nodes, which a
# deck may name without loading any module.

Producer "epc_global" {
	Plants = [
        Plant("plant_ammonia_blue_africa"),
        Plant("plant_ammonia_blue_americas"),
        Plant("plant_ammonia_blue_asia"),
        Plant("plant_ammonia_blue_europe"),
        Plant("plant_ammonia_blue_middle_east"),
        Plant("plant_ammonia_electro_alkaline_africa"),
        Plant("plant_ammonia_electro_alkaline_americas"),
        Plant("plant_ammonia_electro_alkaline_asia"),
        Plant("plant_ammonia_electro_alkaline_europe"),
        Plant("plant_ammonia_electro_alkaline_middle_east"),
        Plant("plant_ammonia_electro_pem_africa"),
        Plant("plant_ammonia_electro_pem_americas"),
        Plant("plant_ammonia_electro_pem_asia"),
        Plant("plant_ammonia_electro_pem_europe"),
        Plant("plant_ammonia_electro_pem_middle_east"),
        Plant("plant_ammonia_electro_soec_africa"),
        Plant("plant_ammonia_electro_soec_americas"),
        Plant("plant_ammonia_electro_soec_asia"),
        Plant("plant_ammonia_electro_soec_europe"),
        Plant("plant_ammonia_electro_soec_middle_east"),
        Plant("plant_methane_electro_alkaline_africa"),
        Plant("plant_methane_electro_alkaline_americas"),
        Plant("plant_methane_electro_alkaline_asia"),
        Plant("plant_methane_electro_alkaline_europe"),
        Plant("plant_methane_electro_alkaline_middle_east"),
        Plant("plant_methane_electro_pem_africa"),
        Plant("plant_methane_electro_pem_americas"),
        Plant("plant_methane_electro_pem_asia"),
        Plant("plant_methane_electro_pem_europe"),
        Plant("plant_methane_electro_pem_middle_east"),
        Plant("plant_methane_electro_soec_africa"),
        Plant("plant_methane_electro_soec_americas"),
        Plant("plant_methane_electro_soec_asia"),
        Plant("plant_methane_electro_soec_europe"),
        Plant("plant_methane_electro_soec_middle_east"),
        Plant("plant_methanol_electro_alkaline_africa"),
        Plant("plant_methanol_electro_alkaline_americas"),
        Plant("plant_methanol_electro_alkaline_asia"),
        Plant("plant_methanol_electro_alkaline_europe"),
        Plant("plant_methanol_electro_alkaline_middle_east"),
        Plant("plant_methanol_electro_pem_africa"),
        Plant("plant_methanol_electro_pem_americas"),
        Plant("plant_methanol_electro_pem_asia"),
        Plant("plant_methanol_electro_pem_europe"),
        Plant("plant_methanol_electro_pem_middle_east"),
        Plant("plant_methanol_electro_soec_africa"),
        Plant("plant_methanol_electro_soec_americas"),
        Plant("plant_methanol_electro_soec_asia"),
        Plant("plant_methanol_electro_soec_europe"),
        Plant("plant_methanol_electro_soec_middle_east"),
        Plant("plant_diesel_electro_alkaline_africa"),
        Plant("plant_diesel_electro_alkaline_americas"),
        Plant("plant_diesel_electro_alkaline_asia"),
        Plant("plant_diesel_electro_alkaline_europe"),
        Plant("plant_diesel_electro_alkaline_middle_east"),
        Plant("plant_diesel_electro_pem_africa"),
        Plant("plant_diesel_electro_pem_americas"),
        Plant("plant_diesel_electro_pem_asia"),
        Plant("plant_diesel_electro_pem_europe"),
        Plant("plant_diesel_electro_pem_middle_east"),
        Plant("plant_diesel_electro_soec_africa"),
        Plant("plant_diesel_electro_soec_americas"),
        Plant("plant_diesel_electro_soec_asia"),
        Plant("plant_diesel_electro_soec_europe"),
        Plant("plant_diesel_electro_soec_middle_east"),
        Plant("plant_methanol_bio_gasification_africa"),
        Plant("plant_methanol_bio_gasification_americas"),
        Plant("plant_methanol_bio_gasification_asia"),
        Plant("plant_methanol_bio_gasification_europe"),
        # there is no gasification bio-methanol plant in the Middle East due to an assumption of lack of feedstock
        Plant("plant_ethanol_bio_africa"),
        Plant("plant_ethanol_bio_americas"),
        Plant("plant_ethanol_bio_asia"),
        Plant("plant_ethanol_bio_europe")
        # no bio-ethanol plant in the Middle East due to limited crop residue availability
	]

	#InitialCapacity = [
	#    0,
    #    <6434 * Variable("epc_global_initial_shipping_share")>,
    #    <10510 * Variable("epc_global_initial_shipping_share")>,
    #    0,
    #    <10328 * Variable("epc_global_initial_shipping_share")>,
    #    <25 * Variable("epc_global_initial_shipping_share")>,
    #    <5 * Variable("epc_global_initial_shipping_share")>,
    #    <55 * Variable("epc_global_initial_shipping_share")>,
    #    <108 * Variable("epc_global_initial_shipping_share")>,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    <6 * Variable("epc_global_initial_shipping_share")>,
    #    <277 * Variable("epc_global_initial_shipping_share")>,
    #    <190 * Variable("epc_global_initial_shipping_share")>,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0
	#]

	#InitialAgeDistribution = [
	#	0,
	#	Curve("age_dist_ammonia_blue_americas"),
	#	Curve("age_dist_ammonia_blue_asia"),
	#	0,
	#	Curve("age_dist_ammonia_blue_middle_east"),
	#	Curve("age_dist_ammonia_electro_alkaline_africa"),
	#	Curve("age_dist_ammonia_electro_alkaline_americas"),
	#	Curve("age_dist_ammonia_electro_alkaline_asia"),
	#	Curve("age_dist_ammonia_electro_alkaline_europe"),
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	Curve("age_dist_methanol_electro_alkaline_americas"),
	#	Curve("age_dist_methanol_electro_alkaline_asia"),
	#	Curve("age_dist_methanol_electro_alkaline_europe"),
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0,
	#	0
	#]


    # pipeline
	#set_existing_pipeline("plant_methanol_electro_alkaline_asia", Forecast("pipeline_methanol_electro_alkaline_asia"))
    #set_existing_pipeline("plant_methanol_electro_alkaline_europe", Forecast("pipeline_methanol_electro_alkaline_europe"))

    #set_existing_pipeline("plant_ammonia_blue_americas", Forecast("pipeline_ammonia_blue_americas"))
    #set_existing_pipeline("plant_ammonia_blue_asia", Forecast("pipeline_ammonia_blue_asia"))

    #set_existing_pipeline("plant_ammonia_electro_alkaline_africa", Forecast("pipeline_ammonia_electro_alkaline_africa"))
    #set_existing_pipeline("plant_ammonia_electro_alkaline_americas", Forecast("pipeline_ammonia_electro_alkaline_americas"))
    #set_existing_pipeline("plant_ammonia_electro_alkaline_asia", Forecast("pipeline_ammonia_electro_alkaline_asia"))
    #set_existing_pipeline("plant_ammonia_electro_alkaline_europe", Forecast("pipeline_ammonia_electro_alkaline_europe"))
    #set_existing_pipeline("plant_ammonia_electro_alkaline_middle_east", Forecast("pipeline_ammonia_electro_alkaline_middle_east"))

    # feedstock availability
    set_feed_limit("carbon_dioxide_biogenic", <Forecast("carbon_dioxide_biogenic_availability") * Forecast("carbon_dioxide_biogenic_share_shipping")>)
    set_feed_limit("feedstock_biomethanol_gasification", <Forecast("feedstock_biomethanol_gasification_availability") * Forecast("feedstock_biomethanol_gasification_share_shipping")>)
    set_feed_limit("feedstock_bioethanol_fermentation", <Forecast("feedstock_bioethanol_fermentation_availability") * Forecast("feedstock_bioethanol_fermentation_share_shipping")>)

    # development constraint
    MaximumDevelopment = <Forecast("epc_global_capacity_mid") * Forecast("epc_global_share_shipping")>
}

Producer "epc_bio" {
	Plants = [
	    Plant("plant_methane_bio_africa"),
	    Plant("plant_methane_bio_americas"),
	    Plant("plant_methane_bio_asia"),
	    Plant("plant_methane_bio_europe"),
	    Plant("plant_methane_bio_middle_east"),
	    Plant("plant_methanol_bio_smr_africa"),
	    Plant("plant_methanol_bio_smr_americas"),
	    Plant("plant_methanol_bio_smr_asia"),
	    Plant("plant_methanol_bio_smr_europe"),
	    Plant("plant_methanol_bio_smr_middle_east")
	]

	#InitialCapacity = [
	#    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    0,
    #    356, # 130 ktpa existing (BioMCN 60 + BASF 72 bio-share) = 356 t/d
    #    0
	#]

    MaximumDevelopment = Forecast("epc_bio_maximum_development")

    # feedstock availability
    set_feed_limit("feedstock_biogas", <Forecast("feedstock_biogas_availability") * Forecast("feedstock_biogas_share_shipping")>)
}

Producer "epc_fame_europe" {
	Plants = [Plant("plant_fatty_acid_methyl_ester_europe")]

	MaximumDevelopment = 1000 # Arbitrary/Unconstrained. Expected to be feedstock constrained rather than construction constrained.

	set_feed_limit("used_cooking_oil", <Forecast("used_cooking_oil_availability_europe") * Forecast("used_cooking_oil_share_shipping")>)
}

# since all routes are regionalized and not reliant on a specific route,
# there is no difference between bunkering all fuels in a single port or
# in multiple ports. For simplicity all fuel is routed to "global".
# This way port_europe is only relevant for regulation purposes.
Producer "*" {
    set_export_weight("port_global", 1.)
}
