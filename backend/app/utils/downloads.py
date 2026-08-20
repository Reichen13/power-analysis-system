"""Helpers for browser-compatible spreadsheet downloads."""

from io import BytesIO
from urllib.parse import quote

from flask import send_file


XLSX_MIMETYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def send_xlsx(source, *, ascii_name, display_name):
    """Return an XLSX attachment with both ASCII and UTF-8 filenames.

    Some embedded browsers ignore ``filename*``. Werkzeug's automatic ASCII
    fallback for an all-Chinese filename can therefore become just ``.xlsx``.
    Supplying a stable ASCII fallback keeps direct downloads usable while
    modern browsers still show the intended Chinese filename.
    """
    if (
        not ascii_name
        or not ascii_name.isascii()
        or not ascii_name.lower().endswith(".xlsx")
        or any(char in ascii_name for char in '"\r\n/\\;')
    ):
        raise ValueError("ascii_name must be a safe ASCII .xlsx filename")
    if not display_name or not display_name.lower().endswith(".xlsx"):
        raise ValueError("display_name must be an .xlsx filename")

    payload = BytesIO(source) if isinstance(source, (bytes, bytearray)) else source
    response = send_file(
        payload,
        mimetype=XLSX_MIMETYPE,
        as_attachment=True,
        download_name=ascii_name,
    )
    response.headers["Content-Disposition"] = (
        f'attachment; filename="{ascii_name}"; '
        f"filename*=UTF-8''{quote(display_name, safe='')}"
    )
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response
