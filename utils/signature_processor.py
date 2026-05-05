import io, base64, uuid, logging
from datetime import datetime
from PyPDF2 import PdfReader, PdfWriter
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.lib.utils import ImageReader

logger = logging.getLogger(__name__)

def _get_page_size(page):
    try:
        mb = page.mediabox
        if mb is not None:
            return float(mb.width), float(mb.height)
    except Exception:
        pass
    return 612.0, 792.0

def _resolve_position(position, page_width, page_height, sig_w, sig_h, margin=30):
    total_h = sig_h + 22
    positions = {
        'bottom-right':  (page_width - sig_w - margin,      margin),
        'bottom-left':   (margin,                            margin),
        'bottom-center': ((page_width - sig_w) / 2,         margin),
        'top-right':     (page_width - sig_w - margin,      page_height - total_h - margin),
        'top-left':      (margin,                            page_height - total_h - margin),
        'top-center':    ((page_width - sig_w) / 2,         page_height - total_h - margin),
    }
    x, y = positions.get(position, positions['bottom-right'])
    return int(x), int(y)

def add_signature_to_pdf(
    input_pdf_path, output_pdf_path, signer_name,
    signature_data=None, page_number=None, position='bottom-right',
):
    result = {'success': False, 'output_path': output_pdf_path,
              'page_signed': None, 'timestamp': None, 'sig_id': None, 'error': None}
    try:
        reader = PdfReader(input_pdf_path)
        total_pages = len(reader.pages)
        if total_pages == 0:
            result['error'] = 'PDF has no pages.'; return result

        page_idx = total_pages - 1 if (page_number is None or page_number < 1) else min(page_number - 1, total_pages - 1)
        target_page = reader.pages[page_idx]
        page_width, page_height = _get_page_size(target_page)

        # Small, professional size
        sig_width, sig_height = 140, 38

        x, y = _resolve_position(position, page_width, page_height, sig_width, sig_height)

        sig_id    = str(uuid.uuid4()).upper()[:16]
        timestamp = datetime.now().strftime('%d %b %Y  %H:%M')
        result['timestamp'] = timestamp
        result['sig_id']    = sig_id

        packet = io.BytesIO()
        can = rl_canvas.Canvas(packet, pagesize=(page_width, page_height))

        # Thin border box — no fill, very subtle
        can.setFillColorRGB(0.97, 0.98, 1.0)
        can.setStrokeColorRGB(0.3, 0.4, 0.75)
        can.setLineWidth(0.6)
        can.roundRect(x - 3, y - 10, sig_width + 6, sig_height + 22, 3, stroke=1, fill=1)

        # Signature image or text
        image_ok = False
        if signature_data and signature_data.strip():
            try:
                b64 = signature_data.split(',', 1)[1] if ',' in signature_data else signature_data
                img_reader = ImageReader(io.BytesIO(base64.b64decode(b64)))
                can.drawImage(img_reader, x, y + 10,
                              width=sig_width, height=sig_height - 4,
                              preserveAspectRatio=True, anchor='sw', mask='auto')
                image_ok = True
            except Exception as e:
                logger.warning(f"Image embed failed: {e}")

        if not image_ok:
            # Small stylized text
            can.setFont('Helvetica-BoldOblique', 14)
            can.setFillColorRGB(0.05, 0.05, 0.4)
            display = signer_name[:22] + '…' if len(signer_name) > 24 else signer_name
            can.drawString(x + 4, y + 22, display)
            can.setStrokeColorRGB(0.05, 0.05, 0.4)
            can.setLineWidth(0.5)
            can.line(x + 4, y + 18, x + sig_width - 4, y + 18)

        # Labels — very small
        can.setFont('Helvetica', 5.5)
        can.setFillColorRGB(0.2, 0.2, 0.2)
        can.drawString(x, y + 7, f"Signed by: {signer_name}")

        can.setFont('Helvetica', 5)
        can.setFillColorRGB(0.4, 0.4, 0.4)
        can.drawString(x, y + 1, f"Date: {timestamp}")

        can.setFont('Helvetica', 4.5)
        can.setFillColorRGB(0.4, 0.2, 0.6)
        can.drawString(x, y - 6, f"SIG-ID: {sig_id}")

        can.save()
        packet.seek(0)

        target_page.merge_page(PdfReader(packet).pages[0])

        writer = PdfWriter()
        for page in reader.pages:
            writer.add_page(page)

        writer.add_metadata({
            '/SignedBy': signer_name, '/SignedOn': timestamp,
            '/SignaturePage': str(page_idx + 1),
            '/SignatureID': sig_id, '/SignaturePos': position,
        })

        with open(output_pdf_path, 'wb') as f:
            writer.write(f)

        result['success']     = True
        result['page_signed'] = page_idx + 1
        logger.info(f"Signed → page {page_idx+1} | pos:{position} | ID:{sig_id}")

    except Exception as e:
        logger.error(f"Signature error: {e}", exc_info=True)
        result['error'] = str(e)

    return result