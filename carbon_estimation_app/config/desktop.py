from frappe import _

def get_data():
    return [
        {
            "module_name": "carbon_estimation_app",
            "category": "Modules",
            "label": _("Carbon Projects"),
            "icon": "octicon octicon-briefcase",
            "type": "module",
            "color": "#5E64FF"
        }
    ]
