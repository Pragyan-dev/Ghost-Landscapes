"""
Ghost Landscapes — QGIS Project Setup for Zugspitze

Run this script inside the QGIS Python console:
  Plugins → Python Console → Show Editor → Load Script → Run

Or from the command line:
  qgis --code load_zugspitze.py
"""

from qgis.core import *
from qgis.PyQt.QtGui import QColor
from qgis.utils import iface

# --- Project setup ---
project = QgsProject.instance()
project.clear()
project.setTitle("Ghost Landscapes — Zugspitze")
project.setCrs(QgsCoordinateReferenceSystem("EPSG:32632"))
location_bbox_wgs84 = QgsRectangle(10.93, 47.39, 11.05, 47.45)
bbox_transform = QgsCoordinateTransform(
    QgsCoordinateReferenceSystem("EPSG:4326"),
    project.crs(),
    project.transformContext(),
)
canvas_extent = bbox_transform.transformBoundingBox(location_bbox_wgs84)
canvas_extent.scale(1.15)

# --- RGI Baseline (~2000) ---
rgi_source = QgsVectorLayer("/Users/pragyan/Desktop/hackathon/spacehacks/data/raw/rgi/RGI2000-v7.0-G-11_central_europe.shp", "RGI Source", "ogr")
if rgi_source.isValid():
    rgi_bbox = QgsRectangle(location_bbox_wgs84)
    rgi_bbox.scale(1.5)
    rgi_request = QgsFeatureRequest().setFilterRect(rgi_bbox)
    rgi = QgsVectorLayer(f"Polygon?crs={rgi_source.crs().authid()}", "RGI Baseline (~2000)", "memory")
    rgi_provider = rgi.dataProvider()
    rgi_provider.addAttributes(rgi_source.fields())
    rgi.updateFields()
    rgi_provider.addFeatures(list(rgi_source.getFeatures(rgi_request)))
    rgi.updateExtents()
    sym = QgsFillSymbol.createSimple({
        "color": "255,0,0,40",
        "outline_color": "255,0,0,255",
        "outline_width": "1.5",
    })
    rgi.renderer().setSymbol(sym)
    project.addMapLayer(rgi)

# --- Sentinel-2 Composite 2024 ---
s2_2024 = QgsRasterLayer("/Users/pragyan/Desktop/hackathon/spacehacks/data/raw/gee/sentinel2/s2_zugspitze_2024.tif", "S2 Composite 2024")
if s2_2024.isValid():
    project.addMapLayer(s2_2024)

# --- NDSI 20240907 ---
ndsi_20240907 = QgsRasterLayer("/Users/pragyan/Desktop/hackathon/spacehacks/data/processed/ndsi/zugspitze/zugspitze_20240907_NDSI.tif", "NDSI 20240907")
if ndsi_20240907.isValid():
    shader = QgsRasterShader()
    cr = QgsColorRampShader()
    cr.setColorRampType(QgsColorRampShader.Interpolated)
    cr.setColorRampItemList([
        QgsColorRampShader.ColorRampItem(-1, QColor(139, 90, 43), "Bare"),
        QgsColorRampShader.ColorRampItem(0, QColor(200, 200, 200), "No snow"),
        QgsColorRampShader.ColorRampItem(0.4, QColor(70, 130, 180), "Threshold"),
        QgsColorRampShader.ColorRampItem(1.0, QColor(255, 255, 255), "Pure snow"),
    ])
    shader.setRasterShaderFunction(cr)
    renderer = QgsSingleBandPseudoColorRenderer(ndsi_20240907.dataProvider(), 1, shader)
    ndsi_20240907.setRenderer(renderer)
    ndsi_20240907.setOpacity(0.8)
    project.addMapLayer(ndsi_20240907)

# --- NDSI 20250919 ---
ndsi_20250919 = QgsRasterLayer("/Users/pragyan/Desktop/hackathon/spacehacks/data/processed/ndsi/zugspitze/zugspitze_20250919_NDSI.tif", "NDSI 20250919")
if ndsi_20250919.isValid():
    shader = QgsRasterShader()
    cr = QgsColorRampShader()
    cr.setColorRampType(QgsColorRampShader.Interpolated)
    cr.setColorRampItemList([
        QgsColorRampShader.ColorRampItem(-1, QColor(139, 90, 43), "Bare"),
        QgsColorRampShader.ColorRampItem(0, QColor(200, 200, 200), "No snow"),
        QgsColorRampShader.ColorRampItem(0.4, QColor(70, 130, 180), "Threshold"),
        QgsColorRampShader.ColorRampItem(1.0, QColor(255, 255, 255), "Pure snow"),
    ])
    shader.setRasterShaderFunction(cr)
    renderer = QgsSingleBandPseudoColorRenderer(ndsi_20250919.dataProvider(), 1, shader)
    ndsi_20250919.setRenderer(renderer)
    ndsi_20250919.setOpacity(0.8)
    project.addMapLayer(ndsi_20250919)

# --- Save project and zoom to local AOI ---
project.write("/Users/pragyan/Desktop/hackathon/spacehacks/qgis_projects/load_zugspitze.qgs")
iface.mapCanvas().setExtent(canvas_extent)
iface.mapCanvas().refresh()
print("Project saved: /Users/pragyan/Desktop/hackathon/spacehacks/qgis_projects/load_zugspitze.qgs")