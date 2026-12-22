#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TEI-P5 Validation & Integrity Suite for Urdu Poetry Corpora

Validates:
1. XML well-formedness and TEI-P5 namespace
2. TEI-P5 RelaxNG schema check (if schema available)
3. Structural and ID integrity (no duplicate IDs, no broken references)
4. Metadata and checksum verification (.zenodo.json, CITATION.cff, manifest.json)
5. JSONL record count matches <l> count in TEI

Usage:
    python validate_tei.py [--schema <path-to-tei_all.rng>]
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
ZENODO_PATH = PROJECT_ROOT / ".zenodo.json"
CITATION_PATH = PROJECT_ROOT / "CITATION.cff"

# Dagh corpus paths (new)
DAGH_VERIFIED_XML = PROJECT_ROOT / "corpora" / "dagh" / "verified_xml"
DAGH_TEI_DIR = PROJECT_ROOT / "corpora" / "dagh" / "tei"

NS = {"tei": "http://www.tei-c.org/ns/1.0"}
DEFAULT_NS = "http://www.tei-c.org/ns/1.0"
TEI_NS = "http://www.tei-c.org/ns/1.0"


class ValidationError(Exception):
    """Custom exception for validation errors."""
    pass


def compute_sha256(file_path):
    """Compute SHA-256 checksum of a file."""
    sha256_hash = hashlib.sha256()
    with open(file_path, 'rb') as f:
        for chunk in iter(lambda: f.read(4096), b''):
            sha256_hash.update(chunk)
    return sha256_hash.hexdigest()


def validate_xml_wellformedness(tei_path):
    """Test 1: Validate XML well-formedness and TEI-P5 namespace."""
    print("\n" + "=" * 80)
    print("TEST 1: XML Well-formedness & TEI-P5 Namespace")
    print("=" * 80)
    
    errors = []
    
    try:
        parser = etree.XMLParser(encoding='UTF-8', recover=False)
        tree = etree.parse(str(tei_path), parser)
        root = tree.getroot()
        
        # Check root element
        root_tag = etree.QName(root.tag).localname
        root_ns = etree.QName(root.tag).namespace
        
        if root_tag != 'TEI':
            errors.append(f"Root element is '{root_tag}', expected 'TEI'")
        
        if root_ns != TEI_NS:
            errors.append(f"Root namespace is '{root_ns}', expected '{TEI_NS}'")
        
        # Check for required children
        children = [etree.QName(c.tag).localname for c in root]
        
        if 'teiHeader' not in children:
            errors.append("Missing <teiHeader> element")
        
        if 'text' not in children:
            errors.append("Missing <text> element")
        
        if errors:
            print("❌ VALIDATION FAILED")
            for err in errors:
                print(f"  - {err}")
            return False, errors
        else:
            print(f"✅ XML well-formed, TEI-P5 namespace valid")
            print(f"   Root: <{root_tag}> xmlns=\"{root_ns}\"")
            return True, []
    
    except etree.XMLSyntaxError as e:
        errors.append(f"XML syntax error: {e}")
        print("❌ XML NOT WELL-FORMED")
        for err in errors:
            print(f"  - {err}")
        return False, errors
    except Exception as e:
        errors.append(f"Parse error: {e}")
        print("❌ PARSE FAILED")
        for err in errors:
            print(f"  - {err}")
        return False, errors


def validate_relaxng(tei_path, schema_path):
    """Test 2: Validate against TEI-P5 RelaxNG schema."""
    print("\n" + "=" * 80)
    print("TEST 2: TEI-P5 RelaxNG Schema Validation")
    print("=" * 80)
    
    if not schema_path.exists():
        print(f"⚠️  Schema file not found: {schema_path}")
        print("   Skipping RelaxNG validation (run with --schema <path> to enable)")
        return True, []
    
    errors = []
    
    try:
        # Parse schema
        relaxng_doc = etree.parse(str(schema_path))
        relaxng = etree.RelaxNG(relaxng_doc)
        
        # Parse TEI
        parser = etree.XMLParser(encoding='UTF-8', recover=False)
        tei_tree = etree.parse(str(tei_path), parser)
        
        # Validate
        if relaxng.validate(tei_tree):
            print("✅ TEI-P5 RelaxNG schema validation passed")
            return True, []
        else:
            errors = [str(e) for e in relaxng.error_log]
            print("❌ SCHEMA VALIDATION FAILED")
            for err in errors[:10]:  # Show first 10 errors
                print(f"  - {err}")
            if len(errors) > 10:
                print(f"  ... and {len(errors) - 10} more errors")
            return False, errors
    
    except Exception as e:
        errors.append(f"Schema validation error: {e}")
        print("❌ SCHEMA VALIDATION FAILED")
        for err in errors:
            print(f"  - {err}")
        return False, errors


