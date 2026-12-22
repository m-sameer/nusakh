#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Aruuz.com API Integration for Urdu Prosody (Ilm-ul-Aruuz) Verification

Integrates with Aruuz.com's API to verify meter (bahr) patterns in Urdu poetry.
Used for QA flagging in the HITL OCR workflow.

API Endpoints (configure in ARUUZ_API_BASE):
  - /scan: Scan a verse for meter analysis
  - /taktee: Get taktee (prosody scan) of a verse
  - /islah: Get suggestions for meter corrections

Usage:
    # Scan a single verse
    python3 scripts/ocr/aruuz_qa.py --scan "نقش فریادی ہے کس کی شوخی تحریر کا"
    
    # Scan multiple verses from file
    python3 scripts/ocr/aruuz_qa.py --file verses.txt
    
    # Check meter consistency in a poem
    python3 scripts/ocr/aruuz_qa.py --check-poem corpora/dagh/tei/kulliyat-e-dagh-vol1.xml

Requirements:
    pip3 install requests

Configuration:
    Set ARUUZ_API_KEY environment variable if API requires authentication.
    Set ARUUZ_API_BASE to the API base URL (default: https://aruuz.com/api/v1)
"""

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from collections import defaultdict

# Try to import requests
try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

# TEI-P5 namespace
TEI_NS = "http://www.tei-c.org/ns/1.0"
TEI = f"{{{TEI_NS}}}"

# Aruuz API Configuration
ARUUZ_API_BASE = os.environ.get(
    'ARUUZ_API_BASE', 
    'https://aruuz.com/api/v1'  # Update this when API documentation is available
)
ARUUZ_API_KEY = os.environ.get('ARUUZ_API_KEY', '')

# Common Urdu meters (Bahr) for validation
KNOWN_METERS = {
    'بحرِ متقارب': 'فاعلاتن فاعلاتن فاعلاتن فاعلن',
    'بحرِ حزم': 'فاعلاتن فاعلاتن فاعلاتن فاعلاتن',
    'بحرِ رمل': 'فاعلاتن فاعلاتن فاعلاتن فاعلن',
    'بحرِ ہزج': 'مفاعیلن مفاعیلن مفاعیلن مفاعیلن',
    'بحرِ مضارع': 'مفاعیلن مفاعیلن مفاعیلن فاعلن',
    'بحرِ ویس': 'مفاعیلن مفاعیلن مفاعیلن مفاعیلن',
    'بحرِ کامل': 'متفاعلن متفاعلن متفاعلن متفاعلن',
    'بحرِ وفیر': 'مفاعلتن مفاعلتن مفاعلتن مفاعلتن',
    'بحرِ طویل': 'فعولن مفاعیلن فعولن مفاعیلن',
    'بحرِ مدید': 'فاعلاتن فاعلن فاعلاتن فاعلن',
    'بحرِ بسیط': 'مستفعلن فاعلن مستفعلن فاعلن',
    'بحرِ سریع': 'مستفعلن مستفعلن مفعولن',
    'بحرِ منسرح': 'مستفعلن مفعولن فاعلن',
    'بحرِ مجتث': 'مستفعلن فاعلاتن فاعلن',
    'بحرِ متدارک': 'فاعلاتن فاعلاتن فاعلاتن فاعلاتن',
    'بحرِ مخلع': 'فاعلاتن فاعلاتن فاعلن',
}

# Meter pattern families (for consistency checking)
METER_FAMILIES = {
    'ramal': ['بحرِ رمل', 'بحرِ متقارب'],
    'hazaj': ['بحرِ ہزج', 'بحرِ مضارع', 'بحرِ ویس'],
    'kamil': ['بحرِ کامل', 'بحرِ وفیر'],
    'tawil': ['بحرِ طویل', 'بحرِ مدید'],
    'sari': ['بحرِ سریع', 'بحرِ منسرح', 'بحرِ مجتث'],
}


def print_error(msg):
    print(f"\033[91mERROR: {msg}\033[0m", file=sys.stderr)


def print_success(msg):
    print(f"\033[92m✓ {msg}\033[0m")


def print_info(msg):
    print(f"\033[94mℹ {msg}\033[0m")


def print_warning(msg):
    print(f"\033[93m⚠ {msg}\033[0m")


def print_flag(msg, severity='medium'):
    """Print a flagged issue with color based on severity."""
    colors = {
        'low': '\033[93m',    # Yellow
        'medium': '\033[95m', # Magenta
        'high': '\033[91m',   # Red
    }
    color = colors.get(severity, '\033[93m')
    print(f"{color}🚩 FLAG [{severity.upper()}]: {msg}\033[0m")


class AruuzAPI:
    """Interface for Aruuz.com API."""
    
    def __init__(self, api_key: str = '', base_url: str = ARUUZ_API_BASE):
        self.api_key = api_key
        self.base_url = base_url
        self.session = requests.Session() if HAS_REQUESTS else None
        
        if self.api_key:
            self.session.headers.update({'Authorization': f'Bearer {self.api_key}'})
        
        # Rate limiting
        self.last_request_time = 0
        self.min_request_interval = 1.0  # 1 second between requests
    
    def _rate_limit(self):
        """Enforce rate limiting."""
        if self.session:
            elapsed = time.time() - self.last_request_time
            if elapsed < self.min_request_interval:
                time.sleep(self.min_request_interval - elapsed)
            self.last_request_time = time.time()
    
    def scan_verse(self, verse: str) -> Optional[Dict]:
        """
        Scan a single verse for meter analysis.
        
        Args:
            verse: Urdu verse text (single line)
        
        Returns:
            Dict with meter analysis or None if failed
        """
        if not self.session:
            print_error("requests library not installed. Install with: pip3 install requests")
            return None
        
        self._rate_limit()
        
        try:
            # API endpoint may need adjustment based on actual Aruuz.com API
            response = self.session.post(
                f"{self.base_url}/scan",
                json={
                    'text': verse,
                    'language': 'ur'
                },
                timeout=30
            )
            
            if response.status_code == 200:
                return response.json()
            else:
                print_warning(f"API returned status {response.status_code}")
                return None
        
        except requests.exceptions.Timeout:
            print_error("API request timed out")
            return None
        except requests.exceptions.RequestException as e:
            print_error(f"API request failed: {e}")
            return None
    
    def get_taktee(self, verse: str) -> Optional[Dict]:
        """
        Get taktee (prosody scan) of a verse.
        
        Args:
            verse: Urdu verse text
        
        Returns:
            Dict with taktee pattern or None if failed
        """
        if not self.session:
            return None
        
        self._rate_limit()
        
        try:
            response = self.session.post(
                f"{self.base_url}/taktee",
                json={'text': verse},
                timeout=30
            )
            
            if response.status_code == 200:
                return response.json()
            return None
        
        except Exception as e:
            print_error(f"Taktee API failed: {e}")
            return None
    
    def check_meter_consistency(self, verses: List[str]) -> Optional[Dict]:
        """
        Check if multiple verses follow consistent meter.
        
        Args:
            verses: List of verse texts
        
        Returns:
            Dict with consistency analysis
        """
        if not self.session:
            return None
        
        self._rate_limit()
        
        try:
            response = self.session.post(
                f"{self.base_url}/check-consistency",
                json={'verses': verses},
                timeout=60
            )
            
            if response.status_code == 200:
                return response.json()
            return None
        
        except Exception as e:
            print_error(f"Consistency check failed: {e}")
            return None
    
    def is_available(self) -> bool:
        """Check if API is available."""
        if not HAS_REQUESTS:
            return False
        
        try:
            response = self.session.get(f"{self.base_url}/health", timeout=5)
            return response.status_code == 200
        except:
            return False


class AruuzOfflineAnalyzer:
    """
    Offline meter analysis when API is unavailable.
    
    Uses pattern matching and known meter structures.
    """
    
    def __init__(self):
        self.known_meters = KNOWN_METERS
        self.meter_families = METER_FAMILIES
    
    def extract_meter_pattern(self, verse: str) -> str:
        """
        Extract basic meter pattern from verse.
        
        This is a simplified heuristic - real analysis requires API.
        """
        # Count syllables (very rough approximation)
        # Remove common Urdu characters for counting
        clean_verse = re.sub(r'[^\u0600-\u06FF\u200C\u200D\s]', '', verse)
        
        # Count long vowels and consonant clusters (rough syllable count)
        syllable_markers = re.findall(r'[اویےو\u0650\u064E\u064F\u0651]', clean_verse)
        
        return f"syllables:{len(syllable_markers)}"
    
    def check_consistency(self, verses: List[str]) -> Dict:
        """
        Check meter consistency using heuristics.
        
        Returns:
            Dict with consistency metrics
        """
        if len(verses) < 2:
            return {'consistent': True, 'note': 'Need at least 2 verses'}
        
        patterns = [self.extract_meter_pattern(v) for v in verses]
        
        # Check if all patterns are similar (within tolerance)
        syllable_counts = []
        for p in patterns:
            match = re.search(r'syllables:(\d+)', p)
            if match:
                syllable_counts.append(int(match.group(1)))
        
        if not syllable_counts:
            return {'consistent': False, 'error': 'Could not extract syllable counts'}
        
        avg = sum(syllable_counts) / len(syllable_counts)
        variance = sum((s - avg) ** 2 for s in syllable_counts) / len(syllable_counts)
        std_dev = variance ** 0.5
        
        # Ghazals typically have consistent syllable counts (±2)
        is_consistent = std_dev < 2.0
        
        return {
            'consistent': is_consistent,
            'avg_syllables': avg,
            'std_dev': std_dev,
            'verse_count': len(syllable_counts),
            'min_syllables': min(syllable_counts),
            'max_syllables': max(syllable_counts)
        }


def parse_tei_for_verses(tei_path: Path) -> Dict[str, List[Dict]]:
    """
    Parse TEI-P5 file and extract verses grouped by poem.
    
    Returns:
        Dict mapping poem_id to list of verse dicts
    """
    try:
        from lxml import etree
        
        tree = etree.parse(str(tei_path))
        root = tree.getroot()
        
        poems = defaultdict(list)
        
        # Find all lb (line break) elements
        for lb in root.findall(f'.//{TEI}lb'):
            text = lb.text or ''
            if not text.strip():
                continue
            
            line_id = lb.get('xml:id', '')
            
            # Find parent poem/ghazal div
            parent = lb.findparent()
            while parent is not None:
                if parent.tag == f'{TEI}div':
                    div_type = parent.get('type', '')
                    div_id = parent.get('xml:id', 'unknown')
                    
                    if div_type in ['ghazal', 'qasida', 'qita', 'rubai', 'poem']:
                        poems[div_id].append({
                            'line_id': line_id,
                            'text': text,
                            'page_id': parent.get('n', '')
                        })
                        break
                
                parent = parent.getparent()
        
        return dict(poems)
    
    except Exception as e:
        print_error(f"Failed to parse TEI: {e}")
        return {}


def analyze_poem_meter(poem_id: str, verses: List[Dict], api: AruuzAPI, offline_analyzer: AruuzOfflineAnalyzer) -> List[Dict]:
    """
    Analyze meter consistency for a single poem.
    
    Returns:
        List of flag dicts
    """
    flags = []
    verse_texts = [v['text'] for v in verses]
    
    # Try API first
    if api.is_available():
        print_info(f"Using Aruuz API for {poem_id}...")
        
        # Check consistency via API
        consistency = api.check_meter_consistency(verse_texts)
        
        if consistency and not consistency.get('consistent', True):
            flags.append({
                'type': 'aruuz_meter_inconsistency',
                'severity': 'high',
                'poem_id': poem_id,
                'verse_count': len(verses),
                'detail': f"Meter inconsistency detected by Aruuz API",
                'api_response': consistency,
                'suggestion': 'Review verses for OCR errors or mixed meters'
            })
        
        # Scan individual verses for issues
        for verse in verses[:5]:  # Sample first 5 verses
            result = api.scan_verse(verse['text'])
            
            if result and result.get('issues'):
                flags.append({
                    'type': 'aruuz_scan_issue',
                    'severity': 'medium',
                    'poem_id': poem_id,
                    'line_id': verse['line_id'],
                    'text': verse['text'][:50] + '...',
                    'detail': f"Scan issue: {result['issues']}",
                    'suggestion': 'Review verse in eScriptorium'
                })
    
    else:
        # Fall back to offline analysis
        print_info(f"Using offline analysis for {poem_id}...")
        
        consistency = offline_analyzer.check_consistency(verse_texts)
        
        if not consistency.get('consistent', True):
            flags.append({
                'type': 'aruuz_meter_inconsistency_offline',
                'severity': 'medium',
                'poem_id': poem_id,
                'verse_count': len(verses),
                'detail': f"Meter inconsistency (offline analysis)",
                'avg_syllables': consistency.get('avg_syllables'),
                'std_dev': consistency.get('std_dev', 0),
                'suggestion': 'Install requests and configure Aruuz API for better analysis'
            })
    
    return flags


def scan_single_verse(verse: str, api: AruuzAPI):
    """Scan a single verse and print results."""
    print_info(f"Scanning verse: {verse[:50]}...")
    
    if not api.is_available():
        print_warning("Aruuz API not available. Using offline analysis.")
        analyzer = AruuzOfflineAnalyzer()
        pattern = analyzer.extract_meter_pattern(verse)
        print(f"Pattern: {pattern}")
        return
    
    result = api.scan_verse(verse)
    
    if result:
        print_success("Scan results:")
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print_error("Scan failed")


def scan_tei_file(tei_path: Path, api: AruuzAPI, offline_analyzer: AruuzOfflineAnalyzer) -> List[Dict]:
    """
    Scan entire TEI file for meter issues.
    
    Returns:
        List of all flags
    """
    print_info(f"Parsing TEI file: {tei_path}")
    
    poems = parse_tei_for_verses(tei_path)
    
    if not poems:
        print_error("No poems found in TEI file")
        return []
    
    print_success(f"Found {len(poems)} poems")
    
    all_flags = []
    
    for poem_id, verses in poems.items():
        if len(verses) < 2:
            continue  # Skip single-verse poems
        
        flags = analyze_poem_meter(poem_id, verses, api, offline_analyzer)
        all_flags.extend(flags)
        
        # Progress indicator
        if len(all_flags) % 10 == 0:
            print_info(f"Analyzed {len(all_flags)} flags so far...")
    
    return all_flags


def main():
    parser = argparse.ArgumentParser(
        description='Aruuz.com API integration for Urdu prosody QA',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Scan single verse
  %(prog)s --scan "نقش فریادی ہے کس کی شوخی تحریر کا"
  
  # Scan verses from file
  %(prog)s --file verses.txt
  
  # Check meter in TEI file
  %(prog)s --check-poem corpora/dagh/tei/kulliyat-e-dagh-vol1.xml
  
  # Check API availability
  %(prog)s --check-api

Environment Variables:
  ARUUZ_API_BASE  API base URL (default: https://aruuz.com/api/v1)
  ARUUZ_API_KEY   API authentication key (if required)
        """
    )
    
    parser.add_argument(
        '--scan', '-s',
        help='Scan a single verse'
    )
    
    parser.add_argument(
        '--file', '-f',
        type=Path,
        help='File with verses to scan (one per line)'
    )
    
    parser.add_argument(
        '--check-poem', '-p',
        type=Path,
        help='Check meter consistency in TEI-P5 file'
    )
    
    parser.add_argument(
        '--check-api',
        action='store_true',
        help='Check if Aruuz API is available'
    )
    
    parser.add_argument(
        '--output', '-o',
        type=Path,
        help='Output JSON file for flags'
    )
    
    parser.add_argument(
        '--api-base',
        default=ARUUZ_API_BASE,
        help=f'API base URL (default: {ARUUZ_API_BASE})'
    )
    
    args = parser.parse_args()
    
    # Initialize API
    api = AruuzAPI(api_key=ARUUZ_API_KEY, base_url=args.api_base)
    offline_analyzer = AruuzOfflineAnalyzer()
    
    # Check API availability
    if args.check_api:
        if api.is_available():
            print_success(f"Aruuz API is available at {args.api_base}")
            sys.exit(0)
        else:
            print_warning(f"Aruuz API not available at {args.api_base}")
            print("Falling back to offline analysis")
            sys.exit(1)
    
    # Scan single verse
    if args.scan:
        scan_single_verse(args.scan, api)
        sys.exit(0)
    
    # Scan verses from file
    if args.file:
        if not args.file.exists():
            print_error(f"File not found: {args.file}")
            sys.exit(1)
        
        with open(args.file, 'r', encoding='utf-8') as f:
            verses = [line.strip() for line in f if line.strip()]
        
        print_info(f"Scanning {len(verses)} verses...")
        
        for verse in verses:
            scan_single_verse(verse, api)
            time.sleep(0.5)  # Rate limiting
        
        sys.exit(0)
    
    # Check TEI file
    if args.check_poem:
        if not args.check_poem.exists():
            print_error(f"TEI file not found: {args.check_poem}")
            sys.exit(1)
        
        flags = scan_tei_file(args.check_poem, api, offline_analyzer)
        
        # Output results
        if args.output:
            with open(args.output, 'w', encoding='utf-8') as f:
                json.dump({
                    'tei_file': str(args.check_poem),
                    'total_flags': len(flags),
                    'flags': flags
                }, f, indent=2, ensure_ascii=False)
            print_success(f"Results saved: {args.output}")
        
        # Print summary
        print("\n" + "=" * 80)
        print(f"Total flags: {len(flags)}")
        
        by_type = defaultdict(int)
        for flag in flags:
            by_type[flag['type']] += 1
        
        for flag_type, count in sorted(by_type.items(), key=lambda x: -x[1]):
            print(f"  {flag_type:40s}: {count:4d}")
        
        # Exit code based on high-severity flags
        high_severity = sum(1 for f in flags if f.get('severity') == 'high')
        if high_severity > 0:
            print_warning(f"\n{high_severity} high-severity flags require review")
            sys.exit(2)
        else:
            print_success("\nNo high-severity meter issues found")
            sys.exit(0)
    
    # No action specified
    parser.print_help()
    sys.exit(1)


if __name__ == '__main__':
    main()
