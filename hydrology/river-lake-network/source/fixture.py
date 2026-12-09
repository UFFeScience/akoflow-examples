# SPDX-License-Identifier: GPL-3.0-only
"""Geometry excerpted from Shervan Gharari's illustrative RiverLakeNetwork notebook.

Source: ShervanGharari/RiverLakeNetwork at 152694a595455ecae35d87cd1191150da265960f.
Only fixture geometry and topology assignments are retained.
"""
from shapely.geometry import Polygon, LineString

basin_data = [
    {"COMID": 1, "geometry": Polygon([(-4.0, 4.0), ( 0.0, 4.0), (-2.0, 2.0)])},
    {"COMID": 2, "geometry": Polygon([(-4.0, 4.0), (-2.0, 2.0), (-4.0, 0.0)])},
    {"COMID": 3, "geometry": Polygon([( 0.0, 4.0), ( 0.0, 0.0), (-4.0, 0.0)])},
    {"COMID": 4, "geometry": Polygon([( 0.0, 4.0), ( 4.0, 4.0), ( 2.0, 2.0), ( 0.0, 2.0)])},
    {"COMID": 5, "geometry": Polygon([( 4.0, 4.0), ( 4.0, 0.0), ( 2.0, 0.0), ( 2.0, 2.0)])},
    {"COMID": 6, "geometry": Polygon([( 0.0, 0.0), ( 0.0, 2.0), ( 2.0, 2.0), ( 2.0, 0.0)])},
    {"COMID": 7, "geometry": Polygon([(-4.0, 0.0), (-2.0,-2.0), (-4.0,-4.0)])},
    {"COMID": 8, "geometry": Polygon([(-4.0,-4.0), (-2.0,-2.0), ( 0.0,-4.0)])},
    {"COMID": 9, "geometry": Polygon([( 0.0, 0.0), ( 0.0,-2.0), (-1.0,-1.7), (-1.4,-1.4), (-1.7,-1.0), (-2.0, 0.0)])},
    {"COMID":10, "geometry": Polygon([(-4.0, 0.0), (-2.0, 0.0), (-1.7,-1.0), (-1.4,-1.4), (-1.0,-1.7), ( 0.0,-2.0), ( 0.0,-4.0)])},
    {"COMID":11, "geometry": Polygon([( 0.0, 0.0), ( 2.0, 0.0), ( 2.0,-3.0), ( 0.0,-4.0)])},
    {"COMID":12, "geometry": Polygon([( 2.0, 0.0), ( 4.0, 0.0), ( 4.0,-4.0), ( 2.0,-3.0)])},
    {"COMID":13, "geometry": Polygon([( 0.0,-4.0), ( 2.0,-3.0), ( 4.0,-4.0)])},
]

river_data = [
    {"COMID": 1, "DOWN": 3, "AREA": 4.00, "geometry": LineString([(-2.0, 3.0), (-2.0, 2.0)])},
    {"COMID": 2, "DOWN": 3, "AREA": 4.00, "geometry": LineString([(-3.0, 2.0), (-2.0, 2.0)])},
    {"COMID": 3, "DOWN":11, "AREA": 8.00, "geometry": LineString([(-2.0, 2.0), ( 0.0, 0.0)])},
    {"COMID": 4, "DOWN": 6, "AREA": 6.00, "geometry": LineString([( 1.0, 3.0), ( 2.0, 2.0)])},
    {"COMID": 5, "DOWN": 6, "AREA": 6.00, "geometry": LineString([( 3.5, 0.5), ( 2.0, 2.0)])},
    {"COMID": 6, "DOWN":11, "AREA": 4.00, "geometry": LineString([( 2.0, 2.0), ( 0.0, 0.0)])},
    {"COMID": 7, "DOWN":-9, "AREA": 4.00, "geometry": LineString([(-3.0,-2.0), (-2.0,-2.0)])},
    {"COMID": 8, "DOWN":-9, "AREA": 4.00, "geometry": LineString([(-2.0,-3.0), (-2.0,-2.0)])},
    {"COMID": 9, "DOWN":11, "AREA": 2.98, "geometry": LineString([(-1.0,-1.0), ( 0.0, 0.0)])},
    {"COMID":10, "DOWN":-9, "AREA": 5.02, "geometry": LineString([(-2.5,-1.0), (-2.0,-2.0)])},
    {"COMID":11, "DOWN":13, "AREA": 7   , "geometry": LineString([( 0.0, 0.0), ( 2.0,-3.0)])},
    {"COMID":12, "DOWN":13, "AREA": 7   , "geometry": LineString([( 3.0,-2.0), ( 2.0,-3.0)])},
    {"COMID":13, "DOWN":-9, "AREA": 2   , "geometry": LineString([( 2.0,-3.0), ( 2.0,-4.0)])},
]

lake_data = [
    {"lake_id": 100, "geometry": Polygon([(-2.5,  2.5), (-1.5,  2.5), (-1.5,  1.5), (-2.5, 1.5)])},
    {"lake_id": 200, "geometry": Polygon([(-0.5, -1.0), (-0.5,  0.0), ( 2.5,  3.0), ( 2.5, 2.0)])},
    {"lake_id": 300, "geometry": Polygon([(-2.5, -1.5), (-1.5, -1.5), (-1.5, -2.5), (-2.5,-2.5)])},
    {"lake_id": 400, "geometry": Polygon([(0.75, 3.25), (1.25, 3.25), (1.25, 2.75), (0.75, 2.75)])},
    {"lake_id": 500, "geometry": Polygon([(3.25,-0.25), (3.75,-0.25), (3.75,-0.75), (3.25,-0.75)])},
    {"lake_id": 600, "geometry": Polygon([(-1.25,0.75), (-1.25,1.25), (-0.75,1.25), (-0.75,0.75)])},
    {"lake_id": 700, "geometry": Polygon([(0.5, -0.25), (1.5, -1.75), (1.5, -2.75), (0.5, -1.25)])},
]
