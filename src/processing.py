"""Rasterize bounded, chronological crops directly from PDF pages."""
from pathlib import Path
import math
import fitz
from PIL import Image

def pdf_to_images(pdf_path, output_dir, start_page=None, end_page=None):
    out = Path(output_dir); out.mkdir(parents=True, exist_ok=True)
    frames = []
    with fitz.open(pdf_path) as doc:
        for i in range((start_page or 1)-1, end_page or len(doc)):
            page = doc[i]
            rect = page.rect
            if rect.width <= 0 or rect.height <= 0:
                raise ValueError(f"Invalid page geometry: {i+1}")
            scale = min(2.0, 1400 / rect.width)
            count = max(1, math.ceil(rect.height / (rect.width * 1.65)))
            # Render clips directly: never allocate a full huge webtoon strip.
            for j in range(count):
                y0 = rect.y0 + rect.height * j/count
                y1 = rect.y0 + rect.height * (j+1)/count
                overlap = min(rect.width * .04, (y1-y0)*.1)
                area = fitz.Rect(rect.x0, max(rect.y0,y0-overlap), rect.x1,min(rect.y1,y1+overlap))
                pix = page.get_pixmap(matrix=fitz.Matrix(scale,scale), clip=area, alpha=False, colorspace=fitz.csRGB)
                path = out / f"page_{i+1:04d}_p{j+1:04d}.png"
                pix.save(path)
                frames.append(str(path))
    return frames
