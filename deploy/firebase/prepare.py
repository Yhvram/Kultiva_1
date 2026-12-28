"""Build the public About page for the first Firebase Hosting preview."""
from pathlib import Path
from shutil import copy2, rmtree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PUBLIC = HERE / "public"
ORIGIN = "https://www.cultinex.in"

def build():
    if PUBLIC.exists():
        rmtree(PUBLIC)
    page = PUBLIC / "app/about.html"
    page.parent.mkdir(parents=True)
    html = (ROOT / "app/about.html").read_text()
    for target in ("/", "/#platform", "/#pricing", "/#faq", "/#quote", "signup.html", "workspace.html"):
        path = target if target.startswith("/") else "/app/" + target
        html = html.replace(f'href="{target}"', f'href="{ORIGIN}{path}"')
    page.write_text(html)
    for asset in ("leaf.svg", "css/styles.css", "css/design.css", "js/settings.js", "js/local-preview.js", "js/main.js"):
        destination = PUBLIC / "static" / asset
        destination.parent.mkdir(parents=True, exist_ok=True)
        copy2(ROOT / "static" / asset, destination)

if __name__ == "__main__":
    build()
