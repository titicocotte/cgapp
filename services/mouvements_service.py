from datetime import date
from decimal import Decimal, InvalidOperation
import psycopg
from db.connexion import get_connexion

SENS_RECETTE = 1
SENS_DEPENSE = -1


class MouvementErreur(Exception):
    """Erreur métier liée aux mouvements financiers."""


def _normaliser_sens(sens: int | str) -> int:
    if isinstance(sens, str):
        val_str = sens.strip().lower()
        if val_str in ("1", "+1", "recette", "entree", "entrée"):
            return SENS_RECETTE
        if val_str in ("-1", "depense", "dépense", "sortie"):
            return SENS_DEPENSE
        raise MouvementErreur("Sens de mouvement invalide.")

    if isinstance(sens, int) and not isinstance(sens, bool):
        if sens in (SENS_RECETTE, SENS_DEPENSE):
            return sens

    raise MouvementErreur("Sens de mouvement invalide (attendu : 1 ou -1).")


def _normaliser_montant(montant: Decimal | float | int | str) -> Decimal:
    if montant is None:
        raise MouvementErreur("Le montant est obligatoire.")
    try:
        val = Decimal(str(montant)).quantize(Decimal("0.01"))
    except InvalidOperation as exc:
        raise MouvementErreur("Le montant est invalide.") from exc
    if val <= Decimal("0.00"):
        raise MouvementErreur("Le montant doit être strictement supérieur à 0.")
    return val


def _normaliser_date(valeur: date | str | None, obligatoire: bool = True) -> date | None:
    if valeur is None or (isinstance(valeur, str) and not valeur.strip()):
        if obligatoire:
            raise MouvementErreur("La date d'opération est obligatoire.")
        return None
    if isinstance(valeur, date):
        return valeur
    try:
        return date.fromisoformat(valeur.strip())
    except ValueError as exc:
        raise MouvementErreur(f"Date invalide : {valeur}") from exc


def _normaliser_id_optionnel(valeur: int | str | None) -> int | None:
    if valeur is None or str(valeur).strip() == "":
        return None
    return int(valeur)


def _normaliser_texte_optionnel(valeur: str | None) -> str | None:
    if valeur is None:
        return None
    texte = valeur.strip()
    return texte if texte else None


def _normaliser_tiers_obligatoire(valeur: str | None) -> str:
    tiers_val = _normaliser_texte_optionnel(valeur)
    if tiers_val is None:
        raise MouvementErreur("Le champ tiers est obligatoire.")
    return tiers_val


