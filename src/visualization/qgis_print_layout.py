"""QGIS print layout generator — before/after map compositions for presentation.

Generates publication-ready map compositions using QGIS print layouts:
- Before/after glacier extent (side-by-side panels)
- Ghost overlay with RGI baseline and current extent
- Snow day change map with legend and scale bar
- Multi-location overview panel

Two modes:
1. PyQGIS direct (if running inside QGIS or with PyQGIS available)
2. Script generation (generates a .py to run in QGIS console)
"""

from pathlib import Path
import yaml

PYQGIS_AVAILABLE = False
try:
    from qgis.core import (
        QgsProject,
        QgsLayout,
        QgsLayoutItemMap,
        QgsLayoutItemLabel,
        QgsLayoutItemLegend,
        QgsLayoutItemScaleBar,
        QgsLayoutItemPicture,
        QgsLayoutItemShape,
        QgsLayoutPoint,
        QgsLayoutSize,
        QgsLayoutExporter,
        QgsRectangle,
        QgsCoordinateReferenceSystem,
        QgsCoordinateTransform,
        QgsUnitTypes,
    )
    from qgis.PyQt.QtCore import QRectF
    PYQGIS_AVAILABLE = True
except ImportError:
    pass


def _projected_bbox(project, bbox, scale=1.1):
    """Transform a WGS84 bbox into the current project CRS for map extents."""
    if not PYQGIS_AVAILABLE:
        raise RuntimeError("PyQGIS required for bbox projection.")

    rect = QgsRectangle(*bbox)
    transform = QgsCoordinateTransform(
        QgsCoordinateReferenceSystem("EPSG:4326"),
        project.crs(),
        project.transformContext(),
    )
    rect = transform.transformBoundingBox(rect)
    rect.scale(scale)
    return rect


def load_config():
    config_path = Path(__file__).parents[2] / "config" / "locations.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


# ---------------------------------------------------------------------------
# PyQGIS print layout builder
# ---------------------------------------------------------------------------

def create_before_after_layout(project, location_id, baseline_year=2016, current_year=2024,
                                output_path=None, dpi=300):
    """Create a before/after print layout with two map panels.

    Must be run with a QgsProject that already has the layers loaded
    (i.e., after create_project() from qgis_project.py).

    Args:
        project: QgsProject instance with layers loaded
        location_id: Location key
        baseline_year: Year for the 'before' panel
        current_year: Year for the 'after' panel
        output_path: Output PNG/PDF path
        dpi: Export resolution

    Returns:
        Path to exported image
    """
    if not PYQGIS_AVAILABLE:
        raise RuntimeError("PyQGIS required. Use generate_print_layout_script() instead.")

    config = load_config()
    loc = config["locations"][location_id]

    layout = QgsLayout(project)
    layout.initializeDefaults()  # A4 landscape
    layout.setName(f"Before/After — {loc['name']}")
    extent_rect = _projected_bbox(project, loc["bbox"])

    # --- Title ---
    title = QgsLayoutItemLabel(layout)
    title.setText(f"Ghost Landscapes — {loc['name']}")
    title.setFont(title.font())
    title.adjustSizeToText()
    layout.addLayoutItem(title)
    title.attemptMove(QgsLayoutPoint(10, 5, QgsUnitTypes.LayoutMillimeters))

    # --- Subtitle ---
    subtitle = QgsLayoutItemLabel(layout)
    subtitle.setText(f"Glacier extent change: {baseline_year} vs. {current_year}")
    layout.addLayoutItem(subtitle)
    subtitle.attemptMove(QgsLayoutPoint(10, 15, QgsUnitTypes.LayoutMillimeters))

    # --- Left map panel (baseline) ---
    map_left = QgsLayoutItemMap(layout)
    map_left.attemptMove(QgsLayoutPoint(10, 25, QgsUnitTypes.LayoutMillimeters))
    map_left.attemptResize(QgsLayoutSize(130, 160, QgsUnitTypes.LayoutMillimeters))
    map_left.setExtent(extent_rect)
    layout.addLayoutItem(map_left)

    left_label = QgsLayoutItemLabel(layout)
    left_label.setText(f"Baseline ({baseline_year})")
    layout.addLayoutItem(left_label)
    left_label.attemptMove(QgsLayoutPoint(50, 188, QgsUnitTypes.LayoutMillimeters))

    # --- Right map panel (current) ---
    map_right = QgsLayoutItemMap(layout)
    map_right.attemptMove(QgsLayoutPoint(150, 25, QgsUnitTypes.LayoutMillimeters))
    map_right.attemptResize(QgsLayoutSize(130, 160, QgsUnitTypes.LayoutMillimeters))
    map_right.setExtent(extent_rect)
    layout.addLayoutItem(map_right)

    right_label = QgsLayoutItemLabel(layout)
    right_label.setText(f"Current ({current_year})")
    layout.addLayoutItem(right_label)
    right_label.attemptMove(QgsLayoutPoint(190, 188, QgsUnitTypes.LayoutMillimeters))

    # --- Scale bar ---
    scalebar = QgsLayoutItemScaleBar(layout)
    scalebar.setLinkedMap(map_right)
    scalebar.setStyle("Single Box")
    scalebar.setNumberOfSegments(3)
    scalebar.setUnitsPerSegment(500)
    layout.addLayoutItem(scalebar)
    scalebar.attemptMove(QgsLayoutPoint(150, 192, QgsUnitTypes.LayoutMillimeters))

    # --- Data sources footer ---
    footer = QgsLayoutItemLabel(layout)
    footer.setText(
        "Data: Sentinel-2 (Copernicus/ESA) | RGI 7.0 (GLIMS/NSIDC) | "
        "Processed via Google Earth Engine\n"
        "Ghost Landscapes — Alpine Climate Verification Toolkit"
    )
    layout.addLayoutItem(footer)
    footer.attemptMove(QgsLayoutPoint(10, 198, QgsUnitTypes.LayoutMillimeters))

    # --- Export ---
    if output_path is None:
        output_dir = Path(__file__).parents[2] / "qgis_projects" / "exports"
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"before_after_{location_id}.png"
    output_path = Path(output_path)

    exporter = QgsLayoutExporter(layout)

    if output_path.suffix.lower() == ".pdf":
        settings = QgsLayoutExporter.PdfExportSettings()
        settings.dpi = dpi
        exporter.exportToPdf(str(output_path), settings)
    else:
        settings = QgsLayoutExporter.ImageExportSettings()
        settings.dpi = dpi
        exporter.exportToImage(str(output_path), settings)

    print(f"Exported: {output_path}")
    return output_path


