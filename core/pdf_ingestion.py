"""
PDF ingestion and preprocessing
"""
import hashlib
import fitz  # PyMuPDF
import pdfplumber
from pathlib import Path
from typing import List, Tuple, Dict, Any
from PIL import Image
import io
import uuid

from models.schema import PDFDocument, Page


class PDFIngestion:
    """
    Handles PDF ingestion, normalization, and tiling
    """

    def __init__(self, storage_path: str = "./storage"):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)

    def ingest_pdf(
        self,
        pdf_path: str,
        dpi: int = 800
    ) -> PDFDocument:
        """
        Ingest PDF and create page manifests

        Args:
            pdf_path: Path to PDF file
            dpi: Rendering DPI

        Returns:
            PDFDocument with pages
        """
        pdf_path = Path(pdf_path)

        # Compute hash
        file_hash = self._compute_hash(pdf_path)

        # Generate ID
        pdf_id = f"pdf_{uuid.uuid4().hex[:12]}"

        # Open PDF
        doc = fitz.open(pdf_path)

        # Create document record
        pdf_doc = PDFDocument(
            id=pdf_id,
            filename=pdf_path.name,
            hash=file_hash,
            page_count=len(doc),
            upload_timestamp=datetime.now(),
            file_uri=str(pdf_path),
            pages=[]
        )

        # Process each page
        for page_num in range(len(doc)):
            page = self._process_page(doc, page_num, pdf_id, dpi)
            pdf_doc.pages.append(page)

        doc.close()

        return pdf_doc

    def _process_page(
        self,
        doc: fitz.Document,
        page_num: int,
        pdf_id: str,
        dpi: int
    ) -> Page:
        """Process a single page"""

        page = doc[page_num]

        # Get page dimensions in points (72 DPI)
        rect = page.rect
        width_pt = rect.width
        height_pt = rect.height

        # Convert to mm (1 pt = 0.352778 mm)
        PT_TO_MM = 0.352778
        width_mm = width_pt * PT_TO_MM
        height_mm = height_pt * PT_TO_MM

        # Generate page ID
        page_id = f"{pdf_id}_p{page_num}"

        # Render page to raster
        zoom = dpi / 72  # 72 is base DPI
        mat = fitz.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat)

        # Save raster
        raster_path = self.storage_path / f"{page_id}.png"
        pix.save(str(raster_path))

        # Create tiles (for large pages)
        tile_uris = self._create_tiles(pix, page_id, tile_size=1024, overlap=128)

        page_record = Page(
            id=page_id,
            pdf_id=pdf_id,
            index=page_num,
            dpi=dpi,
            width_mm=width_mm,
            height_mm=height_mm,
            raster_uri=str(raster_path),
            tile_uris=tile_uris
        )

        return page_record

    def _create_tiles(
        self,
        pixmap: fitz.Pixmap,
        page_id: str,
        tile_size: int = 1024,
        overlap: int = 128
    ) -> List[str]:
        """Create overlapping tiles from page image"""

        # Convert pixmap to PIL Image
        img_data = pixmap.tobytes("png")
        img = Image.open(io.BytesIO(img_data))

        width, height = img.size

        # If image is smaller than tile size, no tiling needed
        if width <= tile_size and height <= tile_size:
            return []

        tile_uris = []
        stride = tile_size - overlap

        y = 0
        row = 0
        while y < height:
            x = 0
            col = 0
            while x < width:
                # Extract tile
                x_end = min(x + tile_size, width)
                y_end = min(y + tile_size, height)

                tile = img.crop((x, y, x_end, y_end))

                # Save tile
                tile_id = f"{page_id}_tile_{row}_{col}"
                tile_path = self.storage_path / f"{tile_id}.png"
                tile.save(str(tile_path))

                tile_uris.append(str(tile_path))

                x += stride
                col += 1

                if x >= width:
                    break

            y += stride
            row += 1

            if y >= height:
                break

        return tile_uris

    def _compute_hash(self, file_path: Path) -> str:
        """Compute SHA-256 hash of file"""
        sha256 = hashlib.sha256()

        with open(file_path, 'rb') as f:
            while chunk := f.read(8192):
                sha256.update(chunk)

        return sha256.hexdigest()


class VectorExtractor:
    """
    Extract vector graphics and text from PDF
    """

    def __init__(self):
        pass

    def extract_vectors_and_text(
        self,
        pdf_path: str,
        page_num: int
    ) -> Tuple[List[Dict], List[Dict]]:
        """
        Extract vector paths and text boxes from PDF page

        Returns:
            (vectors, text_boxes)
        """

        vectors = []
        text_boxes = []

        # Use PyMuPDF for vector extraction
        doc = fitz.open(pdf_path)
        page = doc[page_num]

        # Extract text with position
        text_dict = page.get_text("dict")

        for block in text_dict["blocks"]:
            if "lines" in block:
                for line in block["lines"]:
                    for span in line["spans"]:
                        text_box = {
                            "text": span["text"],
                            "bbox": span["bbox"],  # (x0, y0, x1, y1)
                            "font": span["font"],
                            "size": span["size"],
                            "color": span.get("color", 0)
                        }
                        text_boxes.append(text_box)

        # Extract vector paths
        paths = page.get_drawings()

        for path in paths:
            vector = {
                "type": path.get("type", "unknown"),
                "rect": path.get("rect"),  # Bounding box
                "items": path.get("items", []),  # Path commands
                "color": path.get("color"),
                "width": path.get("width", 1.0),
                "fill": path.get("fill")
            }
            vectors.append(vector)

        doc.close()

        # Also try pdfplumber for better line/curve extraction
        with pdfplumber.open(pdf_path) as pdf:
            plumber_page = pdf.pages[page_num]

            # Extract lines
            lines = plumber_page.lines
            for line in lines:
                vectors.append({
                    "type": "line",
                    "x0": line["x0"],
                    "y0": line["y0"],
                    "x1": line["x1"],
                    "y1": line["y1"],
                    "width": line.get("width", 1.0),
                    "source": "pdfplumber"
                })

            # Extract curves
            curves = plumber_page.curves
            for curve in curves:
                vectors.append({
                    "type": "curve",
                    "points": curve.get("points", []),
                    "source": "pdfplumber"
                })

        return vectors, text_boxes

    def detect_lines_and_walls(
        self,
        vectors: List[Dict],
        page_width_mm: float,
        page_height_mm: float
    ) -> List[Dict]:
        """
        Analyze vectors to detect walls (thick lines) and construction lines

        Returns:
            List of wall candidates
        """

        walls = []

        # Convert points to mm
        PT_TO_MM = 0.352778

        for vector in vectors:
            if vector.get("type") == "line":
                # Get line properties
                width_pt = vector.get("width", 1.0)
                width_mm = width_pt * PT_TO_MM

                # Walls are typically thicker lines (> 0.5mm)
                if width_mm > 0.5:
                    x0 = vector["x0"] * PT_TO_MM
                    y0 = vector["y0"] * PT_TO_MM
                    x1 = vector["x1"] * PT_TO_MM
                    y1 = vector["y1"] * PT_TO_MM

                    length_mm = ((x1 - x0)**2 + (y1 - y0)**2)**0.5

                    wall = {
                        "start": [x0, y0],
                        "end": [x1, y1],
                        "thickness_mm": width_mm,
                        "length_mm": length_mm,
                        "type": "wall"
                    }
                    walls.append(wall)

        return walls


from datetime import datetime
