import frappe
from frappe import _
from bs4 import BeautifulSoup
import requests
import re
import json
import uuid
from frappe.utils import now

# Map country names to Wikipedia slug for their first-level administrative division
WIKI_REGION_MAP = {
    "Kenya": "Provinces_of_Kenya",  # Use old provinces for legacy, change to 'Counties_of_Kenya' for current
    "Uganda": "Regions_of_Uganda",
    "Mozambique": "Provinces_of_Mozambique",
    "Lesotho": "Districts_of_Lesotho",
    "Botswana": "Districts_of_Botswana",
    "Zambia": "Provinces_of_Zambia",
    "Namibia": "Regions_of_Namibia",
    "South Africa": "Provinces_of_South_Africa",
}

@frappe.whitelist()
def get_regions(country: str):
    """
    Scrapes first-level administrative regions (provinces, districts, etc.) for a country from Wikipedia.
    """
    # Handle case insensitivity and common typo
    if country.strip().lower() == "nambia":
        country = "Namibia"
    country = country.strip().title() if country.strip().lower() != "south africa" else "South Africa"

    slug = WIKI_REGION_MAP.get(country)
    if not slug:
        return []
    url = f"https://en.wikipedia.org/wiki/{slug}"

    try:
        res = requests.get(url, timeout=10)
        if not res.ok:
            return []
        soup = BeautifulSoup(res.text, "html.parser")
        tables = soup.find_all("table", class_="wikitable")
        regions = set()
        for table in tables:
            rows = table.find_all("tr")
            for row in rows[1:]:  # skip header
                cols = row.find_all(["td", "th"])
                if not cols:
                    continue
                # Use the first non-numeric, sufficiently long cell as the region name
                raw = cols[0].get_text(strip=True)
                if raw.isdigit() or len(raw) < 3:
                    # Sometimes first col is index, get the next one
                    if len(cols) > 1:
                        raw = cols[1].get_text(strip=True)
                name = re.sub(r"\[.*?\]|\d+|Total|–", "", raw).strip()
                if len(name) > 2:
                    regions.add(name)
        return sorted(regions)
    except Exception:
        return []

@frappe.whitelist()
def get_region_info(country: str, region: str):
    """
    Returns HTML summary of a region from Wikipedia and caches coordinates.
    """
    coords = get_region_coordinates(country, region)
    frappe.cache().set_value("country", country)
    frappe.cache().set_value("region", region)
    frappe.cache().set_value("coordinates", coords)
    # Wikipedia summary API needs underscores
    title = f"{region}_{country}".replace(" ", "_")
    url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{title}"
    try:
        res = requests.get(url, timeout=10)
        if res.ok:
            data = res.json()
            extract = data.get("extract", "No summary available.")
            page_url = data.get("content_urls", {}).get("desktop", {}).get("page")
            html = f"<h3>{data.get('title', title)}</h3><p>{extract}</p>"
            if page_url:
                html += f"<p><a href='{page_url}' target='_blank'>Read more</a></p>"
            return html
    except Exception:
        pass
    return "<p>Could not retrieve information for this region.</p>"

@frappe.whitelist()
def get_region_coordinates(country: str, region: str):
    """
    Fetches latitude/longitude for a region from Wikipedia.
    """
    variants = [
        f"{region}_{country}", f"{region},_{country}", f"{region} {country}", region
    ]
    for title in variants:
        url = f"https://en.wikipedia.org/wiki/{title.replace(' ', '_')}"
        try:
            res = requests.get(url, timeout=10)
            if not res.ok:
                continue
            soup = BeautifulSoup(res.text, "html.parser")
            geo = soup.find("span", class_="geo")
            if geo and ';' in geo.text:
                lat, lon = geo.text.split(';')
                return {"lat": lat.strip(), "lon": lon.strip()}
        except Exception:
            continue
    return {}

@frappe.whitelist()
def create_project(project_name: str, country: str, region: str, product: str):
    """
    Inserts a new carbon project with metadata and returns identifiers.
    """
    project_id = str(uuid.uuid4())
    timestamp = now()
    coords = frappe.cache().get_value("coordinates") or {}
    try:
        frappe.db.sql(
            """
            INSERT INTO `tabcarbon_project` (name, project_name, country, region, coordinates, date_created)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (project_id, project_name, country, region, json.dumps(coords), timestamp)
        )
        frappe.db.commit()
    except Exception as e:
        frappe.db.rollback()
        frappe.log_error(f"Error inserting into carbon_project: {e}", "create_project")
        return {"error": _("Failed to create project.")}
    try:
        frappe.db.sql(
            """
            INSERT INTO `tabcarbon_market_price` (name, project_id, date_collected)
            VALUES (%s, %s, %s)
            """,
            (project_id, project_id, timestamp)
        )
        frappe.db.commit()
    except Exception as e:
        frappe.db.rollback()
        frappe.log_error(f"Error inserting into carbon_market_price: {e}", "create_project")
        return {"error": _("Failed to log market price.")}
    return {
        "project_id": project_id,
        "country": country,
        "region": region,
        "coordinates": coords,
        "date_collected": timestamp
    }

@frappe.whitelist()
def get_project_names():
    """
    Retrieve list of all project names.
    """
    projects = frappe.get_all("Project", fields=["name"])
    return [p["name"] for p in projects]

@frappe.whitelist()
def get_project_item(country_of_origin: str):
    """
    Retrieve items filtered by country of origin.
    """
    items = frappe.get_all(
        "Item",
        fields=["item_name", "item_code"],
        filters={"country_of_origin": country_of_origin}
    )
    return [f"{it['item_name']} with {it['item_code']}" for it in items]
