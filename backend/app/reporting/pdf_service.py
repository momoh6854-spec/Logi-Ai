
from pathlib import Path
from decimal import Decimal, InvalidOperation
from collections import defaultdict

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)


OUTPUT_DIR = Path("storage/exports")

NAVY = colors.HexColor("#173F78")
BLUE = colors.HexColor("#315FA3")
LIGHT_BLUE = colors.HexColor("#EAF1FA")
ORANGE = colors.HexColor("#D9822B")
DARK = colors.HexColor("#253247")
GREY = colors.HexColor("#667085")
WHITE = colors.white


def to_decimal(value):
    """Convertit un prix en Decimal sans accepter les valeurs manquantes."""

    if value is None or str(value).strip() == "":
        raise ValueError("Prix HT manquant.")

    cleaned = (
        str(value)
        .replace("€", "")
        .replace("\u00a0", "")
        .replace(" ", "")
        .strip()
    )

    # Format français : 1.234,56 ou 1234,56
    if "," in cleaned:
        cleaned = cleaned.replace(".", "")
        cleaned = cleaned.replace(",", ".")

    try:
        amount = Decimal(cleaned)
    except InvalidOperation:
        raise ValueError(f"Prix HT invalide : {value}")

    if not amount.is_finite():
        raise ValueError(f"Prix HT invalide : {value}")

    return amount.quantize(Decimal("0.01"))


def money(value):
    formatted = f"{value:,.2f}"
    formatted = formatted.replace(",", " ").replace(".", ",")
    return f"{formatted} €"


def draw_page(canvas, document):
    canvas.saveState()

    width, _ = landscape(A4)

    canvas.setStrokeColor(NAVY)
    canvas.setLineWidth(0.7)
    canvas.line(15 * mm, 12 * mm, width - 15 * mm, 12 * mm)

    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(GREY)

    canvas.drawString(
        15 * mm,
        8 * mm,
        "LOGISTIK_AI - Releve mensuel de transports"
    )

    canvas.drawRightString(
        width - 15 * mm,
        8 * mm,
        f"Page {document.page}"
    )

    canvas.restoreState()


def validate_transports(transports):
    """Vérifie les données avant toute génération du PDF."""

    errors = []
    references = set()

    for index, transport in enumerate(transports, start=1):
        reference = str(
            transport.get("reference") or ""
        ).strip()

        if not reference:
            errors.append(
                f"Ligne {index} : référence transport manquante."
            )
        elif reference in references:
            errors.append(
                f"Ligne {index} : référence en double ({reference})."
            )
        else:
            references.add(reference)

        category = str(
            transport.get("category") or ""
        ).strip().upper()

        if category not in {
            "TOURNEE",
            "EXPRESS",
            "HORS_TOURNEE",
        }:
            errors.append(
                f"Ligne {index} ({reference or 'sans référence'}) : "
                "catégorie absente ou non reconnue."
            )

        try:
            to_decimal(transport.get("amount_ht"))
        except ValueError as error:
            errors.append(
                f"Ligne {index} ({reference or 'sans référence'}) : "
                f"{error}"
            )

    if errors:
        raise ValueError(
            "Génération bloquée :\n- " + "\n- ".join(errors)
        )


