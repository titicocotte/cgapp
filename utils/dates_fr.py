from datetime import date, datetime

FORMAT_DATE_FR = "%d/%m/%Y"


def formater_date_fr(d: date | None) -> str:
    if d is None:
        return ""
    return d.strftime(FORMAT_DATE_FR)


def parser_date_fr(valeur: str) -> date:
    texte = (valeur or "").strip()
    if not texte:
        raise ValueError("La date est obligatoire.")
    try:
        return datetime.strptime(texte, FORMAT_DATE_FR).date()
    except ValueError as exc:
        raise ValueError("Format de date invalide (attendu : jj/mm/aaaa).") from exc