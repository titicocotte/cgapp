from decimal import Decimal, InvalidOperation
import psycopg
from psycopg.rows import dict_row
from db.connexion import get_connexion


class InscriptionErreur(Exception):
    """Erreur métier liée aux inscriptions aux activités."""


def lister_inscriptions_membre(membre_id: int, saison_id: int | None = None) -> list[dict]:
    """
    Retourne la liste des inscriptions d'un membre, éventuellement filtrée par saison.
    Chaque élément contient les infos de l'inscription, de l'activité, et du tarif de base.
    """
    sql = """
        SELECT
            i.id,
            i.id_membre,
            i.id_tarif_activite,
            i.tarif_applique,
            i.notes,
            i.date_creation,
            ta.id_activite,
            ta.id_saison,
            ta.tarif AS tarif_catalogue,
            a.nom AS activite_nom,
            a.est_active AS activite_est_active,
            s.code AS saison_code,
            s.nom AS saison_nom
        FROM public.inscriptions i
        JOIN public.tarifs_activites ta ON ta.id = i.id_tarif_activite
        JOIN public.activites a ON a.id = ta.id_activite
        JOIN public.saisons s ON s.id = ta.id_saison
        WHERE i.id_membre = %s
    """
    params: list = [membre_id]
    if saison_id is not None:
        sql += " AND ta.id_saison = %s"
        params.append(saison_id)

    sql += " ORDER BY a.nom ASC, i.id ASC"

    with get_connexion() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(sql, params)
            return cur.fetchall()


def lister_activites_disponibles_pour_inscription(membre_id: int, saison_id: int) -> list[dict]:
    """
    Retourne les activités tarifées pour la saison courante auxquelles le membre
    n'est pas encore inscrit.
    """
    sql = """
        SELECT
            ta.id AS id_tarif_activite,
            ta.id_activite,
            ta.tarif AS tarif_catalogue,
            a.nom AS activite_nom
        FROM public.tarifs_activites ta
        JOIN public.activites a ON a.id = ta.id_activite
        WHERE ta.id_saison = %s
          AND a.est_active = true
          AND ta.id NOT IN (
              SELECT i.id_tarif_activite
              FROM public.inscriptions i
              WHERE i.id_membre = %s
          )
        ORDER BY a.nom ASC
    """
    with get_connexion() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(sql, (saison_id, membre_id))
            return cur.fetchall()


def inscrire_membre(
    membre_id: int,
    id_tarif_activite: int,
    tarif_applique: Decimal | float | str,
    notes: str | None = None,
) -> int:
    """Inscrit un membre à une activité (via id_tarif_activite)."""
    try:
        tarif_val = Decimal(str(tarif_applique).replace(",", ".").strip())
    except (InvalidOperation, AttributeError) as exc:
        raise InscriptionErreur("Le montant du tarif saisi est invalide.") from exc

    if tarif_val < Decimal("0.00"):
        raise InscriptionErreur("Le tarif ne peut pas être négatif.")

    notes_net = (notes or "").strip() or None

    sql = """
        INSERT INTO public.inscriptions (id_membre, id_tarif_activite, tarif_applique, notes)
        VALUES (%s, %s, %s, %s)
        RETURNING id
    """
    try:
        with get_connexion() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(sql, (membre_id, id_tarif_activite, tarif_val, notes_net))
                nouvel_id = cur.fetchone()["id"]
            conn.commit()
        return nouvel_id
    except psycopg.errors.UniqueViolation as exc:
        raise InscriptionErreur("Ce membre est déjà inscrit à cette activité.") from exc


def modifier_inscription(
    inscription_id: int,
    tarif_applique: Decimal | float | str,
    notes: str | None = None,
) -> None:
    """Met à jour le tarif appliqué ou les notes d'une inscription."""
    try:
        tarif_val = Decimal(str(tarif_applique).replace(",", ".").strip())
    except (InvalidOperation, AttributeError) as exc:
        raise InscriptionErreur("Le montant du tarif saisi est invalide.") from exc

    if tarif_val < Decimal("0.00"):
        raise InscriptionErreur("Le tarif ne peut pas être négatif.")

    notes_net = (notes or "").strip() or None

    sql = """
        UPDATE public.inscriptions
        SET tarif_applique = %s,
            notes = %s,
            date_modification = NOW()
        WHERE id = %s
    """
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (tarif_val, notes_net, inscription_id))
        conn.commit()


def supprimer_inscription(inscription_id: int) -> None:
    """Supprime une inscription."""
    sql = "DELETE FROM public.inscriptions WHERE id = %s"
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (inscription_id,))
        conn.commit()


def compter_inscriptions_par_activite(saison_id: int) -> list[dict]:
    """Retourne la synthèse des effectifs inscrits par activité pour une saison donnée."""
    sql = """
        SELECT
            ta.id AS id_tarif_activite,
            a.id AS id_activite,
            a.nom AS activite_nom,
            ta.tarif AS tarif_catalogue,
            COUNT(i.id) AS nb_inscrits,
            COALESCE(SUM(i.tarif_applique), 0) AS total_cotisations
        FROM public.tarifs_activites ta
        JOIN public.activites a ON a.id = ta.id_activite
        LEFT JOIN public.inscriptions i ON i.id_tarif_activite = ta.id
        WHERE ta.id_saison = %s
        GROUP BY ta.id, a.id, a.nom, ta.tarif
        ORDER BY a.nom ASC
    """
    with get_connexion() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(sql, (saison_id,))
            return cur.fetchall()


def lister_inscrits_activite(id_tarif_activite: int) -> list[dict]:
    """Retourne la liste des personnes inscrites à un cours/activité donné(e)."""
    sql = """
        SELECT
            i.id AS id_inscription,
            i.tarif_applique,
            i.notes,
            i.date_creation,
            m.id AS id_membre,
            m.civilite,
            m.nom,
            m.prenom,
            m.date_naissance,
            m.telephone_1,
            m.email,
            f.id AS id_famille,
            f.nom AS nom_famille,
            f.ville
        FROM public.inscriptions i
        JOIN public.membres m ON m.id = i.id_membre
        JOIN public.familles f ON f.id = m.id_famille
        WHERE i.id_tarif_activite = %s
        ORDER BY m.nom ASC, m.prenom ASC
    """
    with get_connexion() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(sql, (id_tarif_activite,))
            return cur.fetchall()
