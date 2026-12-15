from decimal import Decimal, InvalidOperation
from nicegui import ui


def champ_date_fr(label: str, value: str) -> ui.date_input:
    champ = ui.date_input(label, value=value)
    champ.picker.props('mask="DD/MM/YYYY" first-day-of-week="1"')
    return champ


def valider_montant(valeur: float | None, libelle: str = "Le tarif") -> Decimal:
    if valeur is None:
        raise ValueError(f"{libelle} est obligatoire.")
    try:
        montant = Decimal(str(valeur)).quantize(Decimal("0.01"))
    except InvalidOperation as exc:
        raise ValueError(f"{libelle} est invalide.") from exc
    if montant < Decimal("0.00"):
        raise ValueError(f"{libelle} ne peut pas être négatif.")
    return montant