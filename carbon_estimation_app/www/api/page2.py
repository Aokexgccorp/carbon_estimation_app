import frappe
import json
import boto3
import datetime
import uuid
from frappe.utils import now
from shapely.geometry import Polygon
from shapely.errors import TopologicalError
from decimal import Decimal, ROUND_DOWN
from frappe import _
import math
import uuid
import json
from frappe.utils import today, nowtime

@frappe.whitelist(allow_guest=False)
def save_polygon(coordinates, area, project_id, country, *args, **kwargs):
    # Normalize country so it matches your SageMaker & raster naming
    country = country.strip().title()

    product=""
    if "product" in kwargs:
        product = kwargs["product"]    
    
    
    #item_name = parts[0].strip()
    #item_code = parts[1].strip()
    product = kwargs.get("product", "") or ""
    item_name = ""
    item_code = ""

    if " with " in product:
        parts = product.split(" with ", 1)
        item_name = parts[0].strip()
        item_code = parts[1].strip()
    else:
    # Fallback to project name as item_name and UUID for item_code
        productvalue = frappe.db.get_value("carbon_project", project_id, "*", as_dict=True)
        if productvalue:
            item_name = productvalue.get("project_name", "Unnamed Project")
        else:
            item_name = "Unnamed Project"
            item_code = f"REDD_UG_F-{str(uuid.uuid4())[:6]}"

    try:
        # Parse and validate inputs
        if isinstance(coordinates, str):
            coordinates = json.loads(coordinates)
        if isinstance(area, str):
            area = float(area)
        if not coordinates or coordinates.get("type") != "Polygon":
            frappe.throw("Invalid GeoJSON structure. Must be type: Polygon.")

        # Fix geometry
        fixed_coords = fix_polygon_coordinates(coordinates.get("coordinates"), return_geojson=True)
        geometry = { "country": country, "type": "Polygon", "coordinates": fixed_coords }

        # 1. Update project polygon
        frappe.db.sql("""
            UPDATE tabcarbon_project
            SET polygon_geometry = %s, area_ha = %s
            WHERE name = %s
        """, (json.dumps(geometry), area / 10000, project_id))
        frappe.db.commit()

        # 2. Upload to S3
        upload_success = _upload_to_s3(geometry, area, project_id, country)

        # 3. Get predictions
        sagemaker_result = _send_to_sagemaker(fixed_coords, country)

        product_cost = premium_price = low_price = 0.0
        agb_per_ha = confidence = co2e_per_ha = 0.0
        area_ha = area / 10000

        # 4. Save predictions
        if sagemaker_result.get("status") == "success" and "prediction" in sagemaker_result:
            prediction = sagemaker_result["prediction"]
            agb_per_ha = prediction.get("agb_Mg_per_ha") or 0.0
            co2e_per_ha = prediction.get("co2e_Mg_per_ha") or 0.0
            confidence = prediction.get("confidence") or 0.0
            total_co2e = co2e_per_ha * area_ha
            prediction["total_co2e_metric_tons"] = round(total_co2e, 2)



            frappe.db.sql("""
                UPDATE tabcarbon_project
                SET agb_mg_ha = %s,
                    co2e_ma_ha = %s,
                    canopy_height_avg = %s,
                    ndvi_avg = %s,
                    deforestration_level = %s,
                    confidence_score = %s
                WHERE name = %s
            """, (
                agb_per_ha,
                co2e_per_ha,
                prediction.get("average_canopy_height"),
                prediction.get("average_ndvi"),
                prediction.get("deforestation_level"),
                confidence,
                project_id
            ))
            frappe.db.commit()

            revenue = prediction.get("revenue_forecasts_usd", {})
            product_cost = revenue.get("typical") or 0.0
            premium_price = revenue.get("premium") or 0.0
            low_price = revenue.get("low") or 0.0

            frappe.db.sql("""
                UPDATE tabcarbon_market_price
                SET price_high = %s,
                    price_avg = %s,
                    price_low = %s,
                    currency = %s
                WHERE name = %s
            """, (premium_price, product_cost, low_price, "US Dollar", project_id))
            frappe.db.commit()

        # 5. Get project values
        productvalue = frappe.db.sql("""
            SELECT name, project_name, country, region, area_ha, agb_mg_ha, confidence_score
            FROM tabcarbon_project
            WHERE name = %s
            LIMIT 1
        """, (project_id,), as_dict=True)

        if productvalue:
            productvalue = productvalue[0]
        else:
            frappe.throw(f"No project found with ID: {project_id}")

        # Item details
        #item_code = f"REDD_UG_F-{str(uuid.uuid4())[:6]}"
        #item_name = productvalue["project_name"] or "Unnamed Project"
        description = f"Carbon Project in {productvalue.get('region')}, {productvalue.get('country')}"
        carbon_area = productvalue.get("area_ha", 0.0)

        # 6. Ensure default warehouse exists (by full name)
        company = frappe.defaults.get_user_default("Company")
        warehouse_abbr = frappe.db.get_value("Company", company, "abbr")
        warehouse_name = f"Finished Goods - {warehouse_abbr}"

        now_dt = datetime.datetime.today()
        serial_series_prefix = f"UG{now_dt.strftime('%y%m')}."

        ''' if not frappe.db.exists("Warehouse", warehouse_name):
            frappe.get_doc({
            "doctype": "Warehouse",
            "warehouse_name": "Finished Goods",
            "company": company,
            "is_group": 0
            }).insert(ignore_permissions=True)
            frappe.db.commit()

        # 7. Create Item with Batch enabled
        if not frappe.db.exists("Item", {"item_code": item_code}):
            item_doc = frappe.get_doc({
                "doctype": "Item",
                "item_code": item_code,
                "item_name": item_name,
                "description": description,
                "stock_uom": "Tonne",
                "item_group": "Carbon Products",
                "is_stock_item": 1,
                "is_sales_item": 1,
                "include_in_website": 1,
                "show_in_website": 1,
                "published_in_website": 1,
                "default_warehouse": warehouse_name,
                "carbon_area": carbon_area,
                "has_batch_no": 1,
                "has_serial_no": 1,
                "naming_series": "UG.#####",
                "serial_no_series": serial_series_prefix + "#####"

                
            })
            item_doc.insert(ignore_permissions=True)
            frappe.db.commit()'''
            
            # Item Price (based on low_price)
        if low_price:
            frappe.get_doc({
                    "doctype": "Item Price",
                    "item_code": item_code,
                    "price_list": "Standard Buying",
                    "price_list_rate": float(low_price),
                    "buying": 1
                }).insert(ignore_permissions=True)
        else:
            selling_price = float(premium_price or low_price * 1.2)
            frappe.get_doc({
                    "doctype": "Item Price",
                    "item_code": item_code,
                    "price_list": "Standard Selling",
                    "price_list_rate": selling_price,
                    "selling": 1
                }).insert(ignore_permissions=True)
            frappe.db.commit()
        
        # 8. Create Stock Entry with total valuation = low_price
        co2e_qty = math.floor(co2e_per_ha * area_ha)
        #co2e_qty = Decimal(co2e_per_ha * area_ha).quantize(Decimal('0.01'), rounding=ROUND_DOWN)
        per_unit_rate = None
        batch_id = str(project_id).strip()

        geojson_data = json.dumps(geometry)
        if co2e_qty > 0 and low_price > 0:
            try:
                # Ensure Batch exists
                if not frappe.db.exists("Batch", {"batch_id": batch_id, "item": item_code}):
                    frappe.get_doc({
                        "doctype": "Batch",
                        "batch_id": batch_id,
                        "item": item_code,
                        "company": company,
                        "description": json.dumps(geometry),
                        "manufacturing_date": today()
                    }).insert(ignore_permissions=True)


                    # After inserting stock_entry

                # Calculate per unit rate to match total valuation = low_price
                per_unit_rate = float(low_price / co2e_qty) if co2e_qty else 0.0

                # Create Stock Entry
                stock_entry = frappe.get_doc({
                    "doctype": "Stock Entry",
                    "stock_entry_type": "Material Receipt",
                    "company": company,
                    "set_posting_time": 1,
                    "posting_date": today(),
                    "posting_time": nowtime(),
                   # "approval_status": "Pending Approval",  # Set pending status,
                    "items": [
                        {
                            "item_code": item_code,
                            "qty": co2e_qty,
                            "uom": "Tonne",
                            "t_warehouse": warehouse_name,
                            "conversion_factor": 1.0,
                            "basic_rate": per_unit_rate,
                            "batch_no": batch_id
                        }
                    ]
                })
                stock_entry.insert(ignore_permissions=True)
                frappe.db.commit()
            except Exception as se_err:
                frappe.log_error(frappe.get_traceback(), "Stock Entry with Batch Creation Failed")

        # 9. Calculate biomass
        biomass_cal = calculate_carbon_credits(area_ha=area_ha, agb_per_ha=agb_per_ha, confidence=confidence)

        return {
            "status": "success",
            "message": "Polygon, prediction, item, batch, and material receipt saved using low price valuation.",
            "s3_upload": upload_success,
            "geometry": geometry,
            "sagemaker_result": sagemaker_result,
            "project_info": productvalue,
            "product_cost": product_cost,
            "item_code": item_code,
            "batch_id": batch_id,
            "stock_entry_qty": co2e_qty,
            "valuation_total": low_price,
            "unit_rate": per_unit_rate,
            "biomass_cal": biomass_cal
        }

    except Exception as e:
        frappe.db.rollback()
        frappe.log_error(frappe.get_traceback(), "save_polygon Error")
        frappe.throw(f"An error occurred: {str(e)}")