# ---------------------------------------------------------------------------
# Script generation fallback
# ---------------------------------------------------------------------------

def generate_print_layout_script(location_id, output_path=None):
    """Generate a Python script to create print layouts inside QGIS.

    This is the primary workflow: run this script in QGIS Python console
    to create the before/after layout and export it.

    Args:
        location_id: Location key
        output_path: Output .py file path

    Returns:
        Path to generated script
    """
    config = load_config()
    loc = config["locations"][location_id]
    bbox = loc["bbox"]

    if output_path is None:
        output_dir = Path(__file__).parents[2] / "qgis_projects"
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"print_layout_{location_id}.py"

    export_dir = str(Path(__file__).parents[2] / "qgis_projects" / "exports").replace("\\", "/")

    script = f'''"""
Ghost Landscapes — Print Layout: Before/After for {loc["name"]}

Run inside QGIS Python Console after loading the project:
  1. Open ghost_{location_id}.qgs (or run load_{location_id}.py first)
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
bbox_wgs84 = QgsRectangle({bbox[0]}, {bbox[1]}, {bbox[2]}, {bbox[3]})
bbox_transform = QgsCoordinateTransform(
    QgsCoordinateReferenceSystem("EPSG:4326"),
    project.crs(),
    project.transformContext(),
)
layout_extent = bbox_transform.transformBoundingBox(bbox_wgs84)
layout_extent.scale(1.1)

# Remove existing layout if it exists
existing = manager.layoutByName("Before/After — {loc['name']}")
if existing:
    manager.removeLayout(existing)

# --- Create layout (A4 landscape) ---
layout = QgsLayout(project)
layout.initializeDefaults()
layout.setName("Before/After — {loc['name']}")

# --- Title ---
title = QgsLayoutItemLabel(layout)
title.setText("Ghost Landscapes — {loc['name']}")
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
    "MOD10A1 (NASA) · Exported via Google Earth Engine\\n"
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
os.makedirs("{export_dir}", exist_ok=True)

exporter = QgsLayoutExporter(layout)

# PNG export
png_settings = QgsLayoutExporter.ImageExportSettings()
png_settings.dpi = 300
png_path = "{export_dir}/before_after_{location_id}.png"
exporter.exportToImage(png_path, png_settings)
print(f"Exported PNG: {{png_path}}")

# PDF export
pdf_settings = QgsLayoutExporter.PdfExportSettings()
pdf_settings.dpi = 300
pdf_path = "{export_dir}/before_after_{location_id}.pdf"
exporter.exportToPdf(pdf_path, pdf_settings)
print(f"Exported PDF: {{pdf_path}}")

print()
print("IMPORTANT: To show different layers in left vs right panels:")
print("  1. Click on the LEFT map item in the layout")
print("  2. Item Properties → Layers → check 'Lock Layers'")
print("  3. Toggle visibility to show only RGI + earliest S2 composite")
print("  4. Click on the RIGHT map item")
print("  5. Lock layers showing only latest NDSI + RGI outline")
print("  6. Re-export for the final version")
'''

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(script)
    print(f"Print layout script saved: {output_path}")
    return output_path


