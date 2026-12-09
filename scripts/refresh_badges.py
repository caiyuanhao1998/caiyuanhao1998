"""Refresh local copies of the profile's dynamic badges."""

from argparse import ArgumentParser
from http.client import HTTPException
import json
from pathlib import Path
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from xml.etree import ElementTree

ASSETS = Path(__file__).resolve().parents[1] / "assets"
SVG = "{http://www.w3.org/2000/svg}svg"
MAX_BADGE_BYTES = 64 * 1024

SCHOLAR_QUERY = urlencode({
    "url": "https://scholar.google.com/citations?user=3YozQwcAAAAJ&hl=en",
    "query": '//*[@id="gsc_rsb_st"]/tbody/tr[1]/td[2]/text()',
    "label": "Google Scholar",
    "logo": "googlescholar",
    "logoColor": "white",
    "color": "4285F4",
    "suffix": " citations",
})

BADGES = (
    (
        "google-scholar-citations.svg",
        "https://img.shields.io/badge/dynamic/xml?" + SCHOLAR_QUERY,
        r"Google Scholar: [0-9]+(?:,[0-9]{3})* citations",
    ),
    (
        "github-stars.svg",
        "https://img.shields.io/github/stars/caiyuanhao1998?affiliations=OWNER%2CCOLLABORATOR&",
        r"Stars: [0-9]+(?:[.,][0-9]+)*[kMGT]?",
    ),
)


def refresh(filename, url, label_pattern):
    path = ASSETS / filename
    try:
        request = Request(url, headers={
            "Accept": "image/svg+xml",
            "User-Agent": "profile-badge-refresh/1.0 (+https://github.com/caiyuanhao1998/caiyuanhao1998)",
        })
        with urlopen(request, timeout=20) as response:
            if response.headers.get_content_type() != "image/svg+xml":
                raise ValueError("response is not an SVG")
            content = response.read(MAX_BADGE_BYTES + 1)
        if len(content) > MAX_BADGE_BYTES:
            raise ValueError("SVG response is larger than expected")
        root = ElementTree.fromstring(content)
        label = root.get("aria-label", "")
        if root.tag != SVG or not re.fullmatch(label_pattern, label):
            raise ValueError("SVG does not contain a valid count")
    except (OSError, HTTPException, ValueError, ElementTree.ParseError) as error:
        print(f"::warning title=Badge fetch failed::{filename}: {error}")
        return path.is_file()

    if path.is_file() and path.read_bytes() == content:
        print(f"{filename}: {label} (unchanged)")
    else:
        temporary = path.with_suffix(".tmp")
        temporary.write_bytes(content)
        temporary.replace(path)
        print(f"{filename}: {label} (updated)")
    return True


def hugging_face_downloads(repo_type):
    url = f"https://huggingface.co/api/{repo_type}?author=CaiYuanhao&expand=downloadsAllTime&limit=100"
    counts = {}
    while url:
        with urlopen(url, timeout=20) as response:
            repos = json.load(response)
            if not isinstance(repos, list):
                raise ValueError("Expected a Hugging Face repository list")
            for repo in repos:
                count = repo["downloadsAllTime"]
                if type(count) is not int or count < 0:
                    raise ValueError(f"Invalid download count for {repo['id']}")
                counts[repo["id"]] = count
            next_page = re.search(r'<([^>]+)>;\s*rel="next"', response.headers.get("Link", ""))
            url = next_page.group(1) if next_page else None
    return sum(counts.values())


def refresh_hugging_face():
    path = ASSETS / "hugging-face-downloads-d3ab32.svg"
    try:
        total = hugging_face_downloads("models") + hugging_face_downloads("datasets")
        label = f"🤗 Hugging Face: {total:,} downloads"
        display = f"{total / 1000:.0f}k" if total >= 1000 else str(total)
        tree = ElementTree.parse(path)
        root = tree.getroot()
        ns = {"svg": "http://www.w3.org/2000/svg"}
        root.set("aria-label", label)
        root.find("svg:title", ns).text = label
        for node in root.findall(".//svg:text", ns):
            if node.text and node.text.endswith(" downloads"):
                node.text = f"{display} downloads"
        ElementTree.register_namespace("", ns["svg"])
        content = ElementTree.tostring(root, encoding="utf-8") + b"\n"
    except (OSError, HTTPException, ValueError, KeyError, TypeError, ElementTree.ParseError) as error:
        print(f"::warning title=Hugging Face badge refresh failed::{error}")
        return path.is_file()
    if path.read_bytes() != content:
        temporary = path.with_suffix(".tmp")
        temporary.write_bytes(content)
        temporary.replace(path)
    print(label)
    return True


def main(scholar_only=False):
    selected = BADGES[:1] if scholar_only else BADGES
    results = [refresh(*badge) for badge in selected]
    if not scholar_only:
        results.append(refresh_hugging_face())
    if not all(results):
        raise SystemExit("Profile badge refresh failed.")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--scholar-only", action="store_true", help="refresh only Google Scholar")
    main(scholar_only=parser.parse_args().scholar_only)
