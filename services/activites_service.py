from decimal import Decimal
import psycopg
from db.connexion import get_connexion


class ActiviteErreur(Exception):
    pass


def lister_activites() -> list[dict]:
    sql = """
        SELECT id, nom, est_active
        FROM activites
        ORDER BY nom ASC, id ASC
    """
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            return cur.fetchall()


def creer_activite(nom: str, est_active: bool = True) -> int:
    sql = """
        INSERT INTO activites (nom, est_active)
        VALUES (%s, %s)
        RETURNING id
    """
    try:
        with get_connexion() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (nom.strip(), est_active))
                nouvel_id = cur.fetchone()["id"]
            conn.commit()
        return nouvel_id
    except psycopg.errors.UniqueViolation as exc:
        raise ActiviteErreur("Une activité avec ce nom existe déjà.") from exc


def modifier_activite(activite_id: int, nom: str, est_active: bool) -> None:
    sql = """
        UPDATE activites
        SET nom = %s,
            est_active = %s
        WHERE id = %s
    """
    try:
        with get_connexion() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (nom.strip(), est_active, activite_id))
            conn.commit()
    except psycopg.errors.UniqueViolation as exc:
        raise ActiviteErreur("Une activité avec ce nom existe déjà.") from exc


def supprimer_activite(activite_id: int) -> None:
    try:
        with get_connexion() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM activites WHERE id = %s", (activite_id,))
            conn.commit()
    except psycopg.errors.ForeignKeyViolation as exc:
        raise ActiviteErreur(
            "Suppression impossible : cette activité est rattachée à des tarifs ou inscriptions."
        ) from exc


def lister_activites_avec_tarif_saison(saison_id: int | None) -> list[dict]:
    if saison_id is None:
        return [
            {**act, "tarif": None}
            for act in lister_activites()
        ]

    sql = """
        SELECT
            a.id,
            a.nom,
            a.est_active,
            ta.tarif
        FROM activites a
        LEFT JOIN tarifs_activites ta
            ON ta.id_activite = a.id
           AND ta.id_saison = %s
        ORDER BY a.nom ASC, a.id ASC
    """
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (saison_id,))
            return cur.fetchall()


def enregistrer_tarif_activite(
    activite_id: int,
    saison_id: int,
    tarif: Decimal,
) -> None:
    sql = """
        INSERT INTO tarifs_activites (id_activite, id_saison, tarif)
        VALUES (%s, %s, %s)
        ON CONFLICT (id_activite, id_saison)
        DO UPDATE SET
            tarif = EXCLUDED.tarif
    """
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (activite_id, saison_id, tarif))
        conn.commit()