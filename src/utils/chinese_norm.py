"""Simplified → Traditional Chinese normalization using zhconv.

The novel text is in traditional Chinese. Queries may use simplified characters.
This module normalizes simplified queries to traditional form so entity linking
and vector search can match correctly against the traditional text corpus.
"""
import zhconv


def normalize_query(text):
    """Convert simplified Chinese characters in query to traditional form."""
    return zhconv.convert(text, "zh-hant")
