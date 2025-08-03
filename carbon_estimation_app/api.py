import json
import datetime
import boto3
import traceback
import frappe
from frappe import _
#from frappe.model.document import ValidationError
from frappe import ValidationError
#from frappe.whitelist import whitelist  # Optional but good for clarity
from shapely.geometry import shape
from frappe.utils import now
  # ✅ This exposes the function as a REST API endpoint
from frappe.utils import now_datetime


@frappe.whitelist()
def geo_fencing(coordinates=None, area=None, shape_type=None):
    try:
        coordinates = _parse_coordinates(coordinates)
        _save_to_frappe(coordinates, area, shape_type)
        _upload_to_s3(coordinates, area)

        # Send to SageMaker
        sagemaker_result = _send_to_sagemaker(coordinates)
        if "error" in sagemaker_result:
            return {
                "status": "failed",
                "message": "SageMaker error",
                "details": sagemaker_result
            }

        frappe.cache().set_value("last_polygon_coords", json.dumps(coordinates))
        frappe.cache().set_value("last_model_result", json.dumps(sagemaker_result))

        return {
            "status": "success",
            "timestamp": now(),
            "coordinates": coordinates,
            "raw_model_output": sagemaker_result,
            "redirect_url": "/geo-results"


        }

    except Exception as e:
        frappe.log_error(
            message=traceback.format_exc(),
            title="Geo Fencing Processing Error"
        )
        frappe.throw(_("Geo fencing failed: ") + str(e), ValidationError)


def _parse_coordinates(coordinates):
    import frappe
    from frappe import _
    from frappe.exceptions import ValidationError
    import json

    frappe.logger().info(f"Raw coordinates input: {coordinates}")

    # Try to decode if it's a string
    if isinstance(coordinates, str):
        try:
            coordinates = json.loads(coordinates)
        except json.JSONDecodeError:
            raise ValidationError("Invalid JSON for coordinates.")

    # Must be a list at this point
    if not isinstance(coordinates, list):
        raise ValidationError("Coordinates must be a list.")

    # Handle GeoJSON-style [[[lon, lat], ...]]
    if len(coordinates) == 1 and isinstance(coordinates[0], list) and isinstance(coordinates[0][0], list):
        coordinates = coordinates[0]

    # Validate each coordinate pair
    for point in coordinates:
        if not (isinstance(point, list) and len(point) == 2):
            raise ValidationError("Each coordinate must be a list of [lon, lat].")
        if not all(isinstance(coord, (float, int)) for coord in point):
            raise ValidationError("Coordinate values must be numeric.")

    return coordinates




def _save_to_frappe(coordinates, area, shape_type):
    doc = frappe.get_doc({
        "doctype": "Geo Fencing",
        "coordinates": json.dumps(coordinates),
        "area": area,
        "shape_type": shape_type or "unknown"
    })
    doc.insert(ignore_permissions=True)



from frappe.utils import now
from shapely.geometry import shape




def _send_to_sagemaker(polygon_coords):
    try:
        sagemaker = boto3.client('sagemaker-runtime', region_name='us-east-1')
        logger = frappe.logger()

        logger.info(f"Raw polygon_coords input: {polygon_coords}")

        # Validate and convert to GeoJSON-friendly coordinates
        fixed_coords = fix_polygon_coordinates(polygon_coords, return_geojson=True)

        # Defensive check: ensure coordinates are not empty
        if not fixed_coords or not isinstance(fixed_coords, list) or not fixed_coords[0]:
            error_msg = f"Invalid or empty coordinates after fix: {fixed_coords}"
            logger.error(error_msg)
            return {
                "status": "failed",
                "message": "Invalid polygon input", 
                "details": {
                    "error": error_msg,
                    "timestamp": now()
                }
            }

        payload = {
            "area": {
                "type": "Polygon",
                "coordinates": fixed_coords
            },
            "timestamp": now()
        }

        logger.info(f"Sending payload to SageMaker: {json.dumps(payload)}")

        response = sagemaker.invoke_endpoint(
            EndpointName='geo-predict-endpointx3',
            ContentType='application/json',
            Body=json.dumps(payload)
        )

        status_code = response['ResponseMetadata']['HTTPStatusCode']
        result = response['Body'].read().decode('utf-8')

        if status_code != 200:
            frappe.log_error("SageMaker Non-200 Response", f"Status: {status_code}, Full Response: {result}")
            return {"error": "SageMaker returned non-200 response", "status": status_code}

        logger.info(f"SageMaker result: {result}")
        return json.loads(result)

    except Exception as e:
        frappe.log_error("SageMaker Error", frappe.get_traceback())
        return {"error": str(e)}




