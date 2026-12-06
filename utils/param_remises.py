from decimal import Decimal, InvalidOperation


class ParamRemiseErreur(Exception):
    """Erreur métier liée à la configuration des remises automatiques."""


def _valider_param_remise(
    id_saison: int | float | str | Decimal | None,
    nom: str,
    regle: str | None,
    formule: str | None,
    est_active: bool,
    priorite: int | float | str | Decimal | None,
) -> tuple[int, str, str | None, str | None, bool, int | None]:
    if isinstance(id_saison, bool):
        raise ParamRemiseErreur("La saison est obligatoire et invalide.")
    try:
        saison_decimale = Decimal(str(id_saison).strip())
    except (InvalidOperation, AttributeError, TypeError, ValueError) as exc:
        raise ParamRemiseErreur("La saison est obligatoire et invalide.") from exc
    if (
        not saison_decimale.is_finite()
        or saison_decimale != saison_decimale.to_integral_value()
        or not 1 <= saison_decimale <= 2147483647
    ):
        raise ParamRemiseErreur("La saison est obligatoire et invalide.")
    saison_validee = int(saison_decimale)

    if not isinstance(nom, str) or not nom.strip():
        raise ParamRemiseErreur("Le nom du paramètre est obligatoire.")
    if regle is not None and not isinstance(regle, str):
        raise ParamRemiseErreur("La règle doit être du texte.")
    if formule is not None and not isinstance(formule, str):
        raise ParamRemiseErreur("La formule doit être du texte.")
    if not isinstance(est_active, bool):
        raise ParamRemiseErreur("L'état actif est invalide.")

    if priorite in (None, ""):
        priorite_validee = None
    else:
        try:
            priorite_decimale = Decimal(str(priorite).strip())
        except (InvalidOperation, AttributeError, ValueError) as exc:
            raise ParamRemiseErreur("La priorité doit être un nombre entier.") from exc
        if (
            not priorite_decimale.is_finite()
            or priorite_decimale != priorite_decimale.to_integral_value()
        ):
            raise ParamRemiseErreur("La priorité doit être un nombre entier.")
        priorite_validee = int(priorite_decimale)
        if not -2147483648 <= priorite_validee <= 2147483647:
            raise ParamRemiseErreur("La priorité dépasse la limite autorisée.")

    return saison_validee, nom.strip(), regle, formule, est_active, priorite_validee