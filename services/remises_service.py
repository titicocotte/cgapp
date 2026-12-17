from decimal import Decimal

import psycopg

from db.connexion import get_connexion
from utils.remises import RemiseErreur, _exiger_remise_manuelle, _valider_donnees


def lister_remises(
    saison_id: int | None = None,
    famille_id: int | None = None,
    membre_id: int | None = None,
) -> list[dict]:
    conditions = []
    parametres = []
    if saison_id is not None:
        conditions.append("r.id_saison = %s")
        parametres.append(saison_id)
    if famille_id is not None:
        conditions.append("r.id_famille = %s")
        parametres.append(famille_id)
    if membre_id is not None:
        conditions.append("r.id_membre = %s")
        parametres.append(membre_id)

    sql = """
        SELECT
            r.id,
            r.id_famille,
            r.id_saison,
            r.id_membre,
            r.id_param_remise,
            r.type_remise,
            r.montant_remise,
            r.note,
            r.date_calcul,
            CONCAT_WS(' ', f.civilite, f.nom, f.prenom) AS famille,
            s.code AS saison_code,
            s.nom AS saison_nom,
            CASE
                WHEN m.id IS NULL THEN NULL
                ELSE CONCAT_WS(' ', m.prenom, m.nom)
            END AS membre
        FROM public.remises r
        JOIN public.familles f ON f.id = r.id_famille
        JOIN public.saisons s ON s.id = r.id_saison
        LEFT JOIN public.membres m ON m.id = r.id_membre
    """
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY r.date_calcul DESC, r.id DESC"

    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, parametres)
            return cur.fetchall()


def get_total_remises_membre(
    famille_id: int, membre_id: int, saison_id: int | None
) -> Decimal:
    if saison_id is None:
        return Decimal("0.00")

    sql = """
        SELECT COALESCE(SUM(montant_remise), 0.00) AS total_remises
        FROM public.remises
        WHERE id_famille = %s
          AND id_membre = %s
          AND id_saison = %s
    """
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (famille_id, membre_id, saison_id))
            ligne = cur.fetchone()
    return Decimal(str(ligne["total_remises"] or "0.00")).quantize(Decimal("0.01"))


def lister_membres_famille(famille_id: int) -> list[dict]:
    sql = """
        SELECT id, nom, prenom
        FROM public.membres
        WHERE id_famille = %s
        ORDER BY prenom, nom, id
    """
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (famille_id,))
            return cur.fetchall()


def recalculer_remises_famille(famille_id: int, saison_id: int | None = None) -> None:
    """Appelle sync_remises_famille en base pour recalculer les remises automatiques."""
    if not famille_id or int(famille_id) <= 0:
        raise RemiseErreur("Famille invalide pour le recalcul des remises.")

    fid = int(famille_id)
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id FROM public.familles WHERE id = %s",
                (fid,),
            )
            if cur.fetchone() is None:
                raise RemiseErreur("Famille introuvable.")

            if saison_id is not None:
                cur.execute(
                    "SELECT sync_remises_famille(%s, %s)",
                    (fid, int(saison_id)),
                )
            else:
                cur.execute(
                    """
                    SELECT DISTINCT id_saison
                    FROM public.remises
                    WHERE id_famille = %s
                    """,
                    (fid,),
                )
                saisons_famille = [
                    int(r["id_saison"])
                    for r in cur.fetchall()
                    if r.get("id_saison") is not None
                ]
                for sid in saisons_famille:
                    cur.execute(
                        "SELECT sync_remises_famille(%s, %s)",
                        (fid, sid),
                    )
        conn.commit()


def _verifier_membre_famille(conn, famille_id: int, membre_id: int | None) -> None:
    if membre_id is None:
        return
    with conn.cursor() as cur:
        cur.execute(
            "SELECT 1 FROM public.membres WHERE id = %s AND id_famille = %s",
            (membre_id, famille_id),
        )
        if cur.fetchone() is None:
            raise RemiseErreur("Le membre sélectionné n'appartient pas à cette famille.")


def _verifier_remise_manuelle(conn, remise_id: int) -> None:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT type_remise FROM public.remises WHERE id = %s FOR UPDATE",
            (remise_id,),
        )
        remise = cur.fetchone()
    if remise is None:
        raise RemiseErreur("Remise introuvable.")
    _exiger_remise_manuelle(remise["type_remise"])


def creer_remise(
    famille_id: int | str | None,
    saison_id: int | str | None,
    membre_id: int | str | None,
    param_remise_id: int | str | None,
    type_remise: str,
    montant_remise: Decimal | float | str | None,
    note: str | None = None,
) -> int:
    donnees = _valider_donnees(
        famille_id,
        saison_id,
        membre_id,
        param_remise_id,
        type_remise,
        montant_remise,
        note,
    )
    _exiger_remise_manuelle(donnees[4])
    try:
        with get_connexion() as conn:
            _verifier_membre_famille(conn, donnees[0], donnees[2])
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO public.remises (
                        id_famille,
                        id_saison,
                        id_membre,
                        id_param_remise,
                        type_remise,
                        montant_remise,
                        note
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    donnees,
                )
                return int(cur.fetchone()["id"])
    except psycopg.errors.ForeignKeyViolation as exc:
        raise RemiseErreur("La famille, la saison, le membre ou le paramètre est introuvable.") from exc


def modifier_remise(
    remise_id: int,
    famille_id: int | str | None,
    saison_id: int | str | None,
    membre_id: int | str | None,
    param_remise_id: int | str | None,
    type_remise: str,
    montant_remise: Decimal | float | str | None,
    note: str | None = None,
) -> None:
    donnees = _valider_donnees(
        famille_id,
        saison_id,
        membre_id,
        param_remise_id,
        type_remise,
        montant_remise,
        note,
    )
    _exiger_remise_manuelle(donnees[4])
    try:
        with get_connexion() as conn:
            _verifier_remise_manuelle(conn, remise_id)
            _verifier_membre_famille(conn, donnees[0], donnees[2])
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE public.remises
                    SET id_famille = %s,
                        id_saison = %s,
                        id_membre = %s,
                        id_param_remise = %s,
                        type_remise = %s,
                        montant_remise = %s,
                        note = %s
                    WHERE id = %s
                    """,
                    (*donnees, remise_id),
                )
                if cur.rowcount == 0:
                    raise RemiseErreur("Remise introuvable.")
    except psycopg.errors.ForeignKeyViolation as exc:
        raise RemiseErreur("La famille, la saison, le membre ou le paramètre est introuvable.") from exc


def supprimer_remise(remise_id: int) -> None:
    with get_connexion() as conn:
        _verifier_remise_manuelle(conn, remise_id)
        with conn.cursor() as cur:
            cur.execute("DELETE FROM public.remises WHERE id = %s", (remise_id,))
            if cur.rowcount == 0:
                raise RemiseErreur("Remise introuvable.")
