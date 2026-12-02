import io
import os
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable


# 1. Подключение шрифтов Windows с поддержкой кириллицы
def register_cyrillic_fonts():
    font_dir = os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Fonts")
    arial = os.path.join(font_dir, "arial.ttf")
    arial_bold = os.path.join(font_dir, "arialbd.ttf")

    # Резервный путь для Linux/Docker (на будущее)
    if not os.path.exists(arial):
        arial = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
        arial_bold = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

    if os.path.exists(arial):
        pdfmetrics.registerFont(TTFont("Arial", arial))
        pdfmetrics.registerFont(TTFont("Arial-Bold", arial_bold if os.path.exists(arial_bold) else arial))
    else:
        # Если шрифт не найден, используются стандартные
        pass

register_cyrillic_fonts()


def generate_wood_tension_pdf(calc_id: int, input_data: dict, result_data: dict, created_at: str = None) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=36,
        rightMargin=36,
        topMargin=36,
        bottomMargin=36
    )

    styles = getSampleStyleSheet()
    font_name = "Arial"
    font_bold = "Arial-Bold"

    # Стили текста
    style_header = ParagraphStyle("Hdr", fontName=font_name, fontSize=8, leading=10, textColor=colors.HexColor("#555555"))
    style_title = ParagraphStyle("Title", fontName=font_bold, fontSize=14, leading=18, textColor=colors.HexColor("#003366"), alignment=1)
    style_subtitle = ParagraphStyle("SubTitle", fontName=font_bold, fontSize=10, leading=14, textColor=colors.HexColor("#222222"), alignment=1)
    style_section = ParagraphStyle("Sec", fontName=font_bold, fontSize=11, leading=15, textColor=colors.HexColor("#003366"), spaceBefore=10, spaceAfter=4)
    style_cell = ParagraphStyle("Cell", fontName=font_name, fontSize=9, leading=12)
    style_cell_bold = ParagraphStyle("CellB", fontName=font_bold, fontSize=9, leading=12)

    story = []

    # 1. Шапка портала
    date_str = created_at or datetime.now().strftime("%d.%m.%Y %H:%M")
    header_data = [
        [
            Paragraph("ГИС «Госстройпортал» Республики Беларусь<br/>Цифровая платформа «Расчет строительных конструкций»", style_header),
            Paragraph(f"Расчет №: <b>ST-{calc_id:05d}</b><br/>Дата: {date_str}", ParagraphStyle("HdrR", parent=style_header, alignment=2))
        ]
    ]
    hdr_table = Table(header_data, colWidths=[350, 170])
    hdr_table.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP')]))
    story.append(hdr_table)
    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#003366"), spaceAfter=12))

    # 2. Название отчета
    story.append(Paragraph("ОТЧЕТ О ПРОВЕРКЕ НЕСУЩЕЙ СПОСОБНОСТИ СТРОИТЕЛЬНЫХ КОНСТРУКЦИЙ", style_title))
    story.append(Spacer(1, 4))
    story.append(Paragraph("Элементы деревянных конструкций, подверженные центральному растяжению", style_subtitle))
    story.append(Paragraph("Нормативный документ: <b>СП 5.05.01-2021 «Деревянные конструкции» (п. 7.1)</b>", style_subtitle))
    story.append(Spacer(1, 10))

    # 3. Таблица исходных данных
    story.append(Paragraph("1. Исходные параметры и нормативные коэффициенты", style_section))

    raw_inputs = [
        [Paragraph("<b>Параметр</b>", style_cell_bold), Paragraph("<b>Обозначение</b>", style_cell_bold), Paragraph("<b>Значение</b>", style_cell_bold), Paragraph("<b>Ед. изм.</b>", style_cell_bold)],
        [Paragraph("Растягивающее продольное усилие", style_cell), Paragraph("N", style_cell), Paragraph(str(input_data.get("n_kn")), style_cell), Paragraph("кН", style_cell)],
        [Paragraph("Ширина поперечного сечения", style_cell), Paragraph("b", style_cell), Paragraph(str(input_data.get("b_mm")), style_cell), Paragraph("мм", style_cell)],
        [Paragraph("Высота поперечного сечения", style_cell), Paragraph("h", style_cell), Paragraph(str(input_data.get("h_mm")), style_cell), Paragraph("мм", style_cell)],
        [Paragraph("Площадь ослабления сечения", style_cell), Paragraph("A<sub>ослаб</sub>", style_cell), Paragraph(str(input_data.get("weakening_mm2", 0)), style_cell), Paragraph("мм²", style_cell)],
        [Paragraph("Нормативное сопротивление растяжению", style_cell), Paragraph("f<sub>t,0,k</sub>", style_cell), Paragraph(str(input_data.get("ft0k_mpa")), style_cell), Paragraph("МПа", style_cell)],
        [Paragraph("Коэффициент надежности по материалу", style_cell), Paragraph("γ<sub>M</sub>", style_cell), Paragraph(str(input_data.get("gamma_m")), style_cell), Paragraph("—", style_cell)],
        [Paragraph("Коэффициент условий работы", style_cell), Paragraph("k<sub>mod</sub>", style_cell), Paragraph(str(input_data.get("kmod")), style_cell), Paragraph("—", style_cell)],
    ]
    inp_table = Table(raw_inputs, colWidths=[240, 90, 110, 80])
    inp_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#f0f4f8")),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(inp_table)
    story.append(Spacer(1, 10))

    # 4. Шаги решения формулы СП
    story.append(Paragraph("2. Результаты поверочного расчёта", style_section))

    steps_table_data = [
        [Paragraph("<b>№</b>", style_cell_bold), Paragraph("<b>Наименование величины</b>", style_cell_bold), Paragraph("<b>Расчетная зависимость</b>", style_cell_bold), Paragraph("<b>Результат</b>", style_cell_bold), Paragraph("<b>Ед.</b>", style_cell_bold)]
    ]
    for idx, s in enumerate(result_data.get("steps", []), 1):
        steps_table_data.append([
            Paragraph(str(idx), style_cell),
            Paragraph(s["name"], style_cell),
            Paragraph(f"<code>{s['formula']}</code>", style_cell),
            Paragraph(f"<b>{s['value']}</b>", style_cell_bold),
            Paragraph(s["unit"], style_cell),
        ])

    steps_table = Table(steps_table_data, colWidths=[25, 170, 185, 90, 50])
    steps_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#f0f4f8")),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(steps_table)
    story.append(Spacer(1, 14))

    # 5. Итоговый экспертный штамп заключения
    ch = result_data.get("ch", 0.0)
    is_ok = result_data.get("ok", False)

    if is_ok:
        reserve = round((1.0 - ch) * 100, 1)
        verdict_text = f"<b>ЗАКЛЮЧЕНИЕ ЭКСПЕРТИЗЫ: ТРЕБОВАНИЯ СП 5.05.01-2021 ВЫПОЛНЕНЫ</b><br/>" \
                       f"Коэффициент использования несущей способности: <b>CH = {ch:.4f} ≤ 1.000</b>.<br/>" \
                       f"Сечение удовлетворяет условиям прочности по п. 7.1. Запас несущей способности составляет <b>{reserve}%</b>."
        bg_color = colors.HexColor("#d4edda")
        border_color = colors.HexColor("#28a745")
        text_color = colors.HexColor("#155724")
    else:
        overload = round((ch - 1.0) * 100, 1)
        verdict_text = f"<b>ЗАКЛЮЧЕНИЕ ЭКСПЕРТИЗЫ: ТРЕБОВАНИЯ СП 5.05.01-2021 НЕ ВЫПОЛНЕНЫ</b><br/>" \
                       f"Коэффициент использования несущей способности: <b>CH = {ch:.4f} > 1.000</b>.<br/>" \
                       f"Внимание! Несущая способность исчерпана. Дефицит прочности составляет <b>{overload}%</b>. Требуется увеличить сечение."
        bg_color = colors.HexColor("#f8d7da")
        border_color = colors.HexColor("#dc3545")
        text_color = colors.HexColor("#721c24")

    style_verdict = ParagraphStyle("Verdict", fontName=font_name, fontSize=10, leading=14, textColor=text_color)
    verdict_table = Table([[Paragraph(verdict_text, style_verdict)]], colWidths=[520])
    verdict_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), bg_color),
        ('BOX', (0, 0), (-1, -1), 1.5, border_color),
        ('TOPPADDING', (0, 0), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
        ('LEFTPADDING', (0, 0), (-1, -1), 12),
        ('RIGHTPADDING', (0, 0), (-1, -1), 12),
    ]))
    story.append(verdict_table)
    story.append(Spacer(1, 24))

    # 6. Место для подписей
    sign_data = [
        [Paragraph("Расчёт выполнил: _____________________", style_cell), Paragraph("Проверил: _____________________", style_cell)],
        [Paragraph("М.П.", style_header), Paragraph("", style_header)]
    ]
    sign_table = Table(sign_data, colWidths=[260, 260])
    sign_table.setStyle(TableStyle([
        ('TOPPADDING', (0, 0), (-1, -1), 6),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
    ]))
    story.append(sign_table)

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()