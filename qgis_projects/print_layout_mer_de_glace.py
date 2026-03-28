"""
Ghost Landscapes — Print Layout: Before/After for Mer de Glace

Run inside QGIS Python Console after loading the project:
  1. Open ghost_mer_de_glace.qgs (or run load_mer_de_glace.py first)
  2. Open Python Console (Plugins → Python Console → Show Editor)
  3. Load and run this script

Exports a before/after map composition as PNG and PDF.
"""

from qgis.core import (
    QgsProject, QgsLayout, QgsLayoutItemMap, QgsLayoutItemLabel,
    QgsLayoutItemScaleBar, QgsLayoutExporter, QgsLayoutPoint,
    QgsLayoutSize, QgsRectangle, QgsCoordinateReferenceSystem,
    QgsCoordinateTransform, QgsUnitTypes,
)
from qgis.PyQt.QtGui import QFont, QColor
from qgis.utils import iface
import os

project = QgsProject.instance()
manager = project.layoutManager()
bbox_wgs84 = QgsRectangle(6.89, 45.87, 6.97, 45.93)
bbox_transform = QgsCoordinateTransform(
    QgsCoordinateReferenceSystem("EPSG:4326"),
    project.crs(),
    project.transformContext(),
)
layout_extent = bbox_transform.transformBoundingBox(bbox_wgs84)
layout_extent.scale(1.1)

# Remove existing layout if it exists
existing = manager.layoutByName("Before/After — Mer de Glace")
if existing:
    manager.removeLayout(existing)

# --- Create layout (A4 landscape) ---
layout = QgsLayout(project)
layout.initializeDefaults()
layout.setName("Before/After — Mer de Glace")

# --- Title ---
title = QgsLayoutItemLabel(layout)
title.setText("Ghost Landscapes — Mer de Glace")
font = QFont("Georgia", 18)
font.setBold(True)
title.setFont(font)
title.adjustSizeToText()
layout.addLayoutItem(title)
title.attemptMove(QgsLayoutPoint(10, 5, QgsUnitTypes.LayoutMillimeters))

# --- Subtitle ---
subtitle = QgsLayoutItemLabel(layout)
subtitle.setText("Glacier Extent Change · RGI Baseline (~2000) vs Current Sentinel-2")
sub_font = QFont("Arial", 10)
sub_font.setItalic(True)
subtitle.setFont(sub_font)
subtitle.adjustSizeToText()
layout.addLayoutItem(subtitle)
subtitle.attemptMove(QgsLayoutPoint(10, 16, QgsUnitTypes.LayoutMillimeters))

# --- Left map: "Before" panel ---
map_left = QgsLayoutItemMap(layout)
map_left.attemptMove(QgsLayoutPoint(10, 28, QgsUnitTypes.LayoutMillimeters))
map_left.attemptResize(QgsLayoutSize(130, 150, QgsUnitTypes.LayoutMillimeters))
map_left.setExtent(layout_extent)
map_left.setFrameEnabled(True)
layout.addLayoutItem(map_left)

label_left = QgsLayoutItemLabel(layout)
label_left.setText("Baseline (~2000)")
label_left.setFont(QFont("Arial", 11, QFont.Bold))
label_left.setFontColor(QColor(220, 50, 50))
label_left.adjustSizeToText()
layout.addLayoutItem(label_left)
label_left.attemptMove(QgsLayoutPoint(45, 180, QgsUnitTypes.LayoutMillimeters))

# --- Right map: "After" panel ---
map_right = QgsLayoutItemMap(layout)
map_right.attemptMove(QgsLayoutPoint(150, 28, QgsUnitTypes.LayoutMillimeters))
map_right.attemptResize(QgsLayoutSize(130, 150, QgsUnitTypes.LayoutMillimeters))
map_right.setExtent(layout_extent)
map_right.setFrameEnabled(True)
layout.addLayoutItem(map_right)

label_right = QgsLayoutItemLabel(layout)
label_right.setText("Current (Sentinel-2)")
label_right.setFont(QFont("Arial", 11, QFont.Bold))
label_right.setFontColor(QColor(70, 130, 180))
label_right.adjustSizeToText()
layout.addLayoutItem(label_right)
label_right.attemptMove(QgsLayoutPoint(180, 180, QgsUnitTypes.LayoutMillimeters))

# --- Scale bar ---
scalebar = QgsLayoutItemScaleBar(layout)
scalebar.setLinkedMap(map_right)
scalebar.setStyle("Single Box")
scalebar.setNumberOfSegments(3)
scalebar.setUnitsPerSegment(500)
layout.addLayoutItem(scalebar)
scalebar.attemptMove(QgsLayoutPoint(150, 184, QgsUnitTypes.LayoutMillimeters))

# --- North arrow (text-based) ---
north = QgsLayoutItemLabel(layout)
north.setText("N ↑")
north.setFont(QFont("Arial", 14, QFont.Bold))
layout.addLayoutItem(north)
north.attemptMove(QgsLayoutPoint(275, 28, QgsUnitTypes.LayoutMillimeters))

# --- Data sources ---
footer = QgsLayoutItemLabel(layout)
footer.setText(
    "Data: Sentinel-2 L2A (Copernicus/ESA) · RGI 7.0 (GLIMS/NSIDC) · "
    "MOD10A1 (NASA) · Exported via Google Earth Engine\n"
    "Ghost Landscapes — Alpine Climate Verification Toolkit · SpaceHacks 2026"
)
footer.setFont(QFont("Arial", 7))
footer.adjustSizeToText()
layout.addLayoutItem(footer)
footer.attemptMove(QgsLayoutPoint(10, 192, QgsUnitTypes.LayoutMillimeters))

# --- Layer visibility for left panel (baseline only) ---
# Tip: in QGIS, you can lock layers per map item to show different layers
# in the left vs. right panels. Do this manually:
#   1. Select the left map item
#   2. Item Properties → Layers → Lock Layers
#   3. Show only RGI + oldest S2 composite
#   4. Repeat for right panel with newest layers

# --- Register layout ---
manager.addLayout(layout)

# --- Export ---
os.makedirs("/Users/pragyan/Desktop/hackathon/spacehacks/qgis_projects/exports", exist_ok=True)

exporter = QgsLayoutExporter(layout)

# PNG export
png_settings = QgsLayoutExporter.ImageExportSettings()
png_settings.dpi = 300
png_path = "/Users/pragyan/Desktop/hackathon/spacehacks/qgis_projects/exports/before_after_mer_de_glace.png"
exporter.exportToImage(png_path, png_settings)
print(f"Exported PNG: {png_path}")

# PDF export
pdf_settings = QgsLayoutExporter.PdfExportSettings()
pdf_settings.dpi = 300
pdf_path = "/Users/pragyan/Desktop/hackathon/spacehacks/qgis_projects/exports/before_after_mer_de_glace.pdf"
exporter.exportToPdf(pdf_path, pdf_settings)
print(f"Exported PDF: {pdf_path}")

print()
print("IMPORTANT: To show different layers in left vs right panels:")
print("  1. Click on the LEFT map item in the layout")
print("  2. Item Properties → Layers → check 'Lock Layers'")
print("  3. Toggle visibility to show only RGI + earliest S2 composite")
print("  4. Click on the RIGHT map item")
print("  5. Lock layers showing only latest NDSI + RGI outline")
print("  6. Re-export for the final version")
