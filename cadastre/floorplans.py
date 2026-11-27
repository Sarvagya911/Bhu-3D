"""Deterministic extraction of enclosed spaces from raster architectural plans."""

import base64
from contextlib import closing
from io import BytesIO
from math import ceil, hypot, isfinite
from threading import Lock

import cv2
import numpy as np
import pypdfium2 as pdfium
from PIL import Image, ImageOps
from django.core.exceptions import ValidationError
from pyproj.enums import TransformDirection

from .geometry import metric_transform, project_geometry

MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 8_000_000
MAX_EDGE = 1400
MAX_PDF_PAGES = 50
PDF_RENDER_LOCK = Lock()


def render_pdf(upload, page_number):
    try:
        with PDF_RENDER_LOCK, pdfium.PdfDocument(upload.read()) as document:
            page_count = len(document)
            if not 1 <= page_count <= MAX_PDF_PAGES:
                raise ValidationError('Use a PDF with 1 to 50 pages.')
            if not 1 <= page_number <= page_count:
                raise ValidationError(f'Choose a PDF page between 1 and {page_count}.')
            with closing(document[page_number - 1]) as page:
                width, height = page.get_size()
                if not all(isfinite(value) and value > 0 for value in (width, height)):
                    raise ValidationError('The selected PDF page has invalid dimensions.')
                scale = (MAX_EDGE - 1) / max(width, height)
                if min(ceil(width * scale), ceil(height * scale)) < 3:
                    raise ValidationError('The selected PDF page is too narrow to process.')
                with closing(page.render(scale=scale)) as bitmap:
                    image = bitmap.to_pil().convert('RGBA')
            return image, page_count
    except (pdfium.PdfiumError, OSError, ValueError, OverflowError) as error:
        raise ValidationError('The PDF could not be rendered. Use an unencrypted, valid PDF.') from error


def extract(upload, page_number=1):
    if upload.size > MAX_BYTES:
        raise ValidationError('Upload a PNG, JPEG or PDF of at most 5 MB.')
    signature = upload.read(5)
    upload.seek(0)
    page_count = None
    if signature == b'%PDF-':
        image, page_count = render_pdf(upload, page_number)
    else:
        if page_number != 1:
            raise ValidationError('Page selection applies only to PDF uploads.')
        try:
            with Image.open(upload) as source:
                if source.format not in {'PNG', 'JPEG'} or source.width * source.height > MAX_PIXELS:
                    raise ValidationError('Use a PNG or JPEG with no more than 8 million pixels.')
                image = ImageOps.exif_transpose(source).convert('RGBA')
        except (OSError, ValueError, Image.DecompressionBombError) as error:
            raise ValidationError('The uploaded image could not be decoded.') from error

    image.thumbnail((MAX_EDGE, MAX_EDGE), Image.Resampling.LANCZOS)
    background = Image.new('RGBA', image.size, 'white')
    grayscale = ImageOps.grayscale(Image.alpha_composite(background, image))
    pixels = np.asarray(grayscale)
    _, walls = cv2.threshold(pixels, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
    walls = cv2.morphologyEx(walls, cv2.MORPH_CLOSE, np.ones((3, 3), dtype=np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(255 - walls, connectivity=4)
    width, height = grayscale.size
    minimum = max(64, width * height // 1500)
    closed = sorted(
        (i for i in range(1, count) if stats[i, cv2.CC_STAT_AREA] >= minimum
         and stats[i, cv2.CC_STAT_LEFT] > 0 and stats[i, cv2.CC_STAT_TOP] > 0
         and stats[i, cv2.CC_STAT_LEFT] + stats[i, cv2.CC_STAT_WIDTH] < width
         and stats[i, cv2.CC_STAT_TOP] + stats[i, cv2.CC_STAT_HEIGHT] < height),
        key=lambda i: int(stats[i, cv2.CC_STAT_AREA]), reverse=True,
    )
    candidates = []
    for label in closed[:40]:
        x, y, w, h, pixel_area = stats[label]
        mask = np.uint8(labels[y:y+h, x:x+w] == label)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        contour = max(contours, key=cv2.contourArea)
        simplified = cv2.approxPolyDP(contour, max(1.5, cv2.arcLength(contour, True) * .002), True)
        if 3 <= len(simplified) <= 128:
            points = (simplified.reshape(-1, 2) + [x, y]).tolist()
            candidates.append({'points': points, 'pixels': int(pixel_area),
                               'fill': round(float(pixel_area / (w * h)), 2)})
    preview = BytesIO()
    grayscale.save(preview, 'PNG')
    return {'width': width, 'height': height, 'candidates': candidates, 'page_count': page_count, 'page_number': page_number,
            'preview': 'data:image/png;base64,' + base64.b64encode(preview.getvalue()).decode('ascii')}


def place(points, pixel_a, pixel_b, geographic_a, geographic_b, width, height):
    def valid_point(point, x_limit, y_limit):
        return (isinstance(point, list) and len(point) == 2
                and all(type(value) in (float, int) for value in point)
                and 0 <= point[0] <= x_limit and 0 <= point[1] <= y_limit)

    if not isinstance(points, list) or not 3 <= len(points) <= 128 or not all(
        valid_point(point, width, height) for point in [*points, pixel_a, pixel_b]
    ):
        raise ValidationError('Use 3 to 128 boundary vertices and two control points inside the raster.')
    transformer = metric_transform(*geographic_a)
    east, north = transformer.transform(*geographic_b)
    dx, dy = pixel_b[0] - pixel_a[0], pixel_a[1] - pixel_b[1]
    squared = dx * dx + dy * dy
    metres = hypot(east, north)
    if squared < 25 or not isfinite(metres) or not 0.1 <= metres <= 2000:
        raise ValidationError('Control points must be at least 5 pixels apart and 0.1 to 2,000 metres apart.')
    scale_cos = (east * dx + north * dy) / squared
    scale_sin = (north * dx - east * dy) / squared
    ring = []
    for px, py in points:
        x, y = px - pixel_a[0], pixel_a[1] - py
        coords = transformer.transform(scale_cos*x - scale_sin*y, scale_sin*x + scale_cos*y,
                                       direction=TransformDirection.INVERSE)
        ring.append(list(coords))
    project_geometry(ring, *geographic_a)
    return ring
