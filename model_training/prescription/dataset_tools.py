"""Import and audit the user's LOCAL RxHandBD dataset. No images shipped in the ZIP."""
import argparse
import csv
import json
import re
import shutil
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / "data" / "prescription_training" / "rxhandbd" / "Prescription_Dataset"
BAD = {"0185", "0525"}  # contradictory labels found by dataset audit


def import_dataset(source: Path, copy_images=False):
    source = source.expanduser().resolve()
    csv_path = source / "Prescription Dataset.csv"
    if not csv_path.is_file():
        raise FileNotFoundError(f"Missing CSV: {csv_path}")
    image_dir = source / "Prescription images.jpg"
    if not image_dir.is_dir():
        raise FileNotFoundError(f"Missing image directory: {image_dir}")
    # Don't accidentally copy a directory into itself.
    if source != DEST.resolve():
        DEST.mkdir(parents=True, exist_ok=True)
        if copy_images:
            shutil.copytree(image_dir, DEST / "Prescription images.jpg", dirs_exist_ok=True)
        shutil.copy2(csv_path, DEST / "Prescription Dataset.csv")
        image_dir = DEST / "Prescription images.jpg" if copy_images else image_dir
    else:
        DEST.mkdir(parents=True, exist_ok=True)
    images = [q for q in image_dir.rglob("*") if q.is_file() and q.suffix.lower() in {".jpg", ".jpeg", ".png"}]
    by_stem = {}
    for image in images:
        by_stem.setdefault(image.stem.lower(), []).append(image)
    with csv_path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    fixed, ambiguous, missing = [], [], []
    for row in rows:
        raw = row["image_filename"].strip().replace(",jpg", ".jpg")
        stem = Path(raw).stem.lower()
        matches = by_stem.get(stem, [])
        if len(matches) != 1:
            missing.append({"filename":raw,"count":len(matches)})
            continue
        normalized = {**row, "image_filename": matches[0].name}
        fixed.append(normalized)
    count = Counter(r["image_filename"] for r in fixed)
    clean = []
    seen = set()
    for filename, n in count.items():
        if filename in seen:
            continue
        found = [r for r in fixed if r['image_filename'] == filename]
        stem = Path(filename).stem.lower()
        conflicting = len({(r['description_english'].strip(), r['description_bangla'].strip()) for r in found}) > 1
        if stem in BAD or (conflicting and stem != '0063'):
            ambiguous.extend(found)
        else:
            clean.append(found[0])
        seen.add(filename)
    # Never turn interpreted descriptive labels into literal OCR labels.
    fields = ["image_filename", "description_english", "description_bangla"]
    for name, content in [("prescription_dataset_clean.csv", clean), ("prescription_dataset_needs_review.csv", ambiguous)]:
        with (DEST / name).open("w", encoding="utf-8", newline="") as f:
            writer=csv.DictWriter(f, fieldnames=fields)
            writer.writeheader(); writer.writerows(content)
    report={"records":len(rows),"image_count":len(images),"matched_rows":len(fixed),"clean_unique_images":len(clean),"review_records":len(ambiguous),"unmatched":missing,"unreferenced_images":sorted({x.name for x in images}-{r['image_filename'] for r in fixed}), "image_directory":str(image_dir), "note":"Descriptions are not exact OCR transcription ground truth. Create line-level literal labels separately."}
    (DEST / "import_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2))
    return report

if __name__ == '__main__':
    a=argparse.ArgumentParser(description='Import and audit prescription dataset')
    a.add_argument('--source',required=True, type=Path,help='Existing Prescription_Dataset folder on this Mac')
    a.add_argument('--copy-images',action='store_true',help='Copy images into the new project when source is external')
    args=a.parse_args(); import_dataset(args.source,args.copy_images)
