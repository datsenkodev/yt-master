"""Tiny urllib wrapper. Adapters call `request`; tests replace it with a fake."""
import json, urllib.error, urllib.parse, urllib.request

from .base import PostingError

TIMEOUT = 300


def request(method, url, *, headers=None, json_body=None, form=None, data=None, params=None,
            want="json"):
    """Send one request. Returns (status, headers, body) where body is parsed JSON when want="json"."""
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    headers = dict(headers or {})
    if json_body is not None:
        data = json.dumps(json_body).encode()
        headers.setdefault("Content-Type", "application/json; charset=UTF-8")
    elif form is not None:
        data = urllib.parse.urlencode(form).encode()
        headers.setdefault("Content-Type", "application/x-www-form-urlencoded")
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            raw = r.read()
            return r.status, dict(r.headers), _parse(raw, want)
    except urllib.error.HTTPError as e:
        raw = e.read()
        raise PostingError(f"{method} {_redact(url)} -> HTTP {e.code}: {raw[:600].decode('utf-8', 'replace')}")
    except urllib.error.URLError as e:
        raise PostingError(f"{method} {_redact(url)} -> {e.reason}")


def _parse(raw, want):
    if want != "json":
        return raw
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except ValueError:
        return {"raw": raw[:600].decode("utf-8", "replace")}


def _redact(url):
    """Never print tokens that ride in query strings."""
    p = urllib.parse.urlsplit(url)
    q = [(k, "***" if "token" in k or "secret" in k else v) for k, v in urllib.parse.parse_qsl(p.query)]
    return urllib.parse.urlunsplit(p._replace(query=urllib.parse.urlencode(q)))
