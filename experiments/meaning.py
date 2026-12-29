import numpy as np
from fastembed import TextEmbedding

SENTENCES = [
    "I want my money back",
    "Please return money",
    "The website is offline",
]


def cosine(a: np.ndarray, b: np.ndarray) -> float:
    """1.0 means same direction. Lower means less alike."""
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


model = TextEmbedding("BAAI/bge-small-en-v1.5")
first, second, third = model.embed(SENTENCES)

print("numbers per sentence:", len(first))
print("first 5 numbers:", first[:5])
print("money back vs refund :", round(cosine(first, second), 3))
print("money back vs offline:", round(cosine(first, third), 3))