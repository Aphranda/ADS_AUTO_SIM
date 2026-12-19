"""Shared ADS_AUTO_SIM footer for paginated reports. Dimensions are in points."""
PROJECT = "ADS_AUTO_SIM"
OWNER = "Aphranda"
PROFILE = "https://github.com/Aphranda"
REPOSITORY = PROFILE + "/" + PROJECT
FOOTER_COLOR = "#B4B9BE"


def draw_pdf_footer(canvas, width, page, total, *, margin=38, baseline=20, font="Helvetica"):
    """Draw in the reserved white margin after the page body and before showPage."""
    from reportlab.lib.colors import HexColor
    from reportlab.pdfbase.pdfmetrics import stringWidth

    if not 1 <= page <= total:
        raise ValueError("Invalid report page number")
    canvas.saveState()
    try:
        canvas.resetTransforms()
        size = min(10, (width - 2*margin) / 36)
        canvas.setFillColor(HexColor(FOOTER_COLOR))
        canvas.setFont(font, size)
        left = width / 2 - stringWidth(PROFILE, font, size) / 2
        for text, href, x in ((PROJECT, REPOSITORY, margin), (PROFILE, PROFILE, left)):
            canvas.drawString(x, baseline, text)
            right = x + stringWidth(text, font, size)
            canvas.linkURL(href, (x, baseline-2, right, baseline+size), thickness=0)
        canvas.drawRightString(width-margin, baseline, f"{page:02d}   /   {total:02d}")
        canvas.setFillColor(HexColor("#FFFFFF"))
        canvas.setFont(font, 7)
        canvas.drawCentredString(width/2, baseline-11, OWNER)
    finally:
        canvas.restoreState()
