"""Frame sheets for the small test, from full recordings and labels/small_test_step_times.csv (times only, no error
fields).

  dish:  one sheet per recipe; one row per recording (normals first): 6 frames spread over the last performed step,
         the last being that step's end (the finished dish). For labeling dish_ok.
  steps: per recording, every performed step in order, 6 frames spread over the step (first and last included),
         5 steps per sheet. For judging conditions. No error text is printed.

Needs decord + Pillow (mdkv env); run on a compute node:
  python scripts/small_test_sheets.py dish --out figs/small_test/dish
  python scripts/small_test_sheets.py steps --half 2 --out figs/small_test/steps
"""
import argparse
import csv
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H, NF, LABEL, PER_SHEET = 320, 180, 6, 22, 5
REC_DIR = Path("data/captaincook4d/gopro_360p")


def font(size):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def grab(rec, t0, t1, n=NF):
    from decord import VideoReader, cpu
    vr = VideoReader(str(REC_DIR / f"{rec}.mp4"), ctx=cpu(0))
    fps, total = vr.get_avg_fps(), len(vr)
    a, b = min(total - 1, int(t0 * fps)), min(total - 1, int(t1 * fps))
    idx = [round(a + i * (b - a) / (n - 1)) for i in range(n)]
    return [(Image.fromarray(x).resize((W, H)), k / fps) for x, k in zip(vr.get_batch(idx).asnumpy(), idx)]


def sheet(rows, path, f):
    """rows: list of (title, [(img, t), ...])."""
    im = Image.new("RGB", (W * NF, len(rows) * (H + LABEL * 2)), "white")
    d = ImageDraw.Draw(im)
    for k, (title, frames) in enumerate(rows):
        y = k * (H + LABEL * 2)
        d.text((4, y + 2), title, fill="black", font=f)
        for j, (fr, t) in enumerate(frames):
            im.paste(fr, (j * W, y + LABEL))
            d.text((j * W + 4, y + LABEL + H + 2), f"t={t:.1f}s", fill="black", font=f)
    im.save(path, quality=85)
    print(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["dish", "steps"])
    ap.add_argument("--half", type=int, choices=[1, 2])
    ap.add_argument("--recipes", nargs="+", default=["microwaveeggsandwich", "sautedmushrooms"])
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    split = [r for r in csv.DictReader(open("labels/small_test_split.csv")) if r["recipe"] in a.recipes]
    if a.half:
        split = [r for r in split if int(r["half"]) == a.half]
    times = list(csv.DictReader(open("labels/small_test_step_times.csv")))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    f = font(16)
    for recipe in a.recipes:
        recs = sorted((r for r in split if r["recipe"] == recipe), key=lambda r: (r["normal"] != "yes", r["recording_id"]))
        if a.mode == "dish":
            rows = []
            for r in recs:
                st = [s for s in times if s["recording_id"] == r["recording_id"]]
                last = max(st, key=lambda s: float(s["end_time"]))
                rows.append((f"{r['recording_id']} ({'normal' if r['normal'] == 'yes' else 'other'}, half {r['half']})"
                             f"  last step {last['graph_step']}: {last['text']}  "
                             f"({float(last['start_time']):.1f}-{float(last['end_time']):.1f} s)",
                             grab(r["recording_id"], float(last["start_time"]), float(last["end_time"]))))
            for i in range(0, len(rows), PER_SHEET):
                sheet(rows[i:i + PER_SHEET], out / f"{recipe}_dish_{i // PER_SHEET + 1}.jpg", f)
        else:
            for r in recs:
                st = sorted((s for s in times if s["recording_id"] == r["recording_id"]), key=lambda s: int(s["order"]))
                rows = [(f"{r['recording_id']} #{s['order']}  step {s['graph_step']}: {s['text']}  "
                         f"({float(s['start_time']):.1f}-{float(s['end_time']):.1f} s)",
                         grab(r["recording_id"], float(s["start_time"]), float(s["end_time"]))) for s in st]
                for i in range(0, len(rows), PER_SHEET):
                    sheet(rows[i:i + PER_SHEET], out / f"{r['recording_id']}_{i // PER_SHEET + 1}.jpg", f)


if __name__ == "__main__":
    main()
