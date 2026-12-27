"""Exact-commit Render deployment and public, read-only release probes."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import time
from urllib.parse import parse_qs, urlsplit

import httpx

ROOT = Path(__file__).resolve().parents[2]
STAGING = "https://kultiva-staging.onrender.com"
SHA = re.compile("[0-9a-f]{40}")
SEMVER = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")


def version():
    value = (ROOT / "VERSION").read_text().strip()
    notes = (ROOT / "CHANGELOG.md").read_text()
    if not SEMVER.fullmatch(value) or not notes.startswith(f"# Cultinex changelog\n\n## {value}\n"):
        raise ValueError("VERSION must match the first changelog section")
    if "### Rollback" not in notes.split("\n## ", 2)[1]:
        raise ValueError("Missing rollback instructions")
    return value


def validate_target(origin, hook, service):
    if not re.fullmatch(r"https://[a-z0-9.-]+", origin):
        raise ValueError("Supply an HTTPS origin without a trailing slash")
    if not re.fullmatch("srv-[a-z0-9]+", service):
        raise ValueError("Invalid Render service ID")
    url = urlsplit(hook)
    if (url.scheme != "https" or url.netloc != "api.render.com" or url.fragment
            or url.path != "/deploy/" + service or set(parse_qs(url.query)) != {"key"}):
        raise ValueError("Missing or mismatched environment deploy hook")


def trigger(hook, sha):
    if not SHA.fullmatch(sha):
        raise ValueError("Expected full commit SHA")
    try:
        response = httpx.post(hook + "&ref=" + sha, timeout=30)
        if not response.is_success:
            raise RuntimeError(f"Render rejected deploy with HTTP {response.status_code}")
    except httpx.HTTPError:
        raise RuntimeError("Render hook request failed. Check deploy history before retrying.") from None


def build(origin):
    response = httpx.get(origin + "/health/build", timeout=30)
    if response.status_code == 404 and origin == STAGING:
        # Last verified staging build before /health/build was introduced.
        legacy = httpx.get(origin + "/openapi.json", timeout=20).json()["info"]
        if legacy["version"] == "0.7.0":
            return {"version":"0.7.0", "environment":"staging",
                    "commit":"f8c542bd7bbaaa2cf006ae35653c792b99613333"}
    response.raise_for_status()
    data = response.json()
    if not SHA.fullmatch(data["commit"]):
        raise ValueError("Service has no hosted build identifier")
    return data


def smoke(origin, sha, environment):
    with httpx.Client(base_url=origin, timeout=25) as client:
        for path, expected in [("/health", 200), ("/health/ready", 200), ("/api/v1/pricing", 200),
                               ("/api/v1/auth/me", 401), ("/api/v1/admin/users", 401),
                               ("/developer", 401), ("/api/v1/developer/status", 401)]:
            response = client.get(path)
            if response.status_code != expected:
                raise RuntimeError(f"{path} expected {expected}, received {response.status_code}")
            if path == "/health/ready" and response.json().get("status") != "ready":
                raise RuntimeError("Database readiness failed")
        info = build(origin)
        if info["commit"] != sha or info["environment"] != environment:
            raise RuntimeError("Unexpected service or build")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for width, page_path, selector in [(390, "/app/workspace.html", "#login"),
                                           (1366, "/app/signup.html", "#signup")]:
            page = browser.new_page(viewport={"width": width, "height": 820})
            page.goto(origin + page_path, wait_until="domcontentloaded")
            page.wait_for_selector(selector)
            page.wait_for_selector(".preferences")
            if not page.evaluate("document.documentElement.scrollWidth <= innerWidth"):
                raise RuntimeError("Unexpected horizontal overflow")
            page.close()
        browser.close()
    print(f"API and browser verified on {environment} at {sha}")


def wait_for_build(origin, sha, timeout=720):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if build(origin)["commit"] == sha:
                return
        except (httpx.HTTPError, ValueError, KeyError):
            pass
        time.sleep(12)
    raise RuntimeError("Target did not become live. Inspect Render before retrying.")


def deploy(origin, sha, environment, hook, service):
    validate_target(origin, hook, service)
    previous = build(origin)
    if previous["environment"] != environment:
        raise RuntimeError("Wrong deployment environment")
    old = previous["commit"]
    if old != sha:
        trigger(hook, sha)
        wait_for_build(origin, sha)
    try:
        if build(origin)["version"] != version():
            raise RuntimeError("Unexpected application version")
        smoke(origin, sha, environment)
    except Exception:
        # Never replace a newer rollout or attempt database downgrades.
        if old != sha and build(origin)["commit"] == sha:
            print(f"Post-deploy checks failed. Restoring {old}", flush=True)
            trigger(hook, old)
            wait_for_build(origin, old)
            smoke(origin, old, environment)
        raise
    print(json.dumps(build(origin)))


def git(*args):
    return subprocess.check_output(["git", *args], text=True, cwd=ROOT).strip()


def validate_release(sha):
    release = version()
    if release.startswith("0.") or git("rev-parse", "origin/main") != sha:
        raise RuntimeError("Only the current main commit with a stable version can ship")
    tags = git("tag", "--list", "v*").splitlines()
    versions = [tuple(map(int, t[1:].split("."))) for t in tags if SEMVER.fullmatch(t[1:])]
    if not versions and release != "1.0.0":
        raise RuntimeError("The first production version must be 1.0.0")
    if versions and tuple(map(int, release.split("."))) <= max(versions):
        raise RuntimeError("Production version must increase")
    staged = build(STAGING)
    if staged["commit"] != git("rev-parse", "origin/develop") or staged["version"] != release:
        raise RuntimeError("Latest develop build has not been staged")
    if git("rev-parse", "origin/develop^{tree}") != git("rev-parse", sha + "^{tree}"):
        raise RuntimeError("Release contents differ from staging")
    smoke(STAGING, staged["commit"], "staging")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["validate", "staging", "production", "verify"])
    args = parser.parse_args()
    sha = os.environ["GITHUB_SHA"]
    if args.action == "validate":
        print(version())
    elif args.action == "verify":
        smoke(STAGING, sha, "staging")
    elif args.action == "production":
        validate_release(sha)
        deploy(os.environ["PRODUCTION_ORIGIN"], sha, "production",
               os.environ.pop("RENDER_DEPLOY_HOOK"), os.environ["PRODUCTION_SERVICE_ID"])
    else:
        if git("rev-parse", "origin/develop") != sha:
            raise RuntimeError("Obsolete staging run")
        deploy(STAGING, sha, "staging", os.environ.pop("RENDER_DEPLOY_HOOK"), "srv-dcmllh4s728c739b3fgg")
