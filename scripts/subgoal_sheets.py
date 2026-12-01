"""Contact sheets for checking subgoals by eye: for each recording, every step clip in performed order, 6 frames
spread evenly over the clip (first and last frame included). Clips are split into three sheets by recipe phase so
the frames stay readable: spread (115 113 112 118 111 107 104), roll (116 110 114 103), slice (106 117 105 108 102
109). Each row is labeled with clip name, step text and the time of each frame in the clip. No labels or error
text are printed (the manifest's error columns are not used).

Used for the necessity check in docs/subgoal_framework.md (normal recordings) and the coverage check (bad-dish
recordings). Needs decord + Pillow (mdkv env); run on a compute node:
  python scripts/subgoal_sheets.py --manifest data/captaincook4d/manifests/pinwheels.csv \
      --clip-dir data/captaincook4d/clips --out figs/subgoal_sheets --recordings 10_6 10_16 10_18 10_24
"""
import argparse, csv
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

PHASES = {
    "spread": [115, 113, 112, 118, 111, 107, 104],
    "roll": [116, 110, 114, 103],
    "slice": [106, 117, 105, 108, 102, 109],
}
W, H, NF, LABEL = 320, 180, 6, 22


def font(size):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def frames(path, n):
    from decord import VideoReader, cpu
    vr = VideoReader(str(path), ctx=cpu(0))
    total, fps = len(vr), vr.get_avg_fps()
    idx = [round(i * (total - 1) / (n - 1)) for i in range(n)]
    return [(Image.fromarray(vr[i].asnumpy()).resize((W, H)), i / fps) for i in idx]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--clip-dir", required=True)
    ap.add_argument("--out", default="figs/subgoal_sheets")
    ap.add_argument("--recordings", nargs="+", required=True)
    a = ap.parse_args()
    rows = [r for r in csv.DictReader(open(a.manifest)) if r["recording_id"] in a.recordings]
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    f = font(16)
    for rec in a.recordings:
        clips = sorted((r for r in rows if r["recording_id"] == rec), key=lambda r: float(r["start_time"]))
        for phase, steps in PHASES.items():
            sel = [r for r in clips if int(r["step_id"]) in steps]
            if not sel:
                continue
            sheet = Image.new("RGB", (W * NF, len(sel) * (H + LABEL * 2)), "white")
            d = ImageDraw.Draw(sheet)
            for k, r in enumerate(sel):
                y = k * (H + LABEL * 2)
                d.text((4, y + 2), f"{r['clip']}  ({float(r['start_time']):.1f}-{float(r['end_time']):.1f} s)  "
                       f"{r['description']}", fill="black", font=f)
                for j, (im, t) in enumerate(frames(Path(a.clip_dir) / r["clip"], NF)):
                    sheet.paste(im, (j * W, y + LABEL))
                    d.text((j * W + 4, y + LABEL + H + 2), f"t={t:.1f}s", fill="black", font=f)
            p = out / f"{rec}_{phase}.jpg"
            sheet.save(p, quality=85)
            print(p)


if __name__ == "__main__":
    main()