def validate_id_integrity(tei_path):
    """Test 3: Validate XML ID uniqueness and reference integrity."""
    print("\n" + "=" * 80)
    print("TEST 3: XML ID Uniqueness & Reference Integrity")
    print("=" * 80)
    
    parser = etree.XMLParser(encoding='UTF-8', recover=True)
    tree = etree.parse(str(tei_path), parser)
    root = tree.getroot()
    
    errors = []
    
    # Collect all xml:id values
    all_ids = {}
    duplicate_ids = []
    
    for elem in root.iter():
        xml_id = elem.get('{http://www.w3.org/XML/1998/namespace}id')
        if xml_id:
            if xml_id in all_ids:
                duplicate_ids.append(xml_id)
            else:
                all_ids[xml_id] = elem
    
    if duplicate_ids:
        errors.append(f"Duplicate xml:id values found: {duplicate_ids[:10]}...")
        print(f"❌ Found {len(duplicate_ids)} duplicate xml:id values")
    else:
        print(f"✅ All {len(all_ids)} xml:id values are unique")
    
    # Check for broken local references (#id)
    broken_refs = []
    ref_attrs = ['target', 'wit', 'resp', 'corresp', 'sameAs', 'next', 'prev']
    
    for elem in root.iter():
        for attr in ref_attrs:
            value = elem.get(attr)
            if value:
                # Handle space-separated lists of references
                for ref in value.split():
                    if ref.startswith('#'):
                        ref_id = ref[1:]
                        if ref_id not in all_ids:
                            broken_refs.append({
                                'elem': etree.QName(elem.tag).localname,
                                'attr': attr,
                                'ref': ref,
                                'id': elem.get('{http://www.w3.org/XML/1998/namespace}id', 'unknown')
                            })
    
    if broken_refs:
        errors.append(f"Found {len(broken_refs)} broken local references")
        print(f"❌ Found {len(broken_refs)} broken #... references")
        for ref in broken_refs[:5]:
            print(f"  - {ref['elem']}[{ref['id']}] @{ref['attr']}=\"{ref['ref']}\"")
        if len(broken_refs) > 5:
            print(f"  ... and {len(broken_refs) - 5} more")
    else:
        print("✅ All local #... references resolve to existing xml:id")
    
    return len(errors) == 0, errors


def clean_text_for_validation(elem):
    """Clean text from element, excluding notes and rdg (same as exporter)."""
    text_parts = []
    if elem.text:
        text_parts.append(elem.text)
    for child in elem:
        child_tag = etree.QName(child.tag).localname
        if child_tag in ('note', 'rdg'):
            if child.tail:
                text_parts.append(child.tail)
        elif child_tag == 'app':
            lem = child.find(f'.//{{{DEFAULT_NS}}}lem')
            if lem is not None:
                text_parts.append(clean_text_for_validation(lem))
            if child.tail:
                text_parts.append(child.tail)
        else:
            text_parts.append(clean_text_for_validation(child))
    result = ''.join(text_parts)
    result = re.sub(r'[ ]{2,}', ' ', result)
    return result.strip()