def _upload_to_s3(geometry, area, project_id, country):
    s3 = boto3.client('s3', region_name='us-east-1')
    payload = {
        "country": country,
        "coordinates": geometry,
        "project_id": project_id,
        "area_sq_meters": area,
        "timestamp": now()
    }
    timestamp = datetime.datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')
    key = f"main/geofence_{project_id}_{timestamp}.json"

    s3.put_object(
        Bucket='xgcwest-dev-geospatial',
        Key=key,
        Body=json.dumps(payload),
        ContentType='application/json'
    )

    frappe.logger().info(f"✅ Uploaded to S3: s3://xgcwest-dev-geospatial/{key}")
    return True

def _send_to_sagemaker(polygon_coords, country):
    try:
        sagemaker = boto3.client('sagemaker-runtime', region_name='us-east-1')
        logger = frappe.logger("geo_ai", allow_site=True)

        fixed_coords = fix_polygon_coordinates(polygon_coords, return_geojson=True)
        payload = {
            "country": country,
           # "area_sq_meters": area,
            "area": {
                "type": "Polygon",
                "coordinates": fixed_coords
            },
            "timestamp": now()
        }

        

        response = sagemaker.invoke_endpoint(
            #EndpointName='geo-predict-endpointx16',
            EndpointName='geo-predict-endpointx66',
            ContentType='application/json',
            Body=json.dumps(payload)
        )

        status_code = response['ResponseMetadata']['HTTPStatusCode']
        result_body = response['Body'].read().decode('utf-8')

        if status_code != 200:
            return {"status": "error", "code": status_code, "raw_response": result_body}

        try:
            parsed_result = json.loads(result_body)
        except json.JSONDecodeError:
            return {"status": "error", "message": "Invalid JSON from SageMaker", "raw": result_body}

        return {"status": "success", "prediction": parsed_result, "timestamp": now()}

    except Exception as e:
        return {"status": "error", "message": str(e), "traceback": frappe.get_traceback()}

