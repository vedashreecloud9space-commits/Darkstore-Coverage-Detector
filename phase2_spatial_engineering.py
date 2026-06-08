import geopandas as gpd
import pandas as pd
import h3
import json
from shapely.geometry import Polygon, Point

def generate_h3_grid(boundary_gdf, resolution=8):
    """
    Fills the given GeoDataFrame boundary with H3 hexagons of the specified resolution.
    """
    print(f"Generating H3 grid at resolution {resolution}...")
    
    boundary_geom = boundary_gdf.union_all() if hasattr(boundary_gdf, 'union_all') else boundary_gdf.unary_union
    
    hexagons = set()
    geoms = boundary_geom.geoms if boundary_geom.geom_type == 'MultiPolygon' else [boundary_geom]
    
    for poly in geoms:
        # H3 v4 expects coordinates as (lat, lng). Shapely is (lng, lat)
        exterior = [(lat, lng) for lng, lat in poly.exterior.coords]
        
        try:
            # H3 v4
            h3_poly = h3.LatLngPoly(exterior)
            cells = h3.polygon_to_cells(h3_poly, resolution)
        except AttributeError:
            pass
            
        hexagons.update(cells)
        
    print(f"Generated {len(hexagons)} hexagons.")
    return list(hexagons)

def assign_points_to_hexagons(points_gdf, resolution=8):
    """
    Takes a GeoDataFrame of points and returns a list of H3 hexagon IDs they belong to.
    """
    hex_ids = []
    for geom in points_gdf.geometry:
        # H3 expects (lat, lng)
        lat, lng = geom.y, geom.x
        try:
            hex_id = h3.latlng_to_cell(lat, lng, resolution)
        except AttributeError:
            hex_id = h3.geo_to_h3(lat, lng, resolution)
        hex_ids.append(hex_id)
    return hex_ids

if __name__ == "__main__":
    RESOLUTION = 8
    
    print("Loading data from Phase 1...")
    boundary_gdf = gpd.read_file("pune_boundary.geojson")
    demand_gdf = gpd.read_file("pune_demand_pois.geojson")
    supply_gdf = gpd.read_file("pune_supply_pois.geojson")
    
    # 2.1 H3 Grid Generation
    hex_list = generate_h3_grid(boundary_gdf, resolution=RESOLUTION)
    
    # Create a base dataframe for our hexagons
    hex_df = pd.DataFrame({'hex_id': hex_list})
    hex_df['demand_count'] = 0
    hex_df['supply_count'] = 0
    
    # 2.2 Spatial Mapping
    print("Mapping Demand POIs to Hexagons...")
    demand_gdf['hex_id'] = assign_points_to_hexagons(demand_gdf, RESOLUTION)
    demand_counts = demand_gdf.groupby('hex_id').size().reset_index(name='demand_count')
    
    print("Mapping Supply POIs to Hexagons...")
    supply_gdf['hex_id'] = assign_points_to_hexagons(supply_gdf, RESOLUTION)
    supply_counts = supply_gdf.groupby('hex_id').size().reset_index(name='supply_count')
    
    # Merge the counts back into the main hex dataframe
    hex_df = hex_df.drop(columns=['demand_count', 'supply_count']) # Drop default 0s
    hex_df = pd.merge(hex_df, demand_counts, on='hex_id', how='left')
    hex_df = pd.merge(hex_df, supply_counts, on='hex_id', how='left')
    
    # Fill NaNs with 0 (hexagons with no POIs)
    hex_df = hex_df.fillna(0)
    
    print("Sample of Hexagon Data:")
    print(hex_df.head(10))
    
    # Save Phase 2 preliminary data
    hex_df.to_csv("pune_hex_grid_data.csv", index=False)
    print("Saved mapped data to pune_hex_grid_data.csv")
    print("Phase 2.1 and 2.2 complete!")