def _calculate_sequestration_and_revenue(result_json, polygon_coords):
    try:
        if "error" in result_json.get("body", {}):
            return result_json["body"]

        result = result_json["body"]

        height = result.get("average_canopy_height", 0)
        ndvi = result.get("average_ndvi", 0)
        confidence = result.get("confidence", 0)
        deforestation_level = result.get("deforestation_level", "unknown")

        # Convert polygon coords to GeoJSON
        polygon_geojson = {
            "type": "Polygon",
            "coordinates": [polygon_coords]
        }

        # Approximate area in m² from degrees (only valid for small areas near the equator)
        area_m2 = shape(polygon_geojson).area * (111139 ** 2)
        area_ha = area_m2 / 10000

        # Biomass and Carbon Calculations
        agb = 0.05 * (height ** 2)             # Above-ground biomass in Mg/ha
        carbon_stock = 0.47 * agb              # Carbon in MgC/ha
        co2_per_ha = carbon_stock * 3.67       # CO2 in MgCO2/ha
        total_co2 = area_ha * co2_per_ha       # Total CO2
        carbon_price = 6.53                    # USD per ton CO2
        estimated_revenue = round(total_co2 * carbon_price, 2)

        return {
            "timestamp": now(),
            "area_m2": round(area_m2, 2),
            "area_ha": round(area_ha, 4),
            "deforestation_level": deforestation_level,
            "average_canopy_height_m": height,
            "average_ndvi": ndvi,
            "confidence": confidence,
            "carbon_sequestration_tCO2_per_ha": round(co2_per_ha, 2),
            "total_sequestration_tCO2": round(total_co2, 2),
            "estimated_annual_revenue_usd": estimated_revenue,
            "notes": {
                "carbon_price_usd_per_tCO2": carbon_price,
                "agb_formula": "AGB = 0.05 × Height²",
                "carbon_conversion": "Carbon = 0.47 × AGB",
                "co2_conversion": "CO2 = Carbon × 3.67",
                "confidence": "Result is high certainty" if confidence > 0.9 else "Result is moderate/low certainty"
            }
        }

    except Exception as e:
        frappe.log_error("Sequestration Calculation Error", frappe.get_traceback())
        return {"error": str(e)}


def _upload_to_s3(coordinates, area):
    s3 = boto3.client('s3', region_name='us-east-1')
    payload = {
        "coordinates": coordinates,
        "timestamp": now(),
        "area_of_the_cordinate": area
    }
    timestamp = datetime.datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')
    key = f"mapfile/geofence_{timestamp}.json"

    s3.put_object(        Bucket='xgcwest-dev-geospatial',
        Key=key,
        Body=json.dumps(payload)
    )

    frappe.logger().info(f"Uploaded to S3: s3://xgcwest-dev-geospatial/{key}")



@frappe.whitelist()
def get_geo_analysis_result():
    try:
        return {
            "coordinates": json.loads(frappe.cache().get_value("last_polygon_coords") or "[]"),
            "raw_model_output": json.loads(frappe.cache().get_value("last_model_result") or "{}"),
            "carbon_analysis": json.loads(frappe.cache().get_value("last_analysis_result") or "{}")
        }
    except Exception as e:
        return {"error": str(e)}



def validate_and_create_polygon(coords):
    if len(coords) < 3:
        raise ValueError("A polygon needs at least 3 unique coordinates")

    # Close the polygon if not closed
    if coords[0] != coords[-1]:
        coords.append(coords[0])

    if len(coords) < 4:
        raise ValueError("A LinearRing must have at least 3 coordinates and be closed")

    return Polygon(coords)


from shapely.geometry import Polygon
from shapely.errors import TopologicalError

def fix_polygon_coordinates1(coords):
    """
    Accepts polygon coordinates and returns a valid Shapely Polygon object,
    or raises an informative ValueError if the coordinates are invalid.

    :param coords: List of coordinates. Can be double- or triple-nested.
    :return: Valid Shapely Polygon
    """
    if not coords or not isinstance(coords, list):
        raise ValueError("Coordinates must be a non-empty list")

    # Unwrap if triple-nested
    if isinstance(coords[0][0], (list, tuple)):
        coords = coords[0]

    # Ensure at least 3 distinct coordinate tuples
    if len(coords) < 3:
        raise ValueError("A polygon must have at least 3 coordinate points")

    # Ensure the polygon is closed (first point == last point)
    if coords[0] != coords[-1]:
        coords.append(coords[0])

    # Try to create a polygon
    try:
        polygon = Polygon(coords)
        if not polygon.is_valid:
            raise ValueError("Polygon geometry is invalid (self-intersecting or malformed)")
        return polygon
    except (ValueError, TopologicalError) as e:
        raise ValueError(f"Failed to create polygon: {str(e)}")


def fix_polygon_coordinates(coords, return_geojson=False):
    from shapely.geometry import Polygon
    from shapely.errors import TopologicalError

    if not coords or not isinstance(coords, list):
        raise ValueError("Coordinates must be a non-empty list")

    if isinstance(coords[0][0], (list, tuple)):
        coords = coords[0]

    if len(coords) < 3:
        raise ValueError("A polygon must have at least 3 coordinate points")

    if coords[0] != coords[-1]:
        coords.append(coords[0])

    try:
        polygon = Polygon(coords)
        if not polygon.is_valid:
            raise ValueError("Polygon geometry is invalid")
        if return_geojson:
            return [list(polygon.exterior.coords)]
        return polygon
    except (ValueError, TopologicalError) as e:
        raise ValueError(f"Failed to create polygon: {str(e)}")



@frappe.whitelist(allow_guest=True)
def get_geo_fencing_results():
    frappe.logger().info("Geo fencing results API was hit.")

    try:
        coordinates_json = frappe.cache().get_value("last_polygon_coords")
        model_result_json = frappe.cache().get_value("last_model_result")
        
        coordinates = json.loads(coordinates_json) if coordinates_json else None
        model_result = json.loads(model_result_json) if model_result_json else None
        
        return {
            "coordinates": coordinates,
            "model_result": model_result,
            "timestamp": now_datetime().strftime("%Y-%m-%d %H:%M:%S")
        }
    except Exception as e:
        frappe.log_error(
            message=traceback.format_exc(),
            title="Error Retrieving Geo Fencing Results"
        )
        return {
            "error": str(e),
            "coordinates": None,
            "model_result": None
        }