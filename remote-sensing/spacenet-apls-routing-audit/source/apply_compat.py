#!/usr/bin/env python3
"""Build-time compatibility patch of the pinned CosmiQ/apls sources for current libraries (pandas 1.5, geopandas 0.12, networkx 2.8)."""
import hashlib, json, re, shutil
from pathlib import Path
src, dst = Path("/app/apls-pristine/apls"), Path("/app/apls")
shutil.copytree(src, dst)
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
before = {p.name: sha(p) for p in sorted(src.glob("*.py"))}
def sub(name, old, new, count=1):
    p = dst / name; s = p.read_text(); assert old in s, (name, old); p.write_text(s.replace(old, new, count))
sub("graphTools.py", """            nodeListGpd = nodeListGpd.append({'geometry': pointShp,
                                              'osmid': osmNodeidx},
                                             ignore_index=True)""", """            nodeListGpd = gpd.GeoDataFrame(pd.concat(
                [nodeListGpd, gpd.GeoDataFrame([{'geometry': pointShp, 'osmid': osmNodeidx}], geometry='geometry')],
                ignore_index=True), geometry='geometry')""")
g = (dst / "graphTools.py").read_text()
if "import pandas as pd" not in g: (dst / "graphTools.py").write_text("import pandas as pd\n" + g)
sub("osmnx_funcs.py", """    gdf_nodes = gpd.GeoDataFrame(list(data), index=nodes)
    gdf_nodes.crs = G_proj.graph['crs']""", """    gdf_nodes = gpd.GeoDataFrame(list(data), index=nodes)
    gdf_nodes['geometry'] = [Point(x_, y_) for x_, y_ in zip(gdf_nodes['x'], gdf_nodes['y'])]
    gdf_nodes = gdf_nodes.set_geometry('geometry')
    gdf_nodes.crs = G_proj.graph['crs']""")
sub("osmnx_funcs.py", "gdf_edges = gpd.GeoDataFrame(edges_with_geom)", "gdf_edges = gpd.GeoDataFrame(edges_with_geom, geometry='geometry')")
sub("osmnx_funcs.py", "if (gdf.crs is not None) and ('proj' in gdf.crs) and (gdf.crs['proj'] == 'utm'):", "if (gdf.crs is not None) and ('proj' in gdf.crs.to_dict()) and (gdf.crs.to_dict()['proj'] == 'utm'):")
sub("osmnx_funcs.py", "    gdf_nodes_utm = gdf_nodes_utm.drop('geometry', axis=1)\n", "    _utm_crs = gdf_nodes_utm.crs\n    gdf_nodes_utm = gdf_nodes_utm.drop('geometry', axis=1)\n")
sub("osmnx_funcs.py", "G_proj.graph['crs'] = gdf_nodes_utm.crs", "G_proj.graph['crs'] = _utm_crs.to_dict()")
sub("apls.py", "list(nx.connected_component_subgraphs(G_))", "list((G_.subgraph(c_).copy() for c_ in nx.connected_components(G_)))")
sub("apls.py", """            print("speed_key not found:", speed_key)
            return
""", """            print("speed_key not found:", speed_key)
            continue
""")
n_node = 0
for f in dst.glob("*.py"):
    s = f.read_text(); s2, k = re.subn(r"\.node\[", ".nodes[", s)
    if k: f.write_text(s2); n_node += k
after = {p.name: sha(p) for p in sorted(dst.glob("*.py"))}
Path("/app/compat-report.json").write_text(json.dumps({"changed_files": sorted(k for k in after if after[k] != before[k]), "node_attr_replacements": n_node,
    "sha256_pristine": before, "sha256_patched": after, "reasons": [
    "DataFrame.append removed (pandas 2 API drift): use concat",
    "GeoDataFrame needs an active geometry column before crs assignment; crs is a pyproj CRS object, converted with to_dict() where the legacy code expects a dict",
    "nx.connected_component_subgraphs removed in networkx 2.4: use subgraph(c).copy()",
    "add_travel_time returned None when the speed key is missing, which breaks length-weighted scoring: skip the edge instead",
    "Graph.node[...] removed in networkx 2.4: use .nodes[...]"]}, indent=2, sort_keys=True) + "\n")
