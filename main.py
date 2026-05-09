import ee
import datetime

# Initialize the Earth Engine API
ee.Initialize(project="gen-lang-client-0273566490")

"""
CASE STUDY: Typhoon Kristine (Trami) - October 2024
Location: Camarines Sur, Bicol Region, Philippines

Impact Summary:
- Typhoon made landfall: October 24, 2024
- Camarines Sur had the highest agricultural losses: PHP 1.1 billion
- ~33,377 hectares of rice fields submerged across Bicol
- 37,795 farmers affected region-wide
- 72% of agricultural damage was to rice production
- Bicol was the MOST affected region with 78 municipalities impacted

This area is ideal for satellite analysis because:
1. Extensive rice paddy fields (easily visible in satellite imagery)
2. Severe flooding and crop damage documented
3. Clear before/after timeframe (Oct 21-25, 2024)
"""

# Rice farming areas in Camarines Sur that were heavily affected
# Using coordinates from Bula, Camarines Sur - a major rice-growing municipality
farmland_center = ee.Geometry.Point([123.2719, 13.4686])  # Bula rice fields
area_of_interest = farmland_center.buffer(5000)  # 5km radius

# Typhoon Kristine timeline
typhoon_landfall = datetime.datetime(2024, 10, 24)

# Date ranges for comparison
before_start = (typhoon_landfall - datetime.timedelta(days=60)).strftime('%Y-%m-%d')
before_end = (typhoon_landfall - datetime.timedelta(days=3)).strftime('%Y-%m-%d')
after_start = (typhoon_landfall + datetime.timedelta(days=7)).strftime('%Y-%m-%d')
after_end = (typhoon_landfall + datetime.timedelta(days=90)).strftime('%Y-%m-%d')

print("=" * 70)
print("TYPHOON KRISTINE (TRAMI) AGRICULTURAL IMPACT ASSESSMENT")
print("=" * 70)
print(f"\nLocation: Bula, Camarines Sur, Philippines")
print(f"Coordinates: {farmland_center.coordinates().getInfo()}")
print(f"Analysis Area: 5km radius (~7,850 hectares)")
print(f"\nTyphoon Landfall: {typhoon_landfall.strftime('%B %d, %Y')}")
print(f"Before period: {before_start} to {before_end}")
print(f"After period: {after_start} to {after_end}")

# Function to get Sentinel-2 imagery with enhanced filtering
def get_sentinel2_collection(start_date, end_date, aoi, period_name):
    print(f"\n{'='*70}")
    print(f"Searching for {period_name.upper()} imagery...")
    print(f"{'='*70}")
    
    # First try: Low cloud cover
    collection = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED') \
        .filterBounds(aoi) \
        .filterDate(start_date, end_date) \
        .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 30))
    
    count = collection.size().getInfo()
    print(f"Found {count} images with <30% cloud cover")
    
    # If no results, try with higher cloud tolerance
    if count == 0:
        print("Expanding search to 60% cloud cover...")
        collection = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED') \
            .filterBounds(aoi) \
            .filterDate(start_date, end_date) \
            .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 60))
        count = collection.size().getInfo()
        print(f"Found {count} images with <60% cloud cover")
    
    # Last resort: any image
    if count == 0:
        print("Searching for any available imagery...")
        collection = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED') \
            .filterBounds(aoi) \
            .filterDate(start_date, end_date)
        count = collection.size().getInfo()
        print(f"Found {count} images (any cloud cover)")
        
        if count == 0:
            return None
    
    # Sort by cloud cover (best first) and return entire collection
    collection = collection.sort('CLOUDY_PIXEL_PERCENTAGE')
    
    # Get metadata for all images
    image_list = collection.toList(count)
    print(f"\n✓ Found {count} images total:")
    for i in range(count):
        image = ee.Image(image_list.get(i))
        date = ee.Date(image.get('system:time_start')).format('YYYY-MM-dd').getInfo()
        cloud_cover = image.get('CLOUDY_PIXEL_PERCENTAGE').getInfo()
        print(f"  {i+1}. {date} (Cloud cover: {cloud_cover:.1f}%)")
    
    return collection

# Function to calculate NDVI
def add_ndvi(image):
    ndvi = image.normalizedDifference(['B8', 'B4']).rename('NDVI')
    return image.addBands(ndvi)

# Function to get image metadata
def get_image_metadata(image):
    date = ee.Date(image.get('system:time_start')).format('YYYY-MM-dd').getInfo()
    cloud_cover = image.get('CLOUDY_PIXEL_PERCENTAGE').getInfo()
    return date, cloud_cover

