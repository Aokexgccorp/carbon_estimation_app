import frappe, json

doc = frappe.get_doc("Workspace", "Carbon Project")


doc.is_group = 1
doc.public = 1
doc.show_customization = 1

# ONLY SHORTCUTS — remove all sections for now
doc.content = json.dumps([
    {
        "type": "shortcut",
        "label": "Carbon Estimation App",
        "type_of_link": "external_link",
        "link_to": "https://dev.corp.xgccorp.net/carbonproject",
        "icon": "carbon:chart-line",
        "color": "blue",
        "only_for": "",
        "dependencies": []
    }
])

doc.save()
frappe.db.commit()
