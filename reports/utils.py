from io import BytesIO
from django.http import HttpResponse
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas
from reportlab.lib.units import cm
import openpyxl
from openpyxl.utils import get_column_letter

def make_pdf(title, headers, rows):
    """
    title: string
    headers: list[str]
    rows: list[list[Any]]
    """
    buffer = BytesIO()
    p = canvas.Canvas(buffer, pagesize=landscape(A4))
    width, height = landscape(A4)

    # Title
    p.setFont("Helvetica-Bold", 16)
    p.drawString(2*cm, height - 2*cm, title)

    # Table (simple)
    y = height - 3*cm
    p.setFont("Helvetica-Bold", 10)
    x_positions = []
    x = 2*cm
    col_width = (width - 4*cm) / max(1, len(headers))
    for i, head in enumerate(headers):
        p.drawString(x, y, str(head))
        x_positions.append(x)
        x += col_width
    y -= 0.8*cm
    p.setFont("Helvetica", 10)

    for r in rows:
        x = 2*cm
        for cell in r:
            txt = str(cell) if cell is not None else ""
            p.drawString(x, y, txt[:45])  # simple clipping
            x += col_width
        y -= 0.65*cm
        if y < 2*cm:  # new page
            p.showPage()
            p.setFont("Helvetica", 10)
            y = height - 2*cm

    p.showPage()
    p.save()
    buffer.seek(0)
    return HttpResponse(buffer, content_type='application/pdf')

def make_excel(filename, headers, rows):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Report"

    ws.append(headers)
    for row in rows:
        ws.append(row)

    # auto width
    for col_idx in range(1, len(headers)+1):
        col = get_column_letter(col_idx)
        ws.column_dimensions[col].width = 18

    output = BytesIO()
    wb.save(output)
    output.seek(0)
    resp = HttpResponse(
        output.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    resp['Content-Disposition'] = f'attachment; filename="{filename}"'
    return resp
