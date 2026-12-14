from datetime import date
from decimal import Decimal
import psycopg
from db.connexion import get_connexion


class RemiseChequesErreur(Exception):
    """Erreur métier liée aux bordereaux de remises de chèques."""


def lister_cheques_disponibles(
    saison_id: int | None,
    mois_yyyymm: str | None = None,
) -> list[dict]:
    if saison_id is None:
        return []

    conditions = [
        "r.id_saison = %s",
        "r.id_remise_cheque IS NULL",
        "r.encaisse = FALSE",
        "lower(mr.libelle) LIKE '%%chèque%%'",
    ]
    params: list = [saison_id]

    if mois_yyyymm and mois_yyyymm != "tous":
        conditions.append(
            "to_char(COALESCE(r.date_encaissement, r.date_reglement), 'YYYY-MM') = %s"
        )
        params.append(mois_yyyymm)

    where_clause = " AND ".join(conditions)
    sql = f"""
        SELECT
            r.id,
            r.id_famille,
            f.nom AS famille_nom,
            f.prenom AS famille_prenom,
            r.id_saison,
            mr.libelle AS mode_reglement,
            r.id_banque,
            b.nom AS banque,
            r.date_reglement,
            COALESCE(r.date_encaissement, r.date_reglement) AS date_encaissement,
            to_char(COALESCE(r.date_encaissement, r.date_reglement), 'YYYY-MM') AS mois_cle,
            r.montant,
            r.emetteur,
            r.reference,
            r.notes
        FROM public.reglements r
        JOIN public.modes_reglement mr ON mr.id = r.id_mode_reglement
        JOIN public.familles f ON f.id = r.id_famille
        LEFT JOIN public.banques b ON b.id = r.id_banque
        WHERE {where_clause}
        ORDER BY COALESCE(r.date_encaissement, r.date_reglement) ASC, f.nom ASC, r.id ASC
    """
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, tuple(params))
            return cur.fetchall()


