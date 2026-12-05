from io import BytesIO
from PIL import Image
import hashlib

def normalize_signature_png(raw_png: bytes) -> bytes:
    """Validate and normalize a signature image to transparent PNG."""
    img = Image.open(BytesIO(raw_png)).convert("RGBA")
    if img.width < 20 or img.height < 10:
        raise ValueError("Signature image is too small.")
    out = BytesIO()
    img.save(out, format="PNG", optimize=True)
    return out.getvalue()

def signature_hash(raw_png: bytes) -> str:
    return hashlib.sha256(raw_png).hexdigest()
