import collections
import csv
import json
import logging
import os
import re
import time
from datetime import date
from pathlib import Path
from typing import Dict, List
import unicodedata
from urllib.parse import quote, urlencode

import requests
TEXT_DATA_PATH = Path('static/data/text_data')
METADATA_JSON_PATH = TEXT_DATA_PATH / 'metadata.json'
METADATA_DIR = TEXT_DATA_PATH / "metadata"
CONTENT_DIR = TEXT_DATA_PATH / "content"
CURATORS_OVERVIEWS_DIR = TEXT_DATA_PATH / "curators_overviews"


def find_app_version():
    app_version_filepath = './VERSION'
    with open(app_version_filepath, 'r', encoding='utf8') as file:
        # Assuming the __version__ line is the first line
        return file.readline().strip().split('=')[1].strip().replace("'", "").replace('"', '')


def find_data_version():
    data_version_filepath = './static/data/text_data/VERSION'
    with open(data_version_filepath, 'r', encoding='utf8') as file:
        for line in file:
            if line.startswith('__data_version__'):
                return line.split('=')[1].strip().replace("'", "").replace('"', '')


def find_data_repo_code_version():
    data_version_filepath = './static/data/text_data/VERSION'
    with open(data_version_filepath, 'r', encoding='utf8') as file:
        for line in file:
            if line.startswith('__data_repo_code_version__'):
                return line.split('=')[1].strip().replace("'", "").replace('"', '')


# JSON log file for downloads
DOWNLOAD_LOG_DIR = "logging"
DOWNLOAD_LOG_FILE = os.path.join(DOWNLOAD_LOG_DIR, "downloads.json")

# Ensure the logging directory exists
os.makedirs(DOWNLOAD_LOG_DIR, exist_ok=True)

# Create the log file if it doesn't exist
if not os.path.exists(DOWNLOAD_LOG_FILE):
    with open(DOWNLOAD_LOG_FILE, 'w', encoding='utf-8') as f:
        json.dump([], f, ensure_ascii=False)


def get_geolocation(ip_address):
    try:
        response = requests.get(f"https://ipinfo.io/{ip_address}/json")
        if response.status_code == 200:
            data = response.json()
            country = data.get("country", "Unknown")
            region = data.get("region", "Unknown")
            city = data.get("city", "Unknown")
        else:
            country, region, city = "Unknown", "Unknown", "Unknown"
    except Exception as e:
        logging.error(f"Geolocation error for IP {ip_address}: {e}")
        country, region, city = "Unknown", "Unknown", "Unknown"
    return country, region, city


def log_download(filename, ip, country, region, city, file_size, processing_time):
    log_entry = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "filename": filename,
        "ip_address": ip,
        "country": country,
        "region": region,
        "city": city,
        "file_size": file_size,
        "processing_time": processing_time
    }
    try:
        with open(DOWNLOAD_LOG_FILE, 'r+', encoding='utf-8') as f:
            data = json.load(f)
            data.append(log_entry)
            f.seek(0)
            json.dump(data, f, indent=4, ensure_ascii=False)
    except Exception as e:
        logging.error(f"Error logging download: {e}")


def load_metadata(file_path="static/data/text_data/metadata.json") -> Dict:
    with open(file_path, "r", encoding="utf-8") as f:
        metadata = json.load(f)
    ordered_metadata = collections.OrderedDict(sorted(metadata.items()))
    return ordered_metadata


def get_author(record):
    if 'Author' in record:
        return record['Author']
    elif 'Commentator' in record:
        return record['Commentator']
    else:
        return "Unknown"


def get_panditya_str_and_url(record):
    pandit_work = record.get('Pandit Work ID', '')
    pandit_author = record.get('Pandit Author ID', '')

    panditya_str = "Work and Author" if pandit_author else "Work"

    if not (pandit_author or pandit_work):
        return '', '' # Return empty string for both if neither exists

    params = {'hops': '1'}
    if pandit_author:
        params['authors'] = pandit_author
    if pandit_work:
        params['works'] = pandit_work

    panditya_url = 'https://panditya.info/view?' + urlencode(params)
    return panditya_str, panditya_url


def get_curator_overview_path(record) -> Path:
    htm_filename = Path(record['filename']).stem + '.htm'
    return CURATORS_OVERVIEWS_DIR / htm_filename


def load_curator_overview(record) -> str:
    path = get_curator_overview_path(record)
    with open(path, 'r', encoding='utf-8') as f:
        html = f.read()
    # Extract just the <body> content
    import re
    body_match = re.search(r'<body[^>]*>(.*?)</body>', html, re.DOTALL | re.IGNORECASE)
    return body_match.group(1).strip() if body_match else html


_TIMEFRAME_RE = re.compile(
    r'(\d{4}-\d{2}-\d{2})\s*[-–—]\s*(\d{4}-\d{2}-\d{2})'
)

