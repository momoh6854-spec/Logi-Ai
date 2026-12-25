
import os
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, joinedload

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from app.core.database import get_db
from app.models.models import Transport, Customer
from app.financial.routes import calculate_monthly_financials


router = APIRouter(
    prefix="/reports",
    tags=["PDF and Excel Reports"],
)

REPORT_DIR = Path("storage/reports")
REPORT_DIR.mkdir(parents=True, exist_ok=True)

CATEGORY_LABELS = {
    "TOURNEE": "TOURNÉES",
    "EXPRESS": "EXPRESS",
    "HORS_TOURNEE": "HORS TOURNÉE",
}


def get_month_transports(db, year, month):
    transports = (
        db.query(Transport)
        .options(
            joinedload(Transport.customer).joinedload(Customer.group),
            joinedload(Transport.stages),
        )
        .filter(
            Transport.transport_date.is_not(None),
        )
        .all()
    )

    result = []

    for transport in transports:
        if (
            transport.transport_date.year != year
            or transport.transport_date.month != month
        ):
            continue

        if transport.status and transport.status.strip().casefold() in {
            "cancelled", "canceled", "annule", "annulé",
            "annulee", "annulée", "cancelado"
        }:
            continue

        if transport.needs_review:
            continue

        if transport.amount_ht is None:
            continue

        if transport.customer is None or not transport.customer.is_active:
            continue

        category = (transport.category or "").strip().upper()

        if category not in CATEGORY_LABELS:
            continue

        result.append(transport)

    return result


def euro(value):
    return f"{Decimal(str(value)):,.2f} €".replace(",", " ").replace(".", ",")


def month_name(month):
    names = [
        "JANVIER", "FÉVRIER", "MARS", "AVRIL",
        "MAI", "JUIN", "JUILLET", "AOÛT",
        "SEPTEMBRE", "OCTOBRE", "NOVEMBRE", "DÉCEMBRE",
    ]
    return names[month - 1]


def transport_rows(transports):
    rows = []

    for transport in transports:
        stages = sorted(
            transport.stages,
            key=lambda stage: stage.stage_number,
        )

        if stages:
            pickup = " / ".join(
                dict.fromkeys(
                    stage.pickup_company or stage.pickup_city or ""
                    for stage in stages
                    if stage.pickup_company or stage.pickup_city
                )
            )

            delivery = " / ".join(
                dict.fromkeys(
                    stage.delivery_company or stage.delivery_city or ""
                    for stage in stages
                    if stage.delivery_company or stage.delivery_city
                )
            )
        else:
            pickup = ""
            delivery = ""

        rows.append({
            "date": transport.transport_date.strftime("%d/%m/%Y"),
            "reference": transport.reference,
            "pickup": pickup or "Non renseigné",
            "delivery": delivery or "Non renseigné",
            "price": Decimal(str(transport.amount_ht)),
            "category": transport.category,
            "customer": transport.customer.name,
            "group": (
                transport.customer.group.name
                if transport.customer.group
                else "Sans groupe"
            ),
        })

    return rows


