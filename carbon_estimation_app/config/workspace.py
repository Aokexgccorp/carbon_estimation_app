from frappe import _

def get_data():
    return {
        "label": _("Carbon Project"),
        "module_name": "carbon_estimation_app",
        "icon": "octicon octicon-flame",
        "type": "module",
        "color": "#5E64FF",
        "category": "Modules",
        "items": [
            {
                "type": "doctype",
                "name": "Carbon Project",
                "label": _("Carbon Project")
            },
            {
                "type": "report",
                "name": "Carbon Impact Summary",
                "label": _("Impact Summary"),
                "is_query_report": False
            },
            {
                "type": "page",
                "name": "carbon-map-dashboard",
                "label": _("Map Dashboard")
            }
        ]
    }
