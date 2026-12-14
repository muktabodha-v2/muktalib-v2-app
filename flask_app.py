import logging
import os
import sys
import time
from typing import Dict
import io
import zipfile
from functools import wraps

import requests as http_requests
from flask import Flask, request, send_file, render_template, abort, make_response, redirect, session, url_for
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

from utils import (
    find_app_version, find_data_version, find_data_repo_code_version,
    get_geolocation, log_download,
    load_metadata, get_custom_metadata_subset,
    combine, load_curator_overview,
    get_tradition_counts, load_priority_traditions, load_tradition_descriptions, load_library_description,
    load_genre_descriptions, get_genres, get_genre_counts,
    process_and_export_metadata,
)

STATIC_FILES_PATH = './static/data'
FULL_METADATA: Dict = load_metadata()
CUSTOM_METADATA = get_custom_metadata_subset(FULL_METADATA)
APP_VERSION = find_app_version()
DATA_VERSION = find_data_version()
DATA_REPO_CODE_VERSION = find_data_repo_code_version()

# Metadata exports offered for download (format -> file in text_data/)
METADATA_DOWNLOADS = {
    'csv': 'muktabodha_metadata.csv',
    'json': 'muktabodha_metadata.json',
}


def with_data_version(filename):
    """'name.ext' -> 'name_<DATA_VERSION>.ext', so every data download records its version."""
    stem, ext = os.path.splitext(filename)
    return f"{stem}_{DATA_VERSION}{ext}"
PRIORITY_TRADITIONS = load_priority_traditions()
TRADITION_DESCRIPTIONS = load_tradition_descriptions()
GENRE_DESCRIPTIONS = load_genre_descriptions()
LIBRARY_DESCRIPTION = load_library_description()
tradition_counts = get_tradition_counts(CUSTOM_METADATA)
genre_counts = get_genre_counts(CUSTOM_METADATA)
GENRES = get_genres(CUSTOM_METADATA)
TOTAL_ITEMS = len(CUSTOM_METADATA)
NEW_ITEMS = [item for item in CUSTOM_METADATA if item.get('is_new')]
_new_by_date = {}
for _item in NEW_ITEMS:
    _new_by_date.setdefault(_item['added_date'], []).append(_item)
NEW_ITEMS_BY_DATE = [
    {'date': d, 'texts': _new_by_date[d]}
    for d in sorted(_new_by_date, reverse=True)
]
TOP_TRADITIONS = [
    item for item in tradition_counts
    if item[1] >= 30 or item[0] in PRIORITY_TRADITIONS
]
MORE_TRADITIONS = [
    item for item in tradition_counts
    if item[1] < 30 and item[0] not in PRIORITY_TRADITIONS
]

TURNSTILE_SITE_KEY = os.getenv("TURNSTILE_SITE_KEY")
TURNSTILE_SECRET_KEY = os.getenv("TURNSTILE_SECRET_KEY")
TURNSTILE_ENABLED = bool(TURNSTILE_SITE_KEY and TURNSTILE_SECRET_KEY)
TURNSTILE_WHITELIST = {'/welcome', '/turnstile/verify', '/about'}

app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
app.secret_key = os.getenv("SECRET_KEY", "dev-only-insecure-key")
app.cache = {}  # In-memory cache for generated zip files