def fix_polygon_coordinates(coords, return_geojson=False):
    if not coords or not isinstance(coords, list):
        raise ValueError("Coordinates must be a non-empty list")

    if isinstance(coords[0][0], (list, tuple)):
        coords = coords[0]

    if coords[0] != coords[-1]:
        coords.append(coords[0])

    try:
        polygon = Polygon(coords)
        if not polygon.is_valid:
            raise ValueError("Invalid polygon geometry")
        return [list(polygon.exterior.coords)] if return_geojson else polygon
    except (ValueError, TopologicalError) as e:
        raise ValueError(f"Polygon error: {str(e)}")


def calculate_carbon_credits(area_ha, agb_per_ha, confidence):
    """
    Estimate carbon credits based on area, above ground biomass (AGB), and model confidence.

    Parameters:
        area_ha (float): Area in hectares
        agb_per_ha (float): Above ground biomass per hectare (in Mg/ha or tonnes/ha)
        confidence (float): Confidence score from model [0.0 - 1.0]

    Returns:
        dict: {
            "Total_AGB_tonnes": float,
            "Carbon_tonnes": float,
            "CO2e_tonnes": float,
            "Adjusted_CO2e_tonnes": float
        }
    """
    if None in (area_ha, agb_per_ha, confidence):
        raise ValueError("All inputs (area_ha, agb_per_ha, confidence) must be non-null")

    try:
        # Step 1: Total Above Ground Biomass
        total_agb = area_ha * agb_per_ha

        # Step 2: Carbon stock (47% of biomass)
        carbon = total_agb * 0.47

        # Step 3: Convert carbon to CO2 equivalent (44/12 molecular weight ratio)
        co2e = carbon * (44 / 12)

        # Step 4: Adjust by model confidence
        adjusted_co2e = co2e * confidence

        return {
            "Total_AGB_tonnes": round(total_agb, 2),
            "Carbon_tonnes": round(carbon, 2),
            "CO2e_tonnes": round(co2e, 2),
            "Adjusted_CO2e_tonnes": round(adjusted_co2e, 2)
        }

    except Exception as e:
        frappe.log_error(f"Carbon credit calculation failed: {str(e)}", "calculate_carbon_credits")
        raise


from frappe.model.naming import make_autoname

def generate_batch_id():
    # Format: UGYYYYMM.######
    today = datetime.datetime.today()
    prefix = f"UG{today.strftime('%Y%m')}."
    return make_autoname(prefix + "######")