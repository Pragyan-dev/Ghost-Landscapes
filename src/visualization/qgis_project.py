import re

"""QGIS project generator — programmatically create .qgs projects with styled layers.

Creates QGIS projects that load:
- GEE-exported Sentinel-2 composites (true-color and NDSI)
- GEE-exported MOD10A1 snow day rasters
- RGI 7.0 glacier baseline shapefiles
- NDSI change rasters

All styling (color ramps, transparency, labels) is set programmatically so
the project opens ready for screenshot/export.

This module uses PyQGIS (qgis.core). If QGIS is not installed, it falls back
to generating a standalone Python script that can be run inside QGIS.

Usage:
    # If PyQGIS is available (QGIS installed and on PYTHONPATH):
    from src.visualization.qgis_project import create_project
    create_project("mer_de_glace")

    # If PyQGIS is NOT available, generate a .py script to run inside QGIS:
    from src.visualization.qgis_project import generate_qgis_script
    generate_qgis_script("mer_de_glace")
"""

import json
import textwrap
from pathlib import Path

import yaml

PYQGIS_AVAILABLE = False
try:
    from qgis.core import (
        QgsApplication,
        QgsProject,
        QgsRasterLayer,
        QgsVectorLayer,
        QgsCoordinateReferenceSystem,
        QgsRasterShader,
        QgsColorRampShader,
        QgsSingleBandPseudoColorRenderer,
        QgsFeatureRequest,
        QgsSimpleFillSymbolLayer,
        QgsSimpleLineSymbolLayer,
        QgsFillSymbol,
        QgsLineSymbol,
        QgsRuleBasedRenderer,
        QgsPalLayerSettings,
        QgsVectorLayerSimpleLabeling,
        QgsTextFormat,
        QgsMarkerSymbol,
    )
    from qgis.PyQt.QtGui import QColor, QFont
    from qgis.PyQt.QtCore import Qt
    PYQGIS_AVAILABLE = True
except ImportError:
    pass


def load_config():
    config_path = Path(__file__).parents[2] / "config" / "locations.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


def _find_gee_rasters(location_id, data_dir=None):
    """Find GEE-exported rasters for a location."""
    if data_dir is None:
        data_dir = Path(__file__).parents[2] / "data" / "raw" / "gee"
    data_dir = Path(data_dir)

    rasters = {
        "s2_composites": sorted(data_dir.glob(f"sentinel2/s2_{location_id}_*.tif")),
        "snow_days": sorted(data_dir.glob(f"mod10a1/snow_{location_id}_*.tif")),
        "ndsi_change": list(data_dir.glob(f"ndsi_change/ndsi_change_{location_id}_*.tif")),
    }
    return rasters


def _find_rgi_shapefile(data_dir=None):
    """Find the RGI shapefile."""
    if data_dir is None:
        data_dir = Path(__file__).parents[2] / "data" / "raw" / "rgi"
    return list(Path(data_dir).glob("**/*.shp"))


def _find_ndsi_rasters(location_id, data_dir=None):
    """Find Python-pipeline-generated NDSI rasters."""
    if data_dir is None:
        data_dir = Path(__file__).parents[2] / "data" / "processed" / "ndsi" / location_id
    return sorted(Path(data_dir).glob(f"{location_id}_*_NDSI.tif"))


# ---------------------------------------------------------------------------
# PyQGIS project builder (when QGIS is available)
# ---------------------------------------------------------------------------

