"""Download the exact BGE-M3 snapshot with timeouts and weight checksum validation.

This avoids the stalled downloader on this Windows machine. No model substitution.
"""
import hashlib
import json
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
REVISION = '5617a9f61b028005a4858fdac845db406aefb181'
FILES = ['config.json', 'config_sentence_transformers.json', 'modules.json', 'sentence_bert_config.json',
         'tokenizer.json', 'tokenizer_config.json', 'sentencepiece.bpe.model', 'special_tokens_map.json',
         '1_Pooling/config.json', 'pytorch_model.bin']


def main():
    folder = ROOT / 'data' / 'models' / 'bge-m3' / REVISION
    folder.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=httpx.Timeout(60, connect=20), follow_redirects=True) as client:
        response = client.get(f'https://huggingface.co/api/models/BAAI/bge-m3/revision/{REVISION}?blobs=true')
        response.raise_for_status()
        metadata = {f['rfilename']: f for f in response.json()['siblings']}
        manifest = []
        for name in FILES:
            expected = metadata[name].get('lfs', {}).get('sha256')
            path = folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.exists():
                digest = hashlib.file_digest(path.open('rb'), 'sha256').hexdigest()
                if expected and digest != expected:
                    raise ValueError(f'Checksum mismatch for {name}; inspect before retry.')
                print(f'Already downloaded {name}', flush=True)
            else:
                part = path.with_suffix(path.suffix + '.part')
                url = f'https://huggingface.co/BAAI/bge-m3/resolve/{REVISION}/{name}?download=true'
                print(f'Downloading {name}', flush=True)
                digest_obj = hashlib.sha256()
                count, last_report = 0, 0
                with client.stream('GET', url) as r:
                    r.raise_for_status()
                    with part.open('wb') as output:
                        for block in r.iter_bytes(chunk_size=1024 * 1024):
                            output.write(block); digest_obj.update(block); count += len(block)
                            if count - last_report >= 128 * 1024 * 1024:
                                print(f'  {name}: {count // (1024 * 1024)} MiB', flush=True); last_report = count
                digest = digest_obj.hexdigest()
                if expected and digest != expected:
                    raise ValueError(f'Checksum mismatch for {name}; file not activated.')
                expected_size = metadata[name].get('size')
                if expected_size and count != expected_size:
                    raise ValueError(f'Incomplete file {name}.')
                part.rename(path)
            manifest.append({'file': name, 'sha256': digest, 'upstream_lfs_sha256': expected})
        (folder / 'download-manifest.json').write_text(json.dumps({'model': 'BAAI/bge-m3', 'revision': REVISION, 'files': manifest}, indent=2), encoding='utf-8')
        print('Pinned model snapshot downloaded and checksummed.', flush=True)


if __name__ == '__main__':
    main()