def creer_remise_cheques(
    saison_id: int,
    reglement_ids: list[int],
    date_remise: date,
    reference: str | None = None,
    libelle: str | None = None,
    notes: str | None = None,
) -> int:
    ids_propres = [int(rid) for rid in (reglement_ids or [])]
    if not ids_propres:
        raise RemiseChequesErreur(
            "Sélectionnez au moins un chèque pour créer la remise."
        )

    ref_net = (reference or "").strip() or None
    lib_net = (libelle or "").strip() or None
    notes_net = (notes or "").strip() or None

    try:
        with get_connexion() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, id_saison, id_remise_cheque, encaisse
                    FROM public.reglements
                    WHERE id = ANY(%s)
                    """,
                    (ids_propres,),
                )
                lignes = cur.fetchall()
                if len(lignes) != len(ids_propres):
                    raise RemiseChequesErreur(
                        "Un ou plusieurs règlements sélectionnés sont introuvables."
                    )
                for l in lignes:
                    if int(l["id_saison"]) != int(saison_id):
                        raise RemiseChequesErreur(
                            "Tous les chèques doivent appartenir à la saison sélectionnée."
                        )
                    if l["id_remise_cheque"] is not None:
                        raise RemiseChequesErreur(
                            "Un des chèques sélectionnés est déjà rattaché à une remise."
                        )

                cur.execute(
                    """
                    INSERT INTO public.remises_cheques
                        (id_saison, date_remise, reference, libelle, statut, notes)
                    VALUES (%s, %s, %s, %s, 'brouillon', %s)
                    RETURNING id
                    """,
                    (saison_id, date_remise, ref_net, lib_net, notes_net),
                )
                remise_id = int(cur.fetchone()["id"])

                cur.execute(
                    """
                    UPDATE public.reglements
                    SET id_remise_cheque = %s
                    WHERE id = ANY(%s)
                    """,
                    (remise_id, ids_propres),
                )
            conn.commit()
        return remise_id
    except psycopg.errors.ForeignKeyViolation as exc:
        raise RemiseChequesErreur("Saison ou règlement invalide.") from exc


def modifier_remise_cheques(
    remise_id: int,
    date_remise: date,
    reference: str | None = None,
    libelle: str | None = None,
    notes: str | None = None,
) -> None:
    ref_net = (reference or "").strip() or None
    lib_net = (libelle or "").strip() or None
    notes_net = (notes or "").strip() or None

    sql = """
        UPDATE public.remises_cheques
        SET date_remise = %s,
            reference = %s,
            libelle = %s,
            notes = %s
        WHERE id = %s
    """
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (date_remise, ref_net, lib_net, notes_net, remise_id))
            if cur.rowcount == 0:
                raise RemiseChequesErreur("Remise de chèques introuvable.")
        conn.commit()


def lister_remises_cheques(saison_id: int | None) -> list[dict]:
    if saison_id is None:
        return []

    sql = """
        SELECT
            rc.id,
            rc.id_saison,
            rc.date_remise,
            rc.reference,
            rc.libelle,
            rc.statut,
            rc.date_depot,
            rc.notes,
            COUNT(r.id) AS nb_cheques,
            COALESCE(SUM(r.montant), 0.00) AS montant_total
        FROM public.remises_cheques rc
        LEFT JOIN public.reglements r ON r.id_remise_cheque = rc.id
        WHERE rc.id_saison = %s
        GROUP BY rc.id, rc.id_saison, rc.date_remise, rc.reference, rc.libelle, rc.statut, rc.date_depot, rc.notes
        ORDER BY rc.date_remise DESC, rc.id DESC
    """
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (saison_id,))
            return cur.fetchall()


def lister_cheques_remise(remise_id: int) -> list[dict]:
    sql = """
        SELECT
            r.id,
            r.id_famille,
            f.nom AS famille_nom,
            f.prenom AS famille_prenom,
            r.id_banque,
            b.nom AS banque,
            r.date_reglement,
            COALESCE(r.date_encaissement, r.date_reglement) AS date_encaissement,
            r.montant,
            r.emetteur,
            r.reference,
            r.notes,
            r.encaisse
        FROM public.reglements r
        JOIN public.familles f ON f.id = r.id_famille
        LEFT JOIN public.banques b ON b.id = r.id_banque
        WHERE r.id_remise_cheque = %s
        ORDER BY COALESCE(r.date_encaissement, r.date_reglement) ASC, f.nom ASC, r.id ASC
    """
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (remise_id,))
            return cur.fetchall()


def marquer_remise_deposee(
    remise_id: int, date_depot: date | None = None
) -> None:
    depot = date_depot or date.today()
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE public.remises_cheques
                SET statut = 'deposee',
                    date_depot = %s
                WHERE id = %s
                """,
                (depot, remise_id),
            )
            if cur.rowcount == 0:
                raise RemiseChequesErreur("Remise de chèques introuvable.")

            cur.execute(
                """
                UPDATE public.reglements
                SET encaisse = TRUE
                WHERE id_remise_cheque = %s
                """,
                (remise_id,),
            )
        conn.commit()


def retirer_cheque_de_remise(remise_id: int, reglement_id: int) -> None:
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT statut FROM public.remises_cheques WHERE id = %s",
                (remise_id,),
            )
            row = cur.fetchone()
            if row is None:
                raise RemiseChequesErreur("Remise introuvable.")
            if row["statut"] == "deposee":
                raise RemiseChequesErreur(
                    "Impossible de modifier une remise déjà déposée en banque."
                )

            cur.execute(
                """
                UPDATE public.reglements
                SET id_remise_cheque = NULL
                WHERE id = %s AND id_remise_cheque = %s
                """,
                (reglement_id, remise_id),
            )
        conn.commit()


def supprimer_remise_cheques(remise_id: int) -> None:
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT statut FROM public.remises_cheques WHERE id = %s",
                (remise_id,),
            )
            row = cur.fetchone()
            if row is None:
                raise RemiseChequesErreur("Remise introuvable.")
            if row["statut"] == "deposee":
                raise RemiseChequesErreur(
                    "Impossible de supprimer une remise déjà déposée en banque."
                )

            cur.execute(
                """
                UPDATE public.reglements
                SET id_remise_cheque = NULL
                WHERE id_remise_cheque = %s
                """,
                (remise_id,),
            )
            cur.execute(
                "DELETE FROM public.remises_cheques WHERE id = %s",
                (remise_id,),
            )
        conn.commit()