def validate_line_counts(tei_path, jsonl_path):
    """Test 4: Validate JSONL record count matches primary <l> count in TEI.
    
    CRITICAL: Excludes lines inside <note> elements (editorial footnotes).
    """
    print("\n" + "=" * 80)
    print("TEST 4: TEI Line Count vs JSONL Record Count")
    print("=" * 80)
    
    errors = []
    
    # Count <l> elements in TEI
    parser = etree.XMLParser(encoding='UTF-8', recover=True)
    tree = etree.parse(str(tei_path), parser)
    tei_line_count = len(tree.findall(f'.//{{{DEFAULT_NS}}}l'))
    
    # Count lines in <note> (editorial footnotes - should be excluded)
    tei_note_lines = 0
    for line in tree.findall(f'.//{{{DEFAULT_NS}}}l'):
        parent = line.getparent()
        in_note = False
        while parent is not None:
            if etree.QName(parent.tag).localname == 'note':
                in_note = True
                break
            parent = parent.getparent()
        if in_note:
            tei_note_lines += 1
    
    # Count non-empty primary lines (excluding note lines, same as exporter)
    tei_primary_lines = 0
    empty_line_ids = []
    for line in tree.findall(f'.//{{{DEFAULT_NS}}}l'):
        # Skip lines in notes
        parent = line.getparent()
        in_note = False
        while parent is not None:
            if etree.QName(parent.tag).localname == 'note':
                in_note = True
                break
            parent = parent.getparent()
        if in_note:
            continue
        
        text = clean_text_for_validation(line)
        if text:
            tei_primary_lines += 1
        else:
            line_id = line.get('{http://www.w3.org/XML/1998/namespace}id', 'unknown')
            empty_line_ids.append(line_id)
    
    # Count JSONL records
    jsonl_record_count = 0
    if jsonl_path.exists():
        with open(jsonl_path, 'r', encoding='utf-8') as f:
            jsonl_record_count = sum(1 for _ in f)
    
    print(f"TEI total <l> elements: {tei_line_count}")
    print(f"TEI <l> in <note> (excluded): {tei_note_lines}")
    print(f"TEI primary <l> (non-empty): {tei_primary_lines}")
    print(f"TEI empty primary <l>: {len(empty_line_ids)}")
    print(f"JSONL records: {jsonl_record_count}")
    
    # JSONL should match primary non-empty lines exactly
    if tei_primary_lines != jsonl_record_count:
        errors.append(f"Line count mismatch: TEI primary={tei_primary_lines}, JSONL={jsonl_record_count}")
        print(f"❌ Line count mismatch")
    else:
        print("✅ Line counts match exactly")
    
    return len(errors) == 0, errors


def validate_line_text_nonempty(tei_path):
    """Test 5: Report <l> elements that contain only notes (no verse text)."""
    print("\n" + "=" * 80)
    print("TEST 5: Lines With Only Notes (No Verse Text)")
    print("=" * 80)
    
    parser = etree.XMLParser(encoding='UTF-8', recover=True)
    tree = etree.parse(str(tei_path), parser)
    
    empty_lines = []
    for i, line in enumerate(tree.findall(f'.//{{{DEFAULT_NS}}}l')):
        text = clean_text_for_validation(line)
        if not text:
            line_id = line.get('{http://www.w3.org/XML/1998/namespace}id', f'line-{i+1}')
            empty_lines.append(line_id)
    
    if empty_lines:
        print(f"⚠️  Found {len(empty_lines)} <l> elements with notes only (no verse text)")
        print(f"   These are excluded from JSONL export (expected behavior)")
        for line_id in empty_lines[:10]:
            print(f"  - {line_id}")
        if len(empty_lines) > 10:
            print(f"  ... and {len(empty_lines) - 10} more")
        return True, []
    else:
        print("✅ All <l> elements have verse text")
        return True, []


