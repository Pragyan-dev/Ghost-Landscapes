"""
Ghost Landscapes — QGIS Project Setup for Mer de Glace

Run this script inside the QGIS Python console:
  Plugins → Python Console → Show Editor → Load Script → Run

Or from the command line:
  qgis --code load_mer_de_glace.py
"""

from qgis.core import *
from qgis.PyQt.QtGui import QColor
from qgis.utils import iface

# --- Project setup ---
project = QgsProject.instance()
project.clear()
project.setTitle("Ghost Landscapes — Mer de Glace")
project.setCrs(QgsCoordinateReferenceSystem("EPSG:32632"))
location_bbox_wgs84 = QgsRectangle(6.89, 45.87, 6.97, 45.93)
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

# --- Sentinel-2 Composite 2016 ---
s2_2016 = QgsRasterLayer("/Users/pragyan/Desktop/hackathon/spacehacks/data/raw/gee/sentinel2/s2_mer_de_glace_2016.tif", "S2 Composite 2016")
if s2_2016.isValid():
    project.addMapLayer(s2_2016)

# --- Sentinel-2 Composite 2024 ---
s2_2024 = QgsRasterLayer("/Users/pragyan/Desktop/hackathon/spacehacks/data/raw/gee/sentinel2/s2_mer_de_glace_2024.tif", "S2 Composite 2024")
if s2_2024.isValid():
    project.addMapLayer(s2_2024)

# --- NDSI 20240806 ---
ndsi_20240806 = QgsRasterLayer("/Users/pragyan/Desktop/hackathon/spacehacks/data/processed/ndsi/mer_de_glace/mer_de_glace_20240806_NDSI.tif", "NDSI 20240806")
if ndsi_20240806.isValid():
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
    renderer = QgsSingleBandPseudoColorRenderer(ndsi_20240806.dataProvider(), 1, shader)
    ndsi_20240806.setRenderer(renderer)
    ndsi_20240806.setOpacity(0.8)
    project.addMapLayer(ndsi_20240806)

# --- NDSI 20250808 ---
ndsi_20250808 = QgsRasterLayer("/Users/pragyan/Desktop/hackathon/spacehacks/data/processed/ndsi/mer_de_glace/mer_de_glace_20250808_NDSI.tif", "NDSI 20250808")
if ndsi_20250808.isValid():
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
    renderer = QgsSingleBandPseudoColorRenderer(ndsi_20250808.dataProvider(), 1, shader)
    ndsi_20250808.setRenderer(renderer)
    ndsi_20250808.setOpacity(0.8)
    project.addMapLayer(ndsi_20250808)

# --- NDSI Change (Current - Baseline) ---
change = QgsRasterLayer("/Users/pragyan/Desktop/hackathon/spacehacks/data/raw/gee/ndsi_change/ndsi_change_mer_de_glace_2016_2024.tif", "NDSI Change")
if change.isValid():
    shader = QgsRasterShader()
    cr = QgsColorRampShader()
    cr.setColorRampType(QgsColorRampShader.Interpolated)
    cr.setColorRampItemList([
        QgsColorRampShader.ColorRampItem(-0.5, QColor(215, 25, 28), "Strong loss"),
        QgsColorRampShader.ColorRampItem(0, QColor(255, 255, 191), "No change"),
        QgsColorRampShader.ColorRampItem(0.5, QColor(26, 150, 65), "Strong gain"),
    ])
    shader.setRasterShaderFunction(cr)
    renderer = QgsSingleBandPseudoColorRenderer(change.dataProvider(), 3, shader)
    change.setRenderer(renderer)
    project.addMapLayer(change)

# --- Save project and zoom to local AOI ---
project.write("/Users/pragyan/Desktop/hackathon/spacehacks/qgis_projects/load_mer_de_glace.qgs")
iface.mapCanvas().setExtent(canvas_extent)
iface.mapCanvas().refresh()
print("Project saved: /Users/pragyan/Desktop/hackathon/spacehacks/qgis_projects/load_mer_de_glace.qgs")