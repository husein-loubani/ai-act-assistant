"""A conversation as a PDF, each answer followed by the sources it cites."""

from __future__ import annotations

import io
import re
from datetime import date
from html import escape
from pathlib import Path

import reportlab
from pydantic import BaseModel, Field
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from ai_act_assistant import config
from ai_act_assistant.corpus.timeline import format_date
from ai_act_assistant.events import SourceCard

BOLD = re.compile(r"\*\*(.+?)\*\*")
ITALIC = re.compile(r"(?<!\*)\*([^*\n]+)\*(?!\*)")
LIST_ITEM = re.compile(r"^\s*(?:[-*]|\d+\.)\s+")


class ExportTurn(BaseModel):
    question: str = Field(max_length=config.MAX_QUESTION_CHARS)
    answer: str = Field(max_length=config.MAX_EXPORT_CHARS)
    sources: list[SourceCard] = Field(default_factory=list, max_length=config.MAX_EXPORT_SOURCES)


class Export(BaseModel):
    turns: list[ExportTurn] = Field(min_length=1, max_length=config.MAX_EXPORT_TURNS)


def _styles() -> dict[str, ParagraphStyle]:
    # Fonts that come with ReportLab and, unlike the PDF standard fonts, hold accents and €.
    fonts = Path(reportlab.__file__).parent / "fonts"
    for name in ("Vera", "VeraBd", "VeraIt", "VeraBI"):
        pdfmetrics.registerFont(TTFont(name, fonts / f"{name}.ttf"))
    pdfmetrics.registerFontFamily(
        "Vera", normal="Vera", bold="VeraBd", italic="VeraIt", boldItalic="VeraBI"
    )
    text = ParagraphStyle("text", fontName="Vera", fontSize=9.5, leading=14, spaceAfter=6)
    return {
        "title": ParagraphStyle("title", text, fontName="VeraBd", fontSize=15, leading=20),
        "question": ParagraphStyle("question", text, fontName="VeraBd", spaceBefore=12),
        "text": text,
        "item": ParagraphStyle("item", text, leftIndent=12, spaceAfter=3),
        "small": ParagraphStyle(
            "small", text, fontSize=7.5, leading=11, textColor=HexColor(config.PDF_MUTED)
        ),
    }


def _markup(text: str) -> str:
    """The little Markdown an answer uses, with everything else escaped."""
    return ITALIC.sub(r"<i>\1</i>", BOLD.sub(r"<b>\1</b>", escape(text)))


def conversation_pdf(export: Export, *, today: date) -> bytes:
    styles = _styles()
    story = [
        Paragraph("EU AI Act: questions and answers", styles["title"]),
        Paragraph(f"{format_date(today)}. {config.DISCLAIMER}", styles["small"]),
    ]
    for turn in export.turns:
        story.append(Paragraph(escape(turn.question), styles["question"]))
        for line in filter(str.strip, turn.answer.splitlines()):
            style = styles["item"] if LIST_ITEM.match(line) else styles["text"]
            story.append(Paragraph(_markup(line), style))
        story += [
            Paragraph(
                f"[{source.number}] <b>{escape(source.label)}</b> ({escape(source.about)}): "
                f"{escape(source.text)}",
                styles["small"],
            )
            for source in turn.sources
        ]
        story.append(Spacer(1, 4 * mm))
    stream = io.BytesIO()
    margin = 20 * mm
    SimpleDocTemplate(
        stream,
        pagesize=A4,
        leftMargin=margin,
        rightMargin=margin,
        topMargin=margin,
        bottomMargin=margin,
        title="EU AI Act: questions and answers",
    ).build(story)
    return stream.getvalue()
