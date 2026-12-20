"""Turn the user's edited plain-text resume draft into a simple, ATS-friendly .docx (in memory)."""
import io
import re

from docx import Document
from docx.shared import Pt

BULLET = re.compile(r"^\s*[-•*▪●]\s+")
HEADING = re.compile(r"^[A-Z][A-Z &/]{2,30}$")


def text_to_docx(text: str) -> bytes:
    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)
    for raw in text.replace("\r\n", "\n").split("\n"):
        line = raw.rstrip()
        if not line.strip():
            continue
        if BULLET.match(line):
            doc.add_paragraph(BULLET.sub("", line), style="List Bullet")
        elif HEADING.match(line.strip()):
            doc.add_heading(line.strip().title(), level=2)
        else:
            doc.add_paragraph(line)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
