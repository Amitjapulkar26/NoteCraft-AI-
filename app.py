from __future__ import annotations

import html
import os
import re
import requests
from datetime import datetime
from io import BytesIO
from pathlib import Path
from urllib.parse import urljoin

import streamlit as st
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
)

from modules.youtube import extract_video_id, get_transcript
from modules.ollama_ai import check_ollama, check_groq, generate_notes


# ============================================================
# NoteCraft AI — PaperFlow Studio
# ============================================================

APP_NAME = "NoteCraft AI"
DEFAULT_MODEL = "llama3.2:1b"

LANGUAGES = [
    "English", "Hindi", "Marathi", "Hinglish", "Spanish", "French", "German",
    "Portuguese", "Italian", "Russian", "Arabic", "Bengali", "Tamil", "Telugu",
    "Gujarati", "Japanese", "Korean", "Chinese (Simplified)",
]
CAPTION_LANGUAGES = {
    "English": "en", "Hindi": "hi", "Marathi": "mr", "Spanish": "es",
    "French": "fr", "German": "de", "Portuguese": "pt", "Italian": "it",
    "Russian": "ru", "Arabic": "ar", "Bengali": "bn", "Tamil": "ta",
    "Telugu": "te", "Gujarati": "gu", "Japanese": "ja", "Korean": "ko",
    "Chinese (Simplified)": "zh-Hans",
}
NOTE_LENGTHS = ["Quick Revision", "Short", "Detailed", "Exam Ready"]
HANDWRITING_FONTS = ["Kalam", "Caveat", "Patrick Hand", "Comic Neue"]
PEN_COLORS = {
    "Blue": "#2457c5",
    "Black": "#20242c",
    "Red": "#c43b46",
    "Green": "#247a55",
    "Purple": "#7448b8",
}
PAPER_STYLES = {
    "Ruled Notebook": {"background": "#fffefa", "line": "#dce7f5"},
    "Plain White": {"background": "#fffefa", "line": "transparent"},
    "Ruled Paper": {"background": "#fffefa", "line": "#dce7f5"},
    "Grid Paper": {"background": "#fffefa", "line": "#e5eaf2"},
    "Warm Paper": {"background": "#fff8e9", "line": "#eadfc9"},
}


st.set_page_config(
    page_title="NoteCraft AI | PaperFlow Studio",
    page_icon="✍️",
    layout="wide",
    initial_sidebar_state="expanded",
)


