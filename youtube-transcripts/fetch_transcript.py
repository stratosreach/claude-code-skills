#!/usr/bin/env python3
"""Robust YouTube transcript fetcher for the youtube-transcripts skill.

Cache-first + throttle + retry-with-backoff + OPTIONAL rotating-proxy fallback,
so ordinary single-video use never trips YouTube's per-IP rate block (HTTP 429 /
IpBlocked), and a block that does happen ends in a clear message instead of a
stack trace.

Requires: pip install youtube-transcript-api

Usage:
    python fetch_transcript.py <video-id-or-url> [--print] [--no-cache] [--lang en]

Behavior:
  1. Resolve the 11-char video id from an id or any youtube URL form.
  2. Cache-first: if <cache dir>/yt_<id>.txt exists and is non-empty, use it (no network).
     The cache dir is $YT_CACHE_DIR if set, otherwise your OS temp folder.
  3. Otherwise fetch with a small pre-request throttle + retry/backoff on block.
  4. Write the transcript to the cache file. Print a status line; add --print to
     also dump the text to stdout (default is quiet: read the cache file yourself).

Optional proxy (OFF by default; only used if configured). It rotates the exit IP so
you don't trip the per-IP limit. Set environment variables, or put KEY=VALUE lines
in a file and point YT_ENV_FILE at it:
  - Webshare rotating residential:
        YT_WEBSHARE_USER=<your username>
        YT_WEBSHARE_PASS=<your password>
  - Or a generic proxy URL:
        YT_PROXY_HTTP=http://<user>:<pass>@<host>:<port>
        YT_PROXY_HTTPS=http://<user>:<pass>@<host>:<port>
Tunables (env, optional): YT_THROTTLE_SECONDS (default 1.5), YT_MAX_RETRIES (default 3).
"""
import argparse
import os
import re
import sys
import tempfile
import time
import pathlib

CACHE_DIR = pathlib.Path(os.environ.get("YT_CACHE_DIR") or tempfile.gettempdir())


def resolve_id(s: str) -> str:
    s = s.strip()
    # already a bare 11-char id
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", s):
        return s
    # youtu.be/<id>, watch?v=<id>, /shorts/<id>, /embed/<id>
    m = re.search(r"(?:v=|/shorts/|/embed/|youtu\.be/)([A-Za-z0-9_-]{11})", s)
    if m:
        return m.group(1)
    raise SystemExit(f"ERROR: could not parse a video id from: {s!r}")


def load_env_file():
    """Best-effort: if YT_ENV_FILE points at a KEY=VALUE file, fold its lines into
    os.environ (never overwrites variables that are already set)."""
    path = os.environ.get("YT_ENV_FILE")
    if not path:
        return
    f = pathlib.Path(path).expanduser()
    if not f.exists():
        print(f"  note: YT_ENV_FILE not found: {f}", file=sys.stderr)
        return
    try:
        for line in f.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k, v = k.strip(), v.strip().strip('"').strip("'")
            if k and k not in os.environ:
                os.environ[k] = v
    except Exception:
        pass


def build_proxy_config():
    """Return (ProxyConfig, mode) if proxy settings are present, else (None, "direct")."""
    user = os.environ.get("YT_WEBSHARE_USER")
    pw = os.environ.get("YT_WEBSHARE_PASS")
    if user and pw:
        from youtube_transcript_api.proxies import WebshareProxyConfig
        return WebshareProxyConfig(proxy_username=user, proxy_password=pw), "webshare"
    http_url = os.environ.get("YT_PROXY_HTTP")
    https_url = os.environ.get("YT_PROXY_HTTPS")
    if http_url or https_url:
        from youtube_transcript_api.proxies import GenericProxyConfig
        return GenericProxyConfig(http_url=http_url, https_url=https_url), "generic"
    return None, "direct"


def parse_args():
    ap = argparse.ArgumentParser(
        description="Fetch a YouTube transcript (cache-first, throttled, retries on rate block).")
    ap.add_argument("target", help="video id or any YouTube URL")
    ap.add_argument("--print", dest="do_print", action="store_true",
                    help="also print the transcript text to stdout")
    ap.add_argument("--no-cache", action="store_true", help="ignore a cached copy and refetch")
    ap.add_argument("--lang", default="en", help="preferred caption language (default en)")
    return ap.parse_args()


def main():
    a = parse_args()
    vid = resolve_id(a.target)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache = CACHE_DIR / f"yt_{vid}.txt"

    # 1) cache-first
    if cache.exists() and cache.stat().st_size > 0 and not a.no_cache:
        text = cache.read_text(encoding="utf-8")
        print(f"RESULT: cached | words={len(text.split())} | path={cache}")
        if a.do_print:
            print("---")
            print(text)
        return

    load_env_file()
    proxy_config, proxy_mode = build_proxy_config()
    throttle = float(os.environ.get("YT_THROTTLE_SECONDS", "1.5"))
    max_retries = int(os.environ.get("YT_MAX_RETRIES", "3"))

    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        from youtube_transcript_api import IpBlocked, RequestBlocked
    except ImportError:
        raise SystemExit("ERROR: youtube-transcript-api is not installed (or is older than 1.x). "
                         "Run: pip install -U youtube-transcript-api")

    api = YouTubeTranscriptApi(proxy_config=proxy_config) if proxy_config else YouTubeTranscriptApi()

    last_err = None
    for attempt in range(1, max_retries + 1):
        try:
            if throttle > 0:
                time.sleep(throttle)  # pre-request throttle keeps us under the limit
            t = api.fetch(vid, languages=(a.lang, "en"))
            text = " ".join(s.text for s in t)
            cache.write_text(text, encoding="utf-8")
            print(f"RESULT: ok | proxy={proxy_mode} | words={len(text.split())} | path={cache}")
            if a.do_print:
                print("---")
                print(text)
            return
        except (IpBlocked, RequestBlocked) as e:
            last_err = e
            # A rotating proxy picks its own exit IPs, so a block there is terminal for us.
            if proxy_mode != "direct":
                break
            if attempt < max_retries:
                backoff = 5 * attempt
                print(f"  blocked (attempt {attempt}/{max_retries}); backing off {backoff}s...", file=sys.stderr)
                time.sleep(backoff)
        except Exception as e:
            last_err = e
            break

    kind = type(last_err).__name__ if last_err else "Unknown"
    print(f"RESULT: error | kind={kind} | proxy={proxy_mode} | id={vid}")
    if kind in ("IpBlocked", "RequestBlocked"):
        print("  -> YouTube rate-blocked this IP. Options: wait ~30-60 min, switch IP "
              "(phone hotspot), or set YT_WEBSHARE_USER/YT_WEBSHARE_PASS (rotating "
              "residential proxy) in the environment or in a file named by YT_ENV_FILE.",
              file=sys.stderr)
    else:
        print(f"  -> {str(last_err)[:200]}", file=sys.stderr)
    sys.exit(2)


if __name__ == "__main__":
    main()
