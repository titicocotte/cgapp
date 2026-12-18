from datetime import date, datetime
from decimal import Decimal
from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from services.association_service import get_infos_association, resoudre_chemin_logo
from services.remises_cheques_service import (
    RemiseChequesErreur,
    lister_cheques_remise,
    lister_remises_cheques,
)
from utils.dates_fr import formater_date_fr


def _formater_eur(montant: Decimal | float | int | None) -> str:
    if montant is None:
        return "0,00 €"
    val = Decimal(str(montant)).quantize(Decimal("0.01"))
    return f"{str(val).replace('.', ',')} €"


def _nom_payeur(ligne: dict) -> str:
    tiers = (ligne.get("tiers") or "").strip()
    if tiers:
        return tiers
    prenom = (ligne.get("famille_prenom") or "").strip()
    nom = (ligne.get("famille_nom") or "").strip()
    famille = f"{prenom} {nom}".strip()
    if famille:
        return famille
    return f"Mouvement #{ligne.get('id') or ligne.get('id_famille') or ''}".strip()


def _cle_tri_banque_pdf(ligne: dict) -> tuple:
    banque_brut = (ligne.get("banque") or "").strip()
    est_sans_banque = 1 if not banque_brut else 0
    banque_norm = banque_brut.lower()
    date_enc = ligne.get("date_encaissement")
    date_cle = (
        date_enc.isoformat() if hasattr(date_enc, "isoformat") else str(date_enc or "")
    )
    nom_tiers = _nom_payeur(ligne).lower()
    ligne_id = int(ligne.get("id") or 0)
    return (est_sans_banque, banque_norm, date_cle, nom_tiers, ligne_id)


def _nettoyer_segment_fichier(texte: str) -> str:
    propre = "".join(
        c if (c.isalnum() or c in (" ", "-", "_")) else " " for c in texte
    )
    return " ".join(propre.split()).strip()


def _construire_nom_fichier_pdf(remise: dict, remise_id: int) -> str:
    mode_brut = (remise.get("mode_reglement") or "").strip() or "Reglements"
    mode_txt = _nettoyer_segment_fichier(mode_brut)

    date_ref = remise.get("date_remise") or remise.get("date_depot")
    if isinstance(date_ref, str):
        try:
            date_ref = date.fromisoformat(date_ref.strip()[:10])
        except ValueError:
            date_ref = None
    elif isinstance(date_ref, datetime):
        date_ref = date_ref.date()

    aamm = date_ref.strftime("%y%m") if isinstance(date_ref, date) else ""

    reference_brut = (remise.get("reference") or "").strip()
    reference_txt = (
        _nettoyer_segment_fichier(reference_brut)
        if reference_brut
        else str(remise_id)
    )

    parties = ["Remise", mode_txt]
    if aamm:
        parties.append(aamm)
    parties.append(f"({reference_txt})")

    nom_base = " ".join(parties)
    return f"{nom_base}.pdf"


