from decimal import Decimal
import psycopg
from db.connexion import get_connexion


class ActiviteErreur(Exception):
    pass


def lister_activites(saison_id: int | None = None) -> list[dict]:
    if saison_id is not None:
        sql = """
            SELECT id, nom, id_saison, COALESCE(tarif, 0.00) AS tarif
            FROM public.activites
            WHERE id_saison = %s
            ORDER BY nom ASC, id ASC
        """
        params: tuple = (saison_id,)
    else:
        sql = """
            SELECT id, nom, id_saison, COALESCE(tarif, 0.00) AS tarif
            FROM public.activites
            ORDER BY nom ASC, id ASC
        """
        params = ()

    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()


def lister_activites_avec_tarif_saison(saison_id: int | None) -> list[dict]:
    if saison_id is None:
        return []
    return lister_activites(saison_id=saison_id)


def creer_activite(
    nom: str,
    id_saison: int,
    tarif: Decimal = Decimal("0.00"),
) -> int:
    sql = """
        INSERT INTO public.activites (nom, id_saison, tarif)
        VALUES (%s, %s, %s)
        RETURNING id
    """
    try:
        with get_connexion() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (nom.strip(), id_saison, tarif))
                nouvel_id = cur.fetchone()["id"]
            conn.commit()
        return nouvel_id
    except psycopg.errors.UniqueViolation as exc:
        raise ActiviteErreur("Une activité avec ce nom existe déjà.") from exc


def modifier_activite(
    activite_id: int,
    nom: str,
    tarif: Decimal | None = None,
) -> None:
    if tarif is not None:
        sql = """
            UPDATE public.activites
            SET nom = %s,
                tarif = %s,
                date_modification = NOW()
            WHERE id = %s
        """
        params = (nom.strip(), tarif, activite_id)
    else:
        sql = """
            UPDATE public.activites
            SET nom = %s,
                date_modification = NOW()
            WHERE id = %s
        """
        params = (nom.strip(), activite_id)

    try:
        with get_connexion() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, params)
            conn.commit()
    except psycopg.errors.UniqueViolation as exc:
        raise ActiviteErreur("Une activité avec ce nom existe déjà.") from exc


def supprimer_activite(activite_id: int) -> None:
    try:
        with get_connexion() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM public.activites WHERE id = %s", (activite_id,))
            conn.commit()
    except psycopg.errors.ForeignKeyViolation as exc:
        raise ActiviteErreur(
            "Suppression impossible : cette activité est déjà rattachée à des inscriptions."
        ) from exc