def create_transport_table(rows, section_color):
    data = [[
        "Date",
        "N° transport",
        "Enlèvement",
        "Livraison",
        "Prix HT",
    ]]

    for transport in rows:
        data.append([
            str(transport.get("transport_date") or ""),
            str(transport.get("reference") or ""),
            str(transport.get("pickup") or ""),
            str(transport.get("delivery") or ""),
            money(to_decimal(transport.get("amount_ht"))),
        ])

    table = Table(
        data,
        colWidths=[
            23 * mm,
            35 * mm,
            65 * mm,
            65 * mm,
            28 * mm,
        ],
        repeatRows=1,
    )

    style = [
        ("BACKGROUND", (0, 0), (-1, 0), section_color),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D8DFE8")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (-1, 1), (-1, -1), "RIGHT"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]

    for row_index in range(1, len(data)):
        if row_index % 2 == 0:
            style.append((
                "BACKGROUND",
                (0, row_index),
                (-1, row_index),
                LIGHT_BLUE,
            ))

    table.setStyle(TableStyle(style))
    return table


def generate_monthly_statement(
    transports: list[dict],
    period: str,
    output_filename: str,
    company_name: str = "Votre entreprise",
    customer_name: str = "Tous les clients",
):
    if not transports:
        raise ValueError("Aucun transport fourni.")

    validate_transports(transports)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    output_path = OUTPUT_DIR / Path(output_filename).name

    styles = getSampleStyleSheet()

    styles.add(ParagraphStyle(
        name="ReportTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=19,
        textColor=NAVY,
        alignment=TA_CENTER,
        spaceAfter=5,
    ))

    styles.add(ParagraphStyle(
        name="SectionTitle",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11,
        textColor=WHITE,
        backColor=NAVY,
        borderPadding=8,
        spaceBefore=12,
        spaceAfter=8,
    ))

    styles.add(ParagraphStyle(
        name="GroupTitle",
        parent=styles["Heading3"],
        fontName="Helvetica-Bold",
        fontSize=9,
        textColor=NAVY,
        backColor=LIGHT_BLUE,
        borderPadding=7,
        spaceBefore=8,
        spaceAfter=5,
    ))

    styles.add(ParagraphStyle(
        name="OrangeSection",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11,
        textColor=WHITE,
        backColor=ORANGE,
        borderPadding=8,
        spaceBefore=12,
        spaceAfter=8,
    ))

    styles.add(ParagraphStyle(
        name="SummaryTitle",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12,
        textColor=NAVY,
        spaceBefore=15,
        spaceAfter=8,
    ))

    document = SimpleDocTemplate(
        str(output_path),
        pagesize=landscape(A4),
        rightMargin=15 * mm,
        leftMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=18 * mm,
        title=f"Releve mensuel - {period}",
        author="LOGISTIK_AI",
    )

    tours = defaultdict(list)
    express = defaultdict(list)

    for transport in transports:
        category = str(transport.get("category") or "").upper()
        group = str(transport.get("group_name") or "À CLASSER")

        if category in {"EXPRESS", "HORS_TOURNEE"}:
            express[group].append(transport)
        elif category == "TOURNEE":
            tours[group].append(transport)

    story = []

    story.append(Paragraph(
        "RELEVÉ MENSUEL DE TRANSPORTS",
        styles["ReportTitle"],
    ))

    story.append(Paragraph(
        f"<b>{company_name}</b> &nbsp;&nbsp; | &nbsp;&nbsp; "
        f"Client : {customer_name} &nbsp;&nbsp; | &nbsp;&nbsp; "
        f"Période : {period}",
        styles["Normal"],
    ))

    story.append(Spacer(1, 12))

    total_tours = Decimal("0.00")
    total_express = Decimal("0.00")
    tour_count = 0
    express_count = 0

    story.append(Paragraph(
        "1. PARTIE 1 — TOURNÉES",
        styles["SectionTitle"],
    ))

    if not tours:
        story.append(Paragraph(
            "Aucune tournée pour cette période.",
            styles["Normal"],
        ))

    for group_name, rows in sorted(tours.items()):
        subtotal = sum(
            (to_decimal(row.get("amount_ht")) for row in rows),
            Decimal("0.00"),
        )

        total_tours += subtotal
        tour_count += len(rows)

        story.append(Paragraph(
            f"GROUPE — {group_name}",
            styles["GroupTitle"],
        ))
        story.append(create_transport_table(rows, BLUE))
        story.append(Spacer(1, 4))
        story.append(Paragraph(
            f"<b>SOUS-TOTAL {group_name} : {money(subtotal)}</b>",
            styles["Normal"],
        ))

    story.append(Paragraph(
        "2. PARTIE 2 — HORS TOURNÉE / EXPRESS",
        styles["OrangeSection"],
    ))

    if not express:
        story.append(Paragraph(
            "Aucune prestation hors tournée ou express.",
            styles["Normal"],
        ))

    for group_name, rows in sorted(express.items()):
        subtotal = sum(
            (to_decimal(row.get("amount_ht")) for row in rows),
            Decimal("0.00"),
        )

        total_express += subtotal
        express_count += len(rows)

        story.append(Paragraph(
            f"GROUPE — {group_name}",
            styles["GroupTitle"],
        ))
        story.append(create_transport_table(rows, ORANGE))
        story.append(Spacer(1, 4))
        story.append(Paragraph(
            f"<b>SOUS-TOTAL {group_name} : {money(subtotal)}</b>",
            styles["Normal"],
        ))

    total_general = total_tours + total_express
    total_count = tour_count + express_count

    story.append(Paragraph(
        "3. SYNTHÈSE FINANCIÈRE",
        styles["SummaryTitle"],
    ))

    summary_data = [
        ["Catégorie", "Nombre de transports", "Total HT"],
        ["Tournées", str(tour_count), money(total_tours)],
        ["Hors tournée / Express", str(express_count), money(total_express)],
        ["TOTAL GÉNÉRAL", str(total_count), money(total_general)],
    ]

    summary_table = Table(
        summary_data,
        colWidths=[90 * mm, 55 * mm, 55 * mm],
    )

    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("BACKGROUND", (0, -1), (-1, -1), LIGHT_BLUE),
        ("TEXTCOLOR", (0, -1), (-1, -1), NAVY),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D8DFE8")),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("PADDING", (0, 0), (-1, -1), 8),
    ]))

    story.append(summary_table)

    story.append(Spacer(1, 12))

    story.append(Paragraph(
        "Les montants HT sont repris des données importées. "
        "Ce document est un relevé préparatoire et ne constitue "
        "pas une facture validée.",
        styles["Normal"],
    ))

    document.build(
        story,
        onFirstPage=draw_page,
        onLaterPages=draw_page,
    )

    return output_path
