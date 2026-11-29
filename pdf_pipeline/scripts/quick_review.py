"""Validate an existing batch result folder and print a sponsor-relevant summary."""
import argparse
import csv
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Audit generated PDF-to-SMILES output")
    parser.add_argument('--results', type=Path, required=True)
    args = parser.parse_args()
    p = args.results
    summary_file = p / 'ALL_PDFS_summary.json'
    preds_file = p / 'ALL_PDFS_predictions.csv'
    if not summary_file.exists() or not preds_file.exists():
        parser.error('Expected ALL_PDFS_summary.json and ALL_PDFS_predictions.csv')
    summary = json.loads(summary_file.read_text())
    with preds_file.open(newline='', encoding='utf-8') as f:
        records = list(csv.DictReader(f))
    print(json.dumps(summary, indent=2))
    print('CSV rows:', len(records))
    error_file = p / 'batch_errors.json'
    if error_file.exists():
        print('Batch errors:', len(json.loads(error_file.read_text())))
    print('Note: Parseable SMILES do not constitute ground-truth extraction accuracy.')

if __name__ == '__main__':
    main()
