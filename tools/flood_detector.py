"""
HYDRO-SENTINEL: Flood Detector Tool
=====================================
Robust geospatial tool for processing Sentinel-1 SAR GeoTIFF images.
Uses Otsu's Thresholding to detect water bodies and return flood polygons.

Scientific Basis:
-----------------
Sentinel-1 SAR (C-band) backscatter is significantly lower over water surfaces
compared to land. This property allows us to distinguish water from non-water
areas using automatic thresholding:
  - Water: σ° < threshold (low backscatter, appears dark in SAR)
  - Land: σ° ≥ threshold (high backscatter, appears bright in SAR)

Otsu's method automatically determines the optimal threshold by minimizing
intra-class variance between water and land pixel distributions.

Processing Pipeline:
1. Read GeoTIFF band data (VV polarization preferred)
2. Convert to dB scale: σ°(dB) = 10 * log10(DN²)
3. Apply Gaussian smoothing (reduce speckle noise)
4. Apply Otsu's threshold to create binary water mask
5. Clean mask with morphological operations
6. Vectorize to polygons using rasterio.features
7. Export as GeoJSON with area statistics
"""

import json
import logging
import numpy as np
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)

try:
    import rasterio
    from rasterio.features import shapes
    from rasterio.transform import from_bounds
    from rasterio.crs import CRS
    HAS_RASTERIO = True
except ImportError:
    HAS_RASTERIO = False

try:
    from shapely.geometry import shape, mapping, MultiPolygon
    from shapely.ops import unary_union
    HAS_SHAPELY = True
except ImportError:
    HAS_SHAPELY = False

from scipy.ndimage import gaussian_filter, binary_opening, binary_closing
from scipy.ndimage import label as scipy_label


def otsu_threshold(image):
    """
    Compute Otsu's optimal threshold for bimodal image.
    
    Otsu's method exhaustively searches for the threshold that minimizes
    the weighted within-class variance, which is equivalent to maximizing
    the between-class variance.
    
    σ²_between(t) = ω₀(t) * ω₁(t) * [μ₀(t) - μ₁(t)]²
    
    Parameters:
        image: 2D numpy array of pixel values
    
    Returns:
        optimal_threshold: float value that best separates the two classes
    """
    # Flatten and remove NaN/Inf
    pixel_vals = image[np.isfinite(image)].ravel()
    
    if len(pixel_vals) == 0:
        return 0.0
    
    # Compute histogram (256 bins)
    hist, bin_edges = np.histogram(pixel_vals, bins=256)
    bin_centers = (bin_edges[:-1] + bin_edges[1:]) / 2
    
    # Total number of pixels
    total = hist.sum()
    if total == 0:
        return 0.0
    
    # Cumulative sums and means
    weight_bg = np.cumsum(hist)
    weight_fg = total - weight_bg
    
    mean_bg = np.cumsum(hist * bin_centers)
    
    # Avoid division by zero
    mask = (weight_bg > 0) & (weight_fg > 0)
    
    mean_bg_vals = np.zeros_like(bin_centers)
    mean_fg_vals = np.zeros_like(bin_centers)
    
    mean_bg_vals[mask] = mean_bg[mask] / weight_bg[mask]
    total_mean = (hist * bin_centers).sum()
    mean_fg_vals[mask] = (total_mean - mean_bg[mask]) / weight_fg[mask]
    
    # Between-class variance
    between_var = np.zeros_like(bin_centers)
    between_var[mask] = (weight_bg[mask] * weight_fg[mask] * 
                         (mean_bg_vals[mask] - mean_fg_vals[mask]) ** 2)
    
    # Find the threshold that maximizes between-class variance
    optimal_idx = np.argmax(between_var)
    optimal_threshold = bin_centers[optimal_idx]
    
    logger.info(f"Otsu's threshold computed: {optimal_threshold:.4f}")
    return optimal_threshold


def detect_flood(tiff_path, output_path=None, sigma=0.5, min_area_m2=10000,
                 band_index=1, return_mask=False):
    """
    Main flood detection function.
    
    Takes a Sentinel-1 SAR GeoTIFF and returns flood polygons as GeoJSON.
    
    Parameters:
        tiff_path: Path to input SAR GeoTIFF file
        output_path: Optional path to save output GeoJSON
        sigma: Gaussian blur sigma for speckle noise reduction (default: 0.5)
        min_area_m2: Minimum flood area in m² to retain (filter noise)
        band_index: Raster band to process (default: 1, VV polarization)
        return_mask: If True, also return the binary mask array
    
    Returns:
        dict: GeoJSON FeatureCollection with flood polygons and metadata
    """
    tiff_path = Path(tiff_path)
    
    if not tiff_path.exists():
        raise FileNotFoundError(f"Input TIFF not found: {tiff_path}")
    
    logger.info(f"Processing SAR image: {tiff_path.name}")
    
    if HAS_RASTERIO:
        return _detect_flood_rasterio(tiff_path, output_path, sigma, 
                                       min_area_m2, band_index, return_mask)
    else:
        return _detect_flood_numpy(tiff_path, output_path, sigma, 
                                    min_area_m2, return_mask)


