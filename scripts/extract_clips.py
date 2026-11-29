"""Cut CaptainCook4D step clips and (optionally) save a frame sheet per clip for checking by eye.

Input: a CSV with recording_id, step_id, occurrence (1 = first time that step appears in the recording).
Steps come from annotation_json/error_annotations.json (see docs/captaincook4d_format.md).
Outputs:
  data/captaincook4d/clips/<recording_id>_step<step_id>_<occurrence>.mp4   (video only, re-encoded for exact cuts)
  data/captaincook4d/clips/manifest.csv                                   (times, labels, error tags)
  figs/<name>/<clip>.png                                                  (with --frames N)

Example: python scripts/extract_clips.py --clips configs/pilot_clips.csv --frames 8 --figs figs/pilot
"""
import argparse, csv, json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANN = ROOT / "external" / "captaincook4d_annotations" / "annotation_json" / "error_annotations.json"


def find_step(rec, step_id, occurrence):
    hits = [s for s in rec["step_annotations"] if s["step_id"] == step_id]
    if len(hits) < occurrence:
        raise ValueError(f"{rec['recording_id']}: step {step_id} occurs {len(hits)} times, wanted #{occurrence}")
    return hits[occurrence - 1]


def frame_sheet(video, start, end, n, out_png, title):
    from PIL import Image, ImageDraw
    tmp = out_png.parent / (out_png.stem + "_tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    times = [start + (end - start) * (i + 0.5) / n for i in range(n)]
    frames = []
    for i, t in enumerate(times):
        p = tmp / f"{i:02d}.png"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1", str(p)], check=True)
        frames.append(Image.open(p).convert("RGB"))
    w, h = frames[0].size
    cols = 4
    rows = (n + cols - 1) // cols
    head = 60
    sheet = Image.new("RGB", (cols * w, head + rows * (h + 18)), "white")
    d = ImageDraw.Draw(sheet)
    for j, line in enumerate(title.split("\n")[:3]):
        d.text((6, 4 + 18 * j), line, fill="black")
    for i, (im, t) in enumerate(zip(frames, times)):
        x, y = (i % cols) * w, head + (i // cols) * (h + 18)
        sheet.paste(im, (x, y + 18))
        d.text((x + 4, y + 2), f"t={t:.1f}s", fill="black")
    sheet.save(out_png)
    for p in tmp.iterdir():
        p.unlink()
    tmp.rmdir()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clips", required=True)
    ap.add_argument("--stream", default="gopro_360p")
    ap.add_argument("--data", default=str(ROOT / "data" / "captaincook4d"))
    ap.add_argument("--frames", type=int, default=0, help="frames per clip for the check sheet (0 = none)")
    ap.add_argument("--figs", default=str(ROOT / "figs" / "clips"))
    ap.add_argument("--manifest-out", default=None, help="default: <data>/clips/manifest.csv")
    args = ap.parse_args()

    recs = {r["recording_id"]: r for r in json.load(open(ANN))}
    data = Path(args.data)
    clip_dir = data / "clips"
    clip_dir.mkdir(parents=True, exist_ok=True)
    figs = Path(args.figs)
    rows = []
    for row in csv.DictReader(open(args.clips)):
        rid, sid, occ = row["recording_id"], int(row["step_id"]), int(row.get("occurrence") or 1)
        s = find_step(recs[rid], sid, occ)
        start, end = float(s["start_time"]), float(s["end_time"])
        if start < 0:
            print(f"{rid} step {sid}: no segment (start=-1, usually a missing step); skipping", file=sys.stderr)
            continue
        video = data / args.stream / f"{rid}.mp4"
        name = f"{rid}_step{sid}_{occ}"
        clip = clip_dir / f"{name}.mp4"
        if not clip.exists():
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{start:.3f}", "-to", f"{end:.3f}", "-i", str(video),
                            "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "20", str(clip)], check=True)
        tags = sorted({e["tag"] for e in s.get("errors", [])})
        rows.append({"clip": clip.name, "recording_id": rid, "step_id": sid, "occurrence": occ,
                     "start_time": start, "end_time": end, "description": s["description"],
                     "has_error": int(bool(tags)), "error_tags": ";".join(tags),
                     "error_descriptions": " | ".join(e["description"] for e in s.get("errors", []))})
        print(f"{name}: {end - start:.1f}s {tags or 'correct'}")
        if args.frames:
            figs.mkdir(parents=True, exist_ok=True)
            title = (f"{name}  [{start:.1f}-{end:.1f}s]  {'ERROR: ' + ', '.join(tags) if tags else 'correct'}\n"
                     f"step: {s['description'][:110]}\n"
                     f"error: {rows[-1]['error_descriptions'][:110]}")
            frame_sheet(video, start, end, args.frames, figs / f"{name}.png", title)
    manifest = Path(args.manifest_out) if args.manifest_out else clip_dir / "manifest.csv"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    with open(manifest, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
