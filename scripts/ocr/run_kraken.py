#!/usr/bin/env python3
"""
Run Kraken OCR on page images to generate draft PAGE-XML.

This script runs the Kraken OCR engine with a printed Urdu model to generate
initial transcriptions. These should then be verified/corrected in eScriptorium
before final TEI conversion.

Printed Urdu Models:
  - Zenodo 10.5281/zenodo.7051646 (older, stable)
  - Zenodo 10.5281/zenodo.14574660 (newer, improved)

Usage:
    # Download model first (one-time)
    python3 scripts/ocr/run_kraken.py --download-model
    
    # Run OCR on all PNGs in a directory
    python3 scripts/ocr/run_kraken.py ocr-workspace/page-images/ --output ocr-workspace/draft-ocr/
    
    # Use specific model
    python3 scripts/ocr/run_kraken.py ocr-workspace/page-images/ --model ~/models/urdu-print.mlmodel

Requirements:
    pip3 install kraken

Installation:
    pip3 install kraken
    
    # Or with GPU support (requires CUDA)
    pip3 install kraken[gpu]
"""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

# Try to import kraken
try:
    from kraken.lib import models
    from kraken.baseline import recognize
    from kraken import pageseg
    HAS_KRAKEN = True
except ImportError:
    HAS_KRAKEN = False


def print_error(msg):
    print(f"\033[91mERROR: {msg}\033[0m", file=sys.stderr)


def print_success(msg):
    print(f"\033[92m✓ {msg}\033[0m")


def print_info(msg):
    print(f"\033[94mℹ {msg}\033[0m")


def print_warning(msg):
    print(f"\033[93m⚠ {msg}\033[0m")


URDU_MODEL_ZENODO_OLD = "10.5281/zenodo.7051646"
URDU_MODEL_ZENODO_NEW = "10.5281/zenodo.14574660"
URDU_MODEL_FILENAME = "urdu-print.mlmodel"


def download_model(output_dir=None):
    """Download the printed Urdu model from Zenodo."""
    if output_dir is None:
        output_dir = Path.home() / ".kraken" / "models"
    
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    model_path = output_dir / URDU_MODEL_FILENAME
    
    if model_path.exists():
        print_success(f"Model already exists: {model_path}")
        print(f"  Size: {model_path.stat().st_size / (1024*1024):.1f} MB")
        return model_path
    
    print_info(f"Downloading printed Urdu model from Zenodo...")
    print(f"  DOI: {URDU_MODEL_ZENODO_NEW}")
    print(f"  Output: {output_dir}")
    
    # Use kraken's model download
    try:
        # Try newer model first
        from kraken import app
        model_path = app.get_model(URDU_MODEL_ZENODO_NEW)
        print_success(f"Downloaded: {model_path}")
        return model_path
    except Exception as e:
        print_warning(f"Newer model failed, trying older: {e}")
        try:
            from kraken import app
            model_path = app.get_model(URDU_MODEL_ZENODO_OLD)
            print_success(f"Downloaded (older version): {model_path}")
            return model_path
        except Exception as e2:
            print_error(f"Both models failed: {e2}")
            print("\nManual download instructions:")
            print(f"  1. Go to https://zenodo.org/record/{URDU_MODEL_ZENODO_NEW.split('.')[-1]}")
            print(f"  2. Download the .mlmodel file")
            print(f"  3. Save as: {model_path}")
            return None