def _parse_new_timeframe(record: Dict):
    """Return (added_date_str, is_current) or (None, False) if absent/invalid/expired."""
    raw = record.get("What's New Timeframe", "")
    if not raw:
        return None, False
    m = _TIMEFRAME_RE.search(raw)
    if not m:
        return None, False
    try:
        start = date.fromisoformat(m.group(1))
        end = date.fromisoformat(m.group(2))
    except ValueError:
        return None, False
    return m.group(1), start <= date.today() <= end


def parse_source_scans(record: Dict) -> List[Dict[str, str]]:
    """
    Parse a record's "Source scans" field: links to online scans of the manuscript or
    printed edition the e-text was made from.

    Each entry is one string, "confidence | URL | label", e.g.
    "high | https://archive.org/details/... | eGangotri, Raghunath Temple ms 4966".

    :param record: full metadata record
    :return: list of dicts with keys confidence, url, label (in the field's order);
        entries that don't have that shape, or whose URL isn't http(s), are logged and skipped
    """
    scans = []
    for entry in record.get('Source scans', []):
        parts = [part.strip() for part in entry.split('|', 2)]
        if len(parts) != 3 or not parts[1].startswith(('https://', 'http://')):
            logging.warning(f"Skipping malformed source scan in {record.get('Catalog number')}: {entry!r}")
            continue
        confidence, url, label = parts
        scans.append({'confidence': confidence, 'url': url, 'label': label})
    return scans


def get_custom_metadata_subset(full_metadata: Dict[str, Dict]) -> List[Dict]:
    """
    :param full_metadata: mapping with unique id (mostly = catalog num) to full record (~18 fields)
    :return: flattened list of dicts with 4 fields
    """
    metadata_subset = []
    for (key, record) in full_metadata.items():
        cat_num = record['Catalog number']
        title = record['Uniform title']
        author = get_author(record)
        filename = record['filename']
        normalized_filename = unicodedata.normalize('NFD', filename)
        url_ready_filename = quote(normalized_filename)
        panditya_str, panditya_url = get_panditya_str_and_url(record)
        added_date, is_new = _parse_new_timeframe(record)
        metadata_subset.append({
            'filename': url_ready_filename,
            'title': title,
            'author': author,
            'catalog_number': cat_num,
            'ksts_vols': record['KSTS vols'] if 'KSTS vols' in record else None,
            'devakottai_vols': record['Devakottai vols'] if 'Devakottai vols' in record else None,
            'source_scans': parse_source_scans(record),
            'traditions': record['Traditions'] if 'Traditions' in record else None,
            'genre': record['Genre'] if 'Genre' in record else None,
            'source_type': record.get('type') or None,
            'panditya_str': panditya_str,
            'panditya_url': panditya_url,
            'curator_overview': record.get('curator_overview', False),
            'is_new': is_new,
            'added_date': added_date,
        })
    sorted_metadata_subset = sorted(metadata_subset, key=lambda x: custom_sort_key(x['title']))
    return sorted_metadata_subset


sanskrit_alphabet = [
    'a', 'ā', 'i', 'ī', 'u', 'ū', 'ṛ', 'ṝ', 'ḷ', 'ḹ', 'e', 'ai', 'o', 'au',
    'k', 'kh', 'g', 'gh', 'ṅ',
    'c', 'ch', 'j', 'jh', 'ñ',
    'ṭ', 'ṭh', 'ḍ', 'ḍh', 'ṇ',
    't', 'th', 'd', 'dh', 'n',
    'p', 'ph', 'b', 'bh', 'm',
    'y', 'r', 'l', 'v',
    'ś', 'ṣ', 's',
    'h',
    'ṃ', 'ḥ'
]


# Create a mapping of each symbol to its position
custom_order = {char: idx for idx, char in enumerate(sanskrit_alphabet)}


# Custom sort function
def custom_sort_key(word):
    word = word.lower()  # Normalize case to lowercase
    return [custom_order.get(word[i:i+2], custom_order.get(word[i], len(sanskrit_alphabet)))
            for i in range(len(word))]


def combine(record, scheme, for_download=False, download_url=None):
    """
    :param record: metadata json blob loaded with records = json.load(json_file)
    :param scheme: one of DEV, HK, IAST, VH
    :param for_download: boolean flag to skip HTML replacement if True
    :param download_url: if provided, wraps output in an HTML document with a download button
    :return: combined text string
    """
    filename = record['filename']

    metadata_path = os.path.join(METADATA_DIR, filename)
    with open(metadata_path, 'r', encoding='utf-8') as meta_file:
        metadata_str = meta_file.read().strip()

    content_path = os.path.join(CONTENT_DIR, scheme, filename)
    with open(content_path, 'r', encoding='utf-8') as content_file:
        content_str = content_file.read().strip()

    if not for_download and '<pre>' in content_str:
        content_str = content_str.replace('<pre>', '<p>').replace('</pre>', '</p>').replace('\n', '<br />\n')

    combined_str = f"{metadata_str}\n\n\n{content_str}"

    if download_url:
        title = record.get('Uniform title', record.get('catalog_number', ''))
        author = get_author(record)
        cat_num = record.get('Catalog number', '')
        if author != 'Unknown':
            title = f"{title} by {author} ({cat_num})"
        else:
            title = f"{title} ({cat_num})"
        combined_str = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
