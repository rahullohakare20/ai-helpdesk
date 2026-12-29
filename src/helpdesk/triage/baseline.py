"""Simple methods the LLM has to beat. Trained only on knowledge tickets."""

from collections import Counter

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline


def majority(train_labels: list[str], count: int) -> list[str]:
    """Always answer with the most common label."""
    return [Counter(train_labels).most_common(1)[0][0]] * count


def word_counts(
    train_texts: list[str], train_labels: list[str], texts: list[str]
) -> list[str]:
    """Classic machine learning on word frequencies (TF-IDF)."""
    model = make_pipeline(TfidfVectorizer(), LogisticRegression(max_iter=1000))
    model.fit(train_texts, train_labels)
    return list(model.predict(texts))
