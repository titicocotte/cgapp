from datetime import date
from decimal import Decimal

from nicegui import ui


# --- STYLES DE LIGNE (liste familles) ---

STYLE_LIGNE_BASE = (
    "display: grid; grid-template-columns: minmax(0, 1fr) auto; "
    "align-items: center; gap: 8px; width: 100%; padding: 8px 12px; "
    "border-radius: 6px; border-left: 4px solid transparent; cursor: pointer;"
)
STYLE_LIGNE_ACTIVE = (
    STYLE_LIGNE_BASE
    + " background-color: #dbeafe; border-left-color: #2563eb; font-weight: 600;"
)
STYLE_LIGNE_INACTIVE = (
    STYLE_LIGNE_BASE
    + " background-color: transparent; border-left-color: transparent; font-weight: 400;"
)

# --- STYLES PASTILLE ---

STYLE_PASTILLE_ACTIVE = (
    "background-color: #2563eb; color: #ffffff; padding: 2px 8px; "
    "border-radius: 6px; font-size: 12px; font-weight: 600; text-align: center;"
)
STYLE_PASTILLE_INACTIVE = (
    "background-color: #e5e7eb; color: #374151; padding: 2px 8px; "
    "border-radius: 6px; font-size: 12px; font-weight: 600; text-align: center;"
)
STYLE_PASTILLE_OK = (
    "background-color: #dcfce7; color: #166534; padding: 2px 8px; "
    "border-radius: 6px; font-size: 12px; font-weight: 600; text-align: center;"
)

# --- STYLES PUCE MEMBRE ---

STYLE_MEMBRE_BASE = (
    "display: flex; align-items: center; justify-content: space-between; gap: 8px; width: 100%; "
    "padding: 8px 12px; border-radius: 6px; font-size: 13px; font-weight: 500; "
    "cursor: pointer; user-select: none;"
)
STYLE_MEMBRE_ADH_ACTIF = (
    STYLE_MEMBRE_BASE
    + " background-color: #2563eb; color: #ffffff; border: 1px solid #2563eb;"
)
STYLE_MEMBRE_ADH_INACTIF = (
    STYLE_MEMBRE_BASE
    + " background-color: #ffffff; color: #1d4ed8; border: 1px solid #2563eb;"
)
STYLE_MEMBRE_SANS_ADH_ACTIF = (
    STYLE_MEMBRE_BASE
    + " background-color: #4b5563; color: #ffffff; border: 1px solid #4b5563;"
)
STYLE_MEMBRE_SANS_ADH_INACTIF = (
    STYLE_MEMBRE_BASE
    + " background-color: #f3f4f6; color: #6b7280; border: 1px solid #9ca3af;"
)


def style_puce_membre(est_actif: bool, a_adhesion: bool) -> str:
    """Retourne le style CSS de la puce d'un membre selon son état et son adhésion."""
    if a_adhesion:
        return STYLE_MEMBRE_ADH_ACTIF if est_actif else STYLE_MEMBRE_ADH_INACTIF
    return STYLE_MEMBRE_SANS_ADH_ACTIF if est_actif else STYLE_MEMBRE_SANS_ADH_INACTIF


# --- HELPERS DATE / TARIF ---


def champ_date_fr(label: str, value: str = "") -> ui.date_input:
    """Champ de saisie de date au format français (jj/mm/aaaa)."""
    champ = ui.date_input(label, value=value)
    champ.picker.props('mask="DD/MM/YYYY" first-day-of-week="1"')
    return champ


def calculer_age(date_naissance: date | None) -> int | None:
    """Calcule l'âge en années à partir d'une date de naissance."""
    if date_naissance is None:
        return None
    aujourd_hui = date.today()
    age = aujourd_hui.year - date_naissance.year
    if (aujourd_hui.month, aujourd_hui.day) < (
        date_naissance.month,
        date_naissance.day,
    ):
        age -= 1
    return age


def formater_tarif_fr(montant: Decimal | float | int | None) -> str:
    """Formate un montant en devise française (ex: '12,50 €')."""
    if montant is None:
        return "0,00 €"
    val = Decimal(str(montant)).quantize(Decimal("0.01"))
    return f"{str(val).replace('.', ',')} €"