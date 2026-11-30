"""One review sheet per mistaken clip: 8 frames + step, error description(s) and every proposed label.

Below the clip frames is an after-clip strip (for the severity labels): 8 frames from the full recording, spread
evenly from the clip's end to the end of the recording, the last one being the recording's final frame (the
finished dish). Each is printed with its time in the recording. Needs the full recordings in --recording-dir.

Sheets are named after the row number in labels/mistake_tags.csv (row01.jpg = first data row). Every column of
mistake_tags.csv is printed (so new columns show up without code changes), plus the clip's perception question
from labels/perception_questions.csv. Frames are evenly spaced over the clip, at the times shown under each frame.

Example (needs decord + Pillow, i.e. the mdkv env; run on a compute node):
  python scripts/make_review_sheets.py --manifest data/captaincook4d/manifests/pinwheels.csv \
      --clip-dir data/captaincook4d/clips --recording-dir data/captaincook4d/gopro_360p --out figs/review
"""
import argparse, csv, json, textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SKIP = {"clip", "video_id", "segment_id", "dataset"}  # already in the title line


def font(size):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow < 10.1
        return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tags", default="labels/mistake_tags.csv")
    ap.add_argument("--questions", default="labels/perception_questions.csv")
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--clip-dir", required=True)
    ap.add_argument("--recording-dir", required=True, help="full recordings, <recording_id>.mp4")
    ap.add_argument("--out", default="figs/review")
    ap.add_argument("--annotations", default="external/captaincook4d_annotations/annotation_json/error_annotations.json",
                    help="for (tag, description) pairs; the manifest stores tags sorted, so it cannot pair them")
    ap.add_argument("--frames", type=int, default=8)
    ap.add_argument("--after-frames", type=int, default=8)
    ap.add_argument("--frame-width", type=int, default=480)
    args = ap.parse_args()

    from decord import VideoReader, cpu

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    man = {r["clip"]: r for r in csv.DictReader(open(args.manifest))}
    pq = {r["clip"]: r for r in csv.DictReader(open(args.questions))} if Path(args.questions).exists() else {}
    rows = list(csv.DictReader(open(args.tags)))
    errors = {}  # clip name (as extract_clips.py names it) -> [(tag, description)] in annotation order
    for rec in json.load(open(args.annotations)):
        occ = {}
        for st in rec["step_annotations"]:
            occ[st["step_id"]] = occ.get(st["step_id"], 0) + 1
            name = f"{rec['recording_id']}_step{st['step_id']}_{occ[st['step_id']]}.mp4"
            errors[name] = [(e["tag"], e["description"]) for e in st.get("errors", [])]
    fw, cols = args.frame_width, 4
    fh = fw * 9 // 16
    f_title, f_text, f_small = font(26), font(19), font(15)
    for n, t in enumerate(rows, 1):
        m = man[t["clip"]]
        vr = VideoReader(str(Path(args.clip_dir) / t["clip"]), ctx=cpu(0))
        fps, total = vr.get_avg_fps(), len(vr)
        idx = [min(total - 1, int((i + 0.5) * total / args.frames)) for i in range(args.frames)]
        frames = [Image.fromarray(a).resize((fw, fh)) for a in vr.get_batch(idx).asnumpy()]
        clip_labels = [f"t = {k / fps:.1f} s into clip" for k in idx]

        rec = VideoReader(str(Path(args.recording_dir) / f"{m['recording_id']}.mp4"), ctx=cpu(0))
        rfps, rtotal = rec.get_avg_fps(), len(rec)
        end = min(rtotal - 1, int(round(float(m["end_time"]) * rfps)))
        k_after = args.after_frames
        # evenly spaced after the clip's end; the last index is the recording's final frame
        aidx = [min(rtotal - 1, end + round((i + 1) * (rtotal - 1 - end) / k_after)) for i in range(k_after)]
        after = [Image.fromarray(a).resize((fw, fh)) for a in rec.get_batch(aidx).asnumpy()]
        after_labels = [f"t = {k / rfps:.1f} s in recording" + ("  (final frame)" if k == rtotal - 1 else "")
                        for k in aidx]
        del rec

        lines = [(f_title, f"Row {n}: {t['clip']}   (recording {t['video_id']}, {m['start_time']}-{m['end_time']} s)")]
        lines.append((f_text, "STEP: " + m["description"].split("-", 1)[-1].strip()))
        for tag, desc in errors[t["clip"]]:
            lines.append((f_text, f"ERROR ({tag}): {desc.strip()}"))
        lab = "   ".join(f"{k}={v}" for k, v in t.items() if k not in SKIP and k != "note" and v != "")
        lines.append((f_text, "LABELS: " + lab))
        lines.append((f_text, "NOTE: " + t.get("note", "")))
        if t["clip"] in pq:
            q = pq[t["clip"]]
            lines.append((f_text, f"PERCEPTION Q: {q['question']}  options: {q['options']}  answer: {q['answer']}"
                                  f"  (correct clips: {q['recipe_answer']})"))
        wrapped = []
        for fnt, s in lines:
            for i, w in enumerate(textwrap.wrap(s, width=int(fw * cols / (10 if fnt is f_text else 13))) or [""]):
                wrapped.append((fnt, ("    " if i else "") + w))
        head = 14 + sum(34 if fnt is f_title else 26 for fnt, _ in wrapped)
        rows_n = (args.frames + cols - 1) // cols
        arows_n = (k_after + cols - 1) // cols
        bar = 34  # heading above the after-clip strip
        clip_h = rows_n * (fh + 22)
        sheet = Image.new("RGB", (fw * cols, head + clip_h + bar + arows_n * (fh + 22)), "white")
        d = ImageDraw.Draw(sheet)
        y = 8
        for fnt, s in wrapped:
            d.text((10, y), s, fill="black", font=fnt)
            y += 34 if fnt is f_title else 26
        d.rectangle([0, head + clip_h, fw * cols, head + clip_h + bar - 4], fill="#e8e8e8")
        d.text((10, head + clip_h + 6), f"AFTER THE CLIP: {m['end_time']} s to the end of the recording "
                                        f"({(rtotal - 1) / rfps:.1f} s)", fill="black", font=f_text)
        for top, ims, labs in ((head, frames, clip_labels), (head + clip_h + bar, after, after_labels)):
            for i, (im, lab) in enumerate(zip(ims, labs)):
                x, yy = (i % cols) * fw, top + (i // cols) * (fh + 22)
                sheet.paste(im, (x, yy))
                d.text((x + 6, yy + fh + 2), lab, fill="black", font=f_small)
        sheet.save(out / f"row{n:02d}.jpg", quality=80)
        print(f"row{n:02d}.jpg  {t['clip']}", flush=True)


if __name__ == "__main__":
    main()