def inject_css() -> None:
    """Premium, responsive UI styling with restrained motion."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Kalam:wght@300;400;700&family=Caveat:wght@500;600;700&family=Patrick+Hand&family=Comic+Neue:wght@400;700&family=Noto+Sans+Devanagari:wght@400;500;600;700&family=Noto+Sans+Bengali&family=Noto+Sans+Tamil&family=Noto+Sans+Telugu&family=Noto+Sans+Gujarati&family=Noto+Sans+Arabic&display=swap');
        :root { --ink:#17233d; --muted:#68758d; --blue:#4169f5; --purple:#7657e8; --line:#e3e9f3; --canvas:#f3f6fc; }
        html, body, [class*="css"] { font-family:'DM Sans',sans-serif; }
        .stApp { background:radial-gradient(circle at 85% 4%,#e8edff 0,transparent 26%),var(--canvas); color:var(--ink); }
        [data-testid="stHeader"] { background:rgba(243,246,252,.94); }
        [data-testid="stMainBlockContainer"] { max-width:1500px; padding:1.55rem 2rem 3.2rem; }
        [data-testid="stSidebar"] { background:linear-gradient(180deg,#101c36 0%,#1b3158 100%); border-right:1px solid rgba(255,255,255,.08); }
        [data-testid="stSidebar"] * { color:#f7f9ff; }
        [data-testid="stSidebar"] label,[data-testid="stSidebar"] p,[data-testid="stSidebar"] small { color:#dce6fa !important; font-size:.86rem !important; }
        [data-testid="stSidebar"] [data-baseweb="select"] > div,[data-testid="stSidebar"] input { background:#263e63 !important; border:1px solid rgba(255,255,255,.20) !important; color:#fff !important; border-radius:10px !important; min-height:42px; }
        [data-testid="stSidebar"] [data-baseweb="select"] svg { fill:#fff !important; }
        [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h3 { color:#fff !important; font-size:1.02rem; letter-spacing:-.2px; }
        [data-testid="stMain"] h1,[data-testid="stMain"] h2,[data-testid="stMain"] h3,[data-testid="stMain"] h4,[data-testid="stMain"] p,[data-testid="stMain"] label { color:var(--ink); }
        [data-testid="stMain"] input,[data-testid="stMain"] textarea { color:#17233d !important; background:#fff !important; border:1px solid #cfd8e7 !important; border-radius:11px !important; min-height:42px; }
        [data-testid="stMain"] textarea { line-height:1.65 !important; }
        [data-testid="stMain"] [data-baseweb="select"] > div { background:#fff !important; color:#17233d !important; border:1px solid #cfd8e7 !important; border-radius:11px !important; min-height:42px; }
        [data-testid="stMain"] .stButton button,[data-testid="stMain"] .stDownloadButton button,[data-testid="stMain"] [data-testid="stFormSubmitButton"] button { color:#fff !important; background:linear-gradient(110deg,#4169f5,#7657e8) !important; border:0 !important; border-radius:11px !important; min-height:45px; font-weight:700; box-shadow:0 5px 14px rgba(65,105,245,.13); transition:transform .18s ease,box-shadow .18s ease; }
        [data-testid="stMain"] .stButton button:hover,[data-testid="stMain"] .stDownloadButton button:hover { transform:translateY(-2px); box-shadow:0 10px 22px rgba(65,105,245,.24); }
        [data-testid="stMain"] [data-testid="stTabs"] button { font-weight:700; }
        .brand { display:flex; align-items:center; gap:12px; padding:8px 0 18px; }
        .brand-icon { display:flex; align-items:center; justify-content:center; width:44px; height:44px; border-radius:14px; background:linear-gradient(135deg,#5b83ff,#8a65ee); font-size:23px; box-shadow:0 8px 22px rgba(65,105,245,.3); }
        .brand-title { font-size:18px; font-weight:800; color:#fff; }
        .brand-sub { font-size:9px; letter-spacing:2px; color:#aebfe0; font-weight:800; }
        .hero { position:relative; overflow:hidden; isolation:isolate; padding:42px 46px; border-radius:25px; color:#fff; background:linear-gradient(115deg,#142344 0%,#294ca8 56%,#6756df 100%); background-size:180% 180%; animation:gradientShift 14s ease infinite; box-shadow:0 18px 48px rgba(27,51,112,.16); margin-bottom:23px; }
        .hero:before { content:""; position:absolute; z-index:-1; width:280px; height:280px; right:-70px; top:-125px; border-radius:50%; background:rgba(255,255,255,.09); box-shadow:0 0 0 38px rgba(255,255,255,.035),0 0 0 78px rgba(255,255,255,.025); }
        .hero-tag { display:inline-block; padding:7px 12px; border-radius:30px; background:rgba(255,255,255,.13); border:1px solid rgba(255,255,255,.18); color:#e5edff; font-size:10px; font-weight:800; letter-spacing:1.3px; text-transform:uppercase; margin-bottom:15px; }
        .hero h1 { color:#fff !important; font-size:clamp(30px,4vw,46px); line-height:1.12; letter-spacing:-1.5px; margin:0 0 12px; }
        .hero p { color:#eaf0ff !important; max-width:700px; line-height:1.75; margin:0; font-size:15px; }
        .hero-pen { font-size:35px; display:inline-block; margin-bottom:12px; animation:floatPen 3s ease-in-out infinite; }
        .workflow { background:rgba(255,255,255,.96); border:1px solid var(--line); border-radius:17px; padding:18px 19px; min-height:112px; box-shadow:0 5px 18px rgba(18,35,67,.035); transition:transform .2s ease,box-shadow .2s ease; }
        .workflow:hover { transform:translateY(-3px); box-shadow:0 12px 24px rgba(18,35,67,.08); }
        .workflow-num { display:inline-flex; width:28px; height:28px; align-items:center; justify-content:center; border-radius:9px; background:#edf1ff; color:#4169f5; font-size:11px; font-weight:800; margin-bottom:9px; }
        .workflow-title { color:#1b2945; font-weight:800; font-size:14px; }
        .workflow-desc { color:#65738d; font-size:12px; line-height:1.55; margin-top:4px; }
        .section-heading { font-size:24px; font-weight:800; letter-spacing:-.6px; color:#17233d; margin:18px 0 4px; }
        .section-caption { color:#64738c; font-size:13px; margin-bottom:16px; }
        .surface { background:#fff; border:1px solid var(--line); border-radius:18px; padding:22px; box-shadow:0 6px 20px rgba(18,35,67,.035); }
        .surface-title { color:#1c2b4a; font-size:17px; font-weight:800; margin-bottom:4px; }
        .surface-caption { color:#65738d; font-size:12px; margin-bottom:15px; }
        .empty-state { text-align:center; padding:38px 18px; margin-top:18px; background:rgba(255,255,255,.88); border:1px dashed #bdcbe0; border-radius:18px; }
        .empty-icon { font-size:34px; margin-bottom:8px; }
        .empty-title { color:#1c2b4a; font-weight:800; font-size:17px; }
        .empty-copy { color:#64738c; font-size:13px; margin-top:5px; }
        .paper { position:relative; border:1px solid #e2e6ed; border-radius:10px; padding:32px 42px 38px 54px; min-height:480px; box-shadow:0 14px 36px rgba(15,23,42,.10); overflow-wrap:anywhere; animation:paperIn .42s ease both; }
        .paper:before { content:""; position:absolute; left:36px; top:0; bottom:0; width:1px; background:rgba(221,86,93,.48); }
        .paper-title { font-family:'Kalam','Noto Sans Devanagari',cursive; color:#173a79; font-size:29px; font-weight:700; border-bottom:2px solid #4169f5; padding-bottom:10px; margin-bottom:18px; }
        .note-body { color:#244f9c; font-family:'Kalam','Noto Sans Devanagari',cursive; font-size:17px; line-height:1.8; }
        .note-h1 { color:#173a79; font-size:23px; line-height:1.35; margin:20px 0 13px; font-weight:700; border-bottom:1px solid #9db8ef; padding-bottom:5px; }
        .note-h2 { color:#b43d48; font-size:20px; line-height:1.4; margin:22px 0 10px; font-weight:700; }
        .note-h3 { color:#2357ad; font-size:18px; margin:16px 0 7px; font-weight:700; }
        .note-paragraph { margin:7px 0 12px; }
        .note-list { padding-left:24px; margin:7px 0 15px; }
        .note-list li { padding-left:4px; margin:4px 0; }
        .note-body strong { color:#a52f40; text-decoration:underline; text-decoration-thickness:1px; }
        .note-quote { border-left:3px solid #8ba8e8; padding:5px 13px; margin:12px 0; color:#405b8c; background:rgba(232,239,255,.55); }
        .footer { text-align:center; color:#8793a8; font-size:10px; padding:34px 8px 8px; line-height:1.8; }
        @keyframes gradientShift { 0%,100%{background-position:0% 50%} 50%{background-position:100% 50%} }
        @keyframes floatPen { 0%,100%{transform:translateY(0)} 50%{transform:translateY(-7px)} }
        @keyframes paperIn { from{opacity:0;transform:translateY(10px) scale(.995)} to{opacity:1;transform:translateY(0) scale(1)} }
        @media(max-width:800px) { [data-testid="stMainBlockContainer"]{padding:1rem !important;} .hero{padding:28px 23px;} .hero h1{font-size:31px;} .paper{padding:24px 20px 28px 34px;} .paper:before{left:22px;} .note-body{font-size:16px;} }
        .welcome-wrap { min-height:78vh; display:flex; align-items:center; justify-content:center; padding:24px 0; animation:welcomeFade .8s ease both; }
        .welcome-card { width:min(900px,100%); position:relative; overflow:hidden; padding:clamp(30px,6vw,72px); border-radius:30px; color:#fff; background:radial-gradient(circle at 85% 18%,rgba(141,164,255,.32),transparent 28%),linear-gradient(135deg,#101b35 0%,#203d7c 54%,#6556d9 100%); box-shadow:0 30px 90px rgba(21,37,83,.28); }
        .welcome-card:after { content:""; position:absolute; width:310px;height:310px;right:-100px;bottom:-170px;border:1px solid rgba(255,255,255,.18);border-radius:50%;box-shadow:0 0 0 35px rgba(255,255,255,.04),0 0 0 75px rgba(255,255,255,.025); }
        .welcome-mark { width:66px;height:66px;display:grid;place-items:center;border-radius:20px;background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.2);font-size:34px;animation:markFloat 3.5s ease-in-out infinite; }
        .welcome-kicker { margin-top:28px;color:#cbd8ff;font-size:11px;letter-spacing:2.4px;font-weight:800;text-transform:uppercase; }
        .welcome-title { color:#fff !important;font-size:clamp(36px,6vw,64px);line-height:1.04;letter-spacing:-2px;font-weight:800;margin:12px 0 14px; }
        .welcome-copy { color:#e0e8ff !important;font-size:16px;line-height:1.75;max-width:600px; }
        .welcome-credit { margin-top:34px;color:#d3dcfa;font-size:13px;letter-spacing:.4px; }
        .welcome-credit strong { color:#fff; }
        .price-pill { display:inline-flex;align-items:center;gap:8px;border:1px solid #dce4f7;background:#f4f6ff;color:#344c9b;border-radius:999px;padding:8px 13px;font-weight:800;font-size:12px; }
        .note-table-wrap { width:100%; overflow-x:auto; margin:14px 0 18px; border:1px solid #d9e2f0; border-radius:10px; background:rgba(255,255,255,.88); }
        .note-table { border-collapse:separate;border-spacing:0;width:100%;min-width:420px;font-family:'DM Sans',sans-serif;font-size:13px;line-height:1.5;color:#263653; }
        .note-table th { background:#eaf0ff;color:#203c7c;text-align:left;font-weight:800;padding:11px 13px;border-bottom:1px solid #ccd8f1; }
        .note-table td { padding:10px 13px;border-bottom:1px solid #e8edf5;vertical-align:top; }
        .note-table tr:last-child td { border-bottom:0; }
        .note-table tbody tr:nth-child(even) td { background:rgba(238,243,252,.55); }
        .table-style-Minimal .note-table th { background:#f3f5f8;color:#263653; }
        .table-style-Classic .note-table th { background:#e5efff;color:#173a79; }
        .table-style-Notebook .note-table th { background:#fff1e9;color:#9a3e35; }
        @keyframes welcomeFade { from{opacity:0;transform:translateY(18px) scale(.99)} to{opacity:1;transform:translateY(0) scale(1)} }
        @keyframes markFloat { 0%,100%{transform:translateY(0) rotate(-3deg)} 50%{transform:translateY(-8px) rotate(3deg)} }
        @media(prefers-reduced-motion:reduce){*,*::before,*::after{animation-duration:.01ms !important;transition-duration:.01ms !important;}}
        </style>
        """,
        unsafe_allow_html=True,
    )


