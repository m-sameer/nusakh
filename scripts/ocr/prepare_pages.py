#!/usr/bin/env python3
"""
Prepare PDF pages for OCR processing.

Converts scanned PDF volumes to 300 DPI PNG images with optional deskewing.
Outputs are saved to ocr-workspace/page-images/ for import into eScriptorium.

Usage:
    python3 scripts/ocr/prepare_pages.py <pdf-path> [--volume <name>] [--dpi <300>] [--deskew]

Examples:
    # Basic conversion (300 DPI, no deskew)
    python3 scripts/ocr/prepare_pages.py ~/Downloads/Dagh-Vol1.pdf --volume dagh-vol1

    # With deskewing (slower, but corrects skewed scans)
    python3 scripts/ocr/prepare_pages.py ~/Downloads/Dagh-Vol1.pdf --volume dagh-vol1 --deskew

    # Custom DPI
    python3 scripts/ocr/prepare_pages.py ~/Downloads/Dagh-Vol2.pdf --volume dagh-vol2 --dpi 400
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

# Try to import PDF rendering libraries
try:
    import fitz  # PyMuPDF
    HAS_PYMUPDF = True
except ImportError:
    HAS_PYMUPDF = False

try:
    from pdf2image import convert_from_path
    HAS_PDF2IMAGE = True
except ImportError:
    HAS_PDF2IMAGE = False

# Try to import image processing libraries
try:
    from PIL import Image, ImageFilter, ImageEnhance
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

try:
    import cv2
    import numpy as np
    HAS_OPENCV = True
except ImportError:
    HAS_OPENCV = False


def print_error(msg):
    """Print error message in red."""
    print(f"\033[91mERROR: {msg}\033[0m", file=sys.stderr)


def print_success(msg):
    """Print success message in green."""
    print(f"\033[92m✓ {msg}\033[0m")


def print_info(msg):
    """Print info message in blue."""
    print(f"\033[94mℹ {msg}\033[0m")


def check_dependencies():
    """Check for required dependencies and provide installation instructions."""
    missing = []
    
    if not HAS_PYMUPDF and not HAS_PDF2IMAGE:
        missing.append("PyMuPDF or pdf2image (for PDF rendering)")
    
    if not HAS_PIL:
        missing.append("Pillow (for image processing)")
    
    if missing:
        print_error("Missing required dependencies:")
        for dep in missing:
            print(f"  - {dep}")
        print("\nInstall with:")
        print("  pip3 install PyMuPDF Pillow")
        print("\nOr for pdf2image (requires poppler):")
        print("  brew install poppler  # macOS")
        print("  pip3 install pdf2image")
        return False
    
    return True


def compute_sha256(file_path):
    """Compute SHA-256 hash of a file."""
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()


def deskew_image(image):
    """
    Deskew an image using OpenCV.
    
    Args:
        image: PIL Image object
    
    Returns:
        Deskewed PIL Image object
    """
    if not HAS_OPENCV:
        print_info("OpenCV not available, skipping deskew")
        return image
    
    try:
        # Convert PIL to OpenCV format
        img_cv = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
        gray = cv2.cvtColor(img_cv, cv2.COLOR_BGR2GRAY)
        
        # Edge detection
        edges = cv2.Canny(gray, 50, 150, apertureSize=3)
        
        # Find lines using Hough transform
        lines = cv2.HoughLines(edges, 1, np.pi / 180, 200)
        
        if lines is None:
            print_info("No lines detected for deskewing")
            return image
        
        # Calculate median angle
        angles = []
        for rho, theta in lines[:, 0]:
            angle = (theta * 180 / np.pi) - 90
            angles.append(angle)
        
        if not angles:
            return image
        
        median_angle = np.median(angles)
        
        # Skip if angle is too small
        if abs(median_angle) < 0.5:
            print_info(f"Skew angle {median_angle:.2f}° too small, skipping")
            return image
        
        print_info(f"Deskewing by {median_angle:.2f}°")
        
        # Rotate image
        (h, w) = img_cv.shape[:2]
        center = (w // 2, h // 2)
        rotation_matrix = cv2.getRotationMatrix2D(center, median_angle, 1.0)
        deskewed = cv2.warpAffine(
            img_cv, 
            rotation_matrix, 
            (w, h),
            flags=cv2.INTER_CUBIC,
            borderMode=cv2.BORDER_REPLICATE
        )
        
        # Convert back to PIL
        deskewed_rgb = cv2.cvtColor(deskewed, cv2.COLOR_BGR2RGB)
        return Image.fromarray(deskewed_rgb)
    
    except Exception as e:
        print_info(f"Deskew failed: {e}")
        return image


def render_pdf_to_pngs(
    pdf_path,
    output_dir,
    dpi=300,
    deskew=False,
    volume_name=None,
    page_range=None
):
    """
    Render PDF pages to PNG images.
    
    Args:
        pdf_path: Path to input PDF
        output_dir: Directory to save PNG files
        dpi: Resolution in DPI (default: 300)
        deskew: Whether to deskew pages (default: False)
        volume_name: Name for output files (default: PDF stem)
        page_range: Tuple of (start, end) page numbers (1-indexed), or None for all
    """
    pdf_path = Path(pdf_path)
    output_dir = Path(output_dir)
    
    if not pdf_path.exists():
        print_error(f"PDF not found: {pdf_path}")
        return None
    
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Determine volume name
    if not volume_name:
        volume_name = pdf_path.stem.lower().replace(' ', '-').replace('_', '-')
    
    print_info(f"Processing: {pdf_path.name}")
    print_info(f"Volume name: {volume_name}")
    print_info(f"Output directory: {output_dir}")
    print_info(f"DPI: {dpi}")
    print_info(f"Deskew: {'Yes' if deskew else 'No'}")
    
    # Calculate scale factor
    # 72 DPI is PDF default, so scale = dpi / 72
    scale = dpi / 72.0
    
    # Render pages
    pages_rendered = 0
    pages_failed = 0
    
    try:
        if HAS_PYMUPDF:
            # Use PyMuPDF (faster, no external dependencies)
            doc = fitz.open(pdf_path)
            
            # Determine page range
            total_pages = len(doc)
            if page_range:
                start_page = max(0, page_range[0] - 1)  # Convert to 0-indexed
                end_page = min(total_pages, page_range[1])
            else:
                start_page = 0
                end_page = total_pages
            
            print_info(f"Total pages in PDF: {total_pages}")
            print_info(f"Rendering pages {start_page + 1} to {end_page}")
            
            for page_num in range(start_page, end_page):
                page_output = output_dir / f"{volume_name}_p{page_num + 1:04d}.png"
                
                try:
                    page = doc[page_num]
                    
                    # Render to pixmap
                    mat = fitz.Matrix(scale, scale)
                    pix = page.get_pixmap(matrix=mat, alpha=False)
                    
                    # Convert to PIL Image
                    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                    
                    # Deskew if requested
                    if deskew:
                        img = deskew_image(img)
                    
                    # Save as PNG
                    img.save(page_output, "PNG", optimize=True)
                    
                    # Compute hash
                    sha256 = compute_sha256(page_output)
                    
                    print_success(f"Page {page_num + 1:4d} → {page_output.name} ({pix.width}x{pix.height}, SHA256: {sha256[:8]}...)")
                    pages_rendered += 1
                    
                except Exception as e:
                    print_error(f"Page {page_num + 1} failed: {e}")
                    pages_failed += 1
            
            doc.close()
        
        elif HAS_PDF2IMAGE:
            # Use pdf2image (requires poppler)
            print_info("Using pdf2image (PyMuPDF not available)")
            
            images = convert_from_path(
                str(pdf_path),
                dpi=dpi,
                first_page=page_range[0] if page_range else 1,
                last_page=page_range[1] if page_range else None
            )
            
            for i, img in enumerate(images):
                page_num = (page_range[0] - 1) + i if page_range else i + 1
                page_output = output_dir / f"{volume_name}_p{page_num:04d}.png"
                
                try:
                    # Deskew if requested
                    if deskew:
                        img = deskew_image(img)
                    
                    # Save
                    img.save(page_output, "PNG", optimize=True)
                    sha256 = compute_sha256(page_output)
                    
                    print_success(f"Page {page_num:4d} → {page_output.name} ({img.width}x{img.height}, SHA256: {sha256[:8]}...)")
                    pages_rendered += 1
                    
                except Exception as e:
                    print_error(f"Page {page_num} failed: {e}")
                    pages_failed += 1
        
        else:
            print_error("No PDF rendering library available")
            return None
    
    except Exception as e:
        print_error(f"PDF processing failed: {e}")
        return None
    
    # Summary
    print("\n" + "=" * 60)
    print_success(f"Rendering complete!")
    print(f"  Pages rendered: {pages_rendered}")
    print(f"  Pages failed:   {pages_failed}")
    print(f"  Output dir:     {output_dir}")
    print("=" * 60)
    
    # Generate manifest
    manifest = {
        "source_pdf": str(pdf_path.absolute()),
        "source_sha256": compute_sha256(pdf_path),
        "volume_name": volume_name,
        "dpi": dpi,
        "deskewed": deskew,
        "pages_rendered": pages_rendered,
        "pages_failed": pages_failed,
        "output_directory": str(output_dir.absolute()),
        "timestamp": str(Path(output_dir).stat().st_mtime)
    }
    
    manifest_path = output_dir / f"{volume_name}_manifest.json"
    with open(manifest_path, 'w', encoding='utf-8') as f:
        json.dump(manifest, f, indent=2)
    
    print_info(f"Manifest saved: {manifest_path}")
    
    return manifest


def main():
    parser = argparse.ArgumentParser(
        description="Convert PDF pages to 300 DPI PNG images for OCR",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s ~/Downloads/Dagh-Vol1.pdf --volume dagh-vol1
  %(prog)s ~/Downloads/Dagh-Vol1.pdf --volume dagh-vol1 --deskew
  %(prog)s ~/Downloads/Dagh-Vol2.pdf --volume dagh-vol2 --dpi 400 --pages 1-50
        """
    )
    
    parser.add_argument(
        "pdf_path",
        help="Path to input PDF file"
    )
    
    parser.add_argument(
        "--volume", "-v",
        help="Volume name for output files (default: PDF filename stem)"
    )
    
    parser.add_argument(
        "--output-dir", "-o",
        default="ocr-workspace/page-images",
        help="Output directory (default: ocr-workspace/page-images)"
    )
    
    parser.add_argument(
        "--dpi", "-d",
        type=int,
        default=300,
        help="Resolution in DPI (default: 300)"
    )
    
    parser.add_argument(
        "--deskew",
        action="store_true",
        help="Deskew pages before saving (requires OpenCV, slower)"
    )
    
    parser.add_argument(
        "--pages", "-p",
        help="Page range to render (e.g., '1-50' or '10')"
    )
    
    args = parser.parse_args()
    
    # Check dependencies
    if not check_dependencies():
        sys.exit(1)
    
    # Parse page range
    page_range = None
    if args.pages:
        try:
            if '-' in args.pages:
                start, end = map(int, args.pages.split('-'))
                page_range = (start, end)
            else:
                page_num = int(args.pages)
                page_range = (page_num, page_num)
        except ValueError:
            print_error(f"Invalid page range: {args.pages}")
            sys.exit(1)
    
    # Render PDF
    manifest = render_pdf_to_pngs(
        pdf_path=args.pdf_path,
        output_dir=args.output_dir,
        dpi=args.dpi,
        deskew=args.deskew,
        volume_name=args.volume,
        page_range=page_range
    )
    
    if manifest:
        print("\n✓ Ready for next step:")
        print(f"  1. Import PNGs from {manifest['output_directory']} into eScriptorium")
        print(f"  2. Transcribe/verify pages in eScriptorium")
        print(f"  3. Export verified PAGE-XML to corpora/dagh/verified_xml/")
        sys.exit(0)
    else:
        sys.exit(1)


if __name__ == '__main__':
    main()
