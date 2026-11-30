from datetime import date
from decimal import Decimal
import psycopg
from db.connexion import get_connexion


class SaisonErreur(Exception):
    pass


def lister_saisons() -> list[dict]:
    sql = """
        SELECT id, code, nom, date_debut, date_fin, tarif, est_active
        FROM saisons
        ORDER BY date_debut DESC, id DESC
    """
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            return cur.fetchall()


def creer_saison(
    code: str,
    nom: str,
    date_debut: date,
    date_fin: date,
    tarif: Decimal,
    est_active: bool = False,
) -> int:
    with get_connexion() as conn:
        with conn.cursor() as cur:
            if est_active:
                cur.execute(
                    "UPDATE saisons SET est_active = false WHERE est_active = true"
                )

            sql = """
                INSERT INTO saisons (code, nom, date_debut, date_fin, tarif, est_active)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING id
            """
            cur.execute(
                sql,
                (
                    code.strip(),
                    nom.strip(),
                    date_debut,
                    date_fin,
                    tarif,
                    est_active,
                ),
            )
            nouvel_id = cur.fetchone()["id"]
        conn.commit()
    return nouvel_id


def modifier_saison(
    saison_id: int,
    code: str,
    nom: str,
    date_debut: date,
    date_fin: date,
    tarif: Decimal,
    est_active: bool,
) -> None:
    with get_connexion() as conn:
        with conn.cursor() as cur:
            if est_active:
                cur.execute(
                    "UPDATE saisons SET est_active = false WHERE est_active = true AND id <> %s",
                    (saison_id,),
                )

            sql = """
                UPDATE saisons
                SET code = %s,
                    nom = %s,
                    date_debut = %s,
                    date_fin = %s,
                    tarif = %s,
                    est_active = %s
                WHERE id = %s
            """
            cur.execute(
                sql,
                (
                    code.strip(),
                    nom.strip(),
                    date_debut,
                    date_fin,
                    tarif,
                    est_active,
                    saison_id,
                ),
            )
        conn.commit()


def activer_saison(saison_id: int) -> None:
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE saisons SET est_active = false WHERE est_active = true AND id <> %s",
                (saison_id,),
            )
            cur.execute(
                "UPDATE saisons SET est_active = true WHERE id = %s",
                (saison_id,),
            )
        conn.commit()


def supprimer_saison(saison_id: int) -> None:
    try:
        with get_connexion() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT est_active FROM saisons WHERE id = %s",
                    (saison_id,),
                )
                ligne = cur.fetchone()
                if not ligne:
                    raise SaisonErreur("Saison introuvable.")
                if ligne["est_active"]:
                    raise SaisonErreur(
                        "Impossible de supprimer la saison active. Activez d'abord une autre saison."
                    )

                cur.execute("DELETE FROM saisons WHERE id = %s", (saison_id,))
            conn.commit()
    except psycopg.errors.ForeignKeyViolation as exc:
        raise SaisonErreur(
            "Suppression impossible : cette saison est déjà utilisée par d'autres données."
        ) from exc