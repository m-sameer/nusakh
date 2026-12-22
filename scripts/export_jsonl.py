#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deterministic JSONL Exporter for TEI-P5 Urdu Poetry Corpora

FIXED VERSION (v1.0.0):
- Excludes <l> elements with <note> ancestors (editorial footnotes)
- Uses compact source URLs (repo-relative paths)
- Compact JSON output (ensure_ascii=False, minimal separators)

Extracts all <l> (line) elements from TEI-P5 XML files into JSONL format.
Handles inline editorial markup (<note>, <app>/<lem>/<rdg>) correctly:
- Excludes all <note> subtrees completely (preserving tail text)
- Inside <app>, includes only <lem> text, excludes <rdg> and <note>
- Preserves <seg> and <foreign> inner text verbatim
- Collapses redundant ASCII spaces from excised inline markup
- Never modifies ZWNJ (U+200C), diacritics, or Perso-Arabic characters

Usage:
    python export_jsonl.py [--update-manifest] [--check]
"""

import os
import sys
import json
import hashlib
import re
import argparse
from pathlib import Path
from collections import defaultdict
from lxml import etree

# Base paths
SCRIPT_DIR = Path(__file__).parent
PROJECT_ROOT = SCRIPT_DIR.parent
CORPORA_DIR = PROJECT_ROOT / "corpora"
MANIFEST_PATH = PROJECT_ROOT / "manifest.json"

NS = {"tei": "http://www.tei-c.org/ns/1.0"}
DEFAULT_NS = "http://www.tei-c.org/ns/1.0"

# Upstream base URLs for compact paths
UPSTREAM_BASE_URLS = {
    'kulliyat-e-ghalib': 'https://github.com/saadatm/ghalib/blob/03fcabc61d8b00dc7415aeaddc009957688e4f8c',
}


def clean_text_from_element(elem, exclude_tags=None):
    """
    Extract text from an element while excluding specific child tags.
    
    Critical rules:
    - Exclude all <note> subtrees completely (but keep their tail text)
    - Inside <app>, include only <lem> text, exclude <rdg> and <note>
    - Preserve <seg> and <foreign> inner text verbatim
    - Collapse redundant ASCII spaces introduced by excised inline markup
    - Never touch ZWNJ, diacritics, or Perso-Arabic characters
    """
    if exclude_tags is None:
        exclude_tags = {'note', 'rdg'}
    
    text_parts = []
    
    if elem.text:
        text_parts.append(elem.text)
    
    for child in elem:
        child_tag = etree.QName(child.tag).localname
        
        if child_tag in exclude_tags:
            if child.tail:
                text_parts.append(child.tail)
        elif child_tag == 'app':
            lem = child.find(f'.//{{{DEFAULT_NS}}}lem')
            if lem is not None:
                lem_text = clean_text_from_element(lem, exclude_tags)
                text_parts.append(lem_text)
            if child.tail:
                text_parts.append(child.tail)
        else:
            child_text = clean_text_from_element(child, exclude_tags)
            text_parts.append(child_text)
    
    result = ''.join(text_parts)
    result = re.sub(r'[ ]{2,}', ' ', result)
    return result.strip()


def has_note_ancestor(elem):
    """Check if element has a <note> ancestor. CRITICAL: excludes footnote verses."""
    parent = elem.getparent()
    while parent is not None:
        if etree.QName(parent.tag).localname == 'note':
            return True
        parent = parent.getparent()
    return None


def get_section_info(line_elem):
    """Extract section/diwan/genre/radif information for a line element."""
    info = {
        'section': None, 'section_head': None,
        'diwan': None, 'diwan_head': None,
        'genre': None, 'radif': None
    }
    
    parent = line_elem.getparent()
    while parent is not None:
        if etree.QName(parent.tag).localname == 'div':
            div_type = parent.get('type')
            div_id = parent.get('{http://www.w3.org/XML/1998/namespace}id')
            
            if div_type in ('section', 'diwan') and not info['section']:
                info['section'] = div_id
                head = parent.find(f'.//{{{DEFAULT_NS}}}head')
                if head is not None and head.text:
                    info['section_head'] = clean_text_from_element(head, {'note'})
            
            if div_type == 'diwan' and not info['diwan']:
                info['diwan'] = div_id
                head = parent.find(f'.//{{{DEFAULT_NS}}}head')
                if head is not None and head.text:
                    info['diwan_head'] = clean_text_from_element(head, {'note'})
            
            if div_type == 'genre' and not info['genre']:
                info['genre'] = div_id or parent.get('subtype')
            
            if div_type == 'radif' and not info['radif']:
                info['radif'] = parent.get('n')
        
        parent = parent.getparent()
    
    return info


def get_poem_info(line_elem):
    """Extract poem information. Handles multiple poem types."""
    info = {'poem_id': None, 'poem_title': None}
    poem_types = {'poem', 'ghazal', 'qasida', 'rubai', 'qita', 'masnavi', 'marsia'}
    
    parent = line_elem.getparent()
    while parent is not None:
        if etree.QName(parent.tag).localname == 'div' and parent.get('type') in poem_types:
            info['poem_id'] = parent.get('{http://www.w3.org/XML/1998/namespace}id')
            head = parent.find(f'.//{{{DEFAULT_NS}}}head')
            if head is not None:
                info['poem_title'] = clean_text_from_element(head, {'note'})
            break
        parent = parent.getparent()
    
    return info


def get_couplet_info(line_elem):
    """Extract couplet (<lg>) information for a line element."""
    info = {'couplet_id': None, 'couplet_n': None}
    
    parent = line_elem.getparent()
    while parent is not None:
        if etree.QName(parent.tag).localname == 'lg':
            lg_type = parent.get('type')
            if lg_type == 'couplet':
                info['couplet_id'] = parent.get('{http://www.w3.org/XML/1998/namespace}id')
                info['couplet_n'] = parent.get('n')
                break
        parent = parent.getparent()
    
    return info


def get_lang(line_elem):
    """Get inherited xml:lang attribute."""
    parent = line_elem
    while parent is not None:
        lang = parent.get('{http://www.w3.org/XML/1998/namespace}lang')
        if lang:
            return lang
        parent = parent.getparent()
    return 'ur-Arab'


def get_source(line_elem, corpus_id):
    """Get @source attribute, converted to compact relative path if possible."""
    source = None
    parent = line_elem
    while parent is not None:
        source = parent.get('source')
        if source:
            break
        parent = parent.getparent()
    
    if not source:
        return None
    
    # Convert full upstream URL to compact relative path
    base_url = UPSTREAM_BASE_URLS.get(corpus_id)
    if base_url and source.startswith(base_url):
        return source.replace(base_url + '/', '')
    
    return source


def extract_variants(line_elem):
    """Extract variant readings from <app>/<rdg> elements."""
    variants = []
    for app in line_elem.findall(f'.//{{{DEFAULT_NS}}}app'):
        for rdg in app.findall(f'.//{{{DEFAULT_NS}}}rdg'):
            wit = rdg.get('wit', '')
            rdg_text = clean_text_from_element(rdg, {'note'})
            if rdg_text:
                variants.append({'wit': wit, 'text': rdg_text})
    return variants


def has_apparatus(line_elem):
    """Check if line contains <app> or <note> elements."""
    has_app = line_elem.find(f'.//{{{DEFAULT_NS}}}app') is not None
    has_note = line_elem.find(f'.//{{{DEFAULT_NS}}}note') is not None
    return has_app or has_note


def process_tei_file(tei_path, corpus_id):
    """
    Process a TEI-P5 XML file and extract all lines as JSONL records.
    
    CRITICAL FIXES:
    - Excludes <l> elements with <note> ancestors (editorial footnotes)
    - Uses compact source URLs
    """
    print(f"Processing: {tei_path}")
    
    parser = etree.XMLParser(encoding='UTF-8', recover=True)
    tree = etree.parse(str(tei_path), parser)
    root = tree.getroot()
    
    records = []
    excluded_note_lines = 0
    
    for line in root.findall(f'.//{{{DEFAULT_NS}}}l'):
        # CRITICAL: Exclude lines inside <note> elements (editorial footnotes)
        if has_note_ancestor(line):
            excluded_note_lines += 1
            continue
        
        line_id = line.get('{http://www.w3.org/XML/1998/namespace}id')
        line_n = line.get('n', '')
        text = clean_text_from_element(line, {'note', 'rdg'})
        
        if not text:
            continue
        
        section_info = get_section_info(line)
        poem_info = get_poem_info(line)
        couplet_info = get_couplet_info(line)
        
        record = {
            'corpus_id': corpus_id,
            'xml_id': line_id,
            'section': section_info['section'],
            'section_head': section_info['section_head'],
            'diwan': section_info['diwan'],
            'diwan_head': section_info['diwan_head'],
            'genre': section_info['genre'],
            'radif': section_info['radif'],
            'poem_id': poem_info['poem_id'],
            'poem_title': poem_info['poem_title'],
            'couplet_id': couplet_info['couplet_id'],
            'couplet_n': couplet_info['couplet_n'],
            'line_n': line_n,
            'lang': get_lang(line),
            'text': text,
            'has_apparatus': has_apparatus(line),
            'variants': extract_variants(line),
            'source': get_source(line, corpus_id)
        }
        
        records.append(record)
    
    print(f"  Extracted {len(records)} lines (excluded {excluded_note_lines} note lines)")
    return records


def compute_sha256(file_path):
    """Compute SHA-256 checksum of a file."""
    sha256_hash = hashlib.sha256()
    with open(file_path, 'rb') as f:
        for chunk in iter(lambda: f.read(4096), b''):
            sha256_hash.update(chunk)
    return sha256_hash.hexdigest()


def count_poems_couplets(tei_path):
    """
    Count poems and couplets in a TEI file.
    
    FIXES:
    - Counts all poem types (ghazal, qasida, rubai, qita, etc.)
    - Only counts leaf <lg type="couplet"> (not nested wrappers)
    - Excludes lines inside <note> elements
    """
    parser = etree.XMLParser(encoding='UTF-8', recover=True)
    tree = etree.parse(str(tei_path), parser)
    
    # Count all poem types
    poems = len(tree.findall(f'.//{{{DEFAULT_NS}}}div[@type="poem"]'))
    poems += len(tree.findall(f'.//{{{DEFAULT_NS}}}div[@type="ghazal"]'))
    poems += len(tree.findall(f'.//{{{DEFAULT_NS}}}div[@type="qasida"]'))
    poems += len(tree.findall(f'.//{{{DEFAULT_NS}}}div[@type="rubai"]'))
    poems += len(tree.findall(f'.//{{{DEFAULT_NS}}}div[@type="qita"]'))
    
    # Count only leaf couplets (not nested lg wrappers)
    couplets = 0
    for lg in tree.findall(f'.//{{{DEFAULT_NS}}}lg[@type="couplet"]'):
        child_lgs = lg.findall(f'.//{{{DEFAULT_NS}}}lg')
        if not child_lgs:
            couplets += 1
    
    # Count lines excluding those in notes
    lines = 0
    for line in tree.findall(f'.//{{{DEFAULT_NS}}}l'):
        if not has_note_ancestor(line):
            lines += 1
    
    return {'poems': poems, 'couplets': couplets, 'lines': lines}


def update_manifest():
    """Update manifest.json with current file checksums and counts."""
    print("=" * 80)
    print("UPDATING MANIFEST")
    print("=" * 80)
    
    manifest = {
        'schema_version': '1.0',
        'release': '1.0.0',
        'corpora': {}
    }
    
    # Process Ghalib
    ghalib_tei = CORPORA_DIR / 'ghalib' / 'tei' / 'kulliyat-e-ghalib.xml'
    ghalib_jsonl = CORPORA_DIR / 'ghalib' / 'derived' / 'kulliyat-e-ghalib.jsonl'
    
    if ghalib_tei.exists():
        ghalib_counts = count_poems_couplets(ghalib_tei)
        manifest['corpora']['ghalib'] = {
            'corpus_id': 'kulliyat-e-ghalib',
            'tei_path': str(ghalib_tei.relative_to(PROJECT_ROOT)),
            'jsonl_path': str(ghalib_jsonl.relative_to(PROJECT_ROOT)),
            'tei_sha256': compute_sha256(ghalib_tei),
            'counts': ghalib_counts,
            'upstream_base_url': UPSTREAM_BASE_URLS.get('kulliyat-e-ghalib')
        }
        print(f"Ghalib: {ghalib_counts['poems']} poems, {ghalib_counts['couplets']} couplets, {ghalib_counts['lines']} lines")
    
    # Process Iqbal
    iqbal_tei = CORPORA_DIR / 'iqbal' / 'tei' / 'kulliyat-e-iqbal.xml'
    iqbal_jsonl = CORPORA_DIR / 'iqbal' / 'derived' / 'kulliyat-e-iqbal.jsonl'
    
    if iqbal_tei.exists():
        iqbal_counts = count_poems_couplets(iqbal_tei)
        manifest['corpora']['iqbal'] = {
            'corpus_id': 'kulliyat-e-iqbal',
            'tei_path': str(iqbal_tei.relative_to(PROJECT_ROOT)),
            'jsonl_path': str(iqbal_jsonl.relative_to(PROJECT_ROOT)),
            'tei_sha256': compute_sha256(iqbal_tei),
            'counts': iqbal_counts
        }
        print(f"Iqbal: {iqbal_counts['poems']} poems, {iqbal_counts['couplets']} couplets, {iqbal_counts['lines']} lines")
    
    # Update JSONL checksums if they exist
    for corpus_key in ['ghalib', 'iqbal']:
        jsonl_path = CORPORA_DIR / corpus_key / 'derived' / f'kulliyat-e-{corpus_key}.jsonl'
        if jsonl_path.exists():
            manifest['corpora'][corpus_key]['jsonl_sha256'] = compute_sha256(jsonl_path)
    
    # Write manifest
    with open(MANIFEST_PATH, 'w', encoding='utf-8') as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    
    print(f"\nManifest written to: {MANIFEST_PATH}")
    return manifest


def export_all_corpora():
    """Export all corpora to JSONL format with optimizations."""
    print("=" * 80)
    print("JSONL EXPORTER - TEI-P5 Urdu Poetry Corpora (v1.0.0)")
    print("=" * 80)
    
    total_records = 0
    
    # Process Ghalib
    ghalib_tei = CORPORA_DIR / 'ghalib' / 'tei' / 'kulliyat-e-ghalib.xml'
    ghalib_jsonl = CORPORA_DIR / 'ghalib' / 'derived' / 'kulliyat-e-ghalib.jsonl'
    
    if ghalib_tei.exists():
        ghalib_jsonl.parent.mkdir(parents=True, exist_ok=True)
        records = process_tei_file(ghalib_tei, 'kulliyat-e-ghalib')
        
        # OPTIMIZATION: Compact JSON (ensure_ascii=False, minimal separators)
        with open(ghalib_jsonl, 'w', encoding='utf-8') as f:
            for record in records:
                f.write(json.dumps(record, ensure_ascii=False, separators=(',', ':')) + '\n')
        
        print(f"  Written: {ghalib_jsonl}")
        total_records += len(records)
    
    # Process Iqbal
    iqbal_tei = CORPORA_DIR / 'iqbal' / 'tei' / 'kulliyat-e-iqbal.xml'
    iqbal_jsonl = CORPORA_DIR / 'iqbal' / 'derived' / 'kulliyat-e-iqbal.jsonl'
    
    if iqbal_tei.exists():
        iqbal_jsonl.parent.mkdir(parents=True, exist_ok=True)
        records = process_tei_file(iqbal_tei, 'kulliyat-e-iqbal')
        
        with open(iqbal_jsonl, 'w', encoding='utf-8') as f:
            for record in records:
                f.write(json.dumps(record, ensure_ascii=False, separators=(',', ':')) + '\n')
        
        print(f"  Written: {iqbal_jsonl}")
        total_records += len(records)
    
    print(f"\nTotal records exported: {total_records}")
    return total_records


def check_determinism():
    """Check that JSONL export is deterministic by re-exporting and comparing."""
    print("=" * 80)
    print("CHECKING DETERMINISM")
    print("=" * 80)
    
    errors = []
    
    for corpus_key in ['ghalib', 'iqbal']:
        tei_path = CORPORA_DIR / corpus_key / 'tei' / f'kulliyat-e-{corpus_key}.xml'
        jsonl_path = CORPORA_DIR / corpus_key / 'derived' / f'kulliyat-e-{corpus_key}.jsonl'
        
        if not tei_path.exists() or not jsonl_path.exists():
            continue
        
        records = process_tei_file(tei_path, f'kulliyat-e-{corpus_key}')
        
        with open(jsonl_path, 'r', encoding='utf-8') as f:
            existing_lines = f.readlines()
        
        new_lines = [json.dumps(r, ensure_ascii=False, separators=(',', ':')) + '\n' for r in records]
        
        if len(existing_lines) != len(new_lines):
            errors.append(f"{corpus_key}: Line count mismatch (existing={len(existing_lines)}, new={len(new_lines)})")
        else:
            for i, (old, new) in enumerate(zip(existing_lines, new_lines)):
                if old != new:
                    errors.append(f"{corpus_key}: Line {i+1} differs")
                    break
    
    if errors:
        print("❌ DETERMINISM CHECK FAILED:")
        for err in errors:
            print(f"  - {err}")
        return False
    else:
        print("✅ Export is deterministic")
        return True


def main():
    parser = argparse.ArgumentParser(description='TEI-P5 to JSONL Exporter (v1.0.0)')
    parser.add_argument('--update-manifest', action='store_true',
                        help='Update manifest.json with checksums and counts')
    parser.add_argument('--check', action='store_true',
                        help='Check export determinism')
    args = parser.parse_args()
    
    if args.check:
        success = check_determinism()
        sys.exit(0 if success else 1)
    
    export_all_corpora()
    
    if args.update_manifest:
        update_manifest()
    
    print("\n✅ Export complete")
    sys.exit(0)


if __name__ == '__main__':
    main()