def create_project(location_id, output_path=None):
    """Create a fully styled QGIS project for a location.

    Requires PyQGIS (run inside QGIS or with QGIS on PYTHONPATH).

    Args:
        location_id: Location key from config
        output_path: Output .qgs file path

    Returns:
        Path to the created .qgs file
    """
    if not PYQGIS_AVAILABLE:
        raise RuntimeError(
            "PyQGIS not available. Use generate_qgis_script() instead, "
            "or run this inside QGIS Python console."
        )

    config = load_config()
    loc = config["locations"][location_id]

    if output_path is None:
        output_dir = Path(__file__).parents[2] / "qgis_projects"
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"ghost_{location_id}.qgs"
    output_path = Path(output_path)

    project = QgsProject.instance()
    project.clear()
    project.setTitle(f"Ghost Landscapes — {loc['name']}")
    project.setCrs(QgsCoordinateReferenceSystem("EPSG:32632"))

    # --- Add RGI baseline ---
    rgi_files = _find_rgi_shapefile()
    if rgi_files:
        rgi_source = QgsVectorLayer(str(rgi_files[0]), "RGI Source", "ogr")
        if rgi_source.isValid():
            bbox = QgsRectangle(*loc["bbox"])
            bbox.scale(1.5)
            request = QgsFeatureRequest().setFilterRect(bbox)
            rgi_layer = QgsVectorLayer(
                f"Polygon?crs={rgi_source.crs().authid()}",
                "RGI Baseline (~2000)",
                "memory",
            )
            provider = rgi_layer.dataProvider()
            provider.addAttributes(rgi_source.fields())
            rgi_layer.updateFields()
            provider.addFeatures(list(rgi_source.getFeatures(request)))
            rgi_layer.updateExtents()
            # Style: red outline, semi-transparent red fill
            symbol = QgsFillSymbol.createSimple({
                "color": "255,0,0,40",
                "outline_color": "255,0,0,255",
                "outline_width": "1.5",
            })
            rgi_layer.renderer().setSymbol(symbol)
            project.addMapLayer(rgi_layer)

    # --- Add GEE Sentinel-2 composites ---
    gee_rasters = _find_gee_rasters(location_id)

    for s2_path in gee_rasters["s2_composites"]:
        year = s2_path.stem.split("_")[-1]
        layer = QgsRasterLayer(str(s2_path), f"S2 Composite {year}")
        if layer.isValid():
            # Set true-color rendering (bands 1=B4, 2=B3, 3=B2 in the exported GeoTIFF)
            layer.renderer().setRedBand(1)
            layer.renderer().setGreenBand(2)
            layer.renderer().setBlueBand(3)
            project.addMapLayer(layer)

    # --- Add NDSI rasters from Python pipeline ---
    ndsi_rasters = _find_ndsi_rasters(location_id)
    for ndsi_path in ndsi_rasters[-2:]:  # Latest two for comparison
        date_str = re.search(r'(\d{8})', ndsi_path.stem).group(1)
        layer = QgsRasterLayer(str(ndsi_path), f"NDSI {date_str}")
        if layer.isValid():
            # Apply blue color ramp for NDSI
            shader = QgsRasterShader()
            color_ramp = QgsColorRampShader()
            color_ramp.setColorRampType(QgsColorRampShader.Interpolated)
            color_ramp.setColorRampItemList([
                QgsColorRampShader.ColorRampItem(-1, QColor(139, 90, 43), "Bare"),
                QgsColorRampShader.ColorRampItem(0, QColor(200, 200, 200), "No snow"),
                QgsColorRampShader.ColorRampItem(0.3, QColor(173, 216, 230), "Low NDSI"),
                QgsColorRampShader.ColorRampItem(0.4, QColor(70, 130, 180), "Threshold"),
                QgsColorRampShader.ColorRampItem(0.6, QColor(30, 60, 150), "Snow/Ice"),
                QgsColorRampShader.ColorRampItem(1.0, QColor(255, 255, 255), "Pure snow"),
            ])
            shader.setRasterShaderFunction(color_ramp)
            renderer = QgsSingleBandPseudoColorRenderer(layer.dataProvider(), 1, shader)
            layer.setRenderer(renderer)
            layer.setOpacity(0.8)
            project.addMapLayer(layer)

    # --- Add NDSI change raster ---
    for change_path in gee_rasters["ndsi_change"]:
        layer = QgsRasterLayer(str(change_path), "NDSI Change (Current − Baseline)")
        if layer.isValid():
            shader = QgsRasterShader()
            color_ramp = QgsColorRampShader()
            color_ramp.setColorRampType(QgsColorRampShader.Interpolated)
            color_ramp.setColorRampItemList([
                QgsColorRampShader.ColorRampItem(-0.5, QColor(215, 25, 28), "Strong loss"),
                QgsColorRampShader.ColorRampItem(-0.2, QColor(253, 174, 97), "Moderate loss"),
                QgsColorRampShader.ColorRampItem(0, QColor(255, 255, 191), "No change"),
                QgsColorRampShader.ColorRampItem(0.2, QColor(166, 217, 106), "Moderate gain"),
                QgsColorRampShader.ColorRampItem(0.5, QColor(26, 150, 65), "Strong gain"),
            ])
            shader.setRasterShaderFunction(color_ramp)
            renderer = QgsSingleBandPseudoColorRenderer(layer.dataProvider(), 3, shader)
            layer.setRenderer(renderer)
            project.addMapLayer(layer)

    # --- Add snow day rasters ---
    for snow_path in gee_rasters["snow_days"]:
        hy = snow_path.stem.split("_")[-1]
        layer = QgsRasterLayer(str(snow_path), f"Snow Days HY{hy}")
        if layer.isValid():
            shader = QgsRasterShader()
            color_ramp = QgsColorRampShader()
            color_ramp.setColorRampType(QgsColorRampShader.Interpolated)
            color_ramp.setColorRampItemList([
                QgsColorRampShader.ColorRampItem(0, QColor(139, 90, 43), "0 days"),
                QgsColorRampShader.ColorRampItem(90, QColor(255, 255, 178), "90 days"),
                QgsColorRampShader.ColorRampItem(180, QColor(65, 182, 196), "180 days"),
                QgsColorRampShader.ColorRampItem(270, QColor(34, 94, 168), "270 days"),
                QgsColorRampShader.ColorRampItem(365, QColor(255, 255, 255), "365 days"),
            ])
            shader.setRasterShaderFunction(color_ramp)
            renderer = QgsSingleBandPseudoColorRenderer(layer.dataProvider(), 1, shader)
            layer.setRenderer(renderer)
            layer.setOpacity(0.7)
            # Start hidden — user can toggle
            project.layerTreeRoot().findLayer(layer.id()).setItemVisibilityChecked(False)
            project.addMapLayer(layer)

    # Save project
    project.write(str(output_path))
    print(f"QGIS project saved: {output_path}")
    return output_path


