from fastembed.rerank.cross_encoder import TextCrossEncoder

RERANK_MODEL = "Xenova/ms-marco-MiniLM-L-6-v2"


def load_reranker() -> TextCrossEncoder:
    """Reads the question and a passage together: slower than search, more careful."""
    return TextCrossEncoder(RERANK_MODEL)