def init_state() -> None:
    defaults = {
        "transcript": "",
        "notes": "",
        "video_url": "",
        "subject": "",
        "generated_at": "",
        "source_type": "",
        "notes_language": "",
        "show_welcome": True,
        "payment_credit": False,
        "payment_order_id": "",
        "payment_checkout_url": "",
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _inline_markdown(value: str) -> str:
    value = html.escape(value, quote=False)
    value = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", value)
    value = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", value)
    value = re.sub(r"`([^`]+)`", r"<code>\1</code>", value)
    return value


def notes_markdown_to_html(notes: str) -> str:
    """Render safe Markdown blocks, including responsive Markdown tables."""
    blocks: list[str] = []
    list_kind = None
    list_items: list[str] = []
    lines = notes.replace("\r\n", "\n").split("\n")

    def flush_list() -> None:
        nonlocal list_kind, list_items
        if list_items:
            tag = "ol" if list_kind == "ol" else "ul"
            blocks.append(f'<{tag} class="note-list">' + "".join(f"<li>{item}</li>" for item in list_items) + f"</{tag}>")
        list_kind, list_items = None, []

    def cells(line: str) -> list[str]:
        return [part.strip() for part in line.strip().strip("|").split("|")]

    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line:
            flush_list(); i += 1; continue
        if "|" in line and i + 1 < len(lines) and re.match(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$", lines[i+1]):
            flush_list()
            headers = cells(line)
            i += 2
            rows = []
            while i < len(lines) and "|" in lines[i] and lines[i].strip():
                rows.append(cells(lines[i])); i += 1
            head = "".join(f"<th>{_inline_markdown(c)}</th>" for c in headers)
            body = "".join("<tr>" + "".join(f"<td>{_inline_markdown(c)}</td>" for c in row[:len(headers)]) + "</tr>" for row in rows)
            blocks.append(f'<div class="note-table-wrap"><table class="note-table"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>')
            continue
        heading = re.match(r"^(#{1,3})\s+(.+)$", line)
        if heading:
            flush_list(); level = len(heading.group(1))
            blocks.append(f'<div class="note-h{level}">{_inline_markdown(heading.group(2))}</div>')
        elif re.match(r"^[-*•]\s+", line):
            if list_kind not in (None, "ul"): flush_list()
            list_kind = "ul"; list_items.append(_inline_markdown(re.sub(r"^[-*•]\s+", "", line)))
        elif re.match(r"^\d+[.)]\s+", line):
            if list_kind not in (None, "ol"): flush_list()
            list_kind = "ol"; list_items.append(_inline_markdown(re.sub(r"^\d+[.)]\s+", "", line)))
        elif line.startswith(">"):
            flush_list(); blocks.append(f'<div class="note-quote">{_inline_markdown(line.lstrip("> "))}</div>')
        else:
            flush_list(); blocks.append(f'<p class="note-paragraph">{_inline_markdown(line)}</p>')
        i += 1
    flush_list()
    return "".join(blocks)


def render_paper_preview(notes: str, font_name: str, font_size: int, pen_color: str,
                         paper_type: str, language: str = "English", table_style: str = "Classic") -> None:
    paper = PAPER_STYLES.get(paper_type, PAPER_STYLES["Ruled Notebook"])
    font = {"Kalam": "Kalam", "Caveat": "Caveat", "Patrick Hand": "Patrick Hand", "Comic Neue": "Comic Neue"}.get(font_name, "Kalam")
    background, line = paper["background"], paper["line"]
    if paper_type in {"Ruled Paper", "Ruled Notebook"}:
        background_image = f"repeating-linear-gradient(to bottom,{background} 0px,{background} 31px,{line} 32px,{background} 33px)"
        size = "100% 33px"
    elif paper_type == "Grid Paper":
        background_image = f"linear-gradient({line} 1px,transparent 1px),linear-gradient(90deg,{line} 1px,transparent 1px),{background}"
        size = "22px 22px"
    else:
        background_image, size = background, "auto"
    direction = "rtl" if language == "Arabic" else "ltr"
    rendered = notes_markdown_to_html(notes)
    st.markdown(
        f'''<div class="paper" style="background:{background_image};background-size:{size};color:{pen_color};direction:{direction}">
          <div class="paper-title">✍️ My Study Notebook</div>
          <div class="note-body" style="font-family:'{font}','Noto Sans Devanagari','Noto Sans Bengali','Noto Sans Tamil','Noto Sans Telugu','Noto Sans Gujarati','Noto Sans Arabic',cursive;font-size:{font_size}px;color:{pen_color}">{rendered}</div>
          <div style="border-top:1px solid #dce3ed;color:#8792a5;font:10px 'DM Sans',sans-serif;padding-top:10px;margin-top:25px">NoteCraft AI · PaperFlow Studio</div>
        </div>''',
        unsafe_allow_html=True,
    )


def markdown_to_plain_text(content: str) -> str:
    text = content.replace("\r\n", "\n")
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    text = re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.M)
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"\*(.*?)\*", r"\1", text)
    text = re.sub(r"`(.*?)`", r"\1", text)
    text = re.sub(r"^\s*[-*]\s+", "• ", text, flags=re.M)
    return text.strip()


