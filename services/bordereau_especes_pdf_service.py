from datetime import date
from decimal import Decimal
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from services.caisse_especes_service import (
    obtenir_coupures_remise,
    obtenir_remise_especes,
)


def _fmt_eur(val: Decimal | float | int | None) -> str:
    d = Decimal(str(val or 0))
    return f"{d:,.2f} €".replace(",", " ").replace(".", ",")


def _fmt_date(val: date | str | None) -> str:
    if not val:
        return "-"
    if isinstance(val, date):
        return val.strftime("%d/%m/%Y")
    return str(val)


def _construire_tableau_coupures(titre: str, lignes: list[dict], total: Decimal, nb_total: int) -> Table:
    data = [[titre, "Quantité", "Sous-total"]]
    for l in lignes:
        data.append(
            [
                _fmt_eur(l["valeur_unitaire"]),
                str(l["quantite"]) if l["quantite"] > 0 else "-",
                _fmt_eur(l["sous_total"]) if l["quantite"] > 0 else "-",
            ]
        )
    data.append([f"Total {titre.lower()} ({nb_total})", str(nb_total), _fmt_eur(total)])

    table = Table(data, colWidths=[4.2 * cm, 2.2 * cm, 2.6 * cm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a5f")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 9.5),
                ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
                ("ALIGN", (0, 0), (0, -1), "LEFT"),
                ("FONTNAME", (0, 1), (-1, -2), "Helvetica"),
                ("FONTSIZE", (0, 1), (-1, -2), 9),
                ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, colors.HexColor("#f4f6f9")]),
                ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#e2e8f0")),
                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, -1), (-1, -1), 9.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return table


def generer_bordereau_especes_pdf(remise_id: int) -> bytes:
    """Génère le PDF du bordereau de dépôt d'espèces (coupures billets/pièces + total)."""
    remise = obtenir_remise_especes(remise_id)
    coupures = obtenir_coupures_remise(remise_id)

    billets = [l for l in coupures["lignes"] if l["type_coupure"] == "billet"]
    pieces = [l for l in coupures["lignes"] if l["type_coupure"] == "piece"]

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
    )

    styles = getSampleStyleSheet()
    style_titre = ParagraphStyle(
        "TitreBordereau",
        parent=styles["Heading1"],
        fontSize=16,
        textColor=colors.HexColor("#1e3a5f"),
        spaceAfter=4,
    )
    style_sous_titre = ParagraphStyle(
        "SousTitre",
        parent=styles["Normal"],
        fontSize=9.5,
        textColor=colors.HexColor("#475569"),
        spaceAfter=12,
    )
    style_normal = ParagraphStyle(
        "TexteNormal",
        parent=styles["Normal"],
        fontSize=9.5,
        textColor=colors.HexColor("#1e293b"),
    )

    elements = []

    # En-tête
    elements.append(Paragraph("Bordereau de dépôt d'espèces", style_titre))
    elements.append(
        Paragraph(
            f"Remise n° {remise['id']}  •  Statut : {'Déposée' if remise['statut'] == 'deposee' else 'En préparation'}",
            style_sous_titre,
        )
    )

    # Informations générales
    infos_data = [
        ["Date de remise :", _fmt_date(remise.get("date_remise")), "Référence :", remise.get("reference") or "-"],
        ["Date de dépôt :", _fmt_date(remise.get("date_depot")), "Saison :", remise.get("saison_code") or "-"],
        ["Libellé :", remise.get("libelle") or "-", "", ""],
    ]
    infos_table = Table(infos_data, colWidths=[3.5 * cm, 5.5 * cm, 3.0 * cm, 6.0 * cm])
    infos_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#1e293b")),
                ("SPAN", (1, 2), (3, 2)),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#e2e8f0")),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(infos_table)
    elements.append(Spacer(1, 0.7 * cm))

    # Tableaux Billets & Pièces côte à côte
    tab_billets = _construire_tableau_coupures(
        "Billets", billets, coupures["total_billets"], coupures["nb_billets"]
    )
    tab_pieces = _construire_tableau_coupures(
        "Pièces", pieces, coupures["total_pieces"], coupures["nb_pieces"]
    )
    grille = Table([[tab_billets, "", tab_pieces]], colWidths=[9.0 * cm, 0.5 * cm, 9.0 * cm])
    grille.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    elements.append(grille)
    elements.append(Spacer(1, 0.7 * cm))

    # Récapitulatif / Solde du dépôt
    recap_data = [
        ["Total billets", _fmt_eur(coupures["total_billets"])],
        ["Total pièces", _fmt_eur(coupures["total_pieces"])],
        ["TOTAL DU DÉPÔT", _fmt_eur(coupures["total_general"])],
    ]
    recap_table = Table(recap_data, colWidths=[13.0 * cm, 5.0 * cm])
    recap_table.setStyle(
        TableStyle(
            [
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("FONTNAME", (0, 0), (-1, 1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, 1), 10),
                ("BACKGROUND", (0, 2), (-1, 2), colors.HexColor("#1e3a5f")),
                ("TEXTCOLOR", (0, 2), (-1, 2), colors.white),
                ("FONTNAME", (0, 2), (-1, 2), "Helvetica-Bold"),
                ("FONTSIZE", (0, 2), (-1, 2), 12),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    elements.append(recap_table)

    if remise.get("notes"):
        elements.append(Spacer(1, 0.6 * cm))
        elements.append(Paragraph(f"<b>Notes :</b> {remise['notes']}", style_normal))

    doc.build(elements)
    return buffer.getvalue()