.dl-btn {{
    position: fixed;
    top: 16px;
    right: 16px;
    width: 52px;
    height: 52px;
    background: #f7f4ee;
    border: 1px solid #e0b568;
    border-radius: 10px;
    cursor: pointer;
    z-index: 900;
    display: flex;
    align-items: center;
    justify-content: center;
    text-decoration: none;
    transition: opacity 0.3s ease;
}}
.dl-btn:hover {{
    background: #f0e9dd;
}}
.dl-btn svg {{
    width: 22px;
    height: 22px;
    stroke: #e0b568;
    fill: none;
    stroke-width: 2;
    stroke-linecap: round;
    stroke-linejoin: round;
}}
</style>
</head>
<body>
<a class="dl-btn" href="{download_url}" download="{filename}" title="Download this text" aria-label="Download this text">
<svg viewBox="0 0 24 24"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
</a>
{combined_str}
</body>
</html>"""

    return combined_str


def get_tradition_counts(custom_metadata):
    tradition_counts = collections.Counter()
    for item in custom_metadata:
        if item['traditions']:
            tradition_counts.update(item['traditions'])
    # Sort by count descending
    sorted_counts = sorted(tradition_counts.items(), key=lambda item: item[1], reverse=True)
    return sorted_counts


def load_priority_traditions(file_path="static/data/text_data/priority_traditions.txt") -> List[str]:
    if not os.path.exists(file_path):
        return []
    with open(file_path, "r", encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]


def load_tradition_descriptions(file_path="static/data/text_data/descriptions/tradition_descriptions.json"):
    if not os.path.exists(file_path):
        return {}
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_genre_descriptions(file_path="static/data/text_data/descriptions/genre_descriptions.json"):
    if not os.path.exists(file_path):
        return {}
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)


def get_genres(custom_metadata):
    genres = set()
    for item in custom_metadata:
        if item['genre']:
            genres.add(item['genre'])
    return sorted(list(genres))


def get_genre_counts(custom_metadata):
    genre_counts = collections.Counter()
    for item in custom_metadata:
        if item['genre']:
            genre_counts.update([item['genre']])
    # Sort by count descending
    sorted_counts = sorted(genre_counts.items(), key=lambda item: item[1], reverse=True)
    return sorted_counts


def load_library_description(file_path="static/data/text_data/descriptions/library_description.json"):
    if not os.path.exists(file_path):
        return {}
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)



METADATA_FIELDS_TO_INCLUDE = [
    'Catalog number',
    'Uniform title',
    'Secondary title',
    'Author',
    # 'Subjects',
    'Manuscript',
    'Description',
    'Notes',
    'Internet publisher',
    'Publication year',
    'Publication country',
    # 'E-text IAST URL',
    # 'E-text DEV URL',
    # 'E-text VH URL',
    # 'E-text HK URL',
    # 'metadata_filename',
    # 'content_filename',
    'file_size',
    'Traditions',
    'Genre',
    'Main title',
    'Editor',
    'Publication city',
    'Publisher',
    'Alternate name',
    'KSTS vols',
    'Devakottai vols',
    'Source scans',
    'Commentator',
]

STATIC_FILES_PATH = Path('./static/data')

def process_and_export_metadata(
        input_json_path=STATIC_FILES_PATH / 'text_data' / 'metadata.json',
        output_csv_path=STATIC_FILES_PATH / 'text_data' / 'muktabodha_metadata.csv',
        output_json_path=STATIC_FILES_PATH / 'text_data' / 'muktabodha_metadata.json'
    ):
    """
    Reads metadata from a JSON file, filters it, and writes the result to
    both a CSV and a new JSON file in a single pass.
    """
    try:
        with open(input_json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError) as e:
        logging.error(f"Error reading {input_json_path}: {e}")
        return

    filtered_json_data = {}
    filtered_csv_records = []

    for key, record in data.items():
        filtered_record = {field: record.get(field) for field in METADATA_FIELDS_TO_INCLUDE if record.get(field) is not None and record.get(field) != ''}
        filtered_json_data[key] = filtered_record
        filtered_csv_records.append(filtered_record)

    # Write filtered JSON
    try:
        with open(output_json_path, 'w', encoding='utf-8') as f:
            json.dump(filtered_json_data, f, indent=4, ensure_ascii=False)
        logging.info(f"Successfully created filtered JSON: {output_json_path}")
    except IOError as e:
        logging.error(f"Error writing to {output_json_path}: {e}")

    # Write CSV
    try:
        with open(output_csv_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=METADATA_FIELDS_TO_INCLUDE, extrasaction='ignore')
            writer.writeheader()
            writer.writerows(filtered_csv_records)
        logging.info(f"Successfully created metadata CSV: {output_csv_path}")
    except IOError as e:
        logging.error(f"Error writing to {output_csv_path}: {e}")