def generate_ghost_overlay_layout_script(location_id, output_path=None):
    """Generate a script for a single-panel ghost overlay layout.

    This creates a map composition with the RGI baseline outline over
    the current NDSI extent — the signature "ghost" visualization.
    """
    config = load_config()
    loc = config["locations"][location_id]
    bbox = loc["bbox"]

    if output_path is None:
        output_dir = Path(__file__).parents[2] / "qgis_projects"
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"ghost_overlay_layout_{location_id}.py"

    export_dir = str(Path(__file__).parents[2] / "qgis_projects" / "exports").replace("\\", "/")

    script = f'''"""
Ghost Landscapes — Ghost Overlay Layout for {loc["name"]}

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
bbox_wgs84 = QgsRectangle({bbox[0]}, {bbox[1]}, {bbox[2]}, {bbox[3]})
bbox_transform = QgsCoordinateTransform(
    QgsCoordinateReferenceSystem("EPSG:4326"),
    project.crs(),
    project.transformContext(),
)
layout_extent = bbox_transform.transformBoundingBox(bbox_wgs84)
layout_extent.scale(1.1)

existing = manager.layoutByName("Ghost Overlay — {loc['name']}")
if existing:
    manager.removeLayout(existing)

layout = QgsLayout(project)
layout.initializeDefaults()
layout.setName("Ghost Overlay — {loc['name']}")

# --- Title ---
title = QgsLayoutItemLabel(layout)
title.setText("Ghost Landscapes")
title.setFont(QFont("Georgia", 22, QFont.Bold))
title.setFontColor(QColor(230, 230, 240))
title.adjustSizeToText()
layout.addLayoutItem(title)
title.attemptMove(QgsLayoutPoint(10, 5, QgsUnitTypes.LayoutMillimeters))

location_label = QgsLayoutItemLabel(layout)
location_label.setText("{loc['name']}")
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
    "Ensure the latest NDSI layer is visible with blue color ramp,\\n"
    "and the RGI baseline is shown as a red outline on top.\\n"
    "The gap between red and blue IS the ghost — the vanished ice."
)
metrics.setFont(QFont("Arial", 8))
metrics.setFontColor(QColor(160, 160, 160))
layout.addLayoutItem(metrics)
metrics.attemptMove(QgsLayoutPoint(10, 185, QgsUnitTypes.LayoutMillimeters))

# --- Footer ---
footer = QgsLayoutItemLabel(layout)
footer.setText(
    "Data: Sentinel-2 (Copernicus/ESA) · RGI 7.0 (GLIMS/NSIDC) · Google Earth Engine\\n"
    "Ghost Landscapes — Alpine Climate Verification Toolkit · SpaceHacks 2026"
)
footer.setFont(QFont("Arial", 7))
footer.setFontColor(QColor(120, 120, 120))
layout.addLayoutItem(footer)
footer.attemptMove(QgsLayoutPoint(10, 194, QgsUnitTypes.LayoutMillimeters))

manager.addLayout(layout)

# --- Export ---
os.makedirs("{export_dir}", exist_ok=True)
exporter = QgsLayoutExporter(layout)

png_settings = QgsLayoutExporter.ImageExportSettings()
png_settings.dpi = 300
exporter.exportToImage("{export_dir}/ghost_overlay_{location_id}.png", png_settings)

pdf_settings = QgsLayoutExporter.PdfExportSettings()
pdf_settings.dpi = 300
exporter.exportToPdf("{export_dir}/ghost_overlay_{location_id}.pdf", pdf_settings)

print("Ghost overlay layout exported!")
print("Tip: Ensure RGI layer is on TOP with red outline, NDSI layer beneath with blue ramp.")
'''

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(script)
    print(f"Ghost overlay layout script saved: {output_path}")
    return output_path


def generate_all_layout_scripts():
    """Generate all print layout scripts for all locations.

    Returns:
        Dict mapping location_id to list of script paths
    """
    config = load_config()
    all_paths = {}
    for loc_id in config["locations"]:
        paths = [
            generate_print_layout_script(loc_id),
            generate_ghost_overlay_layout_script(loc_id),
        ]
        all_paths[loc_id] = paths
    return all_paths