def _detect_flood_rasterio(tiff_path, output_path, sigma, min_area_m2, 
                            band_index, return_mask):
    """Full rasterio-based flood detection pipeline."""
    with rasterio.open(tiff_path) as src:
        # Read band data
        band = src.read(band_index).astype(np.float64)
        transform = src.transform
        crs = src.crs
        nodata = src.nodata
        
        logger.info(f"Image shape: {band.shape}, CRS: {crs}")
        
        # Handle nodata values
        if nodata is not None:
            band[band == nodata] = np.nan
        
        # Step 1: Convert to dB scale (if not already)
        # Sentinel-1 GRD values are typically amplitude or intensity
        valid_mask = (band > 0) & np.isfinite(band)
        db_image = np.full_like(band, np.nan)
        db_image[valid_mask] = 10.0 * np.log10(band[valid_mask] + 1e-10)
        
        logger.info(f"dB range: [{np.nanmin(db_image):.2f}, {np.nanmax(db_image):.2f}]")
        
        # Step 2: Gaussian smoothing (reduce SAR speckle noise)
        # Replace NaN with median for filtering
        median_val = np.nanmedian(db_image)
        smooth_input = np.where(np.isfinite(db_image), db_image, median_val)
        smoothed = gaussian_filter(smooth_input, sigma=sigma)
        
        # Step 3: Apply Otsu's Threshold
        threshold = otsu_threshold(smoothed)
        
        # Water appears dark in SAR (low backscatter) → below threshold = water
        water_mask = (smoothed < threshold).astype(np.uint8)
        
        # Step 4: Morphological cleaning
        # Opening removes small bright noise in water areas
        # Closing fills small dark gaps in land areas
        struct = np.ones((3, 3))
        water_mask = binary_opening(water_mask, structure=struct, iterations=2).astype(np.uint8)
        water_mask = binary_closing(water_mask, structure=struct, iterations=2).astype(np.uint8)
        
        # Step 5: Vectorize to polygons
        flood_polygons = []
        for geom, value in shapes(water_mask, mask=(water_mask == 1), 
                                   transform=transform):
            if value == 1:
                poly = shape(geom)
                
                # Filter by minimum area
                if crs and crs.is_projected:
                    area = poly.area
                elif crs:
                    # Approximate area for geographic CRS
                    area = poly.area * 111320 * 111320 * np.cos(np.radians(poly.centroid.y))
                else:
                    area = poly.area
                
                if area >= min_area_m2:
                    flood_polygons.append({
                        "geometry": poly,
                        "area_m2": area,
                        "area_km2": area / 1e6
                    })
        
        logger.info(f"Found {len(flood_polygons)} flood polygons (threshold: {threshold:.4f})")
    
    # Build GeoJSON output
    result = _build_geojson(flood_polygons, str(tiff_path), threshold, crs)
    
    # Save to file
    if output_path:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'w') as f:
            json.dump(result, f, indent=2)
        logger.info(f"Flood mask saved to: {output_path}")
    
    if return_mask:
        return result, water_mask
    return result


def _detect_flood_numpy(tiff_path, output_path, sigma, min_area_m2, return_mask):
    """
    Fallback flood detection using only numpy (for when rasterio is unavailable).
    Works with pre-generated numpy arrays.
    """
    # Try loading as numpy array
    if str(tiff_path).endswith('.npy'):
        band = np.load(tiff_path)
    else:
        # Attempt simple TIFF loading
        try:
            from PIL import Image
            img = Image.open(tiff_path)
            band = np.array(img, dtype=np.float64)
        except Exception:
            raise ImportError(
                "rasterio is required for full GeoTIFF support. "
                "Install with: pip install rasterio"
            )
    
    # Process
    valid_mask = (band > 0) & np.isfinite(band)
    db_image = np.full_like(band, dtype=np.float64, fill_value=np.nan)
    db_image[valid_mask] = 10.0 * np.log10(band[valid_mask] + 1e-10)
    
    median_val = np.nanmedian(db_image)
    smooth_input = np.where(np.isfinite(db_image), db_image, median_val)
    smoothed = gaussian_filter(smooth_input, sigma=sigma)
    
    threshold = otsu_threshold(smoothed)
    water_mask = (smoothed < threshold).astype(np.uint8)
    
    struct = np.ones((3, 3))
    water_mask = binary_opening(water_mask, structure=struct, iterations=2).astype(np.uint8)
    water_mask = binary_closing(water_mask, structure=struct, iterations=2).astype(np.uint8)
    
    # Create simple polygon approximation from mask
    flood_polygons = _mask_to_simple_polygons(water_mask, min_area_m2)
    
    result = _build_geojson(flood_polygons, str(tiff_path), threshold, None)
    
    if output_path:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'w') as f:
            json.dump(result, f, indent=2)
    
    if return_mask:
        return result, water_mask
    return result


