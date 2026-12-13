#!/usr/bin/env python3
"""HTTP(S) health and sampled uptime checker; TLS verification stays enabled."""
import argparse
import ssl
import time
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPSHandler, HTTPRedirectHandler, Request


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclass(frozen=True)
class Result:
    up: bool
    status: int | None
    elapsed_ms: float
    detail: str


def check(url, timeout=5, ca=None):
    start = time.monotonic()
    status = None
    try:
        context = ssl.create_default_context(cafile=ca)
        opener = build_opener(NoRedirect(), HTTPSHandler(context=context))
        with opener.open(Request(url, headers={'User-Agent': 'Wisecow-QA-Health/1.0'}), timeout=timeout) as response:
            status = response.status
            # Read a byte to catch an immediately stalled response body.
            response.read(1)
        up = 200 <= status < 300
        detail = f'HTTP {status}'
    except HTTPError as exc:
        status, up, detail = exc.code, False, f'HTTP {exc.code}'
        exc.close()
    except (URLError, OSError, ValueError) as exc:
        up, detail = False, str(exc)
    return Result(up, status, (time.monotonic() - start) * 1000, detail)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('url')
    p.add_argument('--timeout', type=float, default=5)
    p.add_argument('--count', type=int, default=1)
    p.add_argument('--interval', type=float, default=5)
    p.add_argument('--ca', help='Trusted CA/certificate for local TLS')
    a = p.parse_args()
    if urlsplit(a.url).scheme not in ('http', 'https') or not urlsplit(a.url).hostname or a.count < 1 or not a.timeout > 0 or not a.interval >= 0:
        p.error('HTTP(S) URL and valid count, timeout and interval required')
    healthy = 0
    for i in range(a.count):
        result = check(a.url, a.timeout, a.ca)
        healthy += result.up
        print(f'{time.strftime("%Y-%m-%dT%H:%M:%S%z")} {"UP" if result.up else "DOWN"} | {result.detail} | {result.elapsed_ms:.1f} ms', flush=True)
        if i + 1 < a.count:
            time.sleep(a.interval)
    print(f'Sampled availability: {healthy}/{a.count} ({100 * healthy/a.count:.2f}%)')
    return 0 if healthy == a.count else 1


if __name__ == '__main__':
    raise SystemExit(main())
