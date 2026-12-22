#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic PAGE-XML → TEI-P5 Converter for Dagh Dehlvi Corpus

Reads human-verified PAGE-XML files from corpora/dagh/verified_xml/
and generates valid TEI-P5 XML with preserved provenance coordinates.

CRITICAL: This script ONLY processes human-verified PAGE-XML.
No LLM transcription or auto-correction is applied to Urdu text.

Usage:
    python3 scripts/build_dagh_tei.py --volume <vol1|vol2> --output <output-path>
    
Examples:
    # Convert Volume 1
    python3 scripts/build_dagh_tei.py --volume vol1 --output corpora/dagh/tei/kulliyat-e-dagh-vol1.xml
    
    # Convert Volume 2
    python3 scripts/build_dagh_tei.py --volume vol2 --output corpora/dagh/tei/kulliyat-e-dagh-vol2.xml

Requirements:
    pip3 install lxml
"""

import argparse
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path
from lxml import etree

# TEI-P5 namespace
TEI_NS = "http://www.tei-c.org/ns/1.0"
TEI = f"{{{TEI_NS}}}"

# PAGE-XML namespace
PAGE_NS = "http://schema.primaresearch.org/PAGE/gts/pagecontent/2019-07-15"
PAGE = f"{{{PAGE_NS}}}"


def print_error(msg):
    print(f"\033[91mERROR: {msg}\033[0m", file=sys.stderr)


def print_success(msg):
    print(f"\033[92m✓ {msg}\033[0m")


def print_info(msg):
    print(f"\033[94mℹ {msg}\033[0m")


def print_warning(msg):
    print(f"\033[93m⚠ {msg}\033[0m")


def compute_sha256(file_path):
    """Compute SHA-256 checksum of a file."""
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()


def parse_page_xml(page_xml_path):
    """
    Parse a single PAGE-XML file and extract text lines with coordinates.
    
    Args:
        page_xml_path: Path to PAGE-XML file
    
    Returns:
        dict with:
        - page_number: int
        - image_filename: str
        - lines: list of dicts with text, coords, confidence
    """
    try:
        tree = etree.parse(str(page_xml_path))
        root = tree.getroot()
        
        # Extract page info
        page_data = {
            'page_number': None,
            'image_filename': None,
            'lines': []
        }
        
        # Get filename from PageDocument@imageFilename
        page_doc = root.find(f"{PAGE}PageDocument")
        if page_doc is not None:
            page_data['image_filename'] = page_doc.get('imageFilename', '')
            
            # Try to extract page number from filename
            # Format: dagh-vol1_p0001.png
            import re
            match = re.search(r'_p(\d+)\.png', page_data['image_filename'])
            if match:
                page_data['page_number'] = int(match.group(1))
        
        # Extract text lines
        text_region = root.find(f"{PAGE}TextRegion")
        if text_region is not None:
            for line_elem in text_region.findall(f"{PAGE}TextLine"):
                line_data = {
                    'text': '',
                    'coords': None,
                    'line_id': line_elem.get('id', ''),
                    'confidence': None
                }
                
                # Get text content
                text_line = line_elem.find(f"{PAGE}TextEquiv")
                if text_line is not None:
                    unicode_elem = text_line.find(f"{PAGE}Unicode")
                    if unicode_elem is not None and unicode_elem.text:
                        line_data['text'] = unicode_elem.text.strip()
                
                # Get coordinates
                coords_elem = line_elem.find(f"{PAGE}Coords")
                if coords_elem is not None:
                    points = coords_elem.get('points', '')
                    line_data['coords'] = points
                
                # Get confidence if available
                text_equiv = line_elem.find(f"{PAGE}TextEquiv")
                if text_equiv is not None:
                    line_data['confidence'] = text_equiv.get('confidence')
                
                # Only add lines with actual text
                if line_data['text']:
                    page_data['lines'].append(line_data)
        
        return page_data
    
    except Exception as e:
        print_error(f"Failed to parse {page_xml_path}: {e}")
        return None


def find_verified_xml_files(volume, verified_xml_dir):
    """
    Find all human-verified PAGE-XML files for a volume.
    
    Args:
        volume: 'vol1' or 'vol2'
        verified_xml_dir: Path to verified XML directory
    
    Returns:
        Sorted list of PAGE-XML file paths
    """
    verified_xml_dir = Path(verified_xml_dir)
    
    if not verified_xml_dir.exists():
        print_error(f"Verified XML directory not found: {verified_xml_dir}")
        return []
    
    # Pattern: dagh-{volume}_p0001.xml
    pattern = f"dagh-{volume}_p*.xml"
    xml_files = sorted(verified_xml_dir.glob(pattern))
    
    if not xml_files:
        print_warning(f"No PAGE-XML files found matching {pattern}")
        print(f"  Expected files in: {verified_xml_dir}")
        print(f"  Pattern: {pattern}")
        return []
    
    print_info(f"Found {len(xml_files)} verified PAGE-XML files")
    return xml_files


def create_tei_header(volume, page_count, line_count, source_metadata):
    """
    Create TEI header with metadata for Dagh Dehlvi.
    
    Args:
        volume: Volume identifier (vol1, vol2)
        page_count: Number of pages
        line_count: Total lines
        source_metadata: Dict with edition metadata
    
    Returns:
        teiHeader element
    """
    # Volume-specific metadata
    volume_info = {
        'vol1': {
            'title_ur': 'داغِ دہلوی: کلیاتِ اردو (جلد اول)',
            'title_en': 'Dagh Dehlvi: Kulliyat-e Urdu (Volume 1)',
            'years': '1831-1905',
        },
        'vol2': {
            'title_ur': 'داغِ دہلوی: کلیاتِ اردو (جلد دوم)',
            'title_en': 'Dagh Dehlvi: Kulliyat-e Urdu (Volume 2)',
            'years': '1831-1905',
        }
    }.get(volume, {
        'title_ur': f'داغِ دہلوی: کلیاتِ اردو (جلد {volume})',
        'title_en': f'Dagh Dehlvi: Kulliyat-e Urdu (Volume {volume})',
        'years': '1831-1905',
    })
    
    # Build teiHeader
    tei_header = etree.Element(f"{TEI}teiHeader")
    
    # fileDesc
    file_desc = etree.SubElement(tei_header, f"{TEI}fileDesc")
    
    # titleStmt
    title_stmt = etree.SubElement(file_desc, f"{TEI}titleStmt")
    
    main_title = etree.SubElement(title_stmt, f"{TEI}title", type="main", xml_lang="ur-Arab")
    main_title.text = volume_info['title_ur']
    
    sub_title = etree.SubElement(title_stmt, f"{TEI}title", type="sub", xml_lang="en")
    sub_title.text = f"A Digital Critical Edition of {volume_info['title_en']}"
    
    author = etree.SubElement(title_stmt, f"{TEI}author", xml_id="dagh")
    author_name_ur = etree.SubElement(author, f"{TEI}persName", xml_lang="ur-Arab")
    author_name_ur.text = 'نواب سید محمد داغ خان دہلویؔ'
    author_name_en = etree.SubElement(author, f"{TEI}persName", xml_lang="en")
    author_name_en.text = 'Nawab Syed Muhammad Dagh Khan Dehlvi (1831-1905)'
    
    # Add editor/OCR processor
    ocr_processor = etree.SubElement(title_stmt, f"{TEI}respStmt", xml_id="ocr-processor")
    resp = etree.SubElement(ocr_processor, f"{TEI}resp", xml_lang="en")
    resp.text = 'Human verification and TEI conversion'
    # Add actual editor name when known
    
    # editionStmt
    edition_stmt = etree.SubElement(file_desc, f"{TEI}editionStmt")
    edition = etree.SubElement(edition_stmt, f"{TEI}edition", xml_lang="en")
    edition.text = 'TEI-P5 Digital Critical Edition converted from human-verified PAGE-XML'
    
    # publicationStmt
    pub_stmt = etree.SubElement(file_desc, f"{TEI}publicationStmt")
    publisher = etree.SubElement(pub_stmt, f"{TEI}publisher", xml_lang="en")
    publisher.text = 'nusakh (نسخ) Digital Editions Project'
    date = etree.SubElement(pub_stmt, f"{TEI}date", when=datetime.now().strftime("%Y"))
    date.text = datetime.now().strftime("%Y")
    availability = etree.SubElement(pub_stmt, f"{TEI}availability", status="free")
    licence = etree.SubElement(availability, f"{TEI}licence", 
                               target="https://creativecommons.org/publicdomain/mark/1.0/",
                               xml_lang="en")
    licence.text = 'Original poetry is in the public domain. TEI encoding is CC0 1.0.'
    
    # sourceDesc
    source_desc = etree.SubElement(file_desc, f"{TEI}sourceDesc")
    
    # Add bibliographic description
    bibl = etree.SubElement(source_desc, f"{TEI}bibl", xml_lang="en")
    title = etree.SubElement(bibl, f"{TEI}title")
    title.text = source_metadata.get('title', f'Dagh Dehlvi Kulliyat Volume {volume}')
    
    if source_metadata.get('publisher'):
        pub = etree.SubElement(bibl, f"{TEI}publisher")
        pub.text = source_metadata['publisher']
    
    if source_metadata.get('year'):
        date = etree.SubElement(bibl, f"{TEI}date")
        date.text = source_metadata['year']
    
    note = etree.SubElement(bibl, f"{TEI}note", xml_lang="en")
    note.text = 'Text verified by human transcribers via eScriptorium. No LLM auto-correction applied.'
    
    # encodingDesc
    encoding_desc = etree.SubElement(file_desc, f"{TEI}encodingDesc")
    project_desc = etree.SubElement(encoding_desc, f"{TEI}projectDesc")
    p = etree.SubElement(project_desc, f"{TEI}p", xml_lang="en")
    p.text = 'Deterministic conversion from human-verified PAGE-XML to TEI-P5. All Urdu text manually verified in eScriptorium before conversion.'
    
    editorial_decl = etree.SubElement(encoding_desc, f"{TEI}editorialDecl")
    norm = etree.SubElement(editorial_decl, f"{TEI}normalization", method="silent")
    p2 = etree.SubElement(norm, f"{TEI}p", xml_lang="en")
    p2.text = 'Urdu Unicode preserved verbatim: diacritics (aerab), ZWNJ (U+200C), Perso-Arabic characters (ک, ی, ے) maintained as in verified PAGE-XML.'
    
    profile_desc = etree.SubElement(tei_header, f"{TEI}profileDesc")
    lang_usage = etree.SubElement(profile_desc, f"{TEI}langUsage")
    lang = etree.SubElement(lang_usage, f"{TEI}language", ident="ur-Arab")
    lang.text = 'Urdu in Perso-Arabic (Nastaliq) script — primary language of poetry'
    
    # revisionDesc
    revision_desc = etree.SubElement(tei_header, f"{TEI}revisionDesc")
    change = etree.SubElement(revision_desc, f"{TEI}change", when=datetime.now().strftime("%Y-%m-%d"))
    change.text = f'Initial TEI-P5 conversion from verified PAGE-XML ({page_count} pages, {line_count} lines)'
    
    return tei_header


def page_to_tei_div(page_data, page_index):
    """
    Convert a single PAGE-XML page to TEI <div> element.
    
    Args:
        page_data: Dict from parse_page_xml()
        page_index: Page number/index
    
    Returns:
        TEI div element with page content
    """
    # Create div for this page
    div = etree.Element(f"{TEI}div", type="page", xml_id=f"dagh-p{page_index:04d}")
    
    # Add pb (page break) with provenance
    pb = etree.SubElement(div, f"{TEI}pb", 
                         n=str(page_index),
                         xml_id=f"dagh-p{page_index:04d}")
    
    if page_data.get('image_filename'):
        pb.set('facs', page_data['image_filename'])
    
    # Add lines
    for line_idx, line_data in enumerate(page_data['lines'], 1):
        lb = etree.SubElement(div, f"{TEI}lb", 
                             n=str(line_idx),
                             xml_id=f"dagh-p{page_index:04d}-l{line_idx:03d}")
        
        # Add coordinates if available
        if line_data.get('coords'):
            lb.set('coords', line_data['coords'])
        
        # Add text content
        if line_data['text']:
            lb.text = line_data['text']
        
        # Add confidence if available
        if line_data.get('confidence'):
            lb.set('confidence', line_data['confidence'])
    
    return div


def build_tei_document(volume, xml_files, output_path, source_metadata):
    """
    Build complete TEI-P5 document from PAGE-XML files.
    
    Args:
        volume: Volume identifier
        xml_files: List of PAGE-XML file paths
        output_path: Output TEI file path
        source_metadata: Edition metadata
    
    Returns:
        Output file path if successful
    """
    print_info(f"Building TEI-P5 document for {volume}")
    print(f"  Input files: {len(xml_files)}")
    print(f"  Output: {output_path}")
    
    # Parse all PAGE-XML files
    pages_data = []
    total_lines = 0
    
    for xml_file in xml_files:
        print_info(f"  Processing: {xml_file.name}")
        page_data = parse_page_xml(xml_file)
        
        if page_data and page_data['lines']:
            pages_data.append(page_data)
            total_lines += len(page_data['lines'])
        else:
            print_warning(f"    No text lines found in {xml_file.name}")
    
    if not pages_data:
        print_error("No valid pages found. Aborting.")
        return None
    
    print_success(f"Parsed {len(pages_data)} pages, {total_lines} lines")
    
    # Create root TEI element
    root = etree.Element(f"{TEI}TEI", xmlns=TEI_NS, xml_lang="ur-Arab")
    
    # Add header
    tei_header = create_tei_header(volume, len(pages_data), total_lines, source_metadata)
    root.append(tei_header)
    
    # Add text body
    text = etree.Element(f"{TEI}text")
    body = etree.SubElement(text, f"{TEI}body")
    
    # Main division for the volume
    main_div = etree.SubElement(body, f"{TEI}div", 
                               type="volume",
                               xml_id=f"dagh-{volume}")
    
    head = etree.SubElement(main_div, f"{TEI}head")
    head.text = source_metadata.get('title', f'Dagh Dehlvi Volume {volume}')
    
    # Add each page
    for page_idx, page_data in enumerate(pages_data, 1):
        page_div = page_to_tei_div(page_data, page_idx)
        main_div.append(page_div)
    
    text.append(body)
    root.append(text)
    
    # Create tree and write
    tree = etree.ElementTree(root)
    
    # Ensure output directory exists
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Write with proper XML declaration and indentation
    etree.indent(tree, space="  ")
    tree.write(str(output_path), 
               encoding='UTF-8', 
               xml_declaration=True, 
               pretty_print=True)
    
    print_success(f"TEI-P5 document written: {output_path}")
    print(f"  Pages: {len(pages_data)}")
    print(f"  Lines: {total_lines}")
    print(f"  Size: {output_path.stat().st_size / (1024*1024):.1f} MB")
    
    return output_path


def main():
    parser = argparse.ArgumentParser(
        description='Convert human-verified PAGE-XML to TEI-P5',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s --volume vol1 --output corpora/dagh/tei/kulliyat-e-dagh-vol1.xml
  %(prog)s --volume vol2 --output corpora/dagh/tei/kulliyat-e-dagh-vol2.xml

Workflow:
  1. Verify PAGE-XML in eScriptorium
  2. Export to corpora/dagh/verified_xml/
  3. Run this converter
  4. Validate output: python3 scripts/validate_tei.py
        """
    )
    
    parser.add_argument(
        '--volume', '-v',
        required=True,
        choices=['vol1', 'vol2'],
        help='Volume to convert (vol1 or vol2)'
    )
    
    parser.add_argument(
        '--output', '-o',
        required=True,
        help='Output TEI-P5 file path'
    )
    
    parser.add_argument(
        '--input-dir', '-i',
        default='corpora/dagh/verified_xml',
        help='Input directory with verified PAGE-XML (default: corpora/dagh/verified_xml)'
    )
    
    parser.add_argument(
        '--metadata', '-m',
        help='JSON file with edition metadata (title, publisher, year)'
    )
    
    args = parser.parse_args()
    
    # Load metadata if provided
    source_metadata = {}
    if args.metadata:
        try:
            with open(args.metadata, 'r', encoding='utf-8') as f:
                source_metadata = json.load(f)
        except Exception as e:
            print_error(f"Failed to load metadata: {e}")
            sys.exit(1)
    else:
        # Default metadata
        source_metadata = {
            'title': f'Dagh Dehlvi Kulliyat Volume {args.volume.replace("vol", "")}',
            'publisher': 'nusakh Digital Editions',
            'year': str(datetime.now().year)
        }
    
    # Find verified XML files
    xml_files = find_verified_xml_files(args.volume, args.input_dir)
    
    if not xml_files:
        print_error(f"No verified PAGE-XML files found for {args.volume}")
        print(f"  Please verify pages in eScriptorium and export to: {args.input_dir}")
        sys.exit(1)
    
    # Build TEI document
    output_path = build_tei_document(
        volume=args.volume,
        xml_files=xml_files,
        output_path=args.output,
        source_metadata=source_metadata
    )
    
    if output_path:
        print("\n✅ Conversion complete!")
        print(f"\nNext steps:")
        print(f"  1. Validate: python3 scripts/validate_tei.py")
        print(f"  2. Review output: {output_path}")
        print(f"  3. Check for QA flags: python3 scripts/ocr/flag_suspect_lines.py")
        sys.exit(0)
    else:
        sys.exit(1)


if __name__ == '__main__':
    main()
