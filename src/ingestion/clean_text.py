import re
from pathlib import Path


def load_raw(filepath):
    return Path(filepath).read_text(encoding="utf-8")


def clean(text):
    # Remove common web noise
    text = re.sub(r"本书由.*?制作", "", text)
    text = re.sub(r"更多免费电子书.*", "", text)
    text = re.sub(r"【.*?】", "", text)
    text = re.sub(r"（.*?）", "", text)
    text = re.sub(r"\[.*?\]", "", text)
    # Normalize whitespace
    text = re.sub(r"\r\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