def lister_mouvements(
    id_saison: int | None = None,
    id_famille: int | None = None,
    uniquement_hors_famille: bool = False,
    sens: int | str | None = None,
    id_categorie: int | None = None,
    id_mode_reglement: int | None = None,
    id_banque: int | None = None,
    encaisse: bool | None = None,
    date_debut: date | None = None,
    date_fin: date | None = None,
    recherche: str | None = None,
) -> list[dict]:
    sql = """
        SELECT
            m.id,
            m.sens,
            m.id_famille,
            f.nom AS famille_nom,
            m.id_saison,
            s.code AS saison_code,
            s.nom AS saison_nom,
            m.id_mode_reglement,
            mr.libelle AS mode_reglement_libelle,
            m.id_banque,
            b.nom AS banque_nom,
            m.id_remise_cheque,
            m.id_categorie,
            mc.nom AS categorie_nom,
            m.date_operation,
            m.date_encaissement,
            m.encaisse,
            m.montant,
            (m.sens * m.montant) AS montant_signe,
            m.tiers,
            m.reference,
            m.notes
        FROM public.mouvements m
        LEFT JOIN public.familles f ON f.id = m.id_famille
        LEFT JOIN public.saisons s ON s.id = m.id_saison
        LEFT JOIN public.modes_reglement mr ON mr.id = m.id_mode_reglement
        LEFT JOIN public.banques b ON b.id = m.id_banque
        LEFT JOIN public.mouvements_categories mc ON mc.id = m.id_categorie
        WHERE 1 = 1
    """
    params: list[object] = []

    if id_saison is not None:
        sql += " AND m.id_saison = %s"
        params.append(int(id_saison))

    if id_famille is not None:
        sql += " AND m.id_famille = %s"
        params.append(int(id_famille))
    elif uniquement_hors_famille:
        sql += " AND m.id_famille IS NULL"

    if sens is not None:
        sql += " AND m.sens = %s"
        params.append(_normaliser_sens(sens))

    if id_categorie is not None:
        sql += " AND m.id_categorie = %s"
        params.append(int(id_categorie))

    if id_mode_reglement is not None:
        sql += " AND m.id_mode_reglement = %s"
        params.append(int(id_mode_reglement))

    if id_banque is not None:
        sql += " AND m.id_banque = %s"
        params.append(int(id_banque))

    if encaisse is not None:
        sql += " AND m.encaisse = %s"
        params.append(bool(encaisse))

    if date_debut is not None:
        sql += " AND COALESCE(m.date_encaissement, m.date_operation) >= %s"
        params.append(date_debut)

    if date_fin is not None:
        sql += " AND COALESCE(m.date_encaissement, m.date_operation) <= %s"
        params.append(date_fin)

    recherche_net = _normaliser_texte_optionnel(recherche)
    if recherche_net:
        motif = f"%{recherche_net}%"
        sql += """
            AND (
                COALESCE(m.tiers, '') ILIKE %s
                OR COALESCE(m.reference, '') ILIKE %s
                OR COALESCE(m.notes, '') ILIKE %s
                OR COALESCE(f.nom, '') ILIKE %s
                OR COALESCE(mc.nom, '') ILIKE %s
            )
        """
        params.extend([motif, motif, motif, motif, motif])

    sql += """
        ORDER BY
            COALESCE(m.date_encaissement, m.date_operation) DESC,
            m.date_operation DESC,
            m.id DESC
    """

    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()


def obtenir_mouvement(mouvement_id: int) -> dict | None:
    sql = """
        SELECT
            m.id,
            m.sens,
            m.id_famille,
            f.nom AS famille_nom,
            m.id_saison,
            m.id_mode_reglement,
            mr.libelle AS mode_reglement_libelle,
            m.id_banque,
            b.nom AS banque_nom,
            m.id_remise_cheque,
            m.id_categorie,
            mc.nom AS categorie_nom,
            m.date_operation,
            m.date_encaissement,
            m.encaisse,
            m.montant,
            (m.sens * m.montant) AS montant_signe,
            m.tiers,
            m.reference,
            m.notes
        FROM public.mouvements m
        LEFT JOIN public.familles f ON f.id = m.id_famille
        LEFT JOIN public.modes_reglement mr ON mr.id = m.id_mode_reglement
        LEFT JOIN public.banques b ON b.id = m.id_banque
        LEFT JOIN public.mouvements_categories mc ON mc.id = m.id_categorie
        WHERE m.id = %s
    """
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (int(mouvement_id),))
            return cur.fetchone()


def obtenir_dernier_cheque_famille(
    id_famille: int,
    id_saison: int | None = None,
) -> dict | None:
    sql = """
        SELECT
            m.id,
            m.id_banque,
            b.nom AS banque_nom,
            m.tiers,
            m.date_operation,
            m.date_encaissement
        FROM public.mouvements m
        JOIN public.modes_reglement mr ON mr.id = m.id_mode_reglement
        LEFT JOIN public.banques b ON b.id = m.id_banque
        WHERE m.sens = 1
          AND m.id_famille = %s
          AND (
              mr.libelle ILIKE '%%chèque%%'
              OR mr.libelle ILIKE '%%cheque%%'
          )
    """
    params: list[object] = [int(id_famille)]

    if id_saison is not None:
        sql += " AND m.id_saison = %s"
        params.append(int(id_saison))

    sql += """
        ORDER BY
            m.date_operation DESC,
            COALESCE(m.date_encaissement, m.date_operation) DESC,
            m.id DESC
        LIMIT 1
    """

    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchone()


