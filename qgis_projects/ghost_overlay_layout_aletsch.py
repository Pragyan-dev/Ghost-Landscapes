"""
Ghost Landscapes — Ghost Overlay Layout for Aletsch Glacier

Single-panel composition: RGI baseline (red outline) over current NDSI extent (blue).
The "ghost" of the vanished glacier is the red outline showing where ice used to be.

Run inside QGIS Python Console after loading the project.
"""

from qgis.core import (
    QgsProject, QgsLayout, QgsLayoutItemMap, QgsLayoutItemLabel,
    QgsLayoutItemScaleBar, QgsLayoutItemLegend, QgsLayoutExporter,
    QgsLayoutPoint, QgsLayoutSize, QgsRectangle, QgsCoordinateReferenceSystem,
    QgsCoordinateTransform, QgsUnitTypes,
)
from qgis.PyQt.QtGui import QFont, QColor
import os

project = QgsProject.instance()
manager = project.layoutManager()
bbox_wgs84 = QgsRectangle(7.95, 46.38, 8.12, 46.52)
bbox_transform = QgsCoordinateTransform(
    QgsCoordinateReferenceSystem("EPSG:4326"),
    project.crs(),
    project.transformContext(),
)
layout_extent = bbox_transform.transformBoundingBox(bbox_wgs84)
layout_extent.scale(1.1)

existing = manager.layoutByName("Ghost Overlay — Aletsch Glacier")
if existing:
    manager.removeLayout(existing)

layout = QgsLayout(project)
layout.initializeDefaults()
layout.setName("Ghost Overlay — Aletsch Glacier")

# --- Title ---
title = QgsLayoutItemLabel(layout)
title.setText("Ghost Landscapes")
title.setFont(QFont("Georgia", 22, QFont.Bold))
title.setFontColor(QColor(230, 230, 240))
title.adjustSizeToText()
layout.addLayoutItem(title)
title.attemptMove(QgsLayoutPoint(10, 5, QgsUnitTypes.LayoutMillimeters))

location_label = QgsLayoutItemLabel(layout)
location_label.setText("Aletsch Glacier")
location_label.setFont(QFont("Georgia", 14))
location_label.setFontColor(QColor(100, 181, 246))
location_label.adjustSizeToText()
layout.addLayoutItem(location_label)
location_label.attemptMove(QgsLayoutPoint(10, 18, QgsUnitTypes.LayoutMillimeters))

# --- Main map ---
main_map = QgsLayoutItemMap(layout)
main_map.attemptMove(QgsLayoutPoint(10, 30, QgsUnitTypes.LayoutMillimeters))
main_map.attemptResize(QgsLayoutSize(270, 145, QgsUnitTypes.LayoutMillimeters))
main_map.setExtent(layout_extent)
main_map.setFrameEnabled(True)
main_map.setBackgroundColor(QColor(10, 14, 26))
layout.addLayoutItem(main_map)

# --- Legend annotations ---
legend_baseline = QgsLayoutItemLabel(layout)
legend_baseline.setText("━━ RGI Baseline (~2000)")
legend_baseline.setFont(QFont("Arial", 10, QFont.Bold))
legend_baseline.setFontColor(QColor(255, 0, 0))
layout.addLayoutItem(legend_baseline)
legend_baseline.attemptMove(QgsLayoutPoint(15, 178, QgsUnitTypes.LayoutMillimeters))

legend_current = QgsLayoutItemLabel(layout)
legend_current.setText("■ Current Extent (Sentinel-2 NDSI > 0.4)")
legend_current.setFont(QFont("Arial", 10, QFont.Bold))
legend_current.setFontColor(QColor(70, 130, 180))
layout.addLayoutItem(legend_current)
legend_current.attemptMove(QgsLayoutPoint(100, 178, QgsUnitTypes.LayoutMillimeters))

# --- Scale bar ---
scalebar = QgsLayoutItemScaleBar(layout)
scalebar.setLinkedMap(main_map)
scalebar.setStyle("Single Box")
scalebar.setNumberOfSegments(3)
scalebar.setUnitsPerSegment(500)
layout.addLayoutItem(scalebar)
scalebar.attemptMove(QgsLayoutPoint(200, 178, QgsUnitTypes.LayoutMillimeters))

# --- Metrics box ---
metrics = QgsLayoutItemLabel(layout)
metrics.setText(
    "Ensure the latest NDSI layer is visible with blue color ramp,\n"
    "and the RGI baseline is shown as a red outline on top.\n"
    "The gap between red and blue IS the ghost — the vanished ice."
)
metrics.setFont(QFont("Arial", 8))
metrics.setFontColor(QColor(160, 160, 160))
layout.addLayoutItem(metrics)
metrics.attemptMove(QgsLayoutPoint(10, 185, QgsUnitTypes.LayoutMillimeters))

# --- Footer ---
footer = QgsLayoutItemLabel(layout)
footer.setText(
    "Data: Sentinel-2 (Copernicus/ESA) · RGI 7.0 (GLIMS/NSIDC) · Google Earth Engine\n"
    "Ghost Landscapes — Alpine Climate Verification Toolkit · SpaceHacks 2026"
)
footer.setFont(QFont("Arial", 7))
footer.setFontColor(QColor(120, 120, 120))
layout.addLayoutItem(footer)
footer.attemptMove(QgsLayoutPoint(10, 194, QgsUnitTypes.LayoutMillimeters))

manager.addLayout(layout)

# --- Export ---
os.makedirs("/Users/pragyan/Desktop/hackathon/spacehacks/qgis_projects/exports", exist_ok=True)
exporter = QgsLayoutExporter(layout)

png_settings = QgsLayoutExporter.ImageExportSettings()
png_settings.dpi = 300
exporter.exportToImage("/Users/pragyan/Desktop/hackathon/spacehacks/qgis_projects/exports/ghost_overlay_aletsch.png", png_settings)

pdf_settings = QgsLayoutExporter.PdfExportSettings()
pdf_settings.dpi = 300
exporter.exportToPdf("/Users/pragyan/Desktop/hackathon/spacehacks/qgis_projects/exports/ghost_overlay_aletsch.pdf", pdf_settings)

print("Ghost overlay layout exported!")
print("Tip: Ensure RGI layer is on TOP with red outline, NDSI layer beneath with blue ramp.")
