from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def render_passport_pdf(snapshot, digest, verification_url):
    output = BytesIO()
    styles = getSampleStyleSheet()
    normal = styles['BodyText']
    document = SimpleDocTemplate(output, pagesize=A4, title='Bhu3D property passport',
                                 leftMargin=48, rightMargin=48)
    details = [
        ('Proposed identifier', snapshot.get('identifier')),
        ('Record version', snapshot.get('version')),
        ('Parcel', snapshot.get('parcel')),
        ('Building and unit', f"{snapshot.get('building', '')} / {snapshot.get('unit', '')}"),
        ('Classification', snapshot.get('classification')),
        ('Footprint area', f"{snapshot.get('area')} m²"),
        ('Volume', f"{snapshot.get('volume')} m³"),
        ('Elevation', f"{snapshot.get('lower')} to {snapshot.get('upper')} m MSL"),
        ('Approved (UTC)', snapshot.get('approved_at')),
    ]
    facts = Table(
        [[Paragraph(label, normal), Paragraph(escape(str(value)), normal)] for label, value in details],
        colWidths=(132, document.width - 132),
    )
    facts.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('ROWBACKGROUNDS', (0, 0), (-1, -1), [colors.HexColor('#edf6f4'), colors.white]),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
    ]))
    qr = Drawing(110, 110)
    qr.add(QrCodeWidget(verification_url, barWidth=110, barHeight=110))
    document.build([
        Paragraph('Bhu3D property passport', styles['Title']),
        Paragraph('Prototype registration record. This passport does not confer legal ownership '
                  'or represent a government-issued certificate.', normal),
        Spacer(1, 16), facts, Spacer(1, 16),
        Paragraph('Verify this passport online', styles['Heading2']),
        Paragraph(escape(verification_url), normal), qr,
        Paragraph(f'SHA-256 {escape(digest)}', normal),
    ])
    return output.getvalue()
