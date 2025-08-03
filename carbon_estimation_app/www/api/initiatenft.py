import frappe
import json

def get_nft_ready_items():
    items = frappe.get_all("Item", filters={"is_nft_ready": 1}, fields=[
        "item_code", "item_name", "batch_serial_id", "country_of_origin",
        "ownership_status", "crypto_valuation"
    ])
    return json.dumps(items, indent=2)


#step 2
# nft for carbon project

def format_nft_metadata(frappe_item):
    asset_name = frappe_item['item_code']
    return {
        "721": {
            "your_policy_id_here": {
                asset_name: {
                    "name": frappe_item['item_name'],
                    "country": frappe_item['country_of_origin'],
                    "ownership": frappe_item['ownership_status'],
                    "valuation_usd": frappe_item['crypto_valuation'],
                    "batch_serial_id": frappe_item['batch_serial_id'],
                    "type": "unique" if is_unique(frappe_item) else "batch"
                }
            }
        }
    }

def is_unique(item):
    # Example condition: serialised, one unit only
    return item['ownership_status'] == "Owned" and item['batch_serial_id'].endswith("-1")


# step 3. Monetize NFT  
#Example (using Blockfrost + Python):
# Replace 'your_blockfrost_api_key' with your actual Blockfrost API key
import requests

headers = {
  "project_id": "your_blockfrost_api_key"
}

r = requests.post(
  "https://cardano-mainnet.blockfrost.io/api/v0/assets",
  headers=headers,
  json=your_metadata_json
)



'''import frappe
import json

def is_unique(item):
    # Define logic for identifying uniqueness
    return item.get("ownership_status") == "Owned" and item.get("batch_serial_id", "").endswith("-1")

def get_nft_ready_items():
    items = frappe.get_all("Item", filters={"is_nft_ready": 1}, fields=[
        "item_code", "item_name", "batch_serial_id", "country_of_origin",
        "ownership_status", "crypto_valuation"
    ])
    return items

def format_nft_metadata(frappe_item, policy_id="your_policy_id_here"):
    asset_name = frappe_item['item_code']
    metadata = {
        "721": {
            policy_id: {
                asset_name: {
                    "name": frappe_item['item_name'],
                    "country": frappe_item['country_of_origin'],
                    "ownership": frappe_item['ownership_status'],
                    "valuation_usd": frappe_item['crypto_valuation'],
                    "batch_serial_id": frappe_item['batch_serial_id'],
                    "type": "unique" if is_unique(frappe_item) else "batch"
                }
            }
        }
    }
    return metadata

def export_nft_metadata_to_file():
    nft_items = get_nft_ready_items()
    metadata_list = []
    for item in nft_items:
        metadata = format_nft_metadata(item)
        metadata_list.append(metadata)

    with open("/tmp/nft_inventory_metadata.json", "w") as f:
        json.dump(metadata_list, f, indent=2)

    return "/tmp/nft_inventory_metadata.json"

# Run this function to create the NFT metadata file
data_path = export_nft_metadata_to_file()
print(f"NFT metadata exported to: {data_path}")
'''