# Function to calculate average NDVI over the area
def calculate_mean_ndvi(ndvi_image, aoi):
    try:
        stats = ndvi_image.reduceRegion(
            reducer=ee.Reducer.mean(),
            geometry=aoi,
            scale=10,  # 10m resolution for Sentinel-2
            maxPixels=1e9
        )
        mean_ndvi = stats.get('NDVI').getInfo()
        return mean_ndvi
    except Exception as e:
        print(f"    ⚠️  Error calculating mean NDVI: {str(e)}")
        return None

# Function to interpret NDVI value
def interpret_ndvi(ndvi_value):
    if ndvi_value is None:
        return "Unknown"
    elif ndvi_value < 0.0:
        return "Water/Bare soil"
    elif ndvi_value < 0.3:
        return "Sparse/Stressed vegetation"
    elif ndvi_value < 0.6:
        return "Moderate vegetation (typical rice fields)"
    elif ndvi_value < 0.8:
        return "Healthy vegetation"
    else:
        return "Very dense/healthy vegetation"

# Function to print NDVI color legend
def print_ndvi_legend():
    print("\n    📊 NDVI Color Legend (as shown in the image):")
    print("       🔴 Red (#d73027):        -0.2 to ~0.0  → Water/Bare soil/Dead vegetation")
    print("       🟠 Orange (#fc8d59):     ~0.0 to ~0.2  → Stressed vegetation")
    print("       🟡 Yellow (#fee08b):     ~0.2 to ~0.4  → Moderate vegetation")
    print("       🟢 Light Green (#d9ef8b): ~0.4 to ~0.6  → Good vegetation")
    print("       🟢 Green (#91cf60):      ~0.6 to ~0.7  → Healthy vegetation")
    print("       🟢 Dark Green (#1a9850):  ~0.7 to 0.8+  → Very healthy vegetation")

# Get before and after image collections
before_collection = get_sentinel2_collection(before_start, before_end, area_of_interest, "BEFORE typhoon")
after_collection = get_sentinel2_collection(after_start, after_end, area_of_interest, "AFTER typhoon")

# Validate results
if before_collection is None or after_collection is None:
    print("\n" + "="*70)
    print("❌ ERROR: Unable to find suitable imagery")
    print("="*70)
    print("\nPossible solutions:")
    print("1. Try different coordinates within Camarines Sur:")
    print("   - Pili: [123.1828, 13.5833]")
    print("   - Naga City: [123.1819, 13.6192]")
    print("   - Caramoran: [124.1274, 13.9906]")
    print("2. Extend date ranges further")
    print("3. Use Landsat 8/9 instead (less frequent but may have coverage)")
    exit(1)

# Get image counts
before_count = before_collection.size().getInfo()
after_count = after_collection.size().getInfo()

# Convert collections to lists for iteration
before_list = before_collection.toList(before_count)
after_list = after_collection.toList(after_count)

# Visualization parameters
rgb_vis = {
    'min': 0,
    'max': 3000,
    'bands': ['B4', 'B3', 'B2']
}

# Enhanced NDVI visualization (better for rice fields)
ndvi_vis = {
    'min': -0.2,
    'max': 0.8,
    'palette': [
        '#d73027',  # Red - water/bare soil
        '#fc8d59',  # Orange - stressed vegetation
        '#fee08b',  # Yellow - moderate vegetation
        '#d9ef8b',  # Light green - good vegetation
        '#91cf60',  # Green - healthy vegetation
        '#1a9850'   # Dark green - very healthy vegetation
    ]
}

# Generate download URLs
def get_download_url(image, vis_params, aoi, filename):
    try:
        url = image.visualize(**vis_params).getThumbURL({
            'region': aoi,
            'dimensions': 1024,
            'format': 'png'
        })
        return url
    except Exception as e:
        print(f"❌ Error generating {filename}: {str(e)}")
        return None

print("\n" + "="*70)
print("GENERATING DOWNLOAD URLS FOR ALL IMAGES")
print("="*70)

# TRUE-COLOR IMAGES - BEFORE
print("\n📸 TRUE-COLOR SATELLITE IMAGES - BEFORE TYPHOON:")
print("-" * 70)
for i in range(before_count):
    before_image = ee.Image(before_list.get(i))
    date, cloud_cover = get_image_metadata(before_image)
    print(f"\n[BEFORE #{i+1}] Date: {date} | Cloud cover: {cloud_cover:.1f}%")
    before_rgb_url = get_download_url(before_image, rgb_vis, area_of_interest, f'before_rgb_{i+1}')
    if before_rgb_url:
        print(f"RGB URL: {before_rgb_url}")

