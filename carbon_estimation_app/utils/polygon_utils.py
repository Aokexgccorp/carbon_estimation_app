def fix_polygon_coordinates(coords, return_geojson=False):
    """
    Ensure coordinates are in proper GeoJSON order and closed.
    If return_geojson is True, returns a valid coordinates list for GeoJSON Polygon.
    """
    if not coords or not isinstance(coords, list):
        return []

    # If not closed, close the polygon
    if coords[0] != coords[-1]:
        coords.append(coords[0])

    if return_geojson:
        return [coords]  # wrap for GeoJSON polygon
    return coords