"""Download CaptainCook4D files for selected recordings.

Links come from metadata/download_links.json in https://github.com/CaptainCook4D/downloader.
Files go to data/captaincook4d/<stream>/<recording_id>.<ext>. Existing files of the right size are skipped.

Example: python scripts/download_captaincook4d.py --stream gopro_360p --recordings 10_6 10_50 10_31
"""
import argparse, json, os, shutil, sys, urllib.request
from pathlib import Path

LINKS_URL = "https://raw.githubusercontent.com/CaptainCook4D/downloader/main/metadata/download_links.json"
ROOT = Path(__file__).resolve().parents[1]


def remote_size(url):
    req = urllib.request.Request(url, headers={"Range": "bytes=0-0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return int(r.headers["Content-Range"].split("/")[-1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stream", default="gopro_360p")
    ap.add_argument("--recordings", nargs="+", required=True)
    ap.add_argument("--out", default=str(ROOT / "data" / "captaincook4d"))
    args = ap.parse_args()

    out = Path(args.out)
    links_path = out / "download_links.json"
    if not links_path.exists():
        out.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(LINKS_URL, links_path)
    links = json.load(open(links_path))

    dest_dir = out / args.stream
    dest_dir.mkdir(parents=True, exist_ok=True)
    for rid in args.recordings:
        url = links.get(rid, {}).get(args.stream)
        if not url:
            print(f"{rid}: no {args.stream} link, skipping", file=sys.stderr)
            continue
        dest = dest_dir / f"{rid}{os.path.splitext(url)[1]}"
        size = remote_size(url)
        if dest.exists() and dest.stat().st_size == size:
            print(f"{rid}: already have {dest.name} ({size/1e6:.0f} MB)")
            continue
        tmp = dest.with_suffix(dest.suffix + ".part")
        with urllib.request.urlopen(url, timeout=120) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f, length=1 << 20)
        if tmp.stat().st_size != size:
            sys.exit(f"{rid}: size mismatch ({tmp.stat().st_size} vs {size}); left {tmp}")
        tmp.rename(dest)
        print(f"{rid}: saved {dest} ({size/1e6:.0f} MB)")


if __name__ == "__main__":
    main()