# TRUE-COLOR IMAGES - AFTER
print("\n" + "-" * 70)
print("📸 TRUE-COLOR SATELLITE IMAGES - AFTER TYPHOON:")
print("-" * 70)
for i in range(after_count):
    after_image = ee.Image(after_list.get(i))
    date, cloud_cover = get_image_metadata(after_image)
    print(f"\n[AFTER #{i+1}] Date: {date} | Cloud cover: {cloud_cover:.1f}%")
    after_rgb_url = get_download_url(after_image, rgb_vis, area_of_interest, f'after_rgb_{i+1}')
    if after_rgb_url:
        print(f"RGB URL: {after_rgb_url}")

# NDVI IMAGES - BEFORE
print("\n" + "-" * 70)
print("🌿 NDVI IMAGES (Vegetation Health Index) - BEFORE TYPHOON:")
print("-" * 70)
for i in range(before_count):
    before_image = ee.Image(before_list.get(i))
    date, cloud_cover = get_image_metadata(before_image)
    before_ndvi = add_ndvi(before_image).select('NDVI')
    
    print(f"\n[BEFORE #{i+1}] Date: {date} | Cloud cover: {cloud_cover:.1f}%")
    
    # Calculate mean NDVI
    mean_ndvi = calculate_mean_ndvi(before_ndvi, area_of_interest)
    if mean_ndvi is not None:
        print(f"    📈 Average NDVI: {mean_ndvi:.3f} ({interpret_ndvi(mean_ndvi)})")
    
    before_ndvi_url = get_download_url(before_ndvi, ndvi_vis, area_of_interest, f'before_ndvi_{i+1}')
    if before_ndvi_url:
        print(f"    🔗 NDVI URL: {before_ndvi_url}")
    
    # Print legend for the first image only
    if i == 0:
        print_ndvi_legend()

# NDVI IMAGES - AFTER
print("\n" + "-" * 70)
print("🌿 NDVI IMAGES (Vegetation Health Index) - AFTER TYPHOON:")
print("-" * 70)
for i in range(after_count):
    after_image = ee.Image(after_list.get(i))
    date, cloud_cover = get_image_metadata(after_image)
    after_ndvi = add_ndvi(after_image).select('NDVI')
    
    print(f"\n[AFTER #{i+1}] Date: {date} | Cloud cover: {cloud_cover:.1f}%")
    
    # Calculate mean NDVI
    mean_ndvi = calculate_mean_ndvi(after_ndvi, area_of_interest)
    if mean_ndvi is not None:
        print(f"    📈 Average NDVI: {mean_ndvi:.3f} ({interpret_ndvi(mean_ndvi)})")
    
    after_ndvi_url = get_download_url(after_ndvi, ndvi_vis, area_of_interest, f'after_ndvi_{i+1}')
    if after_ndvi_url:
        print(f"    🔗 NDVI URL: {after_ndvi_url}")
    
    # Print legend for the first image only
    if i == 0:
        print_ndvi_legend()

# NDVI CHANGE ANALYSIS - Compare best images from before and after
print("\n" + "-" * 70)
print("📊 NDVI CHANGE ANALYSIS (Damage Assessment):")
print("-" * 70)
print("\nGenerating change maps for all before/after combinations...")
print("(Note: Using best before and after images for primary analysis)")

# Get best images (first in sorted list)
best_before = ee.Image(before_list.get(0))
best_after = ee.Image(after_list.get(0))
before_ndvi = add_ndvi(best_before).select('NDVI')
after_ndvi = add_ndvi(best_after).select('NDVI')

# Calculate statistics for the change
mean_before = calculate_mean_ndvi(before_ndvi, area_of_interest)
mean_after = calculate_mean_ndvi(after_ndvi, area_of_interest)

ndvi_difference = after_ndvi.subtract(before_ndvi)

# Calculate mean change
try:
    stats = ndvi_difference.reduceRegion(
        reducer=ee.Reducer.mean(),
        geometry=area_of_interest,
        scale=10,
        maxPixels=1e9
    )
    mean_change = stats.get('NDVI').getInfo()
except Exception as e:
    mean_change = None
    print(f"⚠️  Error calculating mean NDVI change: {str(e)}")

