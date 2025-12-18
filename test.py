import httpx
import json
import subprocess
from typing import Dict

FASTAPI_URL = "http://127.0.0.1:8000/"
FLASK_URL = "http://127.0.0.1:8001/"

HTTP_METHODS = [
    "GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD",
    "TRACE", "CONNECT",
    "GETT", "FAKE", "HELLO", "123",
]

PATHS = [
    "", "test", "api", "json", "unknown/route", "?x=1&y=2",
    "calc", "data/info", "/", "docs", "openapi/json"
] + [str(i) for i in range(-2, 6)] + [
    "cause_400", "cause_401", "cause_403", "cause_404", "cause_500"
]

DEFAULT_HEADERS = {}
DEFAULT_BODY = None

CURL_FLAGS = [
    "-i",
    "--compressed",
    "--http1.0",
    "--http2",
    "--max-time", "5",
    "-L",
]

MALFORMED_TESTS = [
    {"method": "GET", "path": "", "headers": {"Bad\x00Header": "value"}},
    {"method": "GET", "path": "", "headers": {"X-CRLF": "line\r\nInjected: test"}},
    {"method": "GET", "path": "", "headers": {"": "empty-header-name"}},
    {"method": "POST", "path": "json", "headers": {"Content-Type": "application/json"}, "body": "{bad-json"},
    {"method": "POST", "path": "api", "headers": {"Content-Length": "-10"}, "body": "abc"},
    {"method": "POST", "path": "api", "headers": {"Content-Length": "999999999999"}},
    {"method": "get ", "path": "test"},
    {"method": "po st", "path": "api"},
    {"method": "DeLeTe", "path": "data/info"},
    {"method": "GET", "path": "data/\x80\x81"},
    {"method": "GET", "path": "calc/%ZZ"},
    {"method": "GET", "path": "", "headers": {"Host": "localhost\r\nAnother: injected"}},
    {"curl_extra": "--http0.9"},
    {"curl_extra": "--http3"},
]

def filtered_headers(h: Dict[str, str]):
    return {k.lower(): v for k, v in h.items() if k.lower() not in ["date", "server", "connection"]}

def compare_responses(r1: httpx.Response, r2: httpx.Response):
    diffs = []
    if r1.status_code != r2.status_code:
        diffs.append(f"Status codes differ ({r1.status_code} vs {r2.status_code})")
    if filtered_headers(r1.headers) != filtered_headers(r2.headers):
        diffs.append("Headers differ")
    if r1.text.strip() != r2.text.strip():
        diffs.append("Body differs")
    len1 = r1.headers.get("content-length")
    len2 = r2.headers.get("content-length")
    if len1 != len2:
        diffs.append(f"Content-Length differs ({len1} vs {len2})")
    return diffs

def run_curl(url: str, method: str, extra: str = "", timeout_sec: int = 6):
    base_cmd = ["curl", "-sS"] + CURL_FLAGS
    if extra:
        base_cmd += extra.split()
    base_cmd += ["-X", method, url]
    try:
        result = subprocess.run(base_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout_sec)
        return result.stdout.decode("utf-8", errors="ignore"), result.stderr.decode("utf-8", errors="ignore")
    except subprocess.TimeoutExpired:
        return "", f"[Timeout after {timeout_sec}s]"

def print_difference(method, path, curl_fast_cmd, curl_flask_cmd, fast_out, flask_out, headers=None, body=None):
    print("=" * 90)
    print(f"[❗] DIFFERENCE FOUND")
    print(f"Method: {method}")
    print(f"Path: {path}")
    if headers: print("Headers:", headers)
    if body: print("Body:", body)
    print("Curl Command:")
    print("FastAPI:", curl_fast_cmd)
    print("Flask:", curl_flask_cmd)
    print("\nFastAPI Output (cleaned):\n", fast_out[:1000])
    print("\nFlask Output (cleaned):\n", flask_out[:1000])
    print("=" * 90)

