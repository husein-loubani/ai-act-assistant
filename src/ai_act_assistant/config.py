"""Every constant of the project: paths, sources, models, limits, thresholds and wording."""

from __future__ import annotations

from datetime import date
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
INTERIM_DIR = DATA_DIR / "interim"
PROCESSED_DIR = DATA_DIR / "processed"
EVAL_DIR = DATA_DIR / "eval"
CORPUS_PATH = INTERIM_DIR / "corpus.json"

# Sources (corpus/sources.py). The law comes from the EU Publications Office, the guidelines
# from the Commission's document server.
LAW = "ai_act"
LAW_BASE_CELEX = "02024R1689"
LAW_CELEX = "02024R1689-20260727"
LAW_AMENDED_BY = "32026R1744"
LAW_URL = "https://publications.europa.eu/resource/celex/{celex}"
LAW_HEADERS = {"Accept": "application/xhtml+xml", "Accept-Language": "eng"}
LAW_PAGE = "https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:{celex}#{anchor}"
GUIDELINE_URL = "https://ec.europa.eu/newsroom/dae/redirection/document/{number}"
# The Commission's server refuses clients that do not look like a browser.
GUIDELINE_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; ai-act-assistant)"}
DOWNLOAD_TIMEOUT_S = 120
SPARQL_URL = "https://publications.europa.eu/webapi/rdf/sparql"
PDF_START = b"%PDF"
LAW_MARK = b"<html"
SOURCE_MARK_WITHIN = 2000
TIMELINE_ARTICLE = "art_113"
FINGERPRINT_CHARS = 16

# How much a source counts when two of them disagree.
RANK_LAW = "law"
RANK_GUIDELINE = "guideline"
RANK_DRAFT = "draft guideline"

DOCUMENTS = {
    LAW: {
        "title": "AI Act",
        "full_title": "Regulation (EU) 2024/1689 (AI Act), consolidated text of 27 July 2026",
        "rank": RANK_LAW,
        "date": date(2026, 7, 27),
        "note": "The consolidated text is a documentation tool; only the Official Journal is "
        "authentic.",
    },
    "prohibited": {
        "title": "Guidelines on prohibited practices",
        "full_title": "Commission Guidelines on prohibited AI practices, C(2025) 5052 final",
        "rank": RANK_GUIDELINE,
        "date": date(2025, 7, 29),
        "files": ("112367",),
        "note": "Written before the amendment of July 2026, which added two prohibitions.",
    },
    "definition": {
        "title": "Guidelines on the AI system definition",
        "full_title": "Commission Guidelines on the definition of an AI system, C(2025) 5053 final",
        "rank": RANK_GUIDELINE,
        "date": date(2025, 7, 29),
        "files": ("112455",),
        "note": "Not binding; the Court of Justice has the last word.",
    },
    "gpai": {
        "title": "Guidelines on general-purpose AI models",
        "full_title": "Commission Guidelines on the scope of the obligations for providers of "
        "general-purpose AI models, C(2025) 7719 final",
        "rank": RANK_GUIDELINE,
        "date": date(2025, 11, 19),
        "files": ("118340",),
        "note": "Written before the amendment of July 2026.",
    },
    "transparency": {
        "title": "Guidelines on transparency",
        "full_title": "Commission Guidelines on the transparency obligations of Article 50, "
        "C(2026) 7702 final",
        "rank": RANK_GUIDELINE,
        "date": date(2026, 11, 5),
        "files": ("131215",),
        "note": "Not binding; the Court of Justice has the last word.",
    },
    "high_risk": {
        "title": "Draft guidelines on high-risk systems",
        "full_title": "Draft Commission guidelines on the classification of high-risk AI systems, "
        "consultation version of 19 May 2026",
        "rank": RANK_DRAFT,
        "date": date(2026, 5, 19),
        "files": ("128559", "128560", "128561"),
        "note": "A draft for consultation, not adopted by the Commission.",
    },
}

# Reading the guideline PDFs (corpus/guidelines.py): the share of the body font size below
# which text is a footnote. Bold small capitals in headings are a little smaller.
FOOTNOTE_SIZE_SHARE = 0.98
HEADING_SIZE_SHARE = 0.85

# Passages (corpus/passages.py). One paragraph of an article is about 500 characters; longer
# units are divided between points.
PASSAGE_MAX_CHARS = 1800
# Kept free in every part of a divided unit for the heading above its examples.
PASSAGE_HEADING_ROOM = 200
# The splitting the course uses, kept as the baseline the structural one has to beat.
FIXED_CHUNK_CHARS = 1000
FIXED_CHUNK_OVERLAP = 200
# A fixed-size chunk counts as holding a paragraph when it has at least half of it.
FIXED_CHUNK_MIN_SHARE = 0.5