ndvi_diff_url = get_download_url(
    ndvi_difference,
    {'min': -0.5, 'max': 0.5, 'palette': ['#d73027', '#ffffff', '#1a9850']},
    area_of_interest,
    'ndvi_difference'
)

if ndvi_diff_url:
    before_date, _ = get_image_metadata(best_before)
    after_date, _ = get_image_metadata(best_after)
    print(f"\nNDVI DIFFERENCE MAP ({before_date} vs {after_date}):")
    print(f"🔗 {ndvi_diff_url}")
    
    # Print statistics
    if mean_before is not None and mean_after is not None:
        print(f"\n📊 NDVI Statistics:")
        print(f"    • Before (avg): {mean_before:.3f} ({interpret_ndvi(mean_before)})")
        print(f"    • After (avg):  {mean_after:.3f} ({interpret_ndvi(mean_after)})")
        if mean_change is not None:
            print(f"    • Change (avg): {mean_change:+.3f}", end="")
            if mean_change < -0.1:
                print(" (Significant vegetation loss 🔴)")
            elif mean_change < -0.05:
                print(" (Moderate vegetation loss 🟠)")
            elif mean_change < 0.05:
                print(" (Minimal change ⚪)")
            elif mean_change < 0.1:
                print(" (Moderate vegetation gain 🟢)")
            else:
                print(" (Significant vegetation gain 🟢)")
    
    print("\n    📊 NDVI Difference Color Legend:")
    print("       🔴 Red (#d73027):   -0.5 to ~-0.1 → Severe vegetation loss/damage")
    print("       🟠 Orange-Red:      ~-0.1 to 0.0  → Moderate vegetation loss")
    print("       ⚪ White (#ffffff):   0.0          → No change")
    print("       🟢 Light Green:      0.0 to ~0.1  → Moderate vegetation gain")
    print("       🟢 Green (#1a9850):  ~0.1 to 0.5  → Significant vegetation recovery")
    
    print("\n    Legend:")
    print("       🔴 Red = Vegetation loss/damage (flooding, crop destruction)")
    print("       ⚪ White = No change")
    print("       🟢 Green = Vegetation gain/recovery")

print("\n" + "="*70)
print("✅ ANALYSIS COMPLETE")
print("="*70)
print(f"\nTotal images found:")
print(f"  • BEFORE typhoon: {before_count} images")
print(f"  • AFTER typhoon: {after_count} images")
print(f"  • Total URLs generated: {(before_count + after_count) * 2} (RGB + NDVI for each)")
print("\nHow to use these images:")
print("1. Copy each URL and paste into your browser to download")
print("2. Compare BEFORE and AFTER RGB images to see flooding")
print("3. Compare BEFORE and AFTER NDVI to see vegetation health changes")
print("4. Use NDVI DIFFERENCE map to quantify damage extent")
print("5. Compare multiple dates to track changes over time")
print("\nNDVI Values Interpretation:")
print("  -0.2 to 0.0 = Water/bare soil/dead vegetation")
print("   0.0 to 0.3 = Sparse/stressed vegetation")
print("   0.3 to 0.6 = Moderate vegetation (typical rice fields)")
print("   0.6 to 0.8 = Dense healthy vegetation")

print("\n" + "="*70)
print("ALTERNATIVE: Export to Google Drive for higher resolution")
print("="*70)
print("""
# Uncomment to export high-resolution images to your Google Drive:

def export_to_drive(image, description, folder='Typhoon_Kristine_Analysis'):
    task = ee.batch.Export.image.toDrive(
        image=image,
        description=description,
        folder=folder,
        scale=10,  # 10m resolution
        region=area_of_interest,
        maxPixels=1e9,
        fileFormat='GeoTIFF'
    )
    task.start()
    print(f"✓ Export started: {description}")

# Example: Export all BEFORE images
# for i in range(before_count):
#     image = ee.Image(before_list.get(i))
#     date, _ = get_image_metadata(image)
#     export_to_drive(image.select(['B4', 'B3', 'B2']), f'Kristine_before_RGB_{date}')
#     ndvi = add_ndvi(image).select('NDVI')
#     export_to_drive(ndvi, f'Kristine_before_NDVI_{date}')

# Example: Export all AFTER images
# for i in range(after_count):
#     image = ee.Image(after_list.get(i))
#     date, _ = get_image_metadata(image)
#     export_to_drive(image.select(['B4', 'B3', 'B2']), f'Kristine_after_RGB_{date}')
#     ndvi = add_ndvi(image).select('NDVI')
#     export_to_drive(ndvi, f'Kristine_after_NDVI_{date}')
""")