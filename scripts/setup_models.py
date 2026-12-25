"""Explicit download of a multilingual CPU ASR checkpoint; no upload of recordings."""
from pathlib import Path
import argparse
import json


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--model-dir', default='models/whisper-base')
    parser.add_argument('--revision', default='ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66', help='Hugging Face revision or commit SHA')
    args = parser.parse_args()
    from huggingface_hub import HfApi, snapshot_download
    repo = 'Systran/faster-whisper-base'
    revision = HfApi().model_info(repo, revision=args.revision).sha
    dest = Path(args.model_dir)
    snapshot_download(repo_id=repo, revision=revision, local_dir=str(dest))
    (dest / 'provenance.json').write_text(json.dumps({'repository': repo, 'revision': revision}, indent=2), encoding='utf-8')
    print(f'Model prepared at {dest} (revision {revision}).')


if __name__ == '__main__':
    main()
