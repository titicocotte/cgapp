import psycopg

from db.connexion import get_connexion
from utils.param_remises import ParamRemiseErreur, _valider_param_remise


def lister_param_remises(id_saison: int | None = None) -> list[dict]:
    if id_saison is None:
        return []

    sql = """
        SELECT p.id, p.id_saison, s.code AS saison_code, s.nom AS saison_nom,
               p.nom, p.regle, p.formule, p.est_active, p.priorite,
               p.date_creation, p.date_modification
        FROM public.param_remises AS p
        LEFT JOIN public.saisons AS s ON s.id = p.id_saison
        WHERE p.id_saison = %s
        ORDER BY p.priorite ASC NULLS LAST, p.id ASC
    """
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (id_saison,))
            return cur.fetchall()


def creer_param_remise(
    id_saison: int | float | str | None,
    nom: str,
    regle: str | None,
    formule: str | None,
    est_active: bool,
    priorite: int | float | str | None,
) -> int:
    donnees = _valider_param_remise(
        id_saison, nom, regle, formule, est_active, priorite
    )
    sql = """
        INSERT INTO public.param_remises
            (id_saison, nom, regle, formule, est_active, priorite)
        VALUES (%s, %s, %s, %s, %s, %s)
        RETURNING id
    """
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, donnees)
            nouvel_id = cur.fetchone()["id"]
        conn.commit()
    return nouvel_id


def modifier_param_remise(
    param_remise_id: int,
    id_saison: int | float | str | None,
    nom: str,
    regle: str | None,
    formule: str | None,
    est_active: bool,
    priorite: int | float | str | None,
) -> None:
    donnees = _valider_param_remise(
        id_saison, nom, regle, formule, est_active, priorite
    )
    sql = """
        UPDATE public.param_remises
        SET id_saison = %s,
            nom = %s,
            regle = %s,
            formule = %s,
            est_active = %s,
            priorite = %s,
            date_modification = NOW()
        WHERE id = %s
    """
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (*donnees, param_remise_id))
            if cur.rowcount == 0:
                raise ParamRemiseErreur("Paramètre de remise introuvable.")
        conn.commit()


def supprimer_param_remise(param_remise_id: int) -> None:
    try:
        with get_connexion() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "DELETE FROM public.param_remises WHERE id = %s",
                    (param_remise_id,),
                )
                if cur.rowcount == 0:
                    raise ParamRemiseErreur("Paramètre de remise introuvable.")
            conn.commit()
    except psycopg.errors.ForeignKeyViolation as exc:
        raise ParamRemiseErreur(
            "Suppression impossible : ce paramètre est déjà utilisé par une remise."
        ) from exc