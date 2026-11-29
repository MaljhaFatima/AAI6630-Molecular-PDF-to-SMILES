"""Evaluate bounding boxes from this pipeline vs manual page-level ground truth.

Ground truth CSV: document,page,x0,y0,x1,y1, in PDF POINTS, page is 1-indexed.
Predicted boxes are read from ALL_PDFS_predictions.csv and converted to PDF points.
Outputs precision/recall/F1 and interpolated AP50; NOT official BioVista mAP.
"""
from __future__ import annotations
import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
from ocsr_pipeline import atomic_json


def iou(a, b):
    ax0, ay0, ax1, ay1 = map(float, a)
    bx0, by0, bx1, by1 = map(float, b)
    ix0, iy0 = max(ax0, bx0), max(ay0, by0)
    ix1, iy1 = min(ax1, bx1), min(ay1, by1)
    intersection = max(0, ix1-ix0) * max(0, iy1-iy0)
    area_a = max(0, ax1-ax0) * max(0, ay1-ay0)
    area_b = max(0, bx1-bx0) * max(0, by1-by0)
    union = area_a + area_b - intersection
    return intersection / union if union > 0 else 0


def score_detections(gt: list[dict], preds: list[dict], threshold=.5) -> dict:
    """Greedy confidence-ordered one-to-one matching; 101-point interpolated AP@IoU threshold."""
    lookup = defaultdict(list)
    for g in gt:
        lookup[(g["document"], int(g["page"]))].append(g["box"])
    used = defaultdict(set)
    results = []
    for pred in sorted(preds, key=lambda p: -float(p["confidence"])):
        k = (pred["document"], int(pred["page"]))
        candidates = [(iou(pred["box"], b), i) for i, b in enumerate(lookup[k]) if i not in used[k]]
        best = max(candidates, default=(0, -1))
        match = best[0] >= threshold
        if match:
            used[k].add(best[1])
        results.append(bool(match))
    n_gt = len(gt)
    tp = sum(results)
    fp = len(results) - tp
    fn = n_gt - tp
    prec, rec = tp/max(1, tp+fp), tp/max(1, n_gt)
    # VOC/COCO-style 101 point recall interpolation at ONE IoU threshold.
    running_tp, precisions, recalls = 0, [], []
    for i, flag in enumerate(results, 1):
        running_tp += int(flag)
        precisions.append(running_tp / i)
        recalls.append(running_tp / n_gt if n_gt else 0)
    ap50 = sum(max((p for p, r in zip(precisions, recalls) if r >= t), default=0)
               for t in [i/100 for i in range(101)]) / 101 if n_gt else None
    return {"ground_truth_boxes": n_gt, "predicted_boxes": len(preds), "TP": tp,
            "FP": fp, "FN": fn, "precision": prec, "recall": rec,
            "f1": 2*prec*rec/(prec+rec) if prec+rec else 0,
            "AP_at_IoU_0_50": ap50, "iou_match_threshold": threshold,
            "not_official_BioVista_mAP": True}


def read_gt(path):
    with Path(path).open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    return [{"document": r["document"], "page": int(r["page"]),
             "box": [float(r[c]) for c in ("x0", "y0", "x1", "y1")]} for r in rows]


def read_predictions(path):
    with Path(path).open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    return [{"document": r["document"], "page": int(r["page"]),
             "confidence": float(r["detection_confidence"]),
             "box": json.loads(r["bbox_xyxy_pdf_points"])} for r in rows]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ground-truth", required=True)
    parser.add_argument("--predictions", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    gt = read_gt(args.ground_truth)
    pred = read_predictions(args.predictions)
    # Gold pages without predictions count as false negatives; detections on non-gold pages
    # would unfairly count as FP when gold is only a subset, so filter predictions.
    gold_pages = {(g["document"], g["page"]) for g in gt}
    pred = [p for p in pred if (p["document"], p["page"]) in gold_pages]
    result = score_detections(gt, pred)
    atomic_json(Path(args.output), result)
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