def main():
    total = 0
    print("🚀 Starting improved behavioral + malformed test suite...\n")

    with httpx.Client(follow_redirects=True, timeout=5.0) as client:
        # تست‌های عادی
        for method in HTTP_METHODS:
            for path in PATHS:
                total += 1
                url_fast = FASTAPI_URL + path
                url_flask = FLASK_URL + path
                curl_fast_cmd = f"curl -sS {' '.join(CURL_FLAGS)} -X {method} {url_fast}"
                curl_flask_cmd = f"curl -sS {' '.join(CURL_FLAGS)} -X {method} {url_flask}"

                try:
                    r_fast = client.request(method, url_fast, headers=DEFAULT_HEADERS, content=DEFAULT_BODY)
                    r_flask = client.request(method, url_flask, headers=DEFAULT_HEADERS, content=DEFAULT_BODY)

                    diffs = compare_responses(r_fast, r_flask)
                    if diffs:
                        fast_out = f"{r_fast.headers}\n{r_fast.text}"
                        flask_out = f"{r_flask.headers}\n{r_flask.text}"
                        print_difference(method, path, curl_fast_cmd, curl_flask_cmd, fast_out, flask_out)
                        return

                    curl_fast_out, curl_fast_err = run_curl(url_fast, method)
                    curl_flask_out, curl_flask_err = run_curl(url_flask, method)
                    # پاکسازی هدرهای متغیر برای curl
                    def clean_curl(out):
                        lines = out.splitlines()
                        return "\n".join([l for l in lines if not l.lower().startswith(("date:", "server:", "connection:"))])
                    if clean_curl(curl_fast_out).strip() != clean_curl(curl_flask_out).strip():
                        print_difference(method, path, curl_fast_cmd, curl_flask_cmd, clean_curl(curl_fast_out), clean_curl(curl_flask_out))
                        return

                except Exception as e:
                    print(f"[!] Exception on {method} {path}: {e}")
                    return

        # تست‌های معیوب
        for i, t in enumerate(MALFORMED_TESTS, 1):
            total += 1
            method = t.get("method", "GET")
            path = t.get("path", "")
            headers = t.get("headers", {})
            body = t.get("body")
            curl_extra = t.get("curl_extra")
            url_fast = FASTAPI_URL + path
            url_flask = FLASK_URL + path
            curl_fast_cmd = f"curl -sS {' '.join(CURL_FLAGS)} {curl_extra or ''} -X {method} {url_fast}"
            curl_flask_cmd = f"curl -sS {' '.join(CURL_FLAGS)} {curl_extra or ''} -X {method} {url_flask}"

            try:
                if curl_extra:
                    curl_fast_out, _ = run_curl(url_fast, method, curl_extra)
                    curl_flask_out, _ = run_curl(url_flask, method, curl_extra)
                    def clean_curl(out):
                        lines = out.splitlines()
                        return "\n".join([l for l in lines if not l.lower().startswith(("date:", "server:", "connection:"))])
                    if clean_curl(curl_fast_out).strip() != clean_curl(curl_flask_out).strip():
                        print_difference(method, path, curl_fast_cmd, curl_flask_cmd, clean_curl(curl_fast_out), clean_curl(curl_flask_out))
                    continue

                r_fast = client.request(method, url_fast, headers=headers, content=body)
                r_flask = client.request(method, url_flask, headers=headers, content=body)
                diffs = compare_responses(r_fast, r_flask)
                if diffs:
                    fast_out = f"{r_fast.headers}\n{r_fast.text}"
                    flask_out = f"{r_flask.headers}\n{r_flask.text}"
                    print_difference(method, path, curl_fast_cmd, curl_flask_cmd, fast_out, flask_out, headers, body)

            except Exception as e:
                print(f"[!] Malformed test exception: {e}")

    print(f"\n✅ No differences found after {total} total tests.")

if __name__ == "__main__":
    main()
