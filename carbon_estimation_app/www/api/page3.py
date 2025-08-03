"""Result summarization and pricing lookup."""
import frappe
import json


@frappe.whitelist()
def get_summary(project_id: str) -> dict:
    """Return project info, polygon geometry and latest price estimate."""
    project = frappe.db.sql(
        "SELECT * FROM tabcarbon_project WHERE id=%s",
        (project_id,),
        as_dict=True,
    )
    market = frappe.db.sql(
        """
        SELECT * FROM tabcarbon_market_price WHERE project_id=%s
        ORDER BY date_collected DESC LIMIT 1
        """,
        (project_id,),
        as_dict=True,
    )
    result = {
        "project": project[0] if project else {},
        "market": market[0] if market else {},
    }
    if project and project[0].get("polygon_geometry"):
        result["geometry"] = json.loads(project[0]["polygon_geometry"])
    return result





def calculate_carbon_credits(area_ha, agb_per_ha, confidence):
    # Step 1
    total_agb = area_ha * agb_per_ha
    
    # Step 2
    carbon = total_agb * 0.47
    
    # Step 3
    co2e = carbon * (44 / 12)
    
    # Step 4
    adjusted_co2e = co2e * confidence
    
    return {
        "Total_AGB_tonnes": total_agb,
        "Carbon_tonnes": carbon,
        "CO2e_tonnes": co2e,
        "Adjusted_CO2e_tonnes": adjusted_co2e
    }

