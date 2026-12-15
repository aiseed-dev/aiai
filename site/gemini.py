# SPDX-License-Identifier: AGPL-3.0-or-later
"""Gemini, called by REST: with GOOGLE_API_KEY set, the Gemini API (a key
from a project without billing stays in the free tier); otherwise Vertex AI
on Google Cloud with the machine's service account. Used by the site search
of site/server.py. Only the standard library is used.

    text = generate(contents, schema={...})

contents is a list of {"role": "user" | "model", "text": "..."}.
"""
import json
import os
import threading
import time
import urllib.error
import urllib.request

MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
KEY = os.environ.get("GOOGLE_API_KEY", "")
META = "http://metadata.google.internal/computeMetadata/v1/"
_token = {"value": "", "until": 0.0}
_lock = threading.Lock()


class GeminiError(Exception):
    """Gemini gave no usable answer; the message can be shown to the person."""


def _meta(path):
    req = urllib.request.Request(META + path, headers={"Metadata-Flavor": "Google"})
    with urllib.request.urlopen(req, timeout=5) as r:
        return r.read().decode()


def _bearer():
    with _lock:
        if time.time() > _token["until"] - 60:
            d = json.loads(_meta("instance/service-accounts/default/token"))
            _token.update(value=d["access_token"], until=time.time() + d["expires_in"])
        return _token["value"]


def _post(model, body, timeout, waits=(5, 20)):
    """The answer; when the model is busy (429, 503), it waits and asks again, once per wait."""
    for n in range(len(waits) + 1):
        try:
            if KEY:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
                auth = {"x-goog-api-key": KEY}
            else:
                project = _meta("project/project-id")
                url = (f"https://aiplatform.googleapis.com/v1/projects/{project}/locations/global/"
                       f"publishers/google/models/{model}:generateContent")
                auth = {"Authorization": f"Bearer {_bearer()}"}
            req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                         headers=auth | {"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (429, 503) and n < len(waits):
                time.sleep(waits[n])
                continue
            raise GeminiError(f"Gemini が答えませんでした({e.code})") from e
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise GeminiError("Gemini につながりませんでした") from e


def generate(contents, schema=None, max_tokens=8192, temperature=0.3, timeout=180, waits=(5, 20)):
    """The text of one answer. schema, a JSON schema, asks for JSON of that shape."""
    body = {"contents": [{"role": c["role"], "parts": [{"text": c["text"]}]} for c in contents],
            "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens}}
    if schema:
        body["generationConfig"] |= {"responseMimeType": "application/json", "responseSchema": schema}
    answer = _post(MODEL, body, timeout, waits)
    parts = (answer.get("candidates") or [{}])[0].get("content", {}).get("parts", [])
    text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
    if not text:
        raise GeminiError("Gemini の答えが空でした")
    return text
