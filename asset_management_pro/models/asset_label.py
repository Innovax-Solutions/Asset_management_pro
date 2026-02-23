# -*- coding: utf-8 -*-
import io
import base64
from odoo import models

# ── Code128B pure-Python encoder ─────────────────────────────────────────────
_C128B = {
    ' ':(0,'11011001100'),'!':(1,'11001101100'),'"':(2,'11001100110'),
    '#':(3,'10010011000'),'$':(4,'10010001100'),'%':(5,'10001001100'),
    '&':(6,'10011001000'),"'":(7,'10011000100'),'(':(8,'10001100100'),
    ')':(9,'11001001000'),'*':(10,'11001000100'),'+':(11,'11000100100'),
    ',':(12,'10110011100'),'-':(13,'10011011100'),'.':(14,'10011001110'),
    '/':(15,'10111001100'),'0':(16,'10011101100'),'1':(17,'10011100110'),
    '2':(18,'11001110010'),'3':(19,'11001011100'),'4':(20,'11001001110'),
    '5':(21,'11011100100'),'6':(22,'11001110100'),'7':(23,'11101101110'),
    '8':(24,'11101001100'),'9':(25,'11100101100'),':':(26,'11100100110'),
    ';':(27,'11101100100'),'<':(28,'11100110100'),'=':(29,'11100110010'),
    '>':(30,'11011011000'),'?':(31,'11011000110'),'@':(32,'11000110110'),
    'A':(33,'10100011000'),'B':(34,'10001011000'),'C':(35,'10001000110'),
    'D':(36,'10110001000'),'E':(37,'10001101000'),'F':(38,'10001100010'),
    'G':(39,'11010001000'),'H':(40,'11000101000'),'I':(41,'11000100010'),
    'J':(42,'10110111000'),'K':(43,'10110001110'),'L':(44,'10001101110'),
    'M':(45,'10111011000'),'N':(46,'10111000110'),'O':(47,'10001110110'),
    'P':(48,'11101110110'),'Q':(49,'11010001110'),'R':(50,'11000101110'),
    'S':(51,'11011101000'),'T':(52,'11011100010'),'U':(53,'11011101110'),
    'V':(54,'11101011000'),'W':(55,'11101000110'),'X':(56,'11100010110'),
    'Y':(57,'11101101000'),'Z':(58,'11101100010'),'[':(59,'11100011010'),
    '\\':(60,'11101111010'),']':(61,'11001000010'),'^':(62,'11110001010'),
    '_':(63,'10100110000'),'`':(64,'10100001100'),'a':(65,'10010110000'),
    'b':(66,'10010000110'),'c':(67,'10000101100'),'d':(68,'10000100110'),
    'e':(69,'10110010000'),'f':(70,'10110000100'),'g':(71,'10011010000'),
    'h':(72,'10011000010'),'i':(73,'10000110100'),'j':(74,'10000110010'),
    'k':(75,'11000010010'),'l':(76,'11001010000'),'m':(77,'11110111010'),
    'n':(78,'11000010100'),'o':(79,'10001111010'),'p':(80,'10100111100'),
    'q':(81,'10010111100'),'r':(82,'10010011110'),'s':(83,'10111100100'),
    't':(84,'10011110100'),'u':(85,'10011110010'),'v':(86,'11110100100'),
    'w':(87,'11110010100'),'x':(88,'11110010010'),'y':(89,'11011011110'),
    'z':(90,'11011110110'),'{' :(91,'11110110110'),'|':(92,'10101111000'),
    '}':(93,'10100011110'),'~':(94,'10001011110'),
}
_VAL_PAT = {v[0]: v[1] for v in _C128B.values()}
_VAL_PAT.update({
    95:'10111101000', 96:'10111100010', 97:'11110101000',
    98:'11110100010', 99:'10111011110', 100:'10111101110',
    101:'11101011110', 102:'11110101110', 103:'11010000100',
    104:'11010010000', 105:'11010011100', 106:'1100011101011',
})
_START_B = '11010010000'


def _make_barcode_svg(text, bar_w=2, bar_h=55, font_size=11):
    """Generate a real Code128B barcode as a base64-encoded SVG."""
    # Sanitize: keep printable ASCII only
    text = ''.join(c if c in _C128B else '?' for c in text)
    vals = [104]
    for ch in text:
        vals.append(_C128B[ch][0])
    check = (vals[0] + sum(i * v for i, v in enumerate(vals[1:], 1))) % 103
    vals.append(check)
    vals.append(106)

    bits = _START_B + ''.join(_VAL_PAT.get(v, '0' * 11) for v in vals[1:])
    pad = 12
    total_w = len(bits) * bar_w + pad * 2
    total_h = bar_h + font_size + 12

    rects = []
    x = pad
    for bit in bits:
        if bit == '1':
            rects.append(f'<rect x="{x}" y="4" width="{bar_w}" height="{bar_h}" fill="black"/>')
        x += bar_w

    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{total_w}" height="{total_h}">'
        f'<rect width="{total_w}" height="{total_h}" fill="white"/>'
        + ''.join(rects) +
        f'<text x="{total_w/2}" y="{bar_h+12}" text-anchor="middle" '
        f'font-family="monospace" font-size="{font_size}" '
        f'fill="black" letter-spacing="1">{text}</text>'
        f'</svg>'
    )
    return 'data:image/svg+xml;base64,' + base64.b64encode(svg.encode()).decode()


def _make_qr_base64(value):
    """Generate QR code using qrcode lib if available, else return None."""
    try:
        import qrcode as _qr
        qr = _qr.QRCode(version=1,
                         error_correction=_qr.constants.ERROR_CORRECT_M,
                         box_size=6, border=2)
        qr.add_data(value)
        qr.make(fit=True)
        img = qr.make_image(fill_color='black', back_color='white')
        buf = io.BytesIO()
        img.save(buf, format='PNG')
        return 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()
    except Exception:
        pass

    # Fallback: reportlab QR
    try:
        from reportlab.graphics.barcode.qr import QrCodeWidget
        from reportlab.graphics.shapes import Drawing
        from reportlab.graphics import renderPM
        qr = QrCodeWidget(value)
        b = qr.getBounds()
        w, h = b[2] - b[0], b[3] - b[1]
        d = Drawing(w, h, transform=[1, 0, 0, 1, -b[0], -b[1]])
        d.add(qr)
        buf = io.BytesIO()
        renderPM.drawToFile(d, buf, fmt='PNG', dpi=72)
        return 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()
    except Exception:
        pass

    return None


class AssetManagementLabel(models.Model):
    _inherit = 'asset.management'

    def _get_barcode_svg(self, value):
        if not value:
            return None
        return _make_barcode_svg(str(value))

    def _get_qr_src(self, value):
        if not value:
            return None
        return _make_qr_base64(str(value))

    def action_print_label(self):
        for rec in self:
            if not rec.barcode:
                rec.barcode = rec.asset_code
        return self.env.ref(
            'asset_management_pro.action_report_asset_label'
        ).report_action(self)