def run_kraken_cli(input_dir, output_dir, model_path=None):
    """
    Run Kraken OCR using command-line interface.
    
    This is more reliable than the Python API for batch processing.
    """
    input_dir = Path(input_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Find all PNG files
    png_files = sorted(input_dir.glob("*.png"))
    
    if not png_files:
        print_error(f"No PNG files found in {input_dir}")
        return False
    
    print_info(f"Found {len(png_files)} PNG files")
    
    # Build kraken command
    # kraken -i <input> <output> segment -b page binarize recognize
    
    if model_path:
        model_arg = f"-m {model_path}"
    else:
        # Kraken will use default model
        model_arg = ""
    
    print_info(f"Running Kraken OCR...")
    print(f"  Input:  {input_dir}")
    print(f"  Output: {output_dir}")
    print(f"  Model:  {model_path or 'default'}")
    
    processed = 0
    failed = 0
    
    for png_file in png_files:
        output_xml = output_dir / f"{png_file.stem}.xml"
        
        # Kraken command for PAGE-XML output
        cmd = f'kraken -i "{png_file}" "{output_xml}" {model_arg} segment -b page recognize'
        
        try:
            result = subprocess.run(
                cmd,
                shell=True,
                capture_output=True,
                text=True,
                timeout=300  # 5 minute timeout per page
            )
            
            if result.returncode == 0 and output_xml.exists():
                print_success(f"{png_file.name} → {output_xml.name}")
                processed += 1
            else:
                print_error(f"{png_file.name} failed: {result.stderr[:100]}")
                failed += 1
        
        except subprocess.TimeoutExpired:
            print_error(f"{png_file.name} timed out")
            failed += 1
        except Exception as e:
            print_error(f"{png_file.name} error: {e}")
            failed += 1
    
    # Summary
    print("\n" + "=" * 60)
    if processed > 0:
        print_success(f"OCR complete!")
        print(f"  Processed: {processed}")
        print(f"  Failed:    {failed}")
        print(f"  Output:    {output_dir}")
    else:
        print_error("No files processed successfully")
    
    return processed > 0


def run_kraken_python_api(input_dir, output_dir, model_path=None):
    """
    Run Kraken OCR using Python API.
    
    This gives more control but is less stable across Kraken versions.
    """
    if not HAS_KRAKEN:
        print_error("Kraken not installed. Install with: pip3 install kraken")
        return False
    
    input_dir = Path(input_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Load model
    if model_path:
        print_info(f"Loading model: {model_path}")
        try:
            model = models.load_any(model_path)
        except Exception as e:
            print_error(f"Failed to load model: {e}")
            return False
    else:
        print_info("Using default Kraken model")
        model = None
    
    # Find all PNG files
    png_files = sorted(input_dir.glob("*.png"))
    
    if not png_files:
        print_error(f"No PNG files found in {input_dir}")
        return False
    
    print_info(f"Found {len(png_files)} PNG files")
    
    processed = 0
    failed = 0
    
    for png_file in png_files:
        output_xml = output_dir / f"{png_file.stem}.xml"
        
        try:
            # Load image
            from PIL import Image
            img = Image.open(png_file)
            
            # Segment page
            seg_result = pageseg.segment(img, baseline_model=None)
            
            # Recognize text
            if model:
                rec_result = recognize(seg_result, img, model)
            else:
                rec_result = recognize(seg_result, img)
            
            # Export to PAGE-XML
            # Note: Kraken's PAGE-XML export API varies by version
            # For now, recommend CLI approach
            print_warning(f"Python API PAGE-XML export not stable, use CLI mode")
            failed += 1
            continue
            
        except Exception as e:
            print_error(f"{png_file.name} failed: {e}")
            failed += 1
    
    return processed > 0


def import_to_escriptorium(output_dir, project_name=None):
    """
    Generate instructions for importing Kraken output into eScriptorium.
    """
    output_dir = Path(output_dir)
    
    print("\n" + "=" * 60)
    print("IMPORT INTO ESCRIPTORIUM")
    print("=" * 60)
    print(f"""
1. Open eScriptorium: http://localhost:8080

2. Create a new project (if not already created):
   - Project name: {project_name or 'Dagh Dehlvi'}
   - Click "Create Project"

3. Import images:
   - Go to project → "Import"
   - Select "Import images"
   - Choose directory: {output_dir.parent / 'page-images'}
   - Click "Import"

4. Import Kraken OCR results:
   - Go to project → "Import"
   - Select "Import annotations"
   - Choose directory: {output_dir}
   - Format: PAGE-XML
   - Click "Import"

5. Verify transcriptions:
   - Open each page in the editor
   - Review Kraken's transcription
   - Correct errors manually
   - Save changes

6. Export verified PAGE-XML:
   - Go to project → "Export"
   - Select "Export annotations"
   - Format: PAGE-XML
   - Export to: corpora/dagh/verified_xml/
""")


def main():
    parser = argparse.ArgumentParser(
        description="Run Kraken OCR on page images",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Download model (one-time)
  %(prog)s --download-model
  
  # Run OCR with default model
  %(prog)s ocr-workspace/page-images/ --output ocr-workspace/draft-ocr/
  
  # Run OCR with specific model
  %(prog)s ocr-workspace/page-images/ --model ~/models/urdu-print.mlmodel
  
  # Import into eScriptorium
  %(prog)s ocr-workspace/page-images/ --output ocr-workspace/draft-ocr/ --import-to-escriptorium
        """
    )
    
    parser.add_argument(
        "input_dir",
        nargs="?",
        help="Directory containing PNG page images"
    )
    
    parser.add_argument(
        "--output", "-o",
        default="ocr-workspace/draft-ocr",
        help="Output directory for PAGE-XML (default: ocr-workspace/draft-ocr)"
    )
    
    parser.add_argument(
        "--model", "-m",
        help="Path to Kraken model file (.mlmodel). Downloads default if not specified."
    )
    
    parser.add_argument(
        "--download-model",
        action="store_true",
        help="Download the printed Urdu model from Zenodo"
    )
    
    parser.add_argument(
        "--import-to-escriptorium",
        action="store_true",
        help="Show instructions for importing into eScriptorium"
    )
    
    parser.add_argument(
        "--project-name",
        default="Dagh Dehlvi",
        help="Project name for eScriptorium import"
    )
    
    args = parser.parse_args()
    
    # Download model if requested
    if args.download_model:
        model_path = download_model()
        if model_path:
            print_success(f"Model ready: {model_path}")
        sys.exit(0 if model_path else 1)
    
    # Check input directory
    if not args.input_dir:
        print_error("Input directory required (or use --download-model)")
        sys.exit(1)
    
    input_dir = Path(args.input_dir)
    if not input_dir.exists():
        print_error(f"Input directory not found: {input_dir}")
        sys.exit(1)
    
    # Check/install Kraken
    if not HAS_KRAKEN:
        print_warning("Kraken not installed as Python package")
        print("Attempting to run via command-line...")
        
        # Check if kraken CLI is available
        try:
            result = subprocess.run(['kraken', '--version'], capture_output=True, text=True)
            if result.returncode == 0:
                print_success(f"Kraken CLI available: {result.stdout.strip()}")
            else:
                print_error("Kraken CLI not found")
                print("\nInstall with:")
                print("  pip3 install kraken")
                sys.exit(1)
        except FileNotFoundError:
            print_error("Kraken not found")
            print("\nInstall with:")
            print("  pip3 install kraken")
            sys.exit(1)
    
    # Get model path
    model_path = args.model
    if not model_path:
        # Try default location
        default_model = Path.home() / ".kraken" / "models" / URDU_MODEL_FILENAME
        if default_model.exists():
            model_path = str(default_model)
            print_info(f"Using default model: {model_path}")
        else:
            print_warning("No model specified, Kraken will use default")
            print("Download printed Urdu model with: --download-model")
    
    # Run OCR
    success = run_kraken_cli(input_dir, args.output, model_path)
    
    if success and args.import_to_escriptorium:
        import_to_escriptorium(args.output, args.project_name)
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
