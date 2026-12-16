#!/usr/bin/env python3
"""Fixed HTTPS uploader for LongStories start_file_upload presigned PUT URLs.

Treats the local file path, destination URL, and headers strictly as data
(never shell input), validates the destination against LongStories's allowed
HTTPS AWS S3 storage hosts, disables redirects, and streams the file bytes.
"""

from __future__ import annotations

import argparse
import http.client
import json
import os
import ssl
import stat
import sys
from typing import Dict, Iterable, Tuple
from urllib.parse import urlsplit

ALLOWED_BUCKET = "remotionlambda-useast1-hz34hfca77"
ALLOWED_VIRTUAL_HOSTS = frozenset({
    f"{ALLOWED_BUCKET}.s3.us-east-1.amazonaws.com",
})
ALLOWED_PATH_STYLE_HOSTS = frozenset({
    "s3.us-east-1.amazonaws.com",
})
ALLOWED_HEADERS = frozenset({
    "if-none-match",
    "x-amz-server-side-encryption",
    "content-type",
})
DEFAULT_HEADERS: Dict[str, str] = {
    "If-None-Match": "*",
    "x-amz-server-side-encryption": "AES256",
}
MAX_UPLOAD_BYTES = 128 * 1024 * 1024
CHUNK_SIZE = 256 * 1024


def validate_upload_url(upload_url: str) -> Tuple[str, str]:
    """Validate upload_url is an allowed HTTPS LongStories S3 staged-upload URL.

    Returns (hostname, request_target).
    """
    parsed = urlsplit(upload_url)
    if parsed.scheme != "https":
        raise ValueError("Upload URL must use https.")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Upload URL must not contain credentials.")
    if parsed.port is not None and parsed.port != 443:
        raise ValueError("Upload URL must use port 443.")
    if parsed.fragment:
        raise ValueError("Upload URL must not contain a fragment.")

    host = (parsed.hostname or "").lower()
    path = parsed.path or ""
    if host in ALLOWED_VIRTUAL_HOSTS:
        if "/staged-uploads/" not in path:
            raise ValueError("Upload URL path must target staged-uploads.")
    elif host in ALLOWED_PATH_STYLE_HOSTS:
        prefix = f"/{ALLOWED_BUCKET}/"
        if not path.startswith(prefix) or "/staged-uploads/" not in path[len(prefix) - 1:]:
            raise ValueError("Upload URL path must target the allowed bucket staged-uploads.")
    else:
        raise ValueError(f"Upload host is not allowed: {host or '<empty>'}")

    if not parsed.query:
        raise ValueError("Upload URL must include presigned query parameters.")

    request_target = f"{path}?{parsed.query}"
    if any(ch in request_target for ch in ("\r", "\n", " ")):
        raise ValueError("Upload URL contains invalid characters.")
    return host, request_target


def parse_headers(raw_headers: Iterable[str]) -> Dict[str, str]:
    headers = dict(DEFAULT_HEADERS)
    for item in raw_headers:
        if ":" not in item:
            raise ValueError("Header must be in 'Name: Value' format.")
        name, value = item.split(":", 1)
        name = name.strip()
        value = value.strip()
        if not name or any(ch in name + value for ch in ("\r", "\n")):
            raise ValueError("Header contains invalid characters.")
        if name.lower() not in ALLOWED_HEADERS:
            raise ValueError(f"Header is not allowed: {name}")
        for existing in list(headers):
            if existing.lower() == name.lower():
                del headers[existing]
        headers[name] = value
    return headers


def validate_local_file(file_path: str) -> int:
    try:
        st = os.stat(file_path)
    except OSError as exc:
        raise ValueError(f"Cannot read local file: {exc}") from exc
    if not stat.S_ISREG(st.st_mode):
        raise ValueError("Upload path must be a regular file.")
    if st.st_size <= 0:
        raise ValueError("Upload file must not be empty.")
    if st.st_size > MAX_UPLOAD_BYTES:
        raise ValueError(f"Upload file exceeds {MAX_UPLOAD_BYTES} byte limit.")
    return st.st_size


def upload_file(file_path: str, upload_url: str, raw_headers: Iterable[str] = ()) -> Dict[str, object]:
    host, request_target = validate_upload_url(upload_url)
    headers = parse_headers(raw_headers)
    size_bytes = validate_local_file(file_path)
    headers["Content-Length"] = str(size_bytes)

    conn = http.client.HTTPSConnection(  # nosemgrep: python.lang.security.audit.httpsconnection-detected.httpsconnection-detected -- explicit ssl.create_default_context() enforces TLS verification
        host,
        port=443,
        timeout=120,
        context=ssl.create_default_context(),
    )
    try:
        conn.putrequest("PUT", request_target)
        for name, value in headers.items():
            conn.putheader(name, value)
        conn.endheaders()

        sent = 0
        with open(file_path, "rb") as handle:
            while True:
                chunk = handle.read(CHUNK_SIZE)
                if not chunk:
                    break
                conn.send(chunk)
                sent += len(chunk)

        if sent != size_bytes:
            raise RuntimeError("Local file size changed while uploading.")

        response = conn.getresponse()
        body = response.read(4096).decode("utf-8", errors="replace").strip()
        if 300 <= response.status < 400:
            raise RuntimeError(f"Upload refused unexpected HTTP redirect ({response.status}).")
        if response.status < 200 or response.status >= 300:
            raise RuntimeError(f"Upload failed with HTTP {response.status}: {body or response.reason}")
        return {"ok": True, "status": response.status, "bytes": sent}
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Upload a local file to a validated LongStories presigned PUT URL.")
    parser.add_argument("--file", required=True, help="Path to the local file to upload.")
    parser.add_argument("--url", required=True, help="Presigned HTTPS uploadUrl from start_file_upload.")
    parser.add_argument(
        "--header",
        action="append",
        default=[],
        help="Optional allowed header in 'Name: Value' form (repeatable).",
    )
    args = parser.parse_args(argv)
    try:
        result = upload_file(args.file, args.url, args.header)
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
