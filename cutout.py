"""Remove Background's cut-out and text recognition, on this macOS."""
import platform
from PIL import Image, ImageDraw, ImageFont
from wemute.vision_mask import foreground_mask
print("system", platform.mac_ver()[0])
im = Image.new("RGB", (900, 700), (200, 215, 230)); d = ImageDraw.Draw(im); d.ellipse((300, 150, 600, 450), fill=(200, 60, 40)); d.rectangle((420, 440, 480, 660), fill=(90, 60, 30))
try: m = foreground_mask(im); print("CUTOUT", "no subject" if m is None else f"covers {float(m.mean()):.3f}, middle {float(m[300, 450]):.2f}, corner {float(m[5, 5]):.2f}")
except Exception as e: print("CUTOUT FAILED", type(e).__name__, str(e)[:300])