def generer_bordereau_pdf(
    remise_id: int, saison_id: int | None = None
) -> tuple[bytes, str]:
    remise: dict | None = None

    if saison_id is not None:
        for r in lister_remises_cheques(saison_id):
            if int(r["id"]) == int(remise_id):
                remise = r
                break

    if remise is None:
        raise RemiseChequesErreur("Bordereau de remise introuvable.")

    lignes_brutes = lister_cheques_remise(int(remise_id))
    lignes = sorted(lignes_brutes, key=_cle_tri_banque_pdf)

    assoc = get_infos_association()
    chemin_logo = resoudre_chemin_logo(assoc.get("logo_path"))

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title=f"Bordereau_remise_{remise_id}",
    )

    styles = getSampleStyleSheet()
    style_assoc_nom = ParagraphStyle(
        "AssocNom",
        parent=styles["Heading2"],
        fontSize=13,
        leading=16,
        textColor=colors.HexColor("#1E293B"),
        spaceAfter=2,
    )
    style_assoc_meta = ParagraphStyle(
        "AssocMeta",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#475569"),
    )
    style_titre = ParagraphStyle(
        "TitreBordereau",
        parent=styles["Heading1"],
        fontSize=15,
        leading=18,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=4,
    )
    style_info = ParagraphStyle(
        "InfoBordereau",
        parent=styles["Normal"],
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#334155"),
    )
    style_cell = ParagraphStyle(
        "Cellule",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#0F172A"),
    )
    style_cell_right = ParagraphStyle(
        "CelluleDroite",
        parent=style_cell,
        alignment=2,
    )
    style_header = ParagraphStyle(
        "EnTeteTableau",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=11,
        textColor=colors.white,
    )
    style_sous_total = ParagraphStyle(
        "SousTotalTableau",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#1E3A8A"),
    )
    style_sous_total_right = ParagraphStyle(
        "SousTotalTableauDroite",
        parent=style_sous_total,
        alignment=2,
    )
    style_total = ParagraphStyle(
        "TotalTableau",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=12,
        textColor=colors.HexColor("#0F172A"),
    )
    style_total_right = ParagraphStyle(
        "TotalTableauDroite",
        parent=style_total,
        alignment=2,
    )

    story = []

    # --- EN-TÊTE ASSOCIATION + LOGO ---
    bloc_texte_assoc = [Paragraph(assoc.get("nom") or "Association", style_assoc_nom)]
    coord_lignes = []
    adresse_txt = (assoc.get("adresse") or "").strip()
    cp_ville_txt = " ".join(
        p
        for p in (
            (assoc.get("code_postal") or "").strip(),
            (assoc.get("ville") or "").strip(),
        )
        if p
    )
    if adresse_txt:
        coord_lignes.append(adresse_txt)
    if cp_ville_txt:
        coord_lignes.append(cp_ville_txt)
    contact_txt = "  •  ".join(
        p
        for p in (
            (assoc.get("telephone") or "").strip(),
            (assoc.get("email") or "").strip(),
        )
        if p
    )
    if contact_txt:
        coord_lignes.append(contact_txt)

    if coord_lignes:
        bloc_texte_assoc.append(Paragraph("<br/>".join(coord_lignes), style_assoc_meta))

    if chemin_logo and chemin_logo.exists():
        img = Image(str(chemin_logo))
        img._restrictSize(24 * mm, 24 * mm)
        header_table = Table(
            [[img, bloc_texte_assoc]],
            colWidths=[28 * mm, doc.width - 28 * mm],
        )
        header_table.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ]
            )
        )
        story.append(header_table)
    else:
        for elem in bloc_texte_assoc:
            story.append(elem)

    story.append(Spacer(1, 4 * mm))
    story.append(
        HRFlowable(
            width="100%",
            thickness=1,
            color=colors.HexColor("#CBD5E1"),
            spaceBefore=1,
            spaceAfter=5,
        )
    )

    # --- MÉTADONNÉES DE LA REMISE ---
    libelle_remise = (remise.get("libelle") or "").strip() or f"Remise #{remise['id']}"
    reference_remise = (remise.get("reference") or "").strip() or "Non renseignée"
    mode_remise = (remise.get("mode_reglement") or "").strip() or "Non précisé"
    date_remise_str = formater_date_fr(remise.get("date_remise"))
    statut_txt = (
        f"Déposée le {formater_date_fr(remise.get('date_depot'))}"
        if remise.get("statut") == "deposee"
        else "En préparation"
    )

    story.append(Paragraph(f"Bordereau de remise — {libelle_remise}", style_titre))

    meta_items = [
        f"<b>Date de remise :</b> {date_remise_str}",
        f"<b>Référence :</b> {reference_remise}",
        f"<b>Mode de règlement :</b> {mode_remise}",
        f"<b>Statut :</b> {statut_txt}",
    ]
    if remise.get("notes"):
        meta_items.append(f"<b>Notes :</b> {remise['notes']}")

    story.append(Paragraph("   |   ".join(meta_items), style_info))
    story.append(Spacer(1, 5 * mm))

    # --- TABLEAU DES OPÉRATIONS (TRIÉ PAR BANQUE + SOUS-TOTAUX) ---
    entetes = [
        Paragraph("<b>Date enc.</b>", style_header),
        Paragraph("<b>Tiers</b>", style_header),
        Paragraph("<b>Banque</b>", style_header),
        Paragraph("<b>Référence</b>", style_header),
        Paragraph("<b>Montant</b>", style_header),
    ]
    donnees_tableau = [entetes]
    indices_sous_totaux: set[int] = set()

    total_general = Decimal("0.00")
    nb_general = 0

    banque_courante: str | None = None
    total_banque = Decimal("0.00")
    nb_banque = 0

    def _ajouter_ligne_sous_total(nom_bq: str, nb_bq: int, montant_bq: Decimal) -> None:
        donnees_tableau.append(
            [
                Paragraph("<b>Sous-total</b>", style_sous_total),
                Paragraph("", style_sous_total),
                Paragraph(f"<b>{nom_bq}</b>", style_sous_total),
                Paragraph(f"<i>{nb_bq} opération(s)</i>", style_sous_total),
                Paragraph(
                    f"<b>{_formater_eur(montant_bq)}</b>", style_sous_total_right
                ),
            ]
        )
        indices_sous_totaux.add(len(donnees_tableau) - 1)

    for ligne in lignes:
        banque_lib = (ligne.get("banque") or "").strip() or "Banque non renseignée"
        montant_val = Decimal(str(ligne.get("montant") or "0.00")).quantize(
            Decimal("0.01")
        )

        if banque_courante is not None and banque_lib != banque_courante:
            _ajouter_ligne_sous_total(banque_courante, nb_banque, total_banque)
            total_banque = Decimal("0.00")
            nb_banque = 0

        banque_courante = banque_lib
        total_banque += montant_val
        nb_banque += 1
        total_general += montant_val
        nb_general += 1

        donnees_tableau.append(
            [
                Paragraph(formater_date_fr(ligne.get("date_encaissement")), style_cell),
                Paragraph(_nom_payeur(ligne), style_cell),
                Paragraph(banque_lib, style_cell),
                Paragraph((ligne.get("reference") or "—").strip(), style_cell),
                Paragraph(f"<b>{_formater_eur(montant_val)}</b>", style_cell_right),
            ]
        )

    if banque_courante is not None:
        _ajouter_ligne_sous_total(banque_courante, nb_banque, total_banque)

    donnees_tableau.append(
        [
            Paragraph("<b>Total général</b>", style_total),
            Paragraph("", style_total),
            Paragraph("", style_total),
            Paragraph(f"<b>{nb_general} opération(s)</b>", style_total),
            Paragraph(f"<b>{_formater_eur(total_general)}</b>", style_total_right),
        ]
    )

    col_widths = [
        23 * mm,
        64 * mm,
        34 * mm,
        31 * mm,
        28 * mm,
    ]
    tableau = Table(donnees_tableau, colWidths=col_widths, repeatRows=1)

    derniere_ligne = len(donnees_tableau) - 1
    styles_table = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ALIGN", (4, 0), (4, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        (
            "BACKGROUND",
            (0, derniere_ligne),
            (-1, derniere_ligne),
            colors.HexColor("#E2E8F0"),
        ),
        (
            "LINEABOVE",
            (0, derniere_ligne),
            (-1, derniere_ligne),
            1.2,
            colors.HexColor("#1E293B"),
        ),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]

    for idx_ligne in range(1, derniere_ligne):
        if idx_ligne in indices_sous_totaux:
            styles_table.append(
                (
                    "BACKGROUND",
                    (0, idx_ligne),
                    (-1, idx_ligne),
                    colors.HexColor("#EFF6FF"),
                )
            )
            styles_table.append(
                (
                    "LINEABOVE",
                    (0, idx_ligne),
                    (-1, idx_ligne),
                    0.8,
                    colors.HexColor("#93C5FD"),
                )
            )
            styles_table.append(
                (
                    "LINEBELOW",
                    (0, idx_ligne),
                    (-1, idx_ligne),
                    0.8,
                    colors.HexColor("#93C5FD"),
                )
            )
        else:
            bg = colors.white if idx_ligne % 2 == 1 else colors.HexColor("#F8FAFC")
            styles_table.append(("BACKGROUND", (0, idx_ligne), (-1, idx_ligne), bg))

    tableau.setStyle(TableStyle(styles_table))
    story.append(tableau)

    doc.build(story)
    pdf_bytes = buffer.getvalue()
    buffer.close()

    nom_fichier = _construire_nom_fichier_pdf(remise, int(remise_id))
    return pdf_bytes, nom_fichier