def validate_no_note_leakage(tei_path, jsonl_path):
    """Test 6: CRITICAL - Verify zero <l> elements from <note> in JSONL."""
    print("\n" + "=" * 80)
    print("TEST 6: CRITICAL - No Footnote Leakage to JSONL")
    print("=" * 80)
    
    # Count lines in TEI that are inside <note>
    parser = etree.XMLParser(encoding='UTF-8', recover=True)
    tree = etree.parse(str(tei_path), parser)
    
    note_lines_tei = 0
    for line in tree.findall(f'.//{{{DEFAULT_NS}}}l'):
        parent = line.getparent()
        in_note = False
        while parent is not None:
            if etree.QName(parent.tag).localname == 'note':
                in_note = True
                break
            parent = parent.getparent()
        if in_note:
            note_lines_tei += 1
    
    # Count lines in JSONL
    jsonl_line_count = 0
    if jsonl_path.exists():
        with open(jsonl_path, 'r', encoding='utf-8') as f:
            jsonl_line_count = sum(1 for _ in f)
    
    # Count primary lines (total - note lines)
    total_lines = len(tree.findall(f'.//{{{DEFAULT_NS}}}l'))
    primary_lines = total_lines - note_lines_tei
    
    print(f"TEI total <l>: {total_lines}")
    print(f"TEI <l> in <note>: {note_lines_tei}")
    print(f"TEI primary <l>: {primary_lines}")
    print(f"JSONL records: {jsonl_line_count}")
    
    if note_lines_tei > 0:
        print(f"\n⚠️  TEI contains {note_lines_tei} lines in <note> (editorial footnotes)")
    
    if jsonl_line_count == primary_lines:
        print("✅ JSONL correctly excludes all <note> lines")
        return True, []
    else:
        error_msg = f"JSONL count ({jsonl_line_count}) != primary TEI lines ({primary_lines})"
        print(f"❌ MISMATCH: {error_msg}")
        return False, [error_msg]


