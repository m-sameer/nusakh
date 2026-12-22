#!/usr/bin/env python3
"""Deploy nusakh corpus to Zenodo via API."""

import json
import hashlib
import subprocess
import requests
import os
from pathlib import Path

# Get API key from keychain or environment
ZENODO_API_KEY = os.environ.get('ZENODO_API_KEY')
if not ZENODO_API_KEY:
    # Try to get from keychain
    result = subprocess.run(
        ['security', 'find-generic-password', '-s', 'ZENODO_API_KEY', '-w'],
        capture_output=True, text=True
    )
    if result.returncode == 0:
        ZENODO_API_KEY = result.stdout.strip()
    else:
        raise RuntimeError("ZENODO_API_KEY not found in environment or keychain")

ZENODO_API = "https://zenodo.org/api"
HEADERS = {"Authorization": f"Bearer {ZENODO_API_KEY}"}

def create_deposition():
    """Create a new deposition on Zenodo."""
    print("Creating Zenodo deposition...")
    
    metadata = {
        "metadata": {
            "title": "nusakh (نسخ): Classical Urdu Poetry TEI-P5 Corpora — Kulliyat-e-Ghalib and Kulliyat-e-Iqbal",
            "description": """This dataset contains two deterministic TEI-P5 digital editions of classical Urdu poetry:

1. **Kulliyat-e-Ghalib**: Collated by Juweria Riaz Masood from the saadatm/ghalib project (based on the 2006–2008 UrduWeb Nuskha-e UrduWeb collation)
2. **Kulliyat-e-Iqbal**: From the Iqbal Academy Pakistan standard edition

Both corpora preserve Urdu Unicode verbatim—including diacritics (aerab), izafat, ZWNJ (U+200C), and Perso-Arabic characters (ک, ی, ے)—with zero LLM transcription or manual text modification.

**Corpus Statistics:**
- Ghalib: 512 poems, 4,271 couplets, 8,745 lines
- Iqbal: 627 poems, 4,741 couplets, 9,469 lines
- Total: 1,139 poems, 9,012 couplets, 18,214 lines

**Sources:**
- Ghalib: Saadat Matin (https://github.com/saadatm/ghalib)
- Iqbal: Iqbal Academy Pakistan (https://www.allamaiqbal.com/)

**License:** CC0 1.0 (data), MIT (scripts)""",
            "publication_date": "2026-12-22",
            "resource_type": {
                "type": "dataset",
                "title": "Dataset"
            },
            "language": "urd",
            "keywords": [
                "Urdu poetry",
                "TEI-P5",
                "Digital Humanities",
                "Mirza Ghalib",
                "Allama Iqbal",
                "Computational Prosody",
                "Corpus Linguistics",
                "Classical Urdu Literature"
            ],
            "creators": [
                {
                    "name": "Sameer, Mohammad",
                    "affiliation": "Universität Osnabrück",
                    "orcid": "0009-0006-7954-3949"
                },
                {
                    "name": "Masood, Juweria Riaz",
                    "affiliation": "UrduWeb Community"
                }
            ],
            "access_right": "open",
            "license": "cc-zero",
            "related_identifiers": [
                {
                    "identifier": "https://github.com/m-sameer/nusakh",
                    "relation": "isSourceOf",
                    "scheme": "url"
                },
                {
                    "identifier": "https://github.com/saadatm/ghalib",
                    "relation": "references",
                    "scheme": "url"
                },
                {
                    "identifier": "https://www.allamaiqbal.com/",
                    "relation": "references",
                    "scheme": "url"
                }
            ]
        }
    }
    
    response = requests.post(
        f"{ZENODO_API}/deposit/depositions",
        json=metadata,
        headers=HEADERS
    )
    
    if response.status_code != 201:
        raise RuntimeError(f"Failed to create deposition: {response.status_code}\n{response.text}")
    
    deposition = response.json()
    print(f"✅ Deposition created: {deposition['id']}")
    print(f"   Links: {deposition['links']}")
    return deposition

