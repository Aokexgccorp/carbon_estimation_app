import frappe
import json
import boto3
import datetime
import uuid
from frappe.utils import now, today, nowtime
from shapely.geometry import Polygon
from shapely.errors import TopologicalError
import math

@frappe.whitelist(allow_guest=False)
def save_polygon(coordinates, area, project_id, country, *args, **kwargs):
    country = country.strip().title()
    product = kwargs.get("product", "") or ""

    item_name, item_code = "", ""
    if " with " in product:
        parts = product.split(" with ", 1)
        item_name, item_code = parts[0].strip(), parts[1].strip()
    else:
        project_row = frappe.db.get_value("carbon_project", project_id, "*", as_dict=True)
        item_name = project_row.get("project_name", "Unnamed Project") if project_row else "Unnamed Project"
        item_code = f"REDD_UG_F-{str(uuid.uuid4())[:6]}"

    try:
        if isinstance(coordinates, str):
            coordinates = json.loads(coordinates)
        if isinstance(area, str):
            area = float(area)

        if not coordinates or coordinates.get("type") != "Polygon":
            frappe.throw("Invalid GeoJSON structure. Must be type: Polygon.")

        fixed_coords = fix_polygon_coordinates(coordinates.get("coordinates"), return_geojson=True)
        geometry = {"country": country, "type": "Polygon", "coordinates": fixed_coords}

        area_ha = area / 10000

        frappe.db.sql("""
            UPDATE tabcarbon_project
            SET polygon_geometry = %s, area_ha = %s
            WHERE name = %s
        """, (json.dumps(geometry), area_ha, project_id))
        frappe.db.commit()

        upload_success = _upload_to_s3(geometry, area, project_id, country)
        sagemaker_result = _send_to_sagemaker(fixed_coords, country)

        product_cost = premium_price = low_price = 0.0
        agb_per_ha = confidence = co2e_per_ha = 0.0

        if sagemaker_result.get("status") == "success" and "prediction" in sagemaker_result:
            prediction = sagemaker_result["prediction"]
            print(f"Prediction received: {prediction}")
            agb_per_ha = prediction.get("agb_Mg_per_ha") or 0.0
            co2e_per_ha = prediction.get("co2e_Mg_per_ha") or 0.0
            confidence = prediction.get("confidence") or 0.0
            total_co2e = co2e_per_ha * area_ha
            prediction["total_co2e_metric_tons"] = round(total_co2e, 2)

            # Add computed total CO2e for display
            prediction["total_co2e_metric_tons"] = round(co2e_per_ha * area_ha, 2)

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
            product_cost = revenue.get("typical", 0.0)
            premium_price = revenue.get("premium", 0.0)
            low_price = revenue.get("low", 0.0)

            frappe.db.sql("""
                UPDATE tabcarbon_market_price
                SET price_high = %s,
                    price_avg = %s,
                    price_low = %s,
                    currency = %s
                WHERE name = %s
            """, (premium_price, product_cost, low_price, "US Dollar", project_id))
            frappe.db.commit()

        biomass_cal = calculate_carbon_credits(area_ha, agb_per_ha, confidence)

        return {
            "status": "success",
            "s3_upload": upload_success,
            "geometry": geometry,
            "sagemaker_result": sagemaker_result,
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
    return True


def _send_to_sagemaker(polygon_coords, country):
    try:
        sagemaker = boto3.client('sagemaker-runtime', region_name='us-east-1')
        fixed_coords = fix_polygon_coordinates(polygon_coords, return_geojson=True)

        payload = {
            "country": country,
            "area": {
                "type": "Polygon",
                "coordinates": fixed_coords
            },
            "timestamp": now()
        }

        response = sagemaker.invoke_endpoint(
            #EndpointName='geo-predict-endpointx3',  # Update with your actual endpoint name
            EndpointName='geo-predict-endpointx66',
            ContentType='application/json',
            Body=json.dumps(payload)
        )

        status_code = response['ResponseMetadata']['HTTPStatusCode']
        result_body = response['Body'].read().decode('utf-8')

        if status_code != 200:
            return {"status": "error", "code": status_code, "raw_response": result_body}

        return {"status": "success", "prediction": json.loads(result_body), "timestamp": now()}

    except Exception as e:
        return {"status": "error", "message": str(e), "traceback": frappe.get_traceback()}


def fix_polygon_coordinates(coords, return_geojson=False):
    if not coords or not isinstance(coords, list):
        raise ValueError("Coordinates must be a non-empty list")

    if isinstance(coords[0][0], (list, tuple)):
        coords = coords[0]

    if coords[0] != coords[-1]:
        coords.append(coords[0])

    polygon = Polygon(coords)
    if not polygon.is_valid:
        raise ValueError("Invalid polygon geometry")
    return [list(polygon.exterior.coords)] if return_geojson else polygon


def calculate_carbon_credits(area_ha, agb_per_ha, confidence):
    total_agb = area_ha * agb_per_ha
    carbon = total_agb * 0.47
    co2e = carbon * (44 / 12)
    adjusted = co2e * confidence

    return {
        "Total_AGB_tonnes": round(total_agb, 2),
        "Carbon_tonnes": round(carbon, 2),
        "CO2e_tonnes": round(co2e, 2),
        "Adjusted_CO2e_tonnes": round(adjusted, 2)
    }