def validate_zenodo_json():
    """Test 6: Validate .zenodo.json structure and required fields."""
    print("\n" + "=" * 80)
    print("TEST 6: .zenodo.json Validation")
    print("=" * 80)
    
    errors = []
    
    if not ZENODO_PATH.exists():
        errors.append(".zenodo.json not found")
        print("❌ .zenodo.json not found")
        return False, errors
    
    try:
        with open(ZENODO_PATH, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        errors.append(f"Invalid JSON: {e}")
        print("❌ Invalid JSON")
        return False, errors
    
    # Required fields
    required = ['title', 'upload_type', 'creators', 'license', 'access_right']
    missing = [f for f in required if f not in data]
    
    if missing:
        errors.append(f"Missing required fields: {missing}")
        print(f"❌ Missing required fields: {missing}")
    else:
        print("✅ All required fields present")
    
    # Check upload_type
    if data.get('upload_type') != 'dataset':
        errors.append(f"upload_type should be 'dataset', got '{data.get('upload_type')}'")
        print(f"⚠️  upload_type should be 'dataset'")
    
    # Check creators
    creators = data.get('creators', [])
    if not creators:
        errors.append("No creators listed")
        print("❌ No creators listed")
    else:
        print(f"✅ {len(creators)} creator(s) listed")
    
    # Check license
    if data.get('license') not in ('cc-zero', 'cc-by', 'cc-by-sa', 'mit', 'apache-2.0'):
        errors.append(f"Unknown license: {data.get('license')}")
        print(f"⚠️  License: {data.get('license')}")
    
    return len(errors) == 0, errors


def validate_citation_cff():
    """Test 7: Validate CITATION.cff structure."""
    print("\n" + "=" * 80)
    print("TEST 7: CITATION.cff Validation")
    print("=" * 80)
    
    errors = []
    
    if not CITATION_PATH.exists():
        errors.append("CITATION.cff not found")
        print("❌ CITATION.cff not found")
        return False, errors
    
    try:
        import yaml
        with open(CITATION_PATH, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f)
    except ImportError:
        print("⚠️  PyYAML not installed, skipping YAML validation")
        # Basic text check
        with open(CITATION_PATH, 'r', encoding='utf-8') as f:
            content = f.read()
        if 'cff-version' in content and 'title' in content:
            print("✅ CITATION.cff has required fields (basic check)")
            return True, []
        else:
            errors.append("CITATION.cff missing required fields")
            return False, errors
    except Exception as e:
        errors.append(f"Parse error: {e}")
        print(f"❌ Parse error: {e}")
        return False, errors
    
    # Required fields
    required = ['cff-version', 'title', 'authors', 'license']
    missing = [f for f in required if f not in data]
    
    if missing:
        errors.append(f"Missing required fields: {missing}")
        print(f"❌ Missing required fields: {missing}")
    else:
        print("✅ All required fields present")
    
    # Check cff-version
    version = data.get('cff-version', '')
    if not version.startswith('1.'):
        errors.append(f"Unexpected CFF version: {version}")
        print(f"⚠️  CFF version: {version}")
    
    return len(errors) == 0, errors


def validate_manifest_checksums():
    """Test 8: Validate manifest.json checksums match actual files."""
    print("\n" + "=" * 80)
    print("TEST 8: manifest.json Checksum Verification")
    print("=" * 80)
    
    errors = []
    
    if not MANIFEST_PATH.exists():
        errors.append("manifest.json not found")
        print("❌ manifest.json not found")
        return False, errors
    
    try:
        with open(MANIFEST_PATH, 'r', encoding='utf-8') as f:
            manifest = json.load(f)
    except json.JSONDecodeError as e:
        errors.append(f"Invalid JSON: {e}")
        print("❌ Invalid JSON")
        return False, errors
    
    # Check schema_version
    if manifest.get('schema_version') != '1.0':
        print(f"⚠️  schema_version: {manifest.get('schema_version')}")
    
    # Verify checksums for each corpus
    corpora = manifest.get('corpora', {})
    
    for corpus_key, corpus_data in corpora.items():
        tei_path = PROJECT_ROOT / corpus_data.get('tei_path', '')
        jsonl_path = PROJECT_ROOT / corpus_data.get('jsonl_path', '')
        
        # Verify TEI checksum
        if tei_path.exists():
            actual_sha = compute_sha256(tei_path)
            expected_sha = corpus_data.get('tei_sha256')
            if actual_sha != expected_sha:
                errors.append(f"{corpus_key}: TEI checksum mismatch")
                print(f"❌ {corpus_key}: TEI SHA-256 mismatch")
                print(f"   Expected: {expected_sha}")
                print(f"   Actual:   {actual_sha}")
            else:
                print(f"✅ {corpus_key}: TEI checksum verified")
        else:
            errors.append(f"{corpus_key}: TEI file not found")
            print(f"❌ {corpus_key}: TEI file not found: {tei_path}")
        
        # Verify JSONL checksum if present
        if 'jsonl_sha256' in corpus_data:
            if jsonl_path.exists():
                actual_sha = compute_sha256(jsonl_path)
                expected_sha = corpus_data.get('jsonl_sha256')
                if actual_sha != expected_sha:
                    errors.append(f"{corpus_key}: JSONL checksum mismatch")
                    print(f"❌ {corpus_key}: JSONL SHA-256 mismatch")
                else:
                    print(f"✅ {corpus_key}: JSONL checksum verified")
            else:
                print(f"⚠️  {corpus_key}: JSONL not yet generated")
    
    return len(errors) == 0, errors


def validate_manifest_counts():
    """Test 9: Validate manifest counts match actual file counts."""
    print("\n" + "=" * 80)
    print("TEST 9: manifest.json Count Verification")
    print("=" * 80)
    
    errors = []
    
    if not MANIFEST_PATH.exists():
        return False, ["manifest.json not found"]
    
    with open(MANIFEST_PATH, 'r', encoding='utf-8') as f:
        manifest = json.load(f)
    
    corpora = manifest.get('corpora', {})
    
    for corpus_key, corpus_data in corpora.items():
        tei_path = PROJECT_ROOT / corpus_data.get('tei_path', '')
        jsonl_path = PROJECT_ROOT / corpus_data.get('jsonl_path', '')
        
        if not tei_path.exists():
            continue
        
        # Count actual elements
        parser = etree.XMLParser(encoding='UTF-8', recover=True)
        tree = etree.parse(str(tei_path), parser)
        
        # Handle both "poem" (Iqbal) and "ghazal"/"qasida"/"rubai" (Ghalib) structures
        actual_poems = len(tree.findall(f'.//{{{DEFAULT_NS}}}div[@type="poem"]'))
        actual_poems += len(tree.findall(f'.//{{{DEFAULT_NS}}}div[@type="ghazal"]'))
        actual_poems += len(tree.findall(f'.//{{{DEFAULT_NS}}}div[@type="qasida"]'))
        actual_poems += len(tree.findall(f'.//{{{DEFAULT_NS}}}div[@type="rubai"]'))
        actual_poems += len(tree.findall(f'.//{{{DEFAULT_NS}}}div[@type="qita"]'))
        
        # Count only leaf couplets (not nested lg wrappers)
        actual_couplets = 0
        for lg in tree.findall(f'.//{{{DEFAULT_NS}}}lg[@type="couplet"]'):
            child_lgs = lg.findall(f'.//{{{DEFAULT_NS}}}lg')
            if not child_lgs:
                actual_couplets += 1
        
        # Count lines EXCLUDING those in <note> (matches export logic)
        actual_lines = 0
        for line in tree.findall(f'.//{{{DEFAULT_NS}}}l'):
            parent = line.getparent()
            in_note = False
            while parent is not None:
                if etree.QName(parent.tag).localname == 'note':
                    in_note = True
                    break
                parent = parent.getparent()
            if not in_note:
                actual_lines += 1
        
        counts = corpus_data.get('counts', {})
        
        if counts.get('poems') != actual_poems:
            errors.append(f"{corpus_key}: Poem count mismatch (manifest={counts.get('poems')}, actual={actual_poems})")
            print(f"❌ {corpus_key}: Poems: manifest={counts.get('poems')}, actual={actual_poems}")
        else:
            print(f"✅ {corpus_key}: Poems count matches ({actual_poems})")
        
        if counts.get('couplets') != actual_couplets:
            errors.append(f"{corpus_key}: Couplet count mismatch")
            print(f"❌ {corpus_key}: Couplets: manifest={counts.get('couplets')}, actual={actual_couplets}")
        else:
            print(f"✅ {corpus_key}: Couplets count matches ({actual_couplets})")
        
        if counts.get('lines') != actual_lines:
            errors.append(f"{corpus_key}: Line count mismatch")
            print(f"❌ {corpus_key}: Lines: manifest={counts.get('lines')}, actual={actual_lines}")
        else:
            print(f"✅ {corpus_key}: Lines count matches ({actual_lines})")
    
    return len(errors) == 0, errors


def run_all_validations(schema_path=None):
    """Run all validation tests."""
    print("=" * 80)
    print("TEI-P5 VALIDATION & INTEGRITY SUITE")
    print("Urdu Poetry Corpora: Kulliyat-e-Ghalib & Kulliyat-e-Iqbal")
    print("=" * 80)
    
    all_passed = True
    results = []
    
    # Validate each corpus
    for corpus_key in ['ghalib', 'iqbal']:
        tei_path = CORPORA_DIR / corpus_key / 'tei' / f'kulliyat-e-{corpus_key}.xml'
        jsonl_path = CORPORA_DIR / corpus_key / 'derived' / f'kulliyat-e-{corpus_key}.jsonl'
        
        if not tei_path.exists():
            print(f"\n⚠️  Skipping {corpus_key}: TEI file not found")
            continue
        
        print(f"\n{'=' * 80}")
        print(f"VALIDATING: {corpus_key.upper()}")
        print(f"{'=' * 80}")
        
        # Test 1: XML well-formedness
        passed, _ = validate_xml_wellformedness(tei_path)
        results.append((f"[{corpus_key}] XML Well-formedness", passed))
        all_passed = all_passed and passed
        
        # Test 2: RelaxNG (if schema available)
        if schema_path:
            passed, _ = validate_relaxng(tei_path, schema_path)
            results.append((f"[{corpus_key}] RelaxNG Schema", passed))
            all_passed = all_passed and passed
        
        # Test 3: ID integrity
        passed, _ = validate_id_integrity(tei_path)
        results.append((f"[{corpus_key}] ID Integrity", passed))
        all_passed = all_passed and passed
        
        # Test 4: Line counts
        if jsonl_path.exists():
            passed, _ = validate_line_counts(tei_path, jsonl_path)
            results.append((f"[{corpus_key}] Line Counts", passed))
            all_passed = all_passed and passed
        
        # Test 5: Non-empty lines
        passed, _ = validate_line_text_nonempty(tei_path)
        results.append((f"[{corpus_key}] Non-Empty Lines", passed))
        all_passed = all_passed and passed
        
        # Test 6: CRITICAL - No note leakage
        if jsonl_path.exists():
            passed, _ = validate_no_note_leakage(tei_path, jsonl_path)
            results.append((f"[{corpus_key}] No Note Leakage", passed))
            all_passed = all_passed and passed
    
    # Metadata validations (project-level)
    print(f"\n{'=' * 80}")
    print("METADATA VALIDATION")
    print(f"{'=' * 80}")
    
    # Test 6: .zenodo.json
    passed, _ = validate_zenodo_json()
    results.append(("[metadata] .zenodo.json", passed))
    all_passed = all_passed and passed
    
    # Test 7: CITATION.cff
    passed, _ = validate_citation_cff()
    results.append(("[metadata] CITATION.cff", passed))
    all_passed = all_passed and passed
    
    # Test 8: Manifest checksums
    passed, _ = validate_manifest_checksums()
    results.append(("[metadata] Manifest Checksums", passed))
    all_passed = all_passed and passed
    
    # Test 9: Manifest counts
    passed, _ = validate_manifest_counts()
    results.append(("[metadata] Manifest Counts", passed))
    all_passed = all_passed and passed
    
    # Dagh corpus validation (if exists)
    if DAGH_TEI_DIR.exists():
        dagh_tei_files = list(DAGH_TEI_DIR.glob("*.xml"))
        if dagh_tei_files:
            print(f"\n{'=' * 80}")
            print("DAGH CORPUS VALIDATION")
            print(f"{'=' * 80}")
            
            for tei_file in dagh_tei_files:
                corpus_name = tei_file.stem  # e.g., kulliyat-e-dagh-vol1
                print(f"\n{'=' * 80}")
                print(f"VALIDATING: {corpus_name.upper()}")
                print(f"{'=' * 80}")
                
                # Test 1: XML well-formedness
                passed, _ = validate_xml_wellformedness(tei_file)
                results.append((f"[{corpus_name}] XML Well-formedness", passed))
                all_passed = all_passed and passed
                
                # Test 2: RelaxNG (if schema available)
                if schema_path:
                    passed, _ = validate_relaxng(tei_file, schema_path)
                    results.append((f"[{corpus_name}] RelaxNG Schema", passed))
                    all_passed = all_passed and passed
                
                # Test 3: ID integrity
                passed, _ = validate_id_integrity(tei_file)
                results.append((f"[{corpus_name}] ID Integrity", passed))
                all_passed = all_passed and passed
                
                # Test 4: Line counts (skip if no JSONL yet)
                jsonl_path = DAGH_TEI_DIR.parent / 'derived' / f"{tei_file.stem}.jsonl"
                if jsonl_path.exists():
                    passed, _ = validate_line_counts(tei_file, jsonl_path)
                    results.append((f"[{corpus_name}] Line Counts", passed))
                    all_passed = all_passed and passed
                
                # Test 5: Non-empty lines
                passed, _ = validate_line_text_nonempty(tei_file)
                results.append((f"[{corpus_name}] Non-Empty Lines", passed))
                all_passed = all_passed and passed
                
                # Test 6: No note leakage (if JSONL exists)
                if jsonl_path.exists():
                    passed, _ = validate_no_note_leakage(tei_file, jsonl_path)
                    results.append((f"[{corpus_name}] No Note Leakage", passed))
                    all_passed = all_passed and passed
    
    # Summary
    print("\n" + "=" * 80)
    print("VALIDATION SUMMARY")
    print("=" * 80)
    
    for name, passed in results:
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{status}: {name}")
    
    print("\n" + "=" * 80)
    if all_passed:
        print("✅ ALL VALIDATIONS PASSED")
    else:
        print("❌ SOME VALIDATIONS FAILED")
    print("=" * 80)
    
    return all_passed


def main():
    parser = argparse.ArgumentParser(description='TEI-P5 Validation Suite')
    parser.add_argument('--schema', type=str, help='Path to TEI-P5 RelaxNG schema (tei_all.rng)')
    args = parser.parse_args()
    
    schema_path = Path(args.schema) if args.schema else PROJECT_ROOT / 'schemas' / 'tei_all.rng'
    
    success = run_all_validations(schema_path)
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