def build_pdf(path, year, month, vat_rate, report, rows):
    doc = SimpleDocTemplate(
        str(path),
        pagesize=landscape(A4),
        rightMargin=12 * mm,
        leftMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=15 * mm,
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        fontSize=20,
        textColor=colors.HexColor("#163A63"),
        alignment=TA_CENTER,
        spaceAfter=8,
    )

    heading_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#163A63"),
        spaceBefore=10,
        spaceAfter=6,
    )

    story = []

    story.append(Paragraph("LOGISTIK_AI", title_style))
    story.append(
        Paragraph(
            f"RELEVÉ MENSUEL - {month_name(month)} {year}",
            styles["Heading2"],
        )
    )
    story.append(Spacer(1, 8))

    accounting = report["accounting"]

    summary = [
        ["TOTAL HT", "TVA", "TOTAL TTC", "TAUX TVA"],
        [
            euro(accounting["total_ht"]),
            euro(accounting["vat"]),
            euro(accounting["total_ttc"]),
            f'{accounting["vat_rate_percent"]} %',
        ],
    ]

    table = Table(summary, colWidths=[65 * mm] * 4)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#163A63")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#EAF0F7")),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("PADDING", (0, 0), (-1, -1), 8),
    ]))

    story.append(table)
    story.append(Spacer(1, 12))

    story.append(Paragraph("RÉPARTITION PAR CATÉGORIE", heading_style))

    category_data = [["CATÉGORIE", "HT", "TVA", "TTC"]]

    for category, values in report["categories"].items():
        category_data.append([
            CATEGORY_LABELS.get(category, category),
            euro(values["total_ht"]),
            euro(values["vat"]),
            euro(values["total_ttc"]),
        ])

    category_table = Table(
        category_data,
        colWidths=[75 * mm, 55 * mm, 55 * mm, 55 * mm],
    )

    category_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#163A63")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))

    story.append(category_table)
    story.append(Spacer(1, 12))

    story.append(Paragraph("DÉTAIL DES TRANSPORTS", heading_style))

    for category in CATEGORY_LABELS:
        category_items = [
            row for row in rows
            if row["category"] == category
        ]

        if not category_items:
            continue

        story.append(
            Paragraph(
                CATEGORY_LABELS[category],
                styles["Heading3"],
            )
        )

        grouped = {}

        for item in category_items:
            grouped.setdefault(item["group"], []).append(item)

        for group_name, group_items in sorted(grouped.items()):
            story.append(
                Paragraph(group_name, styles["Heading4"])
            )

            data = [[
                "DATE",
                "RÉFÉRENCE",
                "ENLÈVEMENT",
                "LIVRAISON",
                "CLIENT",
                "HT",
            ]]

            subtotal = Decimal("0.00")

            for item in group_items:
                data.append([
                    item["date"],
                    item["reference"],
                    item["pickup"],
                    item["delivery"],
                    item["customer"],
                    euro(item["price"]),
                ])
                subtotal += item["price"]

            data.append([
                "", "", "", "", "SOUS-TOTAL",
                euro(subtotal),
            ])

            detail_table = Table(
                data,
                colWidths=[
                    24 * mm,
                    30 * mm,
                    47 * mm,
                    47 * mm,
                    65 * mm,
                    30 * mm,
                ],
                repeatRows=1,
            )

            detail_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DCE7F2")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.grey),
                ("ALIGN", (-1, 1), (-1, -1), "RIGHT"),
                ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#EAF0F7")),
                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]))

            story.append(detail_table)
            story.append(Spacer(1, 8))

    story.append(Paragraph("RÉCAPITULATIF CLIENTS", heading_style))

    customer_data = [["CLIENT", "GROUPE", "HT", "TVA", "TTC"]]

    for customer in report["customers"]:
        customer_data.append([
            customer["customer_name"],
            customer["group_name"] or "Sans groupe",
            euro(customer["total_ht"]),
            euro(customer["vat"]),
            euro(customer["total_ttc"]),
        ])

    if len(customer_data) > 1:
        customer_table = Table(
            customer_data,
            colWidths=[65 * mm, 55 * mm, 45 * mm, 45 * mm, 45 * mm],
            repeatRows=1,
        )
        customer_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#163A63")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
            ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("PADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(customer_table)

    story.append(Spacer(1, 12))
    story.append(Paragraph("CONTRÔLES ET EXCLUSIONS", heading_style))

    exclusion_data = [["CONTRÔLE", "NOMBRE"]]

    for name, count in report["exclusions"].items():
        exclusion_data.append([name.replace("_", " ").upper(), str(count)])

    exclusion_data.extend([
        [
            "TRANSPORTS SANS DATE DEMANDÉE",
            str(report["transport_counts"]["transports_without_requested_date"]),
        ],
        [
            "TRANSPORTS INCLUS",
            str(report["transport_counts"]["included"]),
        ],
    ])

    exclusion_table = Table(
        exclusion_data,
        colWidths=[110 * mm, 35 * mm],
    )
    exclusion_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#163A63")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("ALIGN", (1, 1), (1, -1), "RIGHT"),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))

    story.append(exclusion_table)

    story.append(Spacer(1, 15))
    story.append(
        Paragraph(
            "Document de gestion généré par LOGISTIK_AI. "
            "À vérifier avant toute facturation.",
            styles["Italic"],
        )
    )

    def footer(canvas, document):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.drawRightString(
            landscape(A4)[0] - 12 * mm,
            7 * mm,
            f"Page {document.page}",
        )
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)


