from datetime import date
import psycopg
from db.connexion import get_connexion


class RemiseChequesErreur(Exception):
    """Erreur métier liée aux bordereaux de remises."""


def lister_cheques_disponibles(
    saison_id: int | None,
    mode_reglement_id: int | None,
    mois_yyyymm: str | None = None,
) -> list[dict]:
    if saison_id is None or mode_reglement_id is None:
        return []

    conditions = [
        "m.sens = 1",
        "m.id_famille IS NOT NULL",
        "m.id_saison = %s",
        "m.id_mode_reglement = %s",
        "m.id_remise_cheque IS NULL",
        "COALESCE(m.encaisse, FALSE) = FALSE",
    ]
    params: list = [saison_id, int(mode_reglement_id)]

    if mois_yyyymm and mois_yyyymm != "tous":
        conditions.append(
            "to_char(COALESCE(m.date_encaissement, m.date_operation), 'YYYY-MM') = %s"
        )
        params.append(mois_yyyymm)

    where_clause = " AND ".join(conditions)
    sql = f"""
        SELECT
            m.id,
            m.id_famille,
            f.nom AS famille_nom,
            f.prenom AS famille_prenom,
            m.id_saison,
            m.id_mode_reglement,
            mr.libelle AS mode_reglement,
            m.id_banque,
            b.nom AS banque,
            m.date_operation AS date_reglement,
            COALESCE(m.date_encaissement, m.date_operation) AS date_encaissement,
            to_char(COALESCE(m.date_encaissement, m.date_operation), 'YYYY-MM') AS mois_cle,
            m.montant,
            m.emetteur,
            m.reference,
            m.notes
        FROM public.mouvements m
        JOIN public.modes_reglement mr ON mr.id = m.id_mode_reglement
        JOIN public.familles f ON f.id = m.id_famille
        LEFT JOIN public.banques b ON b.id = m.id_banque
        WHERE {where_clause}
        ORDER BY COALESCE(m.date_encaissement, m.date_operation) ASC, f.nom ASC, m.id ASC
    """
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, tuple(params))
            return cur.fetchall()


def creer_remise_cheques(
    saison_id: int,
    mode_reglement_id: int,
    reglement_ids: list[int],
    date_remise: date,
    reference: str | None = None,
    libelle: str | None = None,
    notes: str | None = None,
) -> int:
    ids_propres = [int(rid) for rid in (reglement_ids or [])]
    if not ids_propres:
        raise RemiseChequesErreur(
            "Sélectionnez au moins un règlement pour créer la remise."
        )

    ref_net = (reference or "").strip() or None
    lib_net = (libelle or "").strip() or None
    notes_net = (notes or "").strip() or None

    try:
        with get_connexion() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT
                        id,
                        id_saison,
                        id_mode_reglement,
                        id_remise_cheque,
                        encaisse,
                        sens,
                        id_famille
                    FROM public.mouvements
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
                    if int(l["sens"]) != 1 or l["id_famille"] is None:
                        raise RemiseChequesErreur(
                            "Seuls les règlements de familles peuvent être remis."
                        )
                    if int(l["id_saison"]) != int(saison_id):
                        raise RemiseChequesErreur(
                            "Tous les règlements doivent appartenir à la saison sélectionnée."
                        )
                    if int(l["id_mode_reglement"]) != int(mode_reglement_id):
                        raise RemiseChequesErreur(
                            "Tous les règlements doivent correspondre au mode de règlement sélectionné."
                        )
                    if l["id_remise_cheque"] is not None:
                        raise RemiseChequesErreur(
                            "Un des règlements sélectionnés est déjà rattaché à une remise."
                        )
                    if bool(l["encaisse"]):
                        raise RemiseChequesErreur(
                            "Un des règlements sélectionnés est déjà encaissé."
                        )

                cur.execute(
                    """
                    INSERT INTO public.remises_cheques
                        (id_saison, id_mode_reglement, date_remise, reference, libelle, statut, notes)
                    VALUES (%s, %s, %s, %s, %s, 'brouillon', %s)
                    RETURNING id
                    """,
                    (
                        saison_id,
                        int(mode_reglement_id),
                        date_remise,
                        ref_net,
                        lib_net,
                        notes_net,
                    ),
                )
                remise_id = int(cur.fetchone()["id"])

                cur.execute(
                    """
                    UPDATE public.mouvements
                    SET id_remise_cheque = %s
                    WHERE id = ANY(%s)
                    """,
                    (remise_id, ids_propres),
                )
            conn.commit()
        return remise_id
    except psycopg.errors.ForeignKeyViolation as exc:
        raise RemiseChequesErreur(
            "Saison, mode de règlement ou règlement invalide."
        ) from exc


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
                raise RemiseChequesErreur("Remise introuvable.")
        conn.commit()


def lister_remises_cheques(saison_id: int | None) -> list[dict]:
    if saison_id is None:
        return []

    sql = """
        SELECT
            rc.id,
            rc.id_saison,
            rc.id_mode_reglement,
            mr.libelle AS mode_reglement,
            rc.date_remise,
            rc.reference,
            rc.libelle,
            rc.statut,
            rc.date_depot,
            rc.notes,
            COUNT(m.id) AS nb_cheques,
            COALESCE(SUM(m.montant), 0.00) AS montant_total
        FROM public.remises_cheques rc
        LEFT JOIN public.modes_reglement mr ON mr.id = rc.id_mode_reglement
        LEFT JOIN public.mouvements m
            ON m.id_remise_cheque = rc.id
           AND m.sens = 1
        WHERE rc.id_saison = %s
        GROUP BY
            rc.id,
            rc.id_saison,
            rc.id_mode_reglement,
            mr.libelle,
            rc.date_remise,
            rc.reference,
            rc.libelle,
            rc.statut,
            rc.date_depot,
            rc.notes
        ORDER BY rc.date_remise DESC, rc.id DESC
    """
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (saison_id,))
            return cur.fetchall()


def lister_cheques_remise(remise_id: int) -> list[dict]:
    sql = """
        SELECT
            m.id,
            m.id_famille,
            f.nom AS famille_nom,
            f.prenom AS famille_prenom,
            m.id_banque,
            b.nom AS banque,
            m.date_operation AS date_reglement,
            COALESCE(m.date_encaissement, m.date_operation) AS date_encaissement,
            m.montant,
            m.emetteur,
            m.reference,
            m.notes,
            m.encaisse
        FROM public.mouvements m
        JOIN public.familles f ON f.id = m.id_famille
        LEFT JOIN public.banques b ON b.id = m.id_banque
        WHERE m.id_remise_cheque = %s
          AND m.sens = 1
        ORDER BY COALESCE(m.date_encaissement, m.date_operation) ASC, f.nom ASC, m.id ASC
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
                raise RemiseChequesErreur("Remise introuvable.")

            cur.execute(
                """
                UPDATE public.mouvements
                SET encaisse = TRUE,
                    date_encaissement = COALESCE(date_encaissement, %s)
                WHERE id_remise_cheque = %s
                  AND sens = 1
                """,
                (depot, remise_id),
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
                UPDATE public.mouvements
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
                UPDATE public.mouvements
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