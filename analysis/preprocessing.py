"""Module 1: Data Quality & Preprocessing Pipeline."""

import html
import logging
import re
import unicodedata
from typing import Any

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

logger = logging.getLogger(__name__)

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WHITESPACE_RE = re.compile(r"\s+")
_URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
_REPEATED_CHAR_RE = re.compile(r"(.)\1{5,}")
_ALPHA_RE = re.compile(r"[A-Za-z]")

_ENGLISH_COMMON_WORDS = {
    "the", "and", "is", "was", "are", "were", "for", "with", "not", "but",
    "this", "that", "have", "had", "has", "very", "good", "bad", "order",
    "delivery", "quality", "snitch", "product", "size", "fit", "shirt",
    "fabric", "return", "refund", "customer", "service", "experience",
    "they", "their", "from", "you", "your", "my", "it", "in", "on", "to", "of",
}

_HINGLISH_MARKERS = {
    "hai", "hain", "nahi", "nhi", "kya", "bhai", "bahut", "bohot", "bekar",
    "bakwas", "achha", "accha", "bura", "mat", "karo", "mera", "meri",
    "paise", "paisa", "wapas", "ghatiya", "ekdam", "bilkul", "sahi",
}


def normalize_text(text: Any) -> str:
    """Unescape HTML entities, normalize Unicode (NFKC), and normalize whitespace."""
    if pd.isna(text) or text is None:
        return ""
    s = str(text)
    s = html.unescape(s)
    s = _HTML_TAG_RE.sub(" ", s)
    s = unicodedata.normalize("NFKC", s)
    s = _WHITESPACE_RE.sub(" ", s).strip()
    return s


def detect_language(text: str) -> str:
    """Lightweight offline language identification (English, Hinglish, Non-English, Unknown)."""
    if not text or not _ALPHA_RE.search(text):
        non_ascii_letters = sum(1 for ch in text if ch.isalpha() and ord(ch) > 127)
        if non_ascii_letters > 0:
            return "Non-English Script"
        return "Unknown"

    tokens = set(re.findall(r"[a-z]+", text.lower()))
    if not tokens:
        return "Unknown"

    hinglish_hits = len(tokens & _HINGLISH_MARKERS)
    english_hits = len(tokens & _ENGLISH_COMMON_WORDS)

    if hinglish_hits >= 2 or (hinglish_hits >= 1 and english_hits <= 1):
        return "Hinglish / Mixed"
    return "English"


def is_suspected_spam(text: str) -> tuple[bool, str]:
    """Flag promotional spam, gibberish, or non-informative noise."""
    if not text:
        return False, ""
    if _URL_RE.search(text):
        return True, "Contains external URL"
    if _REPEATED_CHAR_RE.search(text):
        return True, "Excessive repeated characters"
    alpha_count = len(_ALPHA_RE.findall(text))
    if alpha_count < 3:
        return True, "Insufficient alphabetic content"
    return False, ""


