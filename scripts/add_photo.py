#!/usr/bin/env python3
"""Add a trip's cover photo to the site with its location and camera data removed.

Usage: python scripts/add_photo.py "<Trip name as in Travel History>" path/to/photo.jpg

Saves site/photos/<trip-slug>.jpg (max 1600px wide, no EXIF/GPS). build_places.py
picks it up for that trip on the next build.
"""
import os, sys
from PIL import Image, ImageOps
sys.path.insert(0, os.path.dirname(__file__))
from build_places import slug, PHOTO_DIR

trip, src = sys.argv[1], sys.argv[2]
im = ImageOps.exif_transpose(Image.open(src)).convert("RGB")  # apply rotation, then drop all metadata
im.thumbnail((1600, 1600))
os.makedirs(PHOTO_DIR, exist_ok=True)
out = os.path.join(PHOTO_DIR, slug(trip) + ".jpg")
clean = Image.new("RGB", im.size); clean.paste(im)  # fresh image carries no EXIF, GPS or ICC data
clean.save(out, "JPEG", quality=85, optimize=True)
print("Saved", os.path.normpath(out))
