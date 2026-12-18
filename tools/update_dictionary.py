#!/usr/bin/env python3
"""Check and incrementally update PADtoPDC's schema-2 image dictionary.

Run from repository root. Public upstream reads only; no Git/publish side effects.
Requires Python 3.10+ and Pillow.
"""
import argparse
import hashlib
import io
import json
import os
import re
import tempfile
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

SOURCE_REPO = "Mapaler/PADDashFormation"
SOURCE_DIR = "images/cards_ja"
API = f"https://api.github.com/repos/{SOURCE_REPO}"
HEX256 = re.compile(r"[0-9a-f]{64}")
HEX40 = re.compile(r"[0-9a-f]{40}")
PAGE_NAME = re.compile(r"CARDS_(\d+)\.PNG", re.IGNORECASE)
TILE = 24
COLS = 100
# Match loadPacked's occupancy test exactly.
ALPHA_THRESHOLD = 10


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def git_blob_sha(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def page_path(root, n):
    return root / "dictionary-pages" / f"{n:03d}.png"


def image_page(data):
    with Image.open(io.BytesIO(data)) as im:
        if im.format != "PNG" or im.size != (2400, 24):
            raise ValueError(f"Invalid dictionary page: {im.format} {im.size}")
        return im.convert("RGBA")


def occupied(im, n):
    return {
        (n-1)*COLS+i+1
        for i in range(COLS)
        if im.crop((i*TILE, 0, (i+1)*TILE, TILE)).getchannel("A").getextrema()[1] > ALPHA_THRESHOLD
    }


def aggregate(hashes):
    return sha256("\n".join(hashes[str(n)] for n in range(1, len(hashes)+1)).encode())


def read_meta(root):
    m = json.loads((root / "dictionary.json").read_text(encoding="utf-8"))
    if m.get("schema") != 2 or m.get("columns") != COLS or m.get("tile_size") != TILE:
        raise ValueError("schema 2 required")
    pages = m["image_pages"]
    n = (m["max_id"]+COLS-1)//COLS
    if n < 1 or n > 9999 or set(pages) != {str(i) for i in range(1, n+1)}:
        raise ValueError("Invalid page numbering")
    if set(pages) != set(m["pages"]):
        raise ValueError("Upstream/page numbering mismatch")
    if not all(HEX256.fullmatch(h) for h in pages.values()) or not all(HEX40.fullmatch(h) for h in m["pages"].values()):
        raise ValueError("Invalid page hashes")
    if aggregate(pages) != m["sha256"]:
        raise ValueError("Invalid dictionary digest")
    return m


def verify(root, meta=None):
    m = meta or read_meta(root)
    ids = set()
    for key, h in m["image_pages"].items():
        b = page_path(root, int(key)).read_bytes()
        if sha256(b) != h:
            raise ValueError(f"Page {key}: SHA-256 mismatch")
        ids.update(occupied(image_page(b), int(key)))
    if len(ids) != m["count"] or max(ids, default=0) != m["max_id"]:
        raise ValueError("Dictionary count/max_id mismatch")
    return ids


def request(url):
    headers = {"User-Agent": "PADtoPDC-dictionary-updater", "Accept": "application/vnd.github+json"}
    # Optional token only goes to GitHub's API, never a download host.
    if url.startswith("https://api.github.com/") and os.getenv("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=40) as response:
        return response.read()


def upstream(ref=None):
    if not ref:
        ref = json.loads(request(API))["default_branch"]
    commit = json.loads(request(f"{API}/commits/{urllib.parse.quote(ref, safe='')}"))["sha"]
    if not HEX40.fullmatch(commit):
        raise ValueError("Invalid upstream commit")
    entries = json.loads(request(f"{API}/contents/{SOURCE_DIR}?ref={commit}"))
    pages = {}
    for entry in entries:
        match = PAGE_NAME.fullmatch(entry["name"])
        if entry.get("type") != "file" or not match:
            continue
        n = int(match.group(1))
        if n < 1 or n > 9999 or n in pages or not HEX40.fullmatch(entry["sha"]):
            raise ValueError("Invalid upstream page listing")
        pages[n] = {"name": entry["name"], "sha": entry["sha"]}
    if not pages or set(pages) != set(range(1, max(pages)+1)):
        raise ValueError("Upstream pages are missing or non-contiguous")
    return commit, pages


def changed_pages(m, pages):
    if not {int(k) for k in m["pages"]}.issubset(pages):
        raise ValueError("Upstream page disappeared; stop publication")
    return sorted(n for n, entry in pages.items() if m["pages"].get(str(n)) != entry["sha"])


def convert_source(data):
    # Verified pixel-for-pixel against source pages 001 and 145.
    with Image.open(io.BytesIO(data)) as source:
        if source.format != "PNG" or source.size != (1024, 1024):
            raise ValueError(f"Unexpected source sheet: {source.format} {source.size}")
        src = source.convert("RGBA")
    out = Image.new("RGBA", (COLS*TILE, TILE))
    for i in range(COLS):
        x, y = (i % 10)*102, (i // 10)*102
        tile = src.crop((x, y, x+100, y+100)).resize((TILE, TILE), Image.Resampling.BILINEAR)
        out.paste(tile, (i*TILE, 0))
    return out


def get_source(commit, entry):
    name = urllib.parse.quote(entry["name"], safe="")
    b = request(f"https://raw.githubusercontent.com/{SOURCE_REPO}/{commit}/{SOURCE_DIR}/{name}")
    if git_blob_sha(b) != entry["sha"]:
        raise ValueError(f"{entry['name']}: upstream blob SHA mismatch")
    return b


def update(root, commit, pages, *, write=False, download=get_source):
    m = read_meta(root)
    old_ids = verify(root, m)
    changed = changed_pages(m, pages)
    if not changed:
        return {"result": "unchanged", "source_commit": commit, "count": m["count"], "max_id": m["max_id"], "changed_pages": []}
    changed_ids, new_ids, removed_ids = set(), set(old_ids), set()
    image_changes, output = [], {}
    hashes = dict(m["image_pages"])
    for n in changed:
        old_path = page_path(root, n)
        after = convert_source(download(commit, pages[n]))
        before = image_page(old_path.read_bytes()) if old_path.exists() else Image.new("RGBA", after.size)
        before_ids, after_ids = occupied(before,n), occupied(after,n)
        new_ids.difference_update(before_ids)
        new_ids.update(after_ids)
        removed_ids.update(before_ids-after_ids)
        for id_ in before_ids & after_ids:
            x = ((id_-1)%COLS)*TILE
            if before.crop((x,0,x+TILE,TILE)).tobytes() != after.crop((x,0,x+TILE,TILE)).tobytes():
                changed_ids.add(id_)
        if not old_path.exists() or before.tobytes()!=after.tobytes():
            buf = io.BytesIO()
            after.save(buf, format="PNG", optimize=True)
            output[n] = buf.getvalue()
            hashes[str(n)] = sha256(output[n])
            image_changes.append(n)
    if removed_ids:
        raise ValueError(f"Existing IDs disappeared: {sorted(removed_ids)}; stop publication")
    max_id = max(new_ids, default=0)
    if not max_id or (max_id+COLS-1)//COLS != len(pages):
        raise ValueError("Unexpected trailing empty source pages; stop publication")
    m.update({
        "source_commit": commit,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "pages": {str(n): pages[n]["sha"] for n in sorted(pages)},
        "image_pages": {str(n): hashes[str(n)] for n in sorted(pages)},
        "count": len(new_ids),
        "max_id": max_id,
    })
    m["sha256"] = aggregate(m["image_pages"])
    # Every changed derived PNG is validated before any file is written.
    for n,b in output.items():
        assert sha256(b)==m["image_pages"][str(n)]
        image_page(b)
    report = {"result": "updated" if write else "preview", "source_commit": commit,
              "old_count": len(old_ids), "count": len(new_ids),
              "old_max_id": max(old_ids), "max_id": max_id, "source_changed_pages": changed,
              "changed_pages": image_changes, "added": sorted(new_ids-old_ids),
              "modified": sorted(changed_ids), "removed": sorted(removed_ids),
              "sha256": m["sha256"], "write_bytes": sum(len(b) for b in output.values())}
    if write:
        # Stage outside the published path. Manifest is replaced last; use a single
        # Git commit for all changed pages + dictionary.json.
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            stage = Path(tmp)
            for n,b in output.items():
                (stage/f"{n:03d}.png").write_bytes(b)
            (stage/"dictionary.json").write_text(json.dumps(m,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
            for n in output:
                dest = page_path(root,n)
                dest.parent.mkdir(parents=True,exist_ok=True)
                os.replace(stage/dest.name,dest)
            os.replace(stage/"dictionary.json",root/"dictionary.json")
        verify(root)
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["check","preview","update","verify"])
    p.add_argument("--root",type=Path,default=Path("."))
    p.add_argument("--ref",help="Upstream branch or pinned SHA")
    a=p.parse_args()
    root=a.root.resolve()
    m=read_meta(root)
    if a.action=="verify":
        ids=verify(root,m)
        result={"result":"verified","count":len(ids),"max_id":max(ids),"pages":len(m["image_pages"]),"sha256":m["sha256"]}
    else:
        commit,pages=upstream(a.ref)
        if a.action=="check":
            result={"result":"changed" if changed_pages(m,pages) else "unchanged","source_commit":commit,
                    "changed_pages":changed_pages(m,pages),"count":m["count"],"max_id":m["max_id"]}
        else:
            result=update(root,commit,pages,write=a.action=="update")
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