def run_preprocessing(raw_df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Run full data quality checks and build the cleaned dataset without mutating raw_df."""
    df = raw_df.copy()

    df["missing_flag"] = df["review_text"].isna()
    df["normalized_text"] = df["review_text"].apply(normalize_text)
    df["empty_flag"] = df["normalized_text"].str.len() == 0
    df["character_count"] = df["normalized_text"].str.len()
    df["word_count"] = df["normalized_text"].apply(
        lambda s: len(s.split()) if s else 0
    )
    df["detected_language"] = df["normalized_text"].apply(detect_language)

    spam_results = df["normalized_text"].apply(is_suspected_spam)
    df["spam_flag"] = spam_results.apply(lambda x: x[0])
    df["spam_reason"] = spam_results.apply(lambda x: x[1])

    # Exact duplicate detection on normalized lowercased text
    norm_lower = df["normalized_text"].str.lower()
    exact_dup_mask = (~df["empty_flag"]) & norm_lower.duplicated(keep="first")

    # Near-duplicate detection via TF-IDF cosine similarity (>= 0.88)
    near_dup_mask = pd.Series(False, index=df.index)
    valid_for_sim = df.index[(~df["empty_flag"]) & (~exact_dup_mask)].tolist()
    if len(valid_for_sim) >= 2:
        texts = df.loc[valid_for_sim, "normalized_text"].tolist()
        vec = TfidfVectorizer(ngram_range=(1, 2), min_df=1)
        tfidf = vec.fit_transform(texts)
        sim_matrix = cosine_similarity(tfidf)
        np.fill_diagonal(sim_matrix, 0.0)
        for i in range(len(valid_for_sim)):
            for j in range(i + 1, len(valid_for_sim)):
                if sim_matrix[i, j] >= 0.88:
                    near_dup_mask.iloc[df.index.get_loc(valid_for_sim[j])] = True

    df["exact_duplicate_flag"] = exact_dup_mask
    df["near_duplicate_flag"] = near_dup_mask
    df["duplicate_flag"] = df["exact_duplicate_flag"] | df["near_duplicate_flag"]

    def _status(row: pd.Series) -> str:
        if row["missing_flag"]:
            return "Excluded: Missing"
        if row["empty_flag"]:
            return "Excluded: Empty"
        if row["exact_duplicate_flag"]:
            return "Excluded: Exact Duplicate"
        if row["near_duplicate_flag"]:
            return "Excluded: Near Duplicate"
        if row["spam_flag"]:
            return "Flagged: Suspected Spam"
        return "Retained"

    df["preprocessing_status"] = df.apply(_status, axis=1)
    df["is_retained"] = df["preprocessing_status"] == "Retained"

    total_received = len(df)
    empty_count = int((df["missing_flag"] | df["empty_flag"]).sum())
    exact_dup_count = int(df["exact_duplicate_flag"].sum())
    near_dup_count = int(df["near_duplicate_flag"].sum())
    dup_count = int(df["duplicate_flag"].sum())
    spam_count = int(df["spam_flag"].sum())
    retained_count = int(df["is_retained"].sum())

    retained_df = df[df["is_retained"]]
    source_dist = df["source"].value_counts().to_dict()
    retained_source_dist = retained_df["source"].value_counts().to_dict()
    lang_dist = df["detected_language"].value_counts().to_dict()

    report: dict[str, Any] = {
        "total_reviews_received": total_received,
        "valid_non_empty_reviews": total_received - empty_count,
        "empty_or_missing_reviews": empty_count,
        "duplicate_reviews": dup_count,
        "exact_duplicates": exact_dup_count,
        "near_duplicates": near_dup_count,
        "suspected_spam": spam_count,
        "reviews_retained_for_analysis": retained_count,
        "source_distribution_raw": source_dist,
        "source_distribution_retained": retained_source_dist,
        "language_distribution": lang_dist,
        "word_count_stats": {
            "mean": round(float(retained_df["word_count"].mean()), 1) if retained_count else 0.0,
            "median": round(float(retained_df["word_count"].median()), 1) if retained_count else 0.0,
            "min": int(retained_df["word_count"].min()) if retained_count else 0,
            "max": int(retained_df["word_count"].max()) if retained_count else 0,
        },
        "character_count_stats": {
            "mean": round(float(retained_df["character_count"].mean()), 1) if retained_count else 0.0,
            "median": round(float(retained_df["character_count"].median()), 1) if retained_count else 0.0,
            "min": int(retained_df["character_count"].min()) if retained_count else 0,
            "max": int(retained_df["character_count"].max()) if retained_count else 0,
        },
        "exclusion_explanation": (
            f"{total_received} reviews received. "
            f"{empty_count} empty/missing, {dup_count} duplicate(s) "
            f"({exact_dup_count} exact, {near_dup_count} near-duplicate), and "
            f"{spam_count} suspected spam flagged. "
            f"{retained_count} reviews retained for downstream NLP."
        ),
    }

    logger.info("Preprocessing complete: %s", report["exclusion_explanation"])
    return df, report
