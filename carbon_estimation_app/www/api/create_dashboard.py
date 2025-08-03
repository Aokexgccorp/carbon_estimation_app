import json
import frappe



workspace_label = "Carbon Projects"

# Step 1: Get or create the Workspace
if frappe.db.exists("Workspace", workspace_label):
    workspace = frappe.get_doc("Workspace", workspace_label)
    frappe.msgprint(f"Workspace '{workspace_label}' already exists. Using existing.")
else:
    workspace = frappe.get_doc({
        "doctype": "Workspace",
        "module": "carbon_estimation_app",  # Replace with your actual module
        "label": workspace_label,
        "title": workspace_label,
        "public": 1,
        "for_user": "",
        "is_standard": 0,
        "content": "[]",
    })
    workspace.insert(ignore_permissions=True)

# Step 2: Update required fields
workspace.is_group = 1
workspace.public = 1
workspace.show_customization = 1

# Step 3: Assign valid JSON content as a string
workspace.content = json.dumps([
    {
        "type": "section",
        "label": "Carbon Tools",
        "items": [
            {
                "type": "external_link",
                "label": "Carbon Estimation App",
                "link_to": "https://dev.corp.xgccorp.net/carbonproject",
                "icon": "octicon octicon-link-external",
                "dependencies": [],
                "only_for": "",
                "color": ""
            }
        ]
    },
    {
        "type": "shortcut",
        "label": "Open Carbon App",
        "link_to": "https://dev.corp.xgccorp.net/carbonproject",
        "icon": "carbon:chart-line",
        "type_of_link": "external_link",
        "dependencies": [],
        "only_for": "",
        "color": ""
    }
])

# Step 4: Save and commit
workspace.save(ignore_permissions=True)

# Step 1: Reload the workspace to avoid timestamp mismatch
doc = frappe.get_doc("Workspace", "Carbon Projects")

# Step 2: Update required fields
doc.is_group = 1
doc.public = 1
doc.show_customization = 1

# Step 3: Assign valid JSON content as a string
doc.content = json.dumps([
    {
        "type": "section",
        "label": "Carbon Tools",
        "items": [
            {
                "type": "external_link",
                "label": "Carbon Estimation App",
                "link_to": "https://dev.corp.xgccorp.net/carbonproject",
                "icon": "octicon octicon-link-external",
                "dependencies": [],
                "only_for": "",
                "color": ""
            }
        ]
    },
    {
        "type": "shortcut",
        "label": "Open Carbon App",
        "link_to": "https://dev.corp.xgccorp.net/carbonproject",
        "icon": "carbon:chart-line",
        "type_of_link": "external_link",
        "dependencies": [],
        "only_for": "",
        "color": ""
    }
])

# Step 4: Save and commit
doc.save()
frappe.db.commit()

#To add chart
# Step 1: Reload the workspace to avoid timestamp mismatch
doc = frappe.get_doc("Workspace", "Carbon Projects")

# Step 2: Update required fields
doc.is_group = 1
doc.public = 1
doc.show_customization = 1

# Step 3: Add dashboard_chart block to existing content
existing_content = json.loads(doc.content)
existing_content.append({
    "type": "dashboard_chart",
    "label": "Area (Ha) by Country",
    "chart_name": "Area (Ha) by Country"
})
doc.content = json.dumps(existing_content)

# Step 4: Save and commit
doc.save(ignore_permissions=True)
frappe.db.commit()


# To remove:
doc = frappe.get_doc("Workspace", "Carbon Projects")

# Load existing content
content = json.loads(doc.content)

# Remove the dashboard_chart block with the desired chart_name
content = [
    block for block in content
    if not (block.get("type") == "dashboard_chart" and block.get("chart_name") == "Area (Ha) by Country")
]

# Save updated content
doc.content = json.dumps(content)
doc.save(ignore_permissions=True)
frappe.db.commit()