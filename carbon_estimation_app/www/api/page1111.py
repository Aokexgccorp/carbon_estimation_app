"""Server-side handlers for the project metadata page."""
import json
import uuid
import requests
import frappe

# Country name to ISO3 mapping for GADM dataset
COUNTRY_ISO_MAP = {
    "Uganda": "UGA",
    "Kenya": "KEN",
    "Tanzania": "TZA",
    "Brazil": "BRA",
    "Peru": "PER"
}


@frappe.whitelist()
def get_regions(country: str):
    """
    Return a list of Level 1 administrative regions for a given country using GADM GeoJSON data.
    The GeoJSON is hosted at: https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_<ISO3>_1.json
    """
    iso_code = COUNTRY_ISO_MAP.get(country)
    if not iso_code:
        frappe.log_error(f"Country not supported or ISO code not found: {country}")
        return []

    url = f"https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_{iso_code}_1.json"

    try:
        response = requests.get(url, timeout=10)
        if response.ok:
            geojson = response.json()
            regions = [
                feature['properties'].get('NAME_1')
                for feature in geojson.get('features', [])
                if feature['properties'].get('NAME_1')
            ]
            # Return a sorted unique list
            return sorted(set(regions))
        else:
            frappe.log_error(f"GADM response not OK for {country}: {response.status_code}")
    except requests.RequestException as e:
        frappe.log_error(f"Error fetching GADM regions for {country}: {e}")

    return []


@frappe.whitelist()
def get_region_info(country: str, region: str):
    """
    Fetch region metadata summary from Wikipedia using the public summary API.
    Falls back to a default message if unavailable.
    """
    try:
        url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{region}_{country}"
        response = requests.get(url, timeout=10)
        if response.ok:
            data = response.json()
            return frappe.render_template(
                "<p>{{ extract }}</p>",
                {"extract": data.get("extract", "No summary available.")}
            )
    except requests.RequestException as e:
        frappe.log_error(f"Error fetching Wikipedia summary for {region}, {country}: {e}")

    return "<p>No information available for this region.</p>"


@frappe.whitelist()
def create_project(project_name: str, country: str, region: str) -> str:
    """
    Create a carbon project record and return its UUID.
    """
    project_id = str(uuid.uuid4())
    try:
        frappe.db.sql(
            """
            INSERT INTO carbon_project (id, name, country, region)
            VALUES (%s, %s, %s, %s)
            """,
            (project_id, project_name, country, region),
        )
        frappe.db.commit()
        return project_id
    except Exception as e:
        frappe.db.rollback()
        frappe.log_error(f"Failed to create project: {e}")
        return ""