def build_excel(path, year, month, vat_rate, report, rows):
    workbook = Workbook()

    summary = workbook.active
    summary.title = "Synthèse"

    blue = "163A63"
    light_blue = "DCE7F2"
    orange = "F4B183"

    summary.append(["LOGISTIK_AI"])
    summary.append([f"RELEVÉ MENSUEL - {month_name(month)} {year}"])
    summary.append([])
    summary.append(["INDICATEUR", "MONTANT"])
    summary.append(["Total HT", float(Decimal(report["accounting"]["total_ht"]))])
    summary.append(["TVA", float(Decimal(report["accounting"]["vat"]))])
    summary.append(["Total TTC", float(Decimal(report["accounting"]["total_ttc"]))])
    summary.append(["Taux TVA (%)", float(vat_rate)])
    summary.append([])
    summary.append(["CATÉGORIE", "HT", "TVA", "TTC"])

    for category, values in report["categories"].items():
        summary.append([
            CATEGORY_LABELS.get(category, category),
            float(Decimal(values["total_ht"])),
            float(Decimal(values["vat"])),
            float(Decimal(values["total_ttc"])),
        ])

    summary.append([])
    summary.append(["EXCLUSIONS", "NOMBRE"])

    for name, count in report["exclusions"].items():
        summary.append([name, count])

    summary.append([
        "Transports sans date demandée",
        report["transport_counts"]["transports_without_requested_date"],
    ])

    details = workbook.create_sheet("Transports")

    details.append([
        "Date",
        "Référence",
        "Catégorie",
        "Client",
        "Groupe",
        "Enlèvement",
        "Livraison",
        "Prix HT",
    ])

    for row in rows:
        details.append([
            row["date"],
            row["reference"],
            CATEGORY_LABELS[row["category"]],
            row["customer"],
            row["group"],
            row["pickup"],
            row["delivery"],
            float(row["price"]),
        ])

    customers_sheet = workbook.create_sheet("Clients")

    customers_sheet.append([
        "Client",
        "Groupe",
        "HT",
        "TVA",
        "TTC",
    ])

    for customer in report["customers"]:
        customers_sheet.append([
            customer["customer_name"],
            customer["group_name"] or "Sans groupe",
            float(Decimal(customer["total_ht"])),
            float(Decimal(customer["vat"])),
            float(Decimal(customer["total_ttc"])),
        ])

    groups_sheet = workbook.create_sheet("Groupes")

    groups_sheet.append(["Groupe", "HT", "TVA", "TTC"])

    for group in report["customer_groups"]:
        groups_sheet.append([
            group["group_name"],
            float(Decimal(group["total_ht"])),
            float(Decimal(group["vat"])),
            float(Decimal(group["total_ttc"])),
        ])

    for sheet in workbook.worksheets:
        sheet.freeze_panes = "A4" if sheet == summary else "A2"
        sheet.auto_filter.ref = sheet.dimensions

        for cell in sheet[1]:
            cell.fill = PatternFill(
                "solid",
                fgColor=blue,
            )
            cell.font = Font(
                color="FFFFFF",
                bold=True,
            )

        for row_cells in sheet.iter_rows():
            for cell in row_cells:
                cell.alignment = Alignment(
                    vertical="center",
                )

                if cell.row > 1 and cell.value is not None:
                    if isinstance(cell.value, (int, float)):
                        cell.number_format = '#,##0.00 €'

        for column in sheet.columns:
            column_letter = get_column_letter(column[0].column)
            max_length = max(
                len(str(cell.value or ""))
                for cell in column
            )
            sheet.column_dimensions[column_letter].width = min(
                max(max_length + 3, 12),
                42,
            )

    for sheet in [details, customers_sheet, groups_sheet]:
        for cell in sheet[1]:
            cell.fill = PatternFill("solid", fgColor=blue)
            cell.font = Font(color="FFFFFF", bold=True)

    for cell in summary[4]:
        cell.fill = PatternFill("solid", fgColor=blue)
        cell.font = Font(color="FFFFFF", bold=True)

    for row in summary.iter_rows():
        for cell in row:
            if cell.value in ("TOURNÉES", "EXPRESS", "HORS TOURNÉE"):
                cell.fill = PatternFill("solid", fgColor=light_blue)
                cell.font = Font(bold=True)

    workbook.save(path)


def generate_reports(year, month, vat_rate, db):
    report = calculate_monthly_financials(
        year=year,
        month=month,
        db=db,
        vat_rate=vat_rate,
    )

    transports = get_month_transports(db, year, month)
    rows = transport_rows(transports)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base = f"logistik_ai_{year}_{month:02d}_{timestamp}"

    pdf_path = REPORT_DIR / f"{base}.pdf"
    excel_path = REPORT_DIR / f"{base}.xlsx"

    build_pdf(
        pdf_path,
        year,
        month,
        vat_rate,
        report,
        rows,
    )

    build_excel(
        excel_path,
        year,
        month,
        vat_rate,
        report,
        rows,
    )

    return pdf_path, excel_path, report


@router.post("/monthly/generate")
def generate_monthly_reports(
    year: int = Query(ge=2000, le=2100),
    month: int = Query(ge=1, le=12),
    vat_rate: Decimal = Query(default=Decimal("20"), ge=0, le=100),
    db: Session = Depends(get_db),
):
    try:
        pdf_path, excel_path, report = generate_reports(
            year,
            month,
            vat_rate,
            db,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Report generation failed: {str(exc)}",
        )

    return {
        "message": "PDF and Excel reports generated successfully.",
        "year": year,
        "month": month,
        "pdf_filename": pdf_path.name,
        "excel_filename": excel_path.name,
        "included_transports": report["transport_counts"]["included"],
        "total_ht": report["accounting"]["total_ht"],
        "vat": report["accounting"]["vat"],
        "total_ttc": report["accounting"]["total_ttc"],
    }


@router.get("/download/{filename}")
def download_report(filename: str):
    if Path(filename).name != filename:
        raise HTTPException(status_code=400, detail="Invalid filename.")

    if not filename.startswith("logistik_ai_"):
        raise HTTPException(status_code=400, detail="Invalid report filename.")

    if not filename.endswith((".pdf", ".xlsx")):
        raise HTTPException(status_code=400, detail="Unsupported report format.")

    path = REPORT_DIR / filename

    if not path.is_file():
        raise HTTPException(status_code=404, detail="Report not found.")

    return FileResponse(
        path,
        filename=filename,
        media_type=(
            "application/pdf"
            if filename.endswith(".pdf")
            else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ),
    )
