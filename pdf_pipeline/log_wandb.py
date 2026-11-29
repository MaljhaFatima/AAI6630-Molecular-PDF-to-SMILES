"""Optional W&B logging for a completed all-PDF pipeline run; never calls models."""
import argparse
import json
from pathlib import Path


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--results', required=True, help='Root with ALL_PDFS_summary.json')
    p.add_argument('--project', default='AAI6630-Molecular-Extraction')
    p.add_argument('--entity', default='')
    args=p.parse_args()
    root=Path(args.results)
    summary=json.loads((root/'ALL_PDFS_summary.json').read_text())
    try:
        import wandb
    except ImportError as e:
        raise RuntimeError('Install optional wandb: pip install wandb') from e
    wandb.login()
    with wandb.init(project=args.project, **({'entity':args.entity} if args.entity else {}),
                    name='Complete-PDF-to-SMILES-Pipeline', job_type='pdf-extraction') as run:
        run.log({k:v for k,v in summary.items() if isinstance(v,(int,float))})
        run.summary['validity_is_not_accuracy']=True
        artifact=wandb.Artifact('ocsr-full-pdf-batch', type='extraction_results')
        for path in [root/'ALL_PDFS_predictions.csv',root/'ALL_PDFS_predictions.json',root/'ALL_PDFS_summary.json']:
            if path.exists(): artifact.add_file(str(path))
        run.log_artifact(artifact)
        print('W&B run:',run.url)

if __name__=='__main__':main()
