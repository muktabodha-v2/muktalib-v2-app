import logging
import os
import time
from typing import Dict
import collections
import io
import zipfile

from flask import Flask, request, send_file, render_template, abort

from utils import (
    find_app_version, find_data_version,
    get_geolocation, log_download,
    load_metadata, get_custom_metadata_subset, get_normalized_filename,
    combine, load_priority_subjects, load_category_descriptions
)

STATIC_FILES_PATH = './static/data'
FULL_METADATA: Dict = load_metadata()
CUSTOM_METADATA = get_custom_metadata_subset(FULL_METADATA)
APP_VERSION = find_app_version()
DATA_VERSION = find_data_version()
PRIORITY_CATEGORIES = load_priority_subjects()
CATEGORY_DESCRIPTIONS = load_category_descriptions()

app = Flask(__name__)
app.cache = {}  # In-memory cache for generated zip files

# Configure logging
logging.basicConfig(
    filename="app.log",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

@app.route(f"/{STATIC_FILES_PATH}/<path:filename>")
def serve_file(filename):
    """
    Serve ANY file under the /static/data/... URL, including subdirectories.
    Logs the download details as needed.
    """
    start_time = time.time()
    client_ip  = request.remote_addr

    normalized_filename = get_normalized_filename(filename)
    file_path = os.path.join(STATIC_FILES_PATH, normalized_filename)

    if not os.path.isfile(file_path):
        logging.error(f"File not found: {file_path}")
        abort(404, description="File not found")

    file_size = os.path.getsize(file_path)
    country, region, city = get_geolocation(client_ip)
    processing_time = time.time() - start_time
    log_download(
        normalized_filename,
        client_ip,
        country,
        region,
        city,
        file_size,
        processing_time
    )
    logging.info(
        f"Served {normalized_filename} (size {file_size}) "
        f"to {client_ip} in {processing_time:.2f} seconds"
    )

    as_attachment_flag = normalized_filename.lower().endswith(".zip")

    return send_file(file_path, as_attachment=as_attachment_flag)


def get_subject_counts(custom_metadata):
    subject_counts = collections.Counter()
    for item in custom_metadata:
        if item['subjects2']:
            subject_counts.update(item['subjects2'])
    # Sort by count descending
    sorted_counts = sorted(subject_counts.items(), key=lambda item: item[1], reverse=True)
    return sorted_counts


@app.route("/download", methods=['POST'])
def download_bundle():
    """
    Dynamically creates and serves a zip file of texts for a given scheme.
    Caches the generated zip file in memory.
    """
    if 'scheme' not in request.form:
        abort(400, "Invalid request, 'scheme' required in form data.")

    scheme = request.form.get('scheme')
    if not isinstance(scheme, str):
        abort(400, "Invalid request, 'scheme' must be a string.")

    scheme = scheme.upper()
    # Basic validation for scheme from docstring of combine function.
    if scheme not in ['DEV', 'HK', 'IAST', 'VH']:
        abort(400, "Invalid scheme specified. Must be one of DEV, HK, IAST, VH.")

    # --- Caching ---
    cache_key = f"muktalib_bundle_{scheme}_{DATA_VERSION}.zip"
    user_facing_filename = f"muktalib_{scheme}_download_{DATA_VERSION}.zip"

    if cache_key in app.cache:
        logging.info(f"Serving cached file: {cache_key} as {user_facing_filename}")
        file_to_send = io.BytesIO(app.cache[cache_key])
        return send_file(
            file_to_send,
            as_attachment=True,
            download_name=user_facing_filename,
            mimetype='application/zip'
        )

    logging.info(f"Cache miss for {cache_key}. Generating new zip file.")

    # --- Zip file creation ---
    memory_file = io.BytesIO()
    with zipfile.ZipFile(memory_file, 'w', zipfile.ZIP_DEFLATED) as zf:
        for record in FULL_METADATA.values():
            try:
                html_content = combine(record, scheme)
                filename = record['content_filename']
                zf.writestr(filename, html_content)
            except FileNotFoundError:
                # Some files might not exist for all schemes, log and continue
                logging.warning(f"File not found for record {record.get('Catalog number', 'Unknown')} and scheme {scheme}. Skipping.")
                continue

    app.cache[cache_key] = memory_file.getvalue()
    memory_file.seek(0)

    return send_file(
        memory_file,
        as_attachment=True,
        download_name=user_facing_filename,
        mimetype='application/zip'
    )


@app.route("/texts/<scheme>/<catalog_number>")
def view_text(scheme, catalog_number):
    """
    Generates and serves a combined HTML text on-the-fly for a given catalog number and scheme.
    """
    if catalog_number not in FULL_METADATA:
        abort(404, description="Text not found for this catalog number.")

    upper_scheme = scheme.upper()
    # Basic validation for scheme from docstring of combine function.
    if upper_scheme not in ['DEV', 'HK', 'IAST', 'VH']:
        abort(400, "Invalid scheme specified. Must be one of DEV, HK, IAST, VH.")

    record = FULL_METADATA[catalog_number]

    try:
        html_content = combine(record, upper_scheme)
    except FileNotFoundError:
        abort(404, description="Text content not found for the specified scheme.")

    return html_content


@app.route("/")
def index():
    subject_counts = get_subject_counts(CUSTOM_METADATA)
    total_items = len(CUSTOM_METADATA)
    top_subjects = [
        item for item in subject_counts
        if item[1] >= 30 or item[0] in PRIORITY_CATEGORIES
    ]
    more_subjects = [
        item for item in subject_counts
        if item[1] < 30 and item[0] not in PRIORITY_CATEGORIES
    ]
    return render_template(
        "index.html",
        static_files_path=STATIC_FILES_PATH,
        file_data=CUSTOM_METADATA,
        app_version=APP_VERSION,
        data_version=DATA_VERSION,
        top_subjects=top_subjects,
        more_subjects=more_subjects,
        total_items=total_items,
        category_descriptions=CATEGORY_DESCRIPTIONS,
    )


if __name__ == "__main__":
    # Enable debug mode for local development
    app.run(debug=True, host="0.0.0.0", port=5050)