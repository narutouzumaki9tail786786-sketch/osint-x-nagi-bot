from PIL import Image
from PIL.ExifTags import TAGS, GPSTAGS
import io

def get_exif_data(image_bytes):
    """
    Extracts metadata from an image.
    Returns: Dict of human-readable EXIF tags.
    """
    try:
        image = Image.open(io.BytesIO(image_bytes))
        info = image._getexif()
        if not info:
            return {"error": "No EXIF metadata found in this image."}

        exif_table = {}
        for tag, value in info.items():
            decoded = TAGS.get(tag, tag)
            
            # GPS Info handling
            if decoded == "GPSInfo":
                gps_data = {}
                for t in value:
                    sub_decoded = GPSTAGS.get(t, t)
                    gps_data[sub_decoded] = value[t]
                exif_table["GPS_INFO"] = gps_data
            else:
                exif_table[decoded] = value

        return exif_table
    except Exception as e:
        return {"error": f"Failed to extract metadata: {str(e)}"}

def format_exif(data):
    """Formats EXIF dict into a readable string."""
    if "error" in data: return data["error"]
    
    lines = []
    # Key tags to show first
    priorities = ["Make", "Model", "Software", "DateTime", "ExifImageWidth", "ExifImageHeight", "GPS_INFO"]
    
    for p in priorities:
        if p in data:
            val = data[p]
            if p == "GPS_INFO":
                lines.append(f"📍 GPS DATA DETECTED! Use a separate decoder for Lat/Long.")
            else:
                lines.append(f"🔹 {p}: `{val}`")
    
    if not lines: return "No significant metadata found."
    return "\n".join(lines)