# ---------------------------------------------------------------------------
# Fallback: generate a Python script to run inside QGIS console
# ---------------------------------------------------------------------------

def generate_qgis_script(location_id, output_path=None):
    """Generate a Python script that creates a styled QGIS project.

    Run this script inside the QGIS Python console (Plugins → Python Console)
    or via `qgis --code script.py`.

    Args:
        location_id: Location key
        output_path: Output .py file path

    Returns:
        Path to the generated script
    """
    config = load_config()
    loc = config["locations"][location_id]

    if output_path is None:
        output_dir = Path(__file__).parents[2] / "qgis_projects"
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"load_{location_id}.py"

    # Collect all file paths
    gee_rasters = _find_gee_rasters(location_id)
    rgi_files = _find_rgi_shapefile()
    ndsi_rasters = _find_ndsi_rasters(location_id)

    # Build the script
    lines = [
        '"""',
        f'Ghost Landscapes — QGIS Project Setup for {loc["name"]}',
        '',
        'Run this script inside the QGIS Python console:',
        '  Plugins → Python Console → Show Editor → Load Script → Run',
        '',
        'Or from the command line:',
        f'  qgis --code {output_path.name}',
        '"""',
        '',
        'from qgis.core import *',
        'from qgis.PyQt.QtGui import QColor',
        'from qgis.utils import iface',
        '',
        '# --- Project setup ---',
        'project = QgsProject.instance()',
        'project.clear()',
        f'project.setTitle("Ghost Landscapes — {loc["name"]}")',
        'project.setCrs(QgsCoordinateReferenceSystem("EPSG:32632"))',
        f'location_bbox_wgs84 = QgsRectangle({loc["bbox"][0]}, {loc["bbox"][1]}, {loc["bbox"][2]}, {loc["bbox"][3]})',
        'bbox_transform = QgsCoordinateTransform(',
        '    QgsCoordinateReferenceSystem("EPSG:4326"),',
        '    project.crs(),',
        '    project.transformContext(),',
        ')',
        'canvas_extent = bbox_transform.transformBoundingBox(location_bbox_wgs84)',
        'canvas_extent.scale(1.15)',
        '',
    ]

    # RGI layer
    if rgi_files:
        rgi_path = str(rgi_files[0]).replace("\\", "/")
        lines += [
            '# --- RGI Baseline (~2000) ---',
            f'rgi_source = QgsVectorLayer("{rgi_path}", "RGI Source", "ogr")',
            'if rgi_source.isValid():',
            '    rgi_bbox = QgsRectangle(location_bbox_wgs84)',
            '    rgi_bbox.scale(1.5)',
            '    rgi_request = QgsFeatureRequest().setFilterRect(rgi_bbox)',
            '    rgi = QgsVectorLayer(f"Polygon?crs={rgi_source.crs().authid()}", "RGI Baseline (~2000)", "memory")',
            '    rgi_provider = rgi.dataProvider()',
            '    rgi_provider.addAttributes(rgi_source.fields())',
            '    rgi.updateFields()',
            '    rgi_provider.addFeatures(list(rgi_source.getFeatures(rgi_request)))',
            '    rgi.updateExtents()',
            '    sym = QgsFillSymbol.createSimple({',
            '        "color": "255,0,0,40",',
            '        "outline_color": "255,0,0,255",',
            '        "outline_width": "1.5",',
            '    })',
            '    rgi.renderer().setSymbol(sym)',
            '    project.addMapLayer(rgi)',
            '',
        ]

    # S2 composites
    for s2_path in gee_rasters["s2_composites"]:
        year = s2_path.stem.split("_")[-1]
        safe_path = str(s2_path).replace("\\", "/")
        lines += [
            f'# --- Sentinel-2 Composite {year} ---',
            f's2_{year} = QgsRasterLayer("{safe_path}", "S2 Composite {year}")',
            f'if s2_{year}.isValid():',
            f'    project.addMapLayer(s2_{year})',
            '',
        ]

    # NDSI rasters
    for ndsi_path in ndsi_rasters[-2:]:
        date_str = re.search(r'(\d{8})', ndsi_path.stem).group(1)
        safe_path = str(ndsi_path).replace("\\", "/")
        lines += [
            f'# --- NDSI {date_str} ---',
            f'ndsi_{date_str} = QgsRasterLayer("{safe_path}", "NDSI {date_str}")',
            f'if ndsi_{date_str}.isValid():',
            '    shader = QgsRasterShader()',
            '    cr = QgsColorRampShader()',
            '    cr.setColorRampType(QgsColorRampShader.Interpolated)',
            '    cr.setColorRampItemList([',
            '        QgsColorRampShader.ColorRampItem(-1, QColor(139, 90, 43), "Bare"),',
            '        QgsColorRampShader.ColorRampItem(0, QColor(200, 200, 200), "No snow"),',
            '        QgsColorRampShader.ColorRampItem(0.4, QColor(70, 130, 180), "Threshold"),',
            '        QgsColorRampShader.ColorRampItem(1.0, QColor(255, 255, 255), "Pure snow"),',
            '    ])',
            '    shader.setRasterShaderFunction(cr)',
            f'    renderer = QgsSingleBandPseudoColorRenderer(ndsi_{date_str}.dataProvider(), 1, shader)',
            f'    ndsi_{date_str}.setRenderer(renderer)',
            f'    ndsi_{date_str}.setOpacity(0.8)',
            f'    project.addMapLayer(ndsi_{date_str})',
            '',
        ]

    # NDSI change
    for change_path in gee_rasters["ndsi_change"]:
        safe_path = str(change_path).replace("\\", "/")
        lines += [
            '# --- NDSI Change (Current - Baseline) ---',
            f'change = QgsRasterLayer("{safe_path}", "NDSI Change")',
            'if change.isValid():',
            '    shader = QgsRasterShader()',
            '    cr = QgsColorRampShader()',
            '    cr.setColorRampType(QgsColorRampShader.Interpolated)',
            '    cr.setColorRampItemList([',
            '        QgsColorRampShader.ColorRampItem(-0.5, QColor(215, 25, 28), "Strong loss"),',
            '        QgsColorRampShader.ColorRampItem(0, QColor(255, 255, 191), "No change"),',
            '        QgsColorRampShader.ColorRampItem(0.5, QColor(26, 150, 65), "Strong gain"),',
            '    ])',
            '    shader.setRasterShaderFunction(cr)',
            '    renderer = QgsSingleBandPseudoColorRenderer(change.dataProvider(), 3, shader)',
            '    change.setRenderer(renderer)',
            '    project.addMapLayer(change)',
            '',
        ]

    # Snow day rasters
    for snow_path in gee_rasters["snow_days"]:
        hy = snow_path.stem.split("_")[-1]
        safe_path = str(snow_path).replace("\\", "/")
        lines += [
            f'# --- Snow Days HY{hy} ---',
            f'snow_{hy} = QgsRasterLayer("{safe_path}", "Snow Days HY{hy}")',
            f'if snow_{hy}.isValid():',
            f'    project.addMapLayer(snow_{hy})',
            f'    project.layerTreeRoot().findLayer(snow_{hy}.id()).setItemVisibilityChecked(False)',
            '',
        ]

    # Save and zoom
    save_qgs = str(output_path.with_suffix(".qgs")).replace("\\", "/")
    lines += [
        '# --- Save project and zoom to local AOI ---',
        f'project.write("{save_qgs}")',
        'iface.mapCanvas().setExtent(canvas_extent)',
        'iface.mapCanvas().refresh()',
        f'print("Project saved: {save_qgs}")',
    ]

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines))
    print(f"QGIS script saved: {output_path}")
    return output_path


def generate_all_qgis_scripts():
    """Generate QGIS loading scripts for all three locations.

    Returns:
        List of script paths
    """
    config = load_config()
    paths = []
    for loc_id in config["locations"]:
        path = generate_qgis_script(loc_id)
        paths.append(path)
    return paths