def upload_files(deposition_id, files_to_upload):
    """Upload files to the deposition with retry logic."""
    print(f"\nUploading {len(files_to_upload)} files...")
    
    failed_uploads = []
    
    for file_path in files_to_upload:
        filename = file_path.name
        max_retries = 3
        success = False
        
        for attempt in range(max_retries):
            print(f"  Uploading: {filename} (attempt {attempt+1}/{max_retries})...")
            
            try:
                with open(file_path, 'rb') as f:
                    files = {'file': f}
                    data = {'name': filename}
                    response = requests.post(
                        f"{ZENODO_API}/deposit/depositions/{deposition_id}/files",
                        files=files,
                        data=data,
                        headers=HEADERS,
                        timeout=120  # 2 minute timeout
                    )
                
                if response.status_code == 201:
                    print(f"  ✅ Uploaded: {filename}")
                    success = True
                    break
                elif response.status_code in [504, 503, 502]:
                    print(f"  ⚠️  Timeout/Server error, retrying...")
                    import time
                    time.sleep(5 * (attempt + 1))  # Exponential backoff
                else:
                    print(f"  ❌ Failed: {response.status_code} - {response.text[:200]}")
                    break
            except requests.exceptions.Timeout:
                print(f"  ⚠️  Connection timeout, retrying...")
                import time
                time.sleep(5 * (attempt + 1))
            except Exception as e:
                print(f"  ❌ Error: {e}")
                break
        
        if not success:
            failed_uploads.append(filename)
    
    if failed_uploads:
        print(f"\n⚠️  Failed uploads: {failed_uploads}")
        print(f"   You can manually upload these files at: https://zenodo.org/deposit/{deposition_id}")
    
    return len(failed_uploads) == 0

def publish_deposition(deposition_id):
    """Publish the deposition."""
    print(f"\nPublishing deposition {deposition_id}...")
    
    response = requests.post(
        f"{ZENODO_API}/deposit/depositions/{deposition_id}/actions/publish",
        headers=HEADERS
    )
    
    if response.status_code != 202:
        raise RuntimeError(f"Failed to publish: {response.status_code}\n{response.text}")
    
    result = response.json()
    print(f"✅ Published!")
    print(f"   DOI: {result['doi']}")
    print(f"   URL: {result['doi_url']}")
    return result

def main():
    print("=" * 80)
    print("DEPLOYING NUSAKH TO ZENODO")
    print("=" * 80)
    
    # Files to upload (essential files only)
    files_to_upload = [
        Path("corpora/ghalib/tei/kulliyat-e-ghalib.xml"),
        Path("corpora/ghalib/derived/kulliyat-e-ghalib.jsonl"),
        Path("corpora/iqbal/tei/kulliyat-e-iqbal.xml"),
        Path("corpora/iqbal/derived/kulliyat-e-iqbal.jsonl"),
        Path("README.md"),
        Path("CITATION.cff"),
        Path("LICENSE"),
        Path("manifest.json"),
        Path(".zenodo.json"),
        Path("scripts/export_jsonl.py"),
        Path("scripts/validate_tei.py"),
    ]
    
    # Verify files exist
    missing = [f for f in files_to_upload if not f.exists()]
    if missing:
        print(f"❌ Missing files: {missing}")
        return
    
    print(f"Files to upload: {len(files_to_upload)}")
    total_size = sum(f.stat().st_size for f in files_to_upload)
    print(f"Total size: {total_size / (1024*1024):.1f} MB")
    
    # Step 1: Create deposition
    deposition = create_deposition()
    deposition_id = deposition['id']
    
    # Step 2: Upload files
    upload_files(deposition_id, files_to_upload)
    
    # Step 3: Publish
    result = publish_deposition(deposition_id)
    
    print("\n" + "=" * 80)
    print("✅ DEPLOYMENT COMPLETE!")
    print("=" * 80)
    print(f"DOI: {result['doi']}")
    print(f"URL: {result['doi_url']}")
    print(f"Record ID: {result['id']}")
    print("=" * 80)
    
    # Return DOI for updating metadata
    return result['doi']

if __name__ == '__main__':
    doi = main()
    print(f"\nDOI to add to CITATION.cff: {doi}")
