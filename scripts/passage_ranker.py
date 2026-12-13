"""Optional CPU experiment. Never grants eligibility or modifies source text."""
from threading import Lock


class PassageRanker:
    def __init__(self):
        import torch
        from huggingface_hub import snapshot_download
        from sentence_transformers import CrossEncoder

        path = snapshot_download('cross-encoder/ms-marco-MiniLM-L6-v2',
            revision='233902d25c440f23af6f7d6e94d2946bac0bee0a',
            allow_patterns=['*.json','model.safetensors','vocab.txt'],max_workers=1)
        torch.set_num_threads(min(4,torch.get_num_threads()))
        self.model = CrossEncoder(path,device='cpu',max_length=384,local_files_only=True)
        self.lock = Lock()

    def __call__(self, question, candidates):
        # Score bounded excerpts only. Generation and audit read intact provisions.
        pairs = [(question[:600], source.locator+' '+source.text[:1500]) for source in candidates]
        with self.lock:
            scores = self.model.predict(pairs,batch_size=8,show_progress_bar=False)
        return [item for _,item in sorted(zip(scores,candidates),key=lambda pair:pair[0],reverse=True)]