def create_pdf(
    title: str,
    notes: str,
    subject: str,
    language: str,
    handwriting_font: str = "Kalam",
    handwriting_size: int = 17,
    pen_color: str = "#2457c5",
    paper_type: str = "Ruled Notebook",
) -> bytes:
    """Export a notebook-style PDF with matching paper, ink, headings and spacing."""
    output = BytesIO()
    page_width, page_height = A4
    left_margin, right_margin = 22 * mm, 16 * mm
    top_margin, bottom_margin = 24 * mm, 20 * mm

    font_name = "Times-Italic"
    heading_font = "Times-BoldItalic"
    title_font = "Times-BoldItalic"

    # ReportLab's built-in italic fonts provide a legible handwriting-like fallback.
    # Hindi/Marathi use the bundled Devanagari font because Latin fonts cannot render those scripts.
    if language in {"Hindi", "Marathi"}:
        font_path = Path(__file__).parent / "assets" / "fonts" / "Lohit-Devanagari.ttf"
        if font_path.exists():
            try:
                pdfmetrics.registerFont(TTFont("LohitDevanagari", str(font_path)))
                font_name = heading_font = title_font = "LohitDevanagari"
            except Exception:
                pass

    paper = PAPER_STYLES.get(paper_type, PAPER_STYLES["Ruled Notebook"])
    paper_bg = colors.HexColor(paper["background"])
    rule_color = colors.HexColor(paper["line"] if paper["line"] != "transparent" else "#ffffff")
    ink_color = colors.HexColor(pen_color or "#2457c5")
    red_heading = colors.HexColor("#c43b46")

    doc = SimpleDocTemplate(
        output, pagesize=A4,
        rightMargin=right_margin, leftMargin=left_margin,
        topMargin=top_margin, bottomMargin=bottom_margin,
        title=title, author=APP_NAME,
    )

    styles = getSampleStyleSheet()
    notebook_title = ParagraphStyle(
        "NC_NotebookTitle", parent=styles["Title"], fontName=title_font,
        fontSize=max(16, handwriting_size + 3), leading=max(22, handwriting_size + 9),
        textColor=colors.HexColor("#173a79"), alignment=TA_LEFT,
        spaceAfter=7,
    )
    meta_style = ParagraphStyle(
        "NC_Meta", parent=styles["Normal"], fontName="Helvetica",
        fontSize=7.5, leading=10, textColor=colors.HexColor("#718096"),
        spaceAfter=10,
    )
    h1_style = ParagraphStyle(
        "NC_H1", parent=styles["Heading1"], fontName=heading_font,
        fontSize=handwriting_size + 1, leading=handwriting_size + 8,
        textColor=colors.HexColor("#173a79"), spaceBefore=9, spaceAfter=7,
    )
    h2_style = ParagraphStyle(
        "NC_H2", parent=styles["Heading2"], fontName=heading_font,
        fontSize=max(11, handwriting_size - 1), leading=handwriting_size + 4,
        textColor=red_heading, spaceBefore=9, spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "NC_Body", parent=styles["BodyText"], fontName=font_name,
        fontSize=max(9, handwriting_size - 5), leading=max(15, handwriting_size - 1),
        textColor=ink_color, spaceAfter=4,
    )
    bullet_style = ParagraphStyle(
        "NC_Bullet", parent=body_style, leftIndent=13,
        firstLineIndent=-9, bulletIndent=0,
    )

    created = datetime.now().strftime("%d %b %Y, %I:%M %p")
    story = [
        Paragraph("✍ My Study Notebook", notebook_title),
        Paragraph(
            html.escape(f"{subject or 'Lecture notes'}  ·  {language}  ·  {created}"),
            meta_style,
        ),
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#4169f5"), spaceAfter=8),
    ]

    pdf_lines = notes.replace("\r\n", "\n").splitlines()
    index = 0
    while index < len(pdf_lines):
        raw_line = pdf_lines[index]
        line = raw_line.strip()
        if not line:
            story.append(Spacer(1, 3)); index += 1; continue

        if "|" in line and index + 1 < len(pdf_lines) and re.match(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$", pdf_lines[index+1]):
            def split_cells(value: str) -> list[str]:
                return [part.strip() for part in value.strip().strip("|").split("|")]
            header_cells = split_cells(line)
            table_data = [[Paragraph(html.escape(cell), ParagraphStyle("NC_TH", parent=body_style, fontName="Helvetica-Bold", textColor=colors.white, fontSize=8, leading=10)) for cell in header_cells]]
            index += 2
            while index < len(pdf_lines) and "|" in pdf_lines[index] and pdf_lines[index].strip():
                row = split_cells(pdf_lines[index])
                table_data.append([Paragraph(html.escape(cell), body_style) for cell in row[:len(header_cells)]])
                index += 1
            col_width = (page_width-left_margin-right_margin) / max(1, len(header_cells))
            table = Table(table_data, colWidths=[col_width]*len(header_cells), repeatRows=1, hAlign="LEFT")
            table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#294ca8")),("GRID",(0,0),(-1,-1),0.45,colors.HexColor("#d5deed")),("VALIGN",(0,0),(-1,-1),"TOP"),("LEFTPADDING",(0,0),(-1,-1),7),("RIGHTPADDING",(0,0),(-1,-1),7),("TOPPADDING",(0,0),(-1,-1),6),("BOTTOMPADDING",(0,0),(-1,-1),6),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#f2f5fb")])]))
            story.extend([Spacer(1,5),table,Spacer(1,8)])
            continue

        heading_level = len(line) - len(line.lstrip("#"))
        if heading_level:
            heading_text = line.lstrip("#").strip()
            style = h1_style if heading_level == 1 else h2_style
            story.append(Paragraph(html.escape(heading_text), style))
            index += 1
            continue

        is_bullet = line.startswith(("- ", "* ", "• "))
        is_numbered = bool(re.match(r"^\d+[.)]\s+", line))
        if is_bullet:
            line = line[2:].strip()
        # Preserve simple bold and inline-code emphasis safely in ReportLab paragraphs.
        line = html.escape(line)
        line = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", line)
        line = re.sub(r"`(.+?)`", r"<font name='Helvetica'>\1</font>", line)
        if is_bullet:
            story.append(Paragraph("• " + line, bullet_style))
        else:
            story.append(Paragraph(line, body_style))
        index += 1

    def draw_notebook_page(canvas, document):
        canvas.saveState()
        canvas.setFillColor(paper_bg)
        canvas.rect(0, 0, page_width, page_height, fill=1, stroke=0)

        if paper_type in {"Ruled Notebook", "Ruled Paper"}:
            canvas.setStrokeColor(rule_color)
            canvas.setLineWidth(0.45)
            y = page_height - 18 * mm
            while y > 14 * mm:
                canvas.line(0, y, page_width, y)
                y -= 8 * mm
        elif paper_type == "Grid Paper":
            canvas.setStrokeColor(rule_color)
            canvas.setLineWidth(0.3)
            step = 6 * mm
            y = 0
            while y < page_height:
                canvas.line(0, y, page_width, y)
                y += step
            x = 0
            while x < page_width:
                canvas.line(x, 0, x, page_height)
                x += step

        # Notebook's red left margin.
        if paper_type in {"Ruled Notebook", "Ruled Paper"}:
            canvas.setStrokeColor(colors.HexColor("#e8a0a0"))
            canvas.setLineWidth(0.7)
            canvas.line(17 * mm, 0, 17 * mm, page_height)

        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.HexColor("#8792a5"))
        canvas.drawString(left_margin, 9 * mm, "NoteCraft AI  ·  PaperFlow Studio")
        canvas.drawRightString(page_width - right_margin, 9 * mm, f"Page {document.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=draw_notebook_page, onLaterPages=draw_notebook_page)
    return output.getvalue()


# ------------------------------ START ------------------------------

inject_css()
init_state()

# Payment return: the payment service verifies the signature before this page grants one credit.
def _setting(name: str, default: str = "") -> str:
    try:
        value = st.secrets.get(name, "")
    except Exception:
        value = ""
    return str(value or os.getenv(name, default)).strip()

PAYMENT_API_URL = _setting(
    "PAYMENT_API_URL", "https://notecraft-ai-payment-api.onrender.com"
).rstrip("/")
# Fail closed: payment is required unless preview mode is explicitly enabled.
PAYMENTS_ENABLED = _setting("PAYMENTS_ENABLED", "true").lower() == "true"
returned_order_id = st.query_params.get("payment_order_id", "")
if returned_order_id:
    try:
        payment_status = requests.get(f"{PAYMENT_API_URL}/api/orders/{returned_order_id}", timeout=12)
        payment_status.raise_for_status()
        status_data = payment_status.json()
        if (
            status_data.get("status") == "paid"
            and status_data.get("amount") == 1000
            and status_data.get("currency") == "INR"
        ):
            st.session_state.payment_credit = True
            st.session_state.payment_order_id = returned_order_id
            st.session_state.payment_checkout_url = ""
            st.query_params.clear()
            st.toast("Payment verified. One notebook generation is unlocked.", icon="✅")
        else:
            st.session_state.payment_credit = False
            st.error("Payment is not verified as a captured ₹10 INR order. Do not pay again yet; refresh and check the order status.")
    except requests.RequestException as exc:
        st.error(f"Could not confirm payment status with the payment server: {exc}")

if st.session_state.show_welcome:
    st.markdown(
        """
        <div class="welcome-wrap">
          <div class="welcome-card">
            <div class="welcome-mark">✍️</div>
            <div class="welcome-kicker">PaperFlow Studio · AI-powered learning</div>
            <div class="welcome-title">Welcome to<br>NoteCraft AI.</div>
            <p class="welcome-copy">Turn lectures into clear, beautifully structured study notes. Capture the lesson, shape your notebook, and focus on understanding.</p>
            <div class="welcome-credit">Designed & created by <strong>Amit</strong></div>
          </div>
        </div>
        """, unsafe_allow_html=True
    )
    if st.button("Enter your workspace  →", type="primary", use_container_width=True):
        st.session_state.show_welcome = False
        st.rerun()
    st.stop()

with st.sidebar:
    st.markdown(
        """
        <div class="brand">
            <div class="brand-icon">✍️</div>
            <div>
                <div class="brand-title">NoteCraft AI</div>
                <div class="brand-sub">PAPERFLOW STUDIO</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown("---")
    st.markdown("### ⚙️ Notebook settings")
    st.caption("Collapse this panel with the top-left arrow; use the same arrow to reopen it.")
    output_language = st.selectbox("Output language", LANGUAGES, key="output_language")
    note_length = st.selectbox("Notes length", NOTE_LENGTHS, index=1, key="note_length")
    handwriting_font = st.selectbox("Handwriting font", HANDWRITING_FONTS, key="handwriting_font")
    pen_color_name = st.selectbox("Pen color", list(PEN_COLORS), key="pen_color")
    handwriting_size = st.slider("Handwriting size", 13, 25, 17, key="handwriting_size")
    paper_type = st.selectbox("Paper style", list(PAPER_STYLES), key="paper_type")
    table_style = st.selectbox("Table appearance", ["Classic", "Minimal", "Notebook"], key="table_style")

    st.markdown("---")
    st.markdown("### 🧠 AI engine")
    ai_provider = st.selectbox("AI provider", ["Groq Cloud", "Local Ollama"], key="ai_provider")
    groq_model = st.selectbox("Groq model", ["openai/gpt-oss-20b", "openai/gpt-oss-120b"], key="groq_model")
    model_name = st.text_input("Ollama model", value=DEFAULT_MODEL, key="ollama_model", help="Used only when Local Ollama is selected.").strip() or DEFAULT_MODEL
    groq_api_key = ""
    try:
        groq_api_key = st.secrets.get("GROQ_API_KEY", "")
    except Exception:
        pass
    if not groq_api_key:
        import os
        groq_api_key = os.getenv("GROQ_API_KEY", "")


    if st.button("Check AI connection", use_container_width=True):
        if ai_provider == "Groq Cloud":
            connected, message = check_groq(groq_api_key)
        else:
            connected, message = check_ollama(model_name)
        if connected:
            st.success(message)
        else:
            st.error(message)
    if ai_provider == "Groq Cloud":
        st.caption(f"Cloud model: {groq_model}")
        if groq_api_key:
            st.caption("Groq API key detected. Your transcript is sent to Groq for processing.")
        else:
            st.warning("Add GROQ_API_KEY in Streamlit secrets before using cloud AI.")
    else:
        st.caption(f"Local model: {model_name}")
        st.caption("Local mode sends your transcript to Ollama on this computer.")
        if output_language != "English" and model_name == "llama3.2:1b":
            st.warning("llama3.2:1b is small and may be unreliable for multilingual output. For better language quality, run `ollama pull qwen2.5:3b` and enter `qwen2.5:3b` above.")


st.markdown(
    """
    <div class="hero">
        <div class="hero-pen">✍️</div>
        <div class="hero-tag">Your personal AI notebook</div>
        <h1>Turn lectures into notes.</h1>
        <p>Turn lectures into clear, editable notebook pages with multilingual AI assistance, handwriting-style previews and export options.</p>
    </div>
    """,
    unsafe_allow_html=True,
)
payment_label = "Secure checkout · Razorpay" if PAYMENTS_ENABLED else "Payment setup pending · local preview mode"
st.markdown(f'<div class="price-pill">✦ ₹10 per generated notebook <span style="font-weight:500;color:#64738c">· {payment_label}</span></div>', unsafe_allow_html=True)

workflow = [
    ("01", "Add a lecture", "Use a YouTube URL or paste a transcript."),
    ("02", "Generate with AI", "Organize definitions, concepts and examples."),
    ("03", "Build your notebook", "Edit, preview and export your notes."),
]
columns = st.columns(3)
for col, (number, title, desc) in zip(columns, workflow):
    with col:
        st.markdown(
            f'<div class="workflow"><div class="workflow-num">{number}</div>'
            f'<div class="workflow-title">{title}</div><div class="workflow-desc">{desc}</div></div>',
            unsafe_allow_html=True,
        )

st.markdown('<div class="section-heading">Create your study notes</div>', unsafe_allow_html=True)
st.markdown('<div class="section-caption">Choose a source. You can also paste a transcript if captions are unavailable.</div>', unsafe_allow_html=True)

youtube_tab, paste_tab = st.tabs(["🔗 YouTube lecture", "📝 Paste transcript"])

with youtube_tab:
    st.markdown('<div class="surface">', unsafe_allow_html=True)
    st.markdown('<div class="surface-title">YouTube video source</div><div class="surface-caption">Use a public video that has captions or subtitles available.</div>', unsafe_allow_html=True)
    with st.form("youtube_form"):
        video_url = st.text_input(
            "YouTube URL",
            value=st.session_state.video_url,
            placeholder="https://www.youtube.com/watch?v=XXXXXXXXXXX",
        )
        youtube_subject = st.text_input(
            "Subject / topic (optional)",
            value=st.session_state.subject,
            placeholder="Example: Database Management Systems",
        )
        caption_language = st.selectbox("Caption language", list(CAPTION_LANGUAGES), index=0)
        extract_submit = st.form_submit_button("⬇ Extract transcript", use_container_width=True)

    if extract_submit:
        if not extract_video_id(video_url):
            st.error("Invalid YouTube URL. Paste a full YouTube video, Shorts, or youtu.be link.")
        else:
            try:
                with st.spinner("Fetching available captions..."):
                    transcript_text = get_transcript(
                        video_url,
                        language=CAPTION_LANGUAGES[caption_language],
                    )
                st.session_state.transcript = transcript_text
                st.session_state.video_url = video_url.strip()
                st.session_state.subject = youtube_subject.strip()
                st.session_state.source_type = "YouTube"
                st.success(f"Transcript extracted: {len(transcript_text):,} characters.")
            except Exception as exc:
                st.error(f"Transcript extraction failed: {exc}")
                st.info(
                    "For reliable cloud extraction, configure SUPADATA_API_KEY in Streamlit Cloud Secrets. "
                    "If the video has no accessible captions, use the Paste transcript tab."
                )

    st.markdown("</div>", unsafe_allow_html=True)

with paste_tab:
    st.markdown('<div class="surface">', unsafe_allow_html=True)
    st.markdown('<div class="surface-title">Paste lecture transcript</div><div class="surface-caption">Use this when a video has no accessible captions, or when you already have a transcript.</div>', unsafe_allow_html=True)
    with st.form("paste_form"):
        pasted_subject = st.text_input(
            "Subject / topic",
            value=st.session_state.subject,
            placeholder="Example: Database Management Systems",
        )
        pasted_transcript = st.text_area(
            "Transcript",
            value=st.session_state.transcript,
            height=230,
            placeholder="Paste the complete lecture transcript here...",
        )
        paste_submit = st.form_submit_button("Save transcript", use_container_width=True)

    if paste_submit:
        if not pasted_transcript.strip():
            st.warning("Paste transcript text before saving.")
        else:
            st.session_state.transcript = pasted_transcript.strip()
            st.session_state.subject = pasted_subject.strip()
            st.session_state.source_type = "Pasted transcript"
            st.success(f"Transcript saved: {len(st.session_state.transcript):,} characters.")
    st.markdown("</div>", unsafe_allow_html=True)

if st.session_state.transcript:
    st.markdown("")
    ready_col, count_col = st.columns([2, 1])
    with ready_col:
        st.success(f"Transcript ready · Source: {st.session_state.source_type or 'Transcript'}")
    with count_col:
        st.metric("Characters", f"{len(st.session_state.transcript):,}")
    with st.expander("Review transcript"):
        st.text_area("Transcript preview", st.session_state.transcript, height=190, disabled=True)
    st.download_button(
        "Download transcript (.txt)",
        data=st.session_state.transcript,
        file_name="NoteCraft_transcript.txt",
        mime="text/plain",
    )

st.markdown('<div class="section-heading">Generate your notebook</div>', unsafe_allow_html=True)
if PAYMENTS_ENABLED:
    if st.session_state.payment_credit:
        st.success("Payment verified · one notebook generation available")
    elif st.session_state.payment_checkout_url:
        st.warning("Complete the ₹10 checkout in the payment tab, then return here.")
        st.link_button("Open secure Razorpay checkout · ₹10", st.session_state.payment_checkout_url, use_container_width=True)
    else:
        st.caption("A ₹10 payment is required for each successfully generated notebook.")
else:
    st.info("Payments are not activated yet. You can test the AI workflow in preview mode; no money is collected.")
st.markdown('<div class="section-caption">Your selected output language controls newly generated notes. Existing notes are not silently translated.</div>', unsafe_allow_html=True)
extra_instructions = st.text_input("Extra instructions (optional)", placeholder="Example: Focus on definitions, diagrams to draw, and university exam questions.", key="extra_instructions")

def run_note_generation() -> None:
    # Enforce payment at the generation function itself. UI button checks alone
    # are insufficient because every generation path must pass this validation.
    if PAYMENTS_ENABLED:
        order_id = str(st.session_state.get("payment_order_id", "")).strip()
        if not st.session_state.get("payment_credit") or not order_id:
            st.error("Payment required. Complete the ₹10 Razorpay checkout before generating notes.")
            return
        try:
            verified = requests.get(
                f"{PAYMENT_API_URL}/api/orders/{order_id}", timeout=15
            )
            verified.raise_for_status()
            order_data = verified.json()
            if not (
                order_data.get("status") == "paid"
                and int(order_data.get("amount", 0)) == 1000
                and str(order_data.get("currency", "")).upper() == "INR"
            ):
                st.session_state.payment_credit = False
                st.error("Payment could not be verified as a paid ₹10 INR order. Notes were not generated.")
                return
        except (requests.RequestException, ValueError, TypeError) as exc:
            st.error(f"Payment verification failed. Notes were not generated: {exc}")
            return

    transcript_text = st.session_state.transcript.strip()
    if not transcript_text:
        st.error("Add a YouTube transcript or paste lecture text first.")
    elif len(transcript_text) < 80:
        st.error("The transcript is too short. Add at least a few sentences of lecture content.")
    else:
        try:
            with st.spinner(f"Writing your {output_language} notebook… This may take a few minutes."):
                notes_result = generate_notes(transcript=transcript_text, model=model_name, language=output_language,
                    length=note_length, subject=st.session_state.subject, extra_instructions=extra_instructions,
                    provider=("Groq" if ai_provider == "Groq Cloud" else "Ollama"), api_key=groq_api_key, groq_model=groq_model)
            st.session_state.notes = notes_result
            st.session_state.notes_language = output_language
            st.session_state.generated_at = datetime.now().strftime("%d %b %Y, %I:%M %p")
            if PAYMENTS_ENABLED:
                st.session_state.payment_credit = False
                st.session_state.payment_order_id = ""
            st.success(f"Your {output_language} study notes are ready.")
        except Exception as exc:
            st.error(f"Note generation failed: {exc}")
            st.info("Check the selected AI provider, API key or local Ollama connection. Language quality depends on the selected model; review generated notes before studying.")

if st.button("✨ Generate my study notes", type="primary", use_container_width=True):
    if not st.session_state.transcript.strip():
        st.error("Add a YouTube transcript or paste lecture text first.")
    elif len(st.session_state.transcript.strip()) < 80:
        st.error("The transcript is too short. Add at least a few sentences of lecture content.")
    elif PAYMENTS_ENABLED and not st.session_state.payment_credit:
        try:
            # The payment API creates a fixed ₹10 INR order and accepts no request body.
            order_response = requests.post(f"{PAYMENT_API_URL}/api/orders", timeout=20)
            order_response.raise_for_status()
            order_data = order_response.json()
            order_id = str(order_data.get("order_id", "")).strip()
            checkout_path = str(order_data.get("checkout_url", "")).strip()
            if not order_id or not checkout_path:
                raise ValueError("Payment server returned an incomplete order response.")
            st.session_state.payment_order_id = order_id
            st.session_state.payment_checkout_url = urljoin(f"{PAYMENT_API_URL}/", checkout_path.lstrip("/"))
            st.warning("Your secure checkout is ready. Complete payment before generating notes.")
            st.link_button("Open secure Razorpay checkout · ₹10", st.session_state.payment_checkout_url, use_container_width=True)
        except requests.RequestException as exc:
            st.error(f"Could not create a payment order: {exc}")
            st.info("Check PAYMENT_API_URL and the Razorpay payment service health before retrying.")
    else:
        run_note_generation()

if st.session_state.notes and st.session_state.notes_language != output_language:
    st.warning(f"Your current notebook is in {st.session_state.notes_language or 'an earlier language'}. The selected language is now {output_language}.")
    if st.button(f"↻ Regenerate notebook in {output_language}", use_container_width=True):
        if PAYMENTS_ENABLED and not st.session_state.payment_credit:
            st.warning("A new ₹10 payment is required to generate another notebook.")
        else:
            run_note_generation()

if st.session_state.notes:
    if st.session_state.notes_language and st.session_state.notes_language != output_language:
        st.info(
            f"These notes were generated in {st.session_state.notes_language}. "
            f"You selected {output_language}; generate again to translate/regenerate the existing transcript."
        )
    st.markdown("---")
    st.markdown('<div class="section-heading">Your study notebook</div>', unsafe_allow_html=True)
    st.markdown('<div class="section-caption">Preview your notes, make corrections, and export the final version.</div>', unsafe_allow_html=True)
    preview_tab, edit_tab = st.tabs(["📄 Paper preview", "✏️ Edit notes"])

    with preview_tab:
        render_paper_preview(
            st.session_state.notes,
            handwriting_font,
            handwriting_size,
            PEN_COLORS[pen_color_name],
            paper_type,
            st.session_state.notes_language or output_language,
            table_style,
        )
        st.caption(f"Generated: {st.session_state.generated_at or 'Recently'} · Font: {handwriting_font} · Paper: {paper_type}")

    with edit_tab:
        st.caption("Edit text and Markdown tables directly. For a table, keep the | separators and the dashed separator row; add or remove cells as needed.")
        edited_notes = st.text_area("Edit your notes", value=st.session_state.notes, height=500)
        if st.button("Save edited notes", use_container_width=True):
            st.session_state.notes = edited_notes.strip()
            st.success("Changes saved.")
            st.rerun()

    st.markdown("### Export your notes")
    export_txt, export_pdf = st.columns(2)
    with export_txt:
        st.download_button(
            "⬇ Download TXT",
            data=markdown_to_plain_text(st.session_state.notes),
            file_name="NoteCraft_AI_Study_Notes.txt",
            mime="text/plain",
            use_container_width=True,
        )
    with export_pdf:
        pdf_language = st.session_state.notes_language or output_language
        pdf_supported = {"English", "Hindi", "Marathi", "Hinglish", "Spanish", "French", "German", "Portuguese", "Italian"}
        if pdf_language in pdf_supported:
            try:
                pdf_bytes = create_pdf(
                    "NoteCraft AI — Study Notes",
                    st.session_state.notes,
                    st.session_state.subject,
                    pdf_language,
                    handwriting_font=handwriting_font,
                    handwriting_size=handwriting_size,
                    pen_color=PEN_COLORS[pen_color_name],
                    paper_type=paper_type,
                )
                st.download_button(
                    "⬇ Download PDF",
                    data=pdf_bytes,
                    file_name="NoteCraft_AI_Study_Notes.pdf",
                    mime="application/pdf",
                    use_container_width=True,
                )
            except Exception as exc:
                st.error(f"PDF creation failed: {exc}")
        else:
            st.info("PDF font for this script is not bundled yet. Download TXT to preserve the text correctly.")

    if st.button("＋ Start a new notebook", use_container_width=True):
        for key in ["transcript", "notes", "video_url", "subject", "generated_at", "source_type", "notes_language"]:
            st.session_state[key] = ""
        # A paid credit is for exactly one generated notebook; never carry it into a new notebook.
        st.session_state.payment_credit = False
        st.session_state.payment_order_id = ""
        st.session_state.payment_checkout_url = ""
        st.rerun()
else:
    st.markdown(
        '<div class="empty-state"><div class="empty-icon">📚</div>'
        '<div class="empty-title">Your notebook is waiting</div>'
        '<div class="empty-copy">Add a lecture transcript and generate your first set of study notes.</div></div>',
        unsafe_allow_html=True,
    )

st.markdown(
    '<div class="footer"><strong>NoteCraft AI · PaperFlow Studio</strong><br>'
    'Watch Less. Understand More. Write Better.<br>'
    'Built with Python, Streamlit and Ollama · Local AI workspace</div>',
    unsafe_allow_html=True,
)