def creer_mouvement(
    sens: int | str,
    id_saison: int,
    id_mode_reglement: int,
    montant: Decimal | float | int | str,
    date_operation: date | str,
    tiers: str,
    id_famille: int | str | None = None,
    id_banque: int | str | None = None,
    id_remise_cheque: int | str | None = None,
    id_categorie: int | str | None = None,
    date_encaissement: date | str | None = None,
    encaisse: bool = False,
    reference: str | None = None,
    notes: str | None = None,
) -> int:
    sens_val = _normaliser_sens(sens)
    montant_val = _normaliser_montant(montant)
    date_op_val = _normaliser_date(date_operation, obligatoire=True)
    tiers_val = _normaliser_tiers_obligatoire(tiers)
    encaisse_val = bool(encaisse)
    date_enc_val = _normaliser_date(date_encaissement, obligatoire=False)

    if encaisse_val and date_enc_val is None:
        date_enc_val = date_op_val

    famille_id = _normaliser_id_optionnel(id_famille)
    banque_id = _normaliser_id_optionnel(id_banque)
    remise_id = _normaliser_id_optionnel(id_remise_cheque)
    categorie_id = _normaliser_id_optionnel(id_categorie)
    reference_val = _normaliser_texte_optionnel(reference)
    notes_val = _normaliser_texte_optionnel(notes)

    if famille_id is None and categorie_id is None:
        raise MouvementErreur(
            "Veuillez renseigner une catégorie ou une famille pour ce mouvement."
        )

    sql = """
        INSERT INTO public.mouvements (
            sens,
            id_famille,
            id_saison,
            id_mode_reglement,
            id_banque,
            id_remise_cheque,
            id_categorie,
            date_operation,
            date_encaissement,
            encaisse,
            montant,
            tiers,
            reference,
            notes
        )
        VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
        )
        RETURNING id
    """
    params = (
        sens_val,
        famille_id,
        int(id_saison),
        int(id_mode_reglement),
        banque_id,
        remise_id,
        categorie_id,
        date_op_val,
        date_enc_val,
        encaisse_val,
        montant_val,
        tiers_val,
        reference_val,
        notes_val,
    )

    try:
        with get_connexion() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                nouvel_id = int(cur.fetchone()["id"])
            conn.commit()
        return nouvel_id
    except psycopg.errors.ForeignKeyViolation as exc:
        raise MouvementErreur(
            "Référence invalide (famille, saison, mode de règlement, banque, remise ou catégorie)."
        ) from exc
    except psycopg.errors.NotNullViolation as exc:
        raise MouvementErreur("Le champ tiers est obligatoire.") from exc
    except psycopg.errors.CheckViolation as exc:
        raise MouvementErreur("Le champ tiers ne peut pas être vide.") from exc


