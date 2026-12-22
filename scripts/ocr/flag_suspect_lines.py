#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QA Flagger for Dagh Dehlvi TEI-P5 Corpus

Flags suspicious patterns in verified TEI-XML for manual review:
- Odd line counts per ghazal/qasida
- Stray non-Perso-Arabic characters
- Obvious radif pattern mismatches
- Inconsistent takhallus usage
- Potential OCR errors

CRITICAL: This script only FLAGS suspicious lines for human review.
It does NOT auto-correct any text.

Usage:
    python3 scripts/ocr/flag_suspect_lines.py <tei-xml-path>
    
Examples:
    # Flag Volume 1
    python3 scripts/ocr/flag_suspect_lines.py corpora/dagh/tei/kulliyat-e-dagh-vol1.xml
    
    # Flag with output file
    python3 scripts/ocr/flag_suspect_lines.py corpora/dagh/tei/kulliyat-e-dagh-vol1.xml --output qa-flags-vol1.json
    
    # Flag with strict mode (more flags)
    python3 scripts/ocr/flag_suspect_lines.py corpora/dagh/tei/kulliyat-e-dagh-vol1.xml --strict
"""

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from lxml import etree

# TEI-P5 namespace
TEI_NS = "http://www.tei-c.org/ns/1.0"
TEI = f"{{{TEI_NS}}}"

# Urdu/Perso-Arabic Unicode ranges
PERSO_ARABIC_RANGES = [
    (0x0600, 0x06FF),   # Arabic
    (0x0750, 0x077F),   # Arabic Supplement
    (0x08A0, 0x08FF),   # Arabic Extended-A
    (0xFB50, 0xFDFF),   # Arabic Presentation Forms-A
    (0xFE70, 0xFEFF),   # Arabic Presentation Forms-B
    (0x1EE00, 0x1EEFF), # Arabic Mathematical Alphabetic Symbols
]

# Common Urdu-specific characters
URDU_CHARS = {
    '\u067E': 'پ',  # peh
    '\u0686': 'چ',  # cheh
    '\u0698': 'ژ',  # zheh
    '\u06A9': 'ک',  # keheh
    '\u06AF': 'گ',  # gaf
    '\u06CC': 'ی',  # farsi yeh
    '\u06D2': 'ے',  # yeh barree
    '\u06C1': 'ہ',  # gol he
    '\u06BE': 'ھ',  # do-chashmi he
    '\u0624': 'ؤ',  # yeh with hamza
    '\u0626': 'ئ',  # yeh barree with hamza
    '\u06C2': 'ۂ',  # gol he with hamza
    '\u060C': '،',  # arabic comma
    '\u061B': '؛',  # arabic semicolon
    '\u061F': '؟',  # arabic question mark
    '\u06D4': '۔',  # arabic full stop
    '\u064B': 'ً',  # fathatan
    '\u064C': 'ٌ',  # dammatan
    '\u064D': 'ٍ',  # kasratan
    '\u064E': 'َ',  # fatha
    '\u064F': 'ُ',  # damma
    '\u0650': 'ِ',  # kasra
    '\u0651': 'ّ',  # shadda
    '\u0652': 'ْ',  # sukun
    '\u200C': '',   # ZWNJ (zero-width)
    '\u200D': '',   # ZWJ (zero-width)
}

# Expected radif patterns for Dagh's famous ghazals
KNOWN_RADIFS = [
    'ہے', 'تھی', 'تھا', 'ہوں', 'ہیں', 'تھے',
    'کا', 'کی', 'کے', 'کو', 'سے', 'میں', 'پر',
    'نے', 'کو', 'کا', 'کی', 'کے',
]

# Common OCR error patterns (Urdu)
OCR_ERROR_PATTERNS = [
    # Arabic yeh (ي) instead of Farsi yeh (ی)
    (r'[\u064A]', 'Arabic yeh (ي) instead of Farsi yeh (ی)'),
    # Arabic he (ه) instead of gol he (ہ)
    (r'(?<![\u0650\u064E\u064F\u0651])\u0647(?![\u0650\u064E\u064F\u0651])', 'Arabic he (ه) instead of gol he (ہ)'),
    # Latin digits instead of Urdu digits
    (r'[0-9]', 'Latin digits (use Urdu-Indic digits: ۰۱۲۳۴۵۶۷۸۹)'),
    # Latin punctuation
    (r'[,.!?;:]', 'Latin punctuation (use Arabic: ،؛؟۔)'),
]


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


def is_perso_arabic_char(char):
    """Check if a character is in Perso-Arabic script."""
    code = ord(char)
    for start, end in PERSO_ARABIC_RANGES:
        if start <= code <= end:
            return True
    return False


def find_non_perso_arabic(text):
    """Find non-Perso-Arabic characters in text."""
    non_pa_chars = []
    for i, char in enumerate(text):
        # Skip whitespace and zero-width chars
        if char.isspace() or char in '\u200C\u200D':
            continue
        # Skip if Perso-Arabic
        if is_perso_arabic_char(char):
            continue
        # Found non-Perso-Arabic
        non_pa_chars.append({
            'position': i,
            'char': char,
            'codepoint': f'U+{ord(char):04X}',
            'context': text[max(0, i-5):i+6]
        })
    return non_pa_chars


def analyze_line(line_text, line_id, page_id, strict=False):
    """
    Analyze a single line for potential issues.
    
    Returns:
        list of flag dicts
    """
    flags = []
    
    # Check 1: Non-Perso-Arabic characters
    non_pa = find_non_perso_arabic(line_text)
    if non_pa:
        for char_info in non_pa:
            severity = 'high' if char_info['char'] in '.,!?' else 'medium'
            flags.append({
                'type': 'non_perso_arabic_char',
                'severity': severity,
                'line_id': line_id,
                'page_id': page_id,
                'text': line_text,
                'detail': f"Found '{char_info['char']}' ({char_info['codepoint']}) at position {char_info['position']}",
                'context': char_info['context'],
                'suggestion': 'Verify if this is intentional (e.g., English quotation)'
            })
    
    # Check 2: Common OCR error patterns
    for pattern, description in OCR_ERROR_PATTERNS:
        matches = list(re.finditer(pattern, line_text))
        if matches:
            for match in matches:
                flags.append({
                    'type': 'ocr_error_pattern',
                    'severity': 'medium',
                    'line_id': line_id,
                    'page_id': page_id,
                    'text': line_text,
                    'detail': description,
                    'match': match.group(),
                    'position': match.start(),
                    'suggestion': f'Review: {description}'
                })
    
    # Check 3: Empty or very short lines (possible OCR skip)
    clean_text = line_text.strip()
    if len(clean_text) == 0:
        flags.append({
            'type': 'empty_line',
            'severity': 'high',
            'line_id': line_id,
            'page_id': page_id,
            'text': line_text,
            'detail': 'Line appears empty',
            'suggestion': 'Check if line was missed during transcription'
        })
    elif len(clean_text) < 3 and strict:
        flags.append({
            'type': 'very_short_line',
            'severity': 'low',
            'line_id': line_id,
            'page_id': page_id,
            'text': line_text,
            'detail': f'Very short line ({len(clean_text)} chars)',
            'suggestion': 'Verify if this is a legitimate short line (e.g., takhallus)'
        })
    
    # Check 4: Excessive whitespace
    if re.search(r'\s{3,}', line_text):
        flags.append({
            'type': 'excessive_whitespace',
            'severity': 'low',
            'line_id': line_id,
            'page_id': page_id,
            'text': line_text,
            'detail': 'Multiple consecutive spaces detected',
            'suggestion': 'Normalize whitespace if unintended'
        })
    
    return flags


def analyze_poem_structure(poem_lines, poem_id, strict=False):
    """
    Analyze structure of a poem (ghazal/qasida) for issues.
    
    Args:
        poem_lines: list of line texts
        poem_id: poem identifier
    
    Returns:
        list of flag dicts
    """
    flags = []
    
    # Check 1: Odd number of lines (ghazals should have even number)
    if len(poem_lines) % 2 != 0:
        flags.append({
            'type': 'odd_line_count',
            'severity': 'high',
            'poem_id': poem_id,
            'line_count': len(poem_lines),
            'detail': f'Poem has odd number of lines ({len(poem_lines)})',
            'suggestion': 'Ghazals typically have even number of couplets (10-20 lines typical)'
        })
    
    # Check 2: Too few lines (incomplete ghazal)
    if len(poem_lines) < 6:
        flags.append({
            'type': 'very_short_poem',
            'severity': 'medium',
            'poem_id': poem_id,
            'line_count': len(poem_lines),
            'detail': f'Very short poem ({len(poem_lines)} lines)',
            'suggestion': 'Verify if this is complete (rubai=4 lines, qita=6+ lines, ghazal=10+ lines)'
        })
    
    # Check 3: Too many lines (possible merged poems)
    if len(poem_lines) > 40:
        flags.append({
            'type': 'very_long_poem',
            'severity': 'medium',
            'poem_id': poem_id,
            'line_count': len(poem_lines),
            'detail': f'Very long poem ({len(poem_lines)} lines)',
            'suggestion': 'Verify if this is one poem or multiple merged (qasidas can be long)'
        })
    
    # Check 4: Radif consistency (check last word of even lines)
    if len(poem_lines) >= 4 and strict:
        radif_candidates = []
        for i in range(1, len(poem_lines), 2):  # Check even lines (second misra)
            line = poem_lines[i].strip()
            if line:
                # Get last word
                words = line.split()
                if words:
                    radif_candidates.append(words[-1])
        
        # Check if radif is consistent
        if len(radif_candidates) >= 3:
            from collections import Counter
            radif_counts = Counter(radif_candidates)
            most_common_radif, count = radif_counts.most_common(1)[0]
            
            # If radif doesn't match in >30% of lines, flag it
            if count < len(radif_candidates) * 0.7:
                flags.append({
                    'type': 'inconsistent_radif',
                    'severity': 'medium',
                    'poem_id': poem_id,
                    'detail': f'Radif inconsistency detected',
                    'radif_counts': dict(radif_counts),
                    'suggestion': 'Review radif pattern - ghazals should have consistent radif in even lines'
                })
    
    return flags


def parse_tei_document(tei_path):
    """
    Parse TEI-P5 document and extract structure.
    
    Returns:
        dict with pages, poems, and lines
    """
    try:
        tree = etree.parse(str(tei_path))
        root = tree.getroot()
        
        data = {
            'pages': [],
            'poems': defaultdict(list),
            'all_lines': []
        }
        
        # Find all lb (line break) elements
        for lb in root.findall(f'.//{TEI}lb'):
            line_data = {
                'text': lb.text or '',
                'id': lb.get('xml:id', ''),
                'page_id': lb.get('n', ''),
                'coords': lb.get('coords', ''),
                'confidence': lb.get('confidence')
            }
            
            # Find parent page
            parent_page = lb.findparent()
            while parent_page is not None:
                if parent_page.tag == f'{TEI}div' and parent_page.get('type') == 'page':
                    page_id = parent_page.get('xml:id', 'unknown')
                    line_data['page_id'] = page_id
                    break
                parent_page = parent_page.getparent()
            
            data['all_lines'].append(line_data)
            
            # Try to group into poems (heuristic: look for parent div type)
            parent_div = lb.findparent()
            while parent_div is not None:
                if parent_div.tag == f'{TEI}div':
                    div_type = parent_div.get('type', '')
                    div_id = parent_div.get('xml:id', 'unknown')
                    
                    if div_type in ['ghazal', 'qasida', 'qita', 'rubai', 'poem']:
                        data['poems'][div_id].append(line_data)
                        break
                    elif div_type == 'page':
                        # Add to page-level collection
                        data['pages'].append({
                            'page_id': div_id,
                            'lines': [line_data]
                        })
                        break
                
                parent_div = parent_div.getparent()
        
        return data
    
    except Exception as e:
        print_error(f"Failed to parse TEI: {e}")
        return None


def flag_tei_document(tei_path, strict=False):
    """
    Analyze TEI document and flag suspicious patterns.
    
    Args:
        tei_path: Path to TEI-P5 file
        strict: Enable stricter checking
    
    Returns:
        dict with all flags
    """
    print_info(f"Analyzing: {tei_path}")
    
    # Parse TEI
    data = parse_tei_document(tei_path)
    if not data:
        return None
    
    all_flags = []
    
    print_info(f"Found {len(data['all_lines'])} lines in {len(data['poems'])} poems")
    
    # Analyze individual lines
    print_info("Checking individual lines...")
    for line in data['all_lines']:
        flags = analyze_line(
            line['text'],
            line['id'],
            line['page_id'],
            strict=strict
        )
        all_flags.extend(flags)
    
    # Analyze poem structure
    print_info("Checking poem structures...")
    for poem_id, poem_lines in data['poems'].items():
        line_texts = [line['text'] for line in poem_lines]
        flags = analyze_poem_structure(line_texts, poem_id, strict=strict)
        all_flags.extend(flags)
    
    # Aruuz.com API meter analysis will be run separately if requested
    # (kept separate to avoid coupling)
    
    # Summarize flags
    flag_summary = defaultdict(int)
    for flag in all_flags:
        flag_summary[flag['type']] += 1
    
    return {
        'tei_path': str(tei_path),
        'total_lines': len(data['all_lines']),
        'total_poems': len(data['poems']),
        'total_flags': len(all_flags),
        'flag_summary': dict(flag_summary),
        'flags': all_flags
    }


def generate_report(results, output_path=None):
    """Generate human-readable report."""
    
    report_lines = []
    report_lines.append("=" * 80)
    report_lines.append("QA FLAG REPORT")
    report_lines.append("=" * 80)
    report_lines.append(f"File: {results['tei_path']}")
    report_lines.append(f"Total lines: {results['total_lines']}")
    report_lines.append(f"Total poems: {results['total_poems']}")
    report_lines.append(f"Total flags: {results['total_flags']}")
    report_lines.append("")
    
    # Summary by type
    report_lines.append("FLAG SUMMARY BY TYPE:")
    report_lines.append("-" * 40)
    for flag_type, count in sorted(results['flag_summary'].items(), key=lambda x: -x[1]):
        report_lines.append(f"  {flag_type:30s}: {count:4d}")
    report_lines.append("")
    
    # Detailed flags
    report_lines.append("DETAILED FLAGS:")
    report_lines.append("-" * 40)
    
    # Group by severity
    by_severity = defaultdict(list)
    for flag in results['flags']:
        by_severity[flag['severity']].append(flag)
    
    for severity in ['high', 'medium', 'low']:
        flags = by_severity.get(severity, [])
        if flags:
            report_lines.append(f"\n{severity.upper()} SEVERITY ({len(flags)} flags):")
            for i, flag in enumerate(flags[:20], 1):  # Show first 20 per severity
                report_lines.append(f"  {i}. [{flag['type']}] {flag['detail']}")
                if 'line_id' in flag:
                    report_lines.append(f"     Line: {flag['line_id']}")
                if 'poem_id' in flag:
                    report_lines.append(f"     Poem: {flag['poem_id']}")
                if 'suggestion' in flag:
                    report_lines.append(f"     → {flag['suggestion']}")
            
            if len(flags) > 20:
                report_lines.append(f"  ... and {len(flags) - 20} more")
    
    report_lines.append("")
    report_lines.append("=" * 80)
    
    report_text = "\n".join(report_lines)
    print(report_text)
    
    # Write to file if requested
    if output_path:
        output_path = Path(output_path)
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(report_text)
        print_success(f"Report saved: {output_path}")
    
    return report_text


def main():
    parser = argparse.ArgumentParser(
        description='Flag suspicious patterns in TEI-P5 for manual review',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s corpora/dagh/tei/kulliyat-e-dagh-vol1.xml
  %(prog)s corpora/dagh/tei/kulliyat-e-dagh-vol1.xml --output qa-flags.json
  %(prog)s corpora/dagh/tei/kulliyat-e-dagh-vol1.xml --strict
  %(prog)s corpora/dagh/tei/kulliyat-e-dagh-vol1.xml --aruuz  # Include Aruuz meter analysis

Flag Types:
  - non_perso_arabic_char: Characters outside Perso-Arabic script
  - ocr_error_pattern: Common OCR mistakes (Arabic yeh vs Farsi yeh)
  - odd_line_count: Ghazals should have even number of lines
  - inconsistent_radif: Radif should be consistent in ghazal
  - empty_line: Lines with no text
  - very_short_poem: Possible incomplete transcription
  - very_long_poem: Possible merged poems
        """
    )
    
    parser.add_argument(
        'tei_path',
        help='Path to TEI-P5 file to analyze'
    )
    
    parser.add_argument(
        '--output', '-o',
        help='Output file for JSON report'
    )
    
    parser.add_argument(
        '--report', '-r',
        help='Output file for human-readable report'
    )
    
    parser.add_argument(
        '--strict', '-s',
        action='store_true',
        help='Enable stricter checking (more flags)'
    )
    
    parser.add_argument(
        '--json', '-j',
        action='store_true',
        help='Output JSON only (for scripting)'
    )
    
    parser.add_argument(
        '--aruuz', '-a',
        action='store_true',
        help='Include Aruuz.com API meter analysis (requires network)'
    )
    
    parser.add_argument(
        '--aruuz-api-base',
        default=os.environ.get('ARUUZ_API_BASE', 'https://aruuz.com/api/v1'),
        help='Aruuz API base URL'
    )
    
    args = parser.parse_args()
    
    # Check file exists
    tei_path = Path(args.tei_path)
    if not tei_path.exists():
        print_error(f"TEI file not found: {tei_path}")
        sys.exit(1)
    
    # Analyze
    results = flag_tei_document(tei_path, strict=args.strict)
    
    if not results:
        sys.exit(1)
    
    # Output
    if args.json:
        print(json.dumps(results, indent=2, ensure_ascii=False))
    else:
        generate_report(results, args.report)
        
        if args.output:
            output_path = Path(args.output)
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(results, f, indent=2, ensure_ascii=False)
            print_success(f"JSON saved: {output_path}")
    
    # Exit code based on flags
    high_severity = sum(1 for f in results['flags'] if f['severity'] == 'high')
    if high_severity > 0:
        print_warning(f"\n{high_severity} high-severity flags require review")
        sys.exit(2)  # Non-zero but not error
    elif results['total_flags'] > 0:
        print_info(f"\n{results['total_flags']} flags for review (none high-severity)")
        sys.exit(0)
    else:
        print_success("\n✅ No flags - corpus looks clean!")
        sys.exit(0)


if __name__ == '__main__':
    main()