@app.template_filter('strip_brackets')
def strip_brackets(value):
    """Strip the <...> editorial annotation markers from titles/authors for display."""
    if not value:
        return value
    return value.replace('<', '').replace('>', '')

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("logging/app.log", encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

def log_request(logger):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            start_time = time.time()
            client_ip = request.remote_addr
            country, region, city = get_geolocation(client_ip)

            # Pass details to the view function
            kwargs['client_ip'] = client_ip
            kwargs['country'] = country
            kwargs['region'] = region
            kwargs['city'] = city
            kwargs['start_time'] = start_time

            return f(*args, **kwargs)
        return decorated_function
    return decorator

# also log to stdout
root_logger = logging.getLogger()
stdout_handler = logging.StreamHandler(sys.stdout)
stdout_handler.setLevel(logging.INFO)
formatter = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")
stdout_handler.setFormatter(formatter)
root_logger.addHandler(stdout_handler)

# prep filtered metadata for download
process_and_export_metadata()

if not TURNSTILE_ENABLED:
    logger.warning("TURNSTILE_SITE_KEY / TURNSTILE_SECRET_KEY not set — turnstile gate disabled")
if not app.secret_key:
    logger.warning("SECRET_KEY not set — Flask sessions will error if used")

@app.after_request
def add_security_headers(response):
    """Add standard browser security headers to every response.

    These live in the app rather than in the server's nginx config, so they are
    under version control and come along with any server move.

    - Strict-Transport-Security: browsers that have reached the site over HTTPS
      use HTTPS only for the next year. Browsers ignore it on plain HTTP, so local
      dev is unaffected. No includeSubDomains, so other subdomains are left alone.
    - X-Content-Type-Options: browsers trust our Content-Type instead of guessing,
      so a served text file can't be run as a script.
    - X-Frame-Options: only our own pages may show these pages in a frame
      (protects against clickjacking). This does not affect our own frames of
      other sites, such as the Pāṇḍitya widget.
    - Referrer-Policy: other sites see only our domain, not full paths, when a
      visitor follows a link out.

    setdefault leaves alone any header a route has already set on purpose.
    """
    response.headers.setdefault('Strict-Transport-Security', 'max-age=31536000')
    response.headers.setdefault('X-Content-Type-Options', 'nosniff')
    response.headers.setdefault('X-Frame-Options', 'SAMEORIGIN')
    response.headers.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
    return response


@app.before_request
def require_turnstile():
    if not TURNSTILE_ENABLED:
        return
    if request.path in TURNSTILE_WHITELIST:
        return
    if request.path.startswith('/static/'):
        return
    if not session.get('turnstile_passed'):
        accept = request.headers.get('Accept', '')
        if 'text/html' in accept:
            session['turnstile_next'] = request.url
        return redirect(url_for('welcome'))
    # TODO: currently turnstile_passed lives in a browser-session cookie (no Max-Age),
    # so users are re-prompted on fresh browser open. Could add app.permanent_session_lifetime
    # + session.permanent = True on verify to extend, or a server-side nonce for revocation.


@app.route('/welcome')
def welcome():
    if session.get('turnstile_passed'):
        return redirect(url_for('index'))
    return render_template('welcome.html', site_key=TURNSTILE_SITE_KEY)


@app.route('/turnstile/verify', methods=['POST'])
def turnstile_verify():
    if not TURNSTILE_ENABLED:
        next_url = session.pop('turnstile_next', None) or url_for('index')
        return redirect(next_url)
    token = request.form.get('cf-turnstile-response', '')
    resp = http_requests.post(
        'https://challenges.cloudflare.com/turnstile/v0/siteverify',
        data={'secret': TURNSTILE_SECRET_KEY, 'response': token},
        timeout=5,
    )
    if resp.json().get('success'):
        session['turnstile_passed'] = True
        next_url = session.pop('turnstile_next', None) or url_for('index')
        return redirect(next_url)
    return redirect(url_for('welcome'))


@app.route("/metadata/download/<fmt>")
@log_request(logger)
def download_metadata(fmt, **kwargs):
    """
    Serves the full metadata export (CSV or JSON) under a data-version-stamped name.
    """
    filename = METADATA_DOWNLOADS.get(fmt.lower())
    if filename is None:
        abort(404, description="Unknown metadata format.")

    file_path = os.path.join(STATIC_FILES_PATH, 'text_data', filename)
    if not os.path.isfile(file_path):
        logger.error(f"File not found: {file_path}")
        abort(404, description="File not found")

    file_size = os.path.getsize(file_path)
    processing_time = time.time() - kwargs['start_time']
    log_download(
        filename,
        kwargs['client_ip'],
        kwargs['country'],
        kwargs['region'],
        kwargs['city'],
        file_size,
        processing_time
    )
    logger.info(
        f"Served {filename} (size {file_size}) "
        f"to {kwargs['client_ip']} in {processing_time:.2f} seconds"
    )

    return send_file(file_path, as_attachment=True, download_name=with_data_version(filename))


@app.route("/download", methods=['POST'])
@log_request(logger)
def download_bundle(**kwargs):
    """
    Dynamically creates and serves a zip file of texts for a given scheme.
    Caches the generated zip file in memory.
    """
    client_ip = kwargs['client_ip']
    if 'scheme' not in request.form:
        logger.warning(f"Download request from {client_ip} failed: 'scheme' parameter missing.")
        abort(400, "Invalid request, 'scheme' required in form data.")

    scheme = request.form.get('scheme')
    if not isinstance(scheme, str):
        logger.warning(f"Download request from {client_ip} failed: 'scheme' parameter was not a string.")
        abort(400, "Invalid request, 'scheme' must be a string.")

    scheme = scheme.upper()
    # Basic validation for scheme from docstring of combine function.
    if scheme not in ['DEV', 'HK', 'IAST', 'VH']:
        logger.warning(f"Download request from {client_ip} failed: Invalid scheme '{scheme}'.")
        abort(400, "Invalid scheme specified. Must be one of DEV, HK, IAST, VH.")

    # --- Caching ---
    cache_key = f"muktalib_bundle_{scheme}_{DATA_VERSION}.zip"
    user_facing_filename = f"muktalib_{scheme}_download_{DATA_VERSION}.zip"

    log_message_suffix = ""
    if cache_key in app.cache:
        log_message_suffix = "(cache hit)"
        file_to_send = io.BytesIO(app.cache[cache_key])
    else:
        log_message_suffix = "(cache miss, generating)"
        # --- Zip file creation ---
        memory_file = io.BytesIO()
        with zipfile.ZipFile(memory_file, 'w', zipfile.ZIP_DEFLATED) as zf:
            for record in FULL_METADATA.values():
                try:
                    html_content = combine(record, scheme, for_download=True)
                    filename = record['filename']
                    zf.writestr(filename, html_content)
                except FileNotFoundError:
                    # Some files might not exist for all schemes, log and continue
                    logger.warning(f"File not found for record {record.get('Catalog number', 'Unknown')} and scheme {scheme}. Skipping.")
                    continue

        app.cache[cache_key] = memory_file.getvalue()
        memory_file.seek(0)
        file_to_send = memory_file

    processing_time = time.time() - kwargs['start_time']

    file_size = len(file_to_send.getbuffer())
    log_download(
        user_facing_filename,
        client_ip,
        kwargs['country'],
        kwargs['region'],
        kwargs['city'],
        file_size,
        processing_time
    )

    logger.info(
        f"Served bundle '{user_facing_filename}' to {client_ip} from {kwargs['city']}, {kwargs['region']}, {kwargs['country']} "
        f"in {processing_time:.2f} seconds {log_message_suffix}"
    )

    return send_file(
        file_to_send,
        as_attachment=True,
        download_name=user_facing_filename,
        mimetype='application/zip'
    )


@app.route("/texts/<scheme>/<catalog_number>")
@log_request(logger)
def view_text(scheme, catalog_number, **kwargs):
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

    download_url = f"/texts/{scheme}/{catalog_number}/download"

    try:
        html_content = combine(record, upper_scheme, download_url=download_url)
    except FileNotFoundError:
        abort(404, description="Text content not found for the specified scheme.")

    client_ip = kwargs['client_ip']
    country = kwargs['country']
    region = kwargs['region']
    city = kwargs['city']
    processing_time = time.time() - kwargs['start_time']

    filename = record['filename']
    file_size = len(html_content.encode('utf-8'))
    log_download(
        filename,
        client_ip,
        country,
        region,
        city,
        file_size,
        processing_time
    )

    logger.info(
        f"Viewed text {catalog_number} (scheme {upper_scheme}) "
        f"by {client_ip} from {city}, {region}, {country} "
        f"in {processing_time:.2f} seconds"
    )

    from urllib.parse import quote
    response = make_response(html_content)
    response.headers['Content-Type'] = 'text/html; charset=utf-8'
    ascii_filename = filename.encode('ascii', 'replace').decode('ascii')
    utf8_filename = quote(filename)
    response.headers['Content-Disposition'] = (
        f"inline; filename=\"{ascii_filename}\"; filename*=UTF-8''{utf8_filename}"
    )
    return response


@app.route("/texts/<scheme>/<catalog_number>/download")
@log_request(logger)
def download_text(scheme, catalog_number, **kwargs):
    """
    Serves a single text file as a download.
    """
    if catalog_number not in FULL_METADATA:
        abort(404, description="Text not found for this catalog number.")

    upper_scheme = scheme.upper()
    if upper_scheme not in ['DEV', 'HK', 'IAST', 'VH']:
        abort(400, "Invalid scheme specified. Must be one of DEV, HK, IAST, VH.")

    record = FULL_METADATA[catalog_number]

    try:
        html_content = combine(record, upper_scheme, for_download=True)
    except FileNotFoundError:
        abort(404, description="Text content not found for the specified scheme.")

    client_ip = kwargs['client_ip']
    country = kwargs['country']
    region = kwargs['region']
    city = kwargs['city']
    processing_time = time.time() - kwargs['start_time']

    filename = record['filename']
    file_size = len(html_content.encode('utf-8'))
    log_download(
        filename,
        client_ip,
        country,
        region,
        city,
        file_size,
        processing_time
    )

    logger.info(
        f"Downloaded text {catalog_number} (scheme {upper_scheme}) "
        f"by {client_ip} from {city}, {region}, {country} "
        f"in {processing_time:.2f} seconds"
    )

    from urllib.parse import quote
    response = make_response(html_content)
    response.headers['Content-Type'] = 'text/html; charset=utf-8'
    ascii_filename = filename.encode('ascii', 'replace').decode('ascii')
    utf8_filename = quote(filename)
    response.headers['Content-Disposition'] = (
        f"attachment; filename=\"{ascii_filename}\"; filename*=UTF-8''{utf8_filename}"
    )
    return response


@app.route("/curators-overview/<catalog_number>")
def view_curator_overview(catalog_number):
    if catalog_number not in FULL_METADATA:
        abort(404, description="Text not found for this catalog number.")

    record = FULL_METADATA[catalog_number]
    if not record.get('curator_overview'):
        abort(404, description="No curator's overview available for this text.")

    try:
        body_html = load_curator_overview(record)
    except FileNotFoundError:
        abort(404, description="Curator's overview file not found.")

    title = record.get('Uniform title', catalog_number)
    author = record.get('Author') or record.get('Commentator', '')
    return render_template(
        'curator_overview.html',
        title=title,
        author=author,
        catalog_number=catalog_number,
        body_html=body_html,
    )


@app.errorhandler(Exception)
def handle_exception(e):
    """
    Log unhandled exceptions and return a generic error response.
    """
    # Pass through HTTP errors
    if isinstance(e, HTTPException):
        return e

    # Handle and log non-HTTP exceptions
    logger.error(
        "Unhandled Exception: %s", str(e),
        extra={
            "request_method": request.method,
            "request_url": request.url,
            "request_headers": dict(request.headers),
        },
        exc_info=True
    )
    return "Internal Server Error", 500


# The video tour on the About page. Like the KSTS PDFs, video files are not in
# the repo or the image: a host folder is mounted at static/data/video (see the
# Makefile and redeploy.sh). The section only shows when the file is there, so
# a run without the mount (or before the video is copied up) just omits it.
TOUR_VIDEO = 'video/muktabodha-tour.mp4'
TOUR_VIDEO_POSTER = 'video/muktabodha-tour-poster.jpg'   # optional


def static_data_url_if_present(relative_path):
    """URL of a file under static/data, or None if it isn't there (checked per request)."""
    if os.path.isfile(os.path.join(STATIC_FILES_PATH, relative_path)):
        return url_for('static', filename=f'data/{relative_path}')
    return None


@app.route("/about")
def about():
    return render_template(
        "about.html",
        app_version=APP_VERSION,
        data_version=DATA_VERSION,
        tour_video_url=static_data_url_if_present(TOUR_VIDEO),
        tour_video_poster_url=static_data_url_if_present(TOUR_VIDEO_POSTER),
    )

# @app.route("/history/etext-library")
# def history_etext_library():
#     return render_template("history/etext-library.html")
#
# @app.route("/history/ifp-transcripts")
# def history_ifp_transcripts():
#     return render_template("history/ifp-transcripts.html")
#
# @app.route("/history/gokarna-vedic")
# def history_gokarna_vedic():
#     return render_template("history/gokarna-vedic.html")

@app.route("/")
@log_request(logger)
def index(**kwargs):
    logger.info(f"Index page viewed by {kwargs['client_ip']} from {kwargs['city']}, {kwargs['region']}, {kwargs['country']}")
    return render_template(
        "index.html",
        static_files_path=STATIC_FILES_PATH,
        file_data=CUSTOM_METADATA,
        app_version=APP_VERSION,
        data_version=DATA_VERSION,
        data_repo_code_version=DATA_REPO_CODE_VERSION,
        top_traditions=TOP_TRADITIONS,
        more_traditions=MORE_TRADITIONS,
        total_items=TOTAL_ITEMS,
        tradition_descriptions=TRADITION_DESCRIPTIONS,
        genre_descriptions=GENRE_DESCRIPTIONS,
        genres=GENRES,
        genre_counts=genre_counts,
        library_description=LIBRARY_DESCRIPTION.get("Muktabodha Digital Library", ""),
        new_items_by_date=NEW_ITEMS_BY_DATE,
    )


if __name__ == "__main__":
    # Enable debug mode for local development
    app.run(debug=True, host="0.0.0.0", port=5050)