def modifier_mouvement(
    mouvement_id: int,
    sens: int | str,
    id_saison: int,
    id_mode_reglement: int,
    montant: Decimal | float | int | str,
    date_operation: date | str,
    tiers: str,
    id_famille: int | str | None = None,
    id_banque: int | str | None = None,
    id_remise_cheque: int | str | None = None,
    id_categorie: int | str | None = None,
    date_encaissement: date | str | None = None,
    encaisse: bool = False,
    reference: str | None = None,
    notes: str | None = None,
) -> None:
    sens_val = _normaliser_sens(sens)
    montant_val = _normaliser_montant(montant)
    date_op_val = _normaliser_date(date_operation, obligatoire=True)
    tiers_val = _normaliser_tiers_obligatoire(tiers)
    encaisse_val = bool(encaisse)
    date_enc_val = _normaliser_date(date_encaissement, obligatoire=False)

    if encaisse_val and date_enc_val is None:
        date_enc_val = date_op_val

    famille_id = _normaliser_id_optionnel(id_famille)
    banque_id = _normaliser_id_optionnel(id_banque)
    remise_id = _normaliser_id_optionnel(id_remise_cheque)
    categorie_id = _normaliser_id_optionnel(id_categorie)
    reference_val = _normaliser_texte_optionnel(reference)
    notes_val = _normaliser_texte_optionnel(notes)

    if famille_id is None and categorie_id is None:
        raise MouvementErreur(
            "Veuillez renseigner une catégorie ou une famille pour ce mouvement."
        )

    sql = """
        UPDATE public.mouvements
        SET sens = %s,
            id_famille = %s,
            id_saison = %s,
            id_mode_reglement = %s,
            id_banque = %s,
            id_remise_cheque = %s,
            id_categorie = %s,
            date_operation = %s,
            date_encaissement = %s,
            encaisse = %s,
            montant = %s,
            tiers = %s,
            reference = %s,
            notes = %s
        WHERE id = %s
    """
    params = (
        sens_val,
        famille_id,
        int(id_saison),
        int(id_mode_reglement),
        banque_id,
        remise_id,
        categorie_id,
        date_op_val,
        date_enc_val,
        encaisse_val,
        montant_val,
        tiers_val,
        reference_val,
        notes_val,
        int(mouvement_id),
    )

    try:
        with get_connexion() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                if cur.rowcount == 0:
                    raise MouvementErreur("Mouvement introuvable.")
            conn.commit()
    except psycopg.errors.ForeignKeyViolation as exc:
        raise MouvementErreur(
            "Référence invalide (famille, saison, mode de règlement, banque, remise ou catégorie)."
        ) from exc
    except psycopg.errors.NotNullViolation as exc:
        raise MouvementErreur("Le champ tiers est obligatoire.") from exc
    except psycopg.errors.CheckViolation as exc:
        raise MouvementErreur("Le champ tiers ne peut pas être vide.") from exc


def supprimer_mouvement(mouvement_id: int) -> None:
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM public.mouvements WHERE id = %s",
                (int(mouvement_id),),
            )
            if cur.rowcount == 0:
                raise MouvementErreur("Mouvement introuvable.")
        conn.commit()


def marquer_mouvement_encaisse(
    mouvement_id: int,
    encaisse: bool = True,
    date_encaissement: date | str | None = None,
) -> None:
    encaisse_val = bool(encaisse)
    date_enc_val = _normaliser_date(date_encaissement, obligatoire=False)

    if encaisse_val and date_enc_val is None:
        date_enc_val = date.today()
    elif not encaisse_val:
        date_enc_val = None

    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE public.mouvements
                SET encaisse = %s,
                    date_encaissement = %s
                WHERE id = %s
                """,
                (encaisse_val, date_enc_val, int(mouvement_id)),
            )
            if cur.rowcount == 0:
                raise MouvementErreur("Mouvement introuvable.")
        conn.commit()


def calculer_synthese_mouvements(
    id_saison: int | None = None,
    id_famille: int | None = None,
    uniquement_hors_famille: bool = False,
    uniquement_encaisses: bool = False,
) -> dict:
    sql = """
        SELECT
            COALESCE(SUM(CASE WHEN sens = 1 THEN montant ELSE 0 END), 0.00) AS total_recettes,
            COALESCE(SUM(CASE WHEN sens = -1 THEN montant ELSE 0 END), 0.00) AS total_depenses,
            COALESCE(SUM(sens * montant), 0.00) AS solde_net,
            COUNT(*) AS nb_mouvements
        FROM public.mouvements
        WHERE 1 = 1
    """
    params: list[object] = []

    if id_saison is not None:
        sql += " AND id_saison = %s"
        params.append(int(id_saison))

    if id_famille is not None:
        sql += " AND id_famille = %s"
        params.append(int(id_famille))
    elif uniquement_hors_famille:
        sql += " AND id_famille IS NULL"

    if uniquement_encaisses:
        sql += " AND encaisse = TRUE"

    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            row = cur.fetchone() or {}
            return {
                "total_recettes": Decimal(str(row.get("total_recettes", "0.00"))),
                "total_depenses": Decimal(str(row.get("total_depenses", "0.00"))),
                "solde_net": Decimal(str(row.get("solde_net", "0.00"))),
                "nb_mouvements": int(row.get("nb_mouvements", 0)),
            }
