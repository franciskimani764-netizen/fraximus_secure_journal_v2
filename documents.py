from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, PageBreak, Table, TableStyle, KeepTogether
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase import pdfmetrics
from reportlab.lib.enums import TA_CENTER
from pathlib import Path
from io import BytesIO
from PIL import Image as PILImage
import os, hashlib, datetime

ROOT=Path(__file__).resolve().parent
COPYRIGHT="this is a property of fraximus tech limited.... All rights reserved."
NAVY=colors.HexColor("#071A36"); GOLD=colors.HexColor("#D4AF37"); IVORY=colors.HexColor("#F5F0E6")
def register_cinzel():
    candidates=[ROOT/"assets"/"Cinzel-Regular.ttf",Path("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf")]
    for p in candidates:
        if p.exists():
            try: pdfmetrics.registerFont(TTFont("FraximusCinzel",str(p))); return "FraximusCinzel"
            except Exception: pass
    return "Times-Bold"
def page_decor(canvas,doc,watermark=True):
    canvas.saveState()
    w,h=A4
    if watermark:
        logo=ROOT/"assets"/"fraximus_logo.png"
        if logo.exists():
            try:
                canvas.setFillAlpha(0.10)
                canvas.drawImage(str(logo),w/2-62*mm,h/2-62*mm,width=124*mm,height=124*mm,mask="auto",preserveAspectRatio=True,anchor="c")
                canvas.setFillAlpha(1)
            except Exception: pass
    canvas.setStrokeColor(GOLD); canvas.setLineWidth(.6); canvas.line(18*mm,16*mm,w-18*mm,16*mm)
    canvas.setFont("Helvetica",7); canvas.setFillColor(colors.HexColor("#555555"))
    canvas.drawString(18*mm,10*mm,COPYRIGHT)
    canvas.drawRightString(w-18*mm,10*mm,f"Page {doc.page}")
    canvas.restoreState()
def make_pdf(story,watermark=True):
    buf=BytesIO(); doc=SimpleDocTemplate(buf,pagesize=A4,rightMargin=18*mm,leftMargin=18*mm,topMargin=18*mm,bottomMargin=23*mm)
    doc.build(story,onFirstPage=lambda c,d:page_decor(c,d,watermark),onLaterPages=lambda c,d:page_decor(c,d,watermark))
    return buf.getvalue()
def base_story(title):
    font=register_cinzel(); styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name="FraxiTitle",parent=styles["Title"],fontName=font,fontSize=23,textColor=GOLD,alignment=TA_CENTER,leading=29,spaceAfter=12))
    styles.add(ParagraphStyle(name="FraxiHead",parent=styles["Heading2"],fontName=font,textColor=NAVY,fontSize=13,spaceBefore=12,spaceAfter=6))
    story=[]
    logo=ROOT/"assets"/"fraximus_logo.png"
    if logo.exists(): story.append(Image(str(logo),width=48*mm,height=48*mm,kind="proportional"))
    story += [Paragraph("FRAXIMUS",styles["FraxiTitle"]),Paragraph(title,styles["Heading2"]),Spacer(1,8)]
    return story,styles
def add_photos(story,photos,key,styles):
    for ph in photos:
        try:
            from security import decrypt_bytes
            raw=decrypt_bytes(key,ph["ciphertext"])
            im=PILImage.open(BytesIO(raw)); im.thumbnail((1200,900))
            b=BytesIO(); im.convert("RGB").save(b,format="JPEG",quality=88); b.seek(0)
            story.append(Paragraph(ph["caption"] or ph["filename"],styles["Italic"]))
            story.append(Image(b,width=150*mm,height=105*mm,kind="proportional"))
            story.append(Spacer(1,8))
        except Exception:
            story.append(Paragraph("An attached image could not be rendered.",styles["Normal"]))
def build_project_pdf(p,desc,notes,photos,key,include_notes=False,include_photos=True,watermark=True):
    story,styles=base_story(f"Project Report — {p['code']}")
    story += [Paragraph(p["title"],styles["FraxiHead"]),Paragraph(f"Category: {p['category']} | Priority: {p['priority']} | Status: {p['status']}",styles["Normal"]),Paragraph(f"Created: {p['created_at']}",styles["Normal"]),Spacer(1,10),Paragraph("Project description",styles["FraxiHead"]),Paragraph((desc or "No description supplied.").replace("&","&amp;").replace("<","&lt;").replace(">","&gt;"),styles["BodyText"])]
    if include_notes and notes:
        story += [Paragraph("Confidential notes",styles["FraxiHead"]),Paragraph(notes.replace("&","&amp;").replace("<","&lt;").replace(">","&gt;"),styles["BodyText"])]
    if include_photos and photos:
        story.append(Paragraph("Attached photographs",styles["FraxiHead"])); add_photos(story,photos,key,styles)
    return make_pdf(story,watermark)
def build_portfolio_pdf(rows,key,include_notes=False,watermark=True):
    story,styles=base_story("Project Portfolio")
    story.append(Paragraph(f"Generated: {datetime.datetime.now().strftime('%d %B %Y')}",styles["Normal"]))
    story.append(Spacer(1,12))
    for p,desc,notes,photos in rows:
        story.append(Paragraph(f"{p['code']} — {p['title']}",styles["FraxiHead"]))
        story.append(Paragraph(f"{p['category']} | {p['priority']} | {p['status']}",styles["Normal"]))
        story.append(Paragraph((desc or "No description supplied.").replace("&","&amp;").replace("<","&lt;").replace(">","&gt;"),styles["BodyText"]))
        if include_notes and notes: story.append(Paragraph(("Confidential: "+notes).replace("&","&amp;").replace("<","&lt;").replace(">","&gt;"),styles["BodyText"]))
        if photos: add_photos(story,photos,key,styles)
        story.append(Spacer(1,12))
    return make_pdf(story,watermark)


def add_signature_block(story, styles, signature_png=None, signer_name="", designation="", signed_at=None, document_hash=None):
    """Append an electronic handwritten-signature block to a PDF story."""
    story.append(Paragraph("Electronic signature", styles["FraxiHead"]))
    if signature_png:
        try:
            img = PILImage.open(BytesIO(signature_png)).convert("RGBA")
            img.thumbnail((900, 300))
            b = BytesIO()
            img.save(b, format="PNG")
            b.seek(0)
            story.append(Image(b, width=75*mm, height=25*mm, kind="proportional"))
        except Exception:
            story.append(Paragraph("Signature image could not be rendered.", styles["Normal"]))
    story.append(Paragraph(f"Signatory: {signer_name or 'Not provided'}", styles["Normal"]))
    story.append(Paragraph(f"Designation: {designation or 'Not provided'}", styles["Normal"]))
    story.append(Paragraph(f"Signed: {signed_at or datetime.datetime.now().isoformat(timespec='minutes')}", styles["Normal"]))
    if document_hash:
        story.append(Paragraph(f"Document SHA-256: {document_hash}", styles["Code"]))
