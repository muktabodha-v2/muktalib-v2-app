import logging
import os
import time
from typing import Dict
import collections

from flask import Flask, request, send_file, render_template, abort

from utils import (
    find_app_version, find_data_version,
    get_geolocation, log_download,
    load_metadata, get_custom_metadata_subset, get_normalized_filename, load_priority_categories,
)

STATIC_FILES_PATH = './static/data'
FULL_METADATA: Dict = load_metadata()
CUSTOM_METADATA = get_custom_metadata_subset(FULL_METADATA)
APP_VERSION = find_app_version()
DATA_VERSION = find_data_version()
PRIORITY_CATEGORIES = load_priority_categories()

app = Flask(__name__)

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


def get_category_counts(custom_metadata):
    category_counts = collections.Counter()
    for item in custom_metadata:
        if item['subjects2']:
            category_counts.update(item['subjects2'])
    # Sort by count descending
    sorted_counts = sorted(category_counts.items(), key=lambda item: item[1], reverse=True)
    return sorted_counts


@app.route("/")
def index():
    category_counts = get_category_counts(CUSTOM_METADATA)
    total_items = len(CUSTOM_METADATA)
    top_categories = [
        item for item in category_counts
        if item[1] >= 30 or item[0] in PRIORITY_CATEGORIES
    ]
    more_categories = [
        item for item in category_counts
        if item[1] < 30 and item[0] not in PRIORITY_CATEGORIES
    ]
    return render_template(
        "index.html",
        static_files_path=STATIC_FILES_PATH,
        file_data=CUSTOM_METADATA,
        app_version=APP_VERSION,
        data_version=DATA_VERSION,
        top_categories=top_categories,
        more_categories=more_categories,
        total_items=total_items,
    )


if __name__ == "__main__":
    # Enable debug mode for local development
    app.run(debug=True, host="0.0.0.0", port=5050)
