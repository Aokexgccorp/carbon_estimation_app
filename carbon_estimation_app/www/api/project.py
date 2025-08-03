import frappe
from frappe import _

@frappe.whitelist()
def get_project_names():
    projects = frappe.get_all("Project", fields=["name"])
    return [project["name"] for project in projects]


@frappe.whitelist()
def get_regions(country):
    # Assuming you store region info in a custom Doctype or in the Item Doctype
    regions = frappe.get_all("Item", filters={"country_of_origin": country}, distinct=True)
    return list(set(regions)) if regions else []