def _mask_to_simple_polygons(mask, min_area_m2):
    """Convert binary mask to simple rectangular polygon approximations."""
    labeled_array, num_features = scipy_label(mask)
    polygons = []
    
    for i in range(1, num_features + 1):
        region = (labeled_array == i)
        area = np.sum(region)
        
        if area >= min_area_m2 / 100:  # Approximate pixel-to-m2 conversion
            rows, cols = np.where(region)
            if len(rows) > 0:
                min_r, max_r = rows.min(), rows.max()
                min_c, max_c = cols.min(), cols.max()
                
                if HAS_SHAPELY:
                    from shapely.geometry import box
                    poly = box(min_c, min_r, max_c, max_r)
                    polygons.append({
                        "geometry": poly,
                        "area_m2": area * 100,
                        "area_km2": area * 100 / 1e6
                    })
    
    return polygons


def _build_geojson(flood_polygons, source_file, threshold, crs):
    """Build GeoJSON FeatureCollection from flood polygons."""
    features = []
    total_area_km2 = 0.0
    
    for i, fp in enumerate(flood_polygons):
        geom = fp["geometry"]
        area_km2 = fp["area_km2"]
        total_area_km2 += area_km2
        
        # Determine severity based on area
        if area_km2 > 50:
            severity = "Critical"
        elif area_km2 > 20:
            severity = "Severe"
        elif area_km2 > 5:
            severity = "Moderate"
        else:
            severity = "Minor"
        
        feature = {
            "type": "Feature",
            "id": f"flood_{i+1}",
            "properties": {
                "flood_id": i + 1,
                "area_m2": round(fp["area_m2"], 2),
                "area_km2": round(area_km2, 4),
                "severity": severity,
                "detection_method": "Otsu_SAR_Thresholding",
                "threshold_db": round(float(threshold), 4),
                "timestamp": datetime.now().isoformat()
            },
            "geometry": mapping(geom) if HAS_SHAPELY else geom
        }
        features.append(feature)
    
    return {
        "type": "FeatureCollection",
        "metadata": {
            "source_file": str(source_file),
            "processing_date": datetime.now().isoformat(),
            "detection_method": "Otsu's Thresholding on SAR Backscatter",
            "threshold_db": round(float(threshold), 4),
            "total_flood_polygons": len(features),
            "total_flood_area_km2": round(total_area_km2, 4),
            "crs": str(crs) if crs else "EPSG:4326",
            "sensor": "Sentinel-1 SAR (C-band)",
            "polarization": "VV"
        },
        "features": features
    }


def analyze_flood_extent(geojson_data, district_info=None):
    """
    Analyze flood extent from GeoJSON and generate statistics.
    
    Parameters:
        geojson_data: GeoJSON dict from detect_flood()
        district_info: Optional district metadata from config
    
    Returns:
        dict: Analysis report with statistics and risk assessment
    """
    meta = geojson_data.get("metadata", {})
    features = geojson_data.get("features", [])
    
    total_area = sum(f["properties"]["area_km2"] for f in features)
    severities = [f["properties"]["severity"] for f in features]
    
    report = {
        "summary": {
            "total_flood_area_km2": round(total_area, 4),
            "total_polygons": len(features),
            "severity_breakdown": {
                "Critical": severities.count("Critical"),
                "Severe": severities.count("Severe"),
                "Moderate": severities.count("Moderate"),
                "Minor": severities.count("Minor")
            },
            "max_single_area_km2": round(
                max((f["properties"]["area_km2"] for f in features), default=0), 4
            ),
            "detection_threshold_db": meta.get("threshold_db", 0)
        },
        "timestamp": datetime.now().isoformat()
    }
    
    if district_info:
        district_area = district_info.get("area_km2", 1)
        flood_pct = (total_area / district_area) * 100
        report["district_impact"] = {
            "district_area_km2": district_area,
            "flood_coverage_pct": round(flood_pct, 2),
            "estimated_affected_population": int(
                district_info.get("population", 0) * (flood_pct / 100)
            ),
            "rivers_involved": district_info.get("rivers", []),
            "risk_classification": district_info.get("flood_risk", "Unknown")
        }
    
    return report


if __name__ == "__main__":
    # Quick test with synthetic data
    print("Flood Detector Tool - Test Mode")
    
    # Create a synthetic SAR-like image
    np.random.seed(42)
    rows, cols = 512, 512
    
    # Simulate land (higher backscatter) and water (lower backscatter)
    image = np.random.normal(0.3, 0.05, (rows, cols))  # Land
    
    # Add water bodies (lower values)
    image[100:200, 150:300] = np.random.normal(0.02, 0.01, (100, 150))  # River
    image[300:400, 200:350] = np.random.normal(0.03, 0.01, (100, 150))  # Lake
    
    # Save as npy for testing
    test_path = Path("data/sentinel1/test_sar.npy")
    test_path.parent.mkdir(parents=True, exist_ok=True)
    np.save(test_path, image)
    
    result = detect_flood(str(test_path).replace('.npy', '.npy'))
    print(f"Detected {result['metadata']['total_flood_polygons']} flood polygons")
    print(f"Total flood area: {result['metadata']['total_flood_area_km2']:.4f} km²")
