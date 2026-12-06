from decimal import Decimal, InvalidOperation


class RemiseErreur(Exception):
    """Erreur métier liée aux remises."""


def _exiger_remise_manuelle(type_remise: str) -> None:
    if type_remise != "MANUELLE":
        raise RemiseErreur(
            "Les remises automatiques sont calculées et ne peuvent pas être gérées manuellement."
        )


def _valider_id(valeur: int | str | None, libelle: str, obligatoire: bool) -> int | None:
    if valeur in (None, ""):
        if obligatoire:
            raise RemiseErreur(f"{libelle} est obligatoire.")
        return None
    try:
        valeur_decimale = Decimal(str(valeur).strip())
        if (
            not valeur_decimale.is_finite()
            or valeur_decimale != valeur_decimale.to_integral_value()
        ):
            raise ValueError
        resultat = int(valeur_decimale)
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise RemiseErreur(f"{libelle} est invalide.") from exc
    if resultat <= 0:
        raise RemiseErreur(f"{libelle} est invalide.")
    return resultat


def _valider_donnees(
    famille_id: int | str | None,
    saison_id: int | str | None,
    membre_id: int | str | None,
    param_remise_id: int | str | None,
    type_remise: str,
    montant_remise: Decimal | float | str | None,
    note: str | None,
) -> tuple[int, int, int | None, int | None, str, Decimal, str | None]:
    id_famille = _valider_id(famille_id, "La famille", obligatoire=True)
    id_saison = _valider_id(saison_id, "La saison", obligatoire=True)
    id_membre = _valider_id(membre_id, "Le membre", obligatoire=False)
    id_param = _valider_id(param_remise_id, "Le paramètre de remise", obligatoire=False)

    if type_remise not in ("AUTOMATIQUE", "MANUELLE"):
        raise RemiseErreur("Le type de remise doit être automatique ou manuel.")

    try:
        montant = Decimal(str(montant_remise).replace(",", ".").strip()).quantize(
            Decimal("0.01")
        )
    except (InvalidOperation, AttributeError, ValueError) as exc:
        raise RemiseErreur("Le montant saisi n'est pas valide.") from exc
    if not montant.is_finite() or montant <= Decimal("0.00"):
        raise RemiseErreur("Le montant de la remise doit être supérieur à zéro.")
    if montant > Decimal("99999999.99"):
        raise RemiseErreur("Le montant dépasse la limite autorisée.")

    return (
        id_famille,
        id_saison,
        id_membre,
        id_param,
        type_remise,
        montant,
        (note or "").strip() or None,
    )