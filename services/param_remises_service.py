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
    priorite: int | float | str | None = None,
) -> int:
    with get_connexion() as conn:
        with conn.cursor() as cur:
            priorite_effective = priorite
            if priorite_effective is None or str(priorite_effective).strip() == "":
                cur.execute(
                    """
                    SELECT COALESCE(MAX(priorite), 0) + 1 AS prochaine_priorite
                    FROM public.param_remises
                    WHERE id_saison = %s
                    """,
                    (id_saison,),
                )
                ligne = cur.fetchone()
                priorite_effective = int(ligne["prochaine_priorite"]) if ligne else 1

            donnees = _valider_param_remise(
                id_saison, nom, regle, formule, est_active, priorite_effective
            )
            sql = """
                INSERT INTO public.param_remises
                    (id_saison, nom, regle, formule, est_active, priorite)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING id
            """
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


def deplacer_param_remise(param_remise_id: int, direction: str) -> None:
    if direction not in ("haut", "bas"):
        raise ParamRemiseErreur("Direction de déplacement invalide.")

    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, id_saison
                FROM public.param_remises
                WHERE id = %s
                """,
                (param_remise_id,),
            )
            cible_row = cur.fetchone()
            if cible_row is None:
                raise ParamRemiseErreur("Paramètre de remise introuvable.")

            saison_id = int(cible_row["id_saison"])
            cur.execute(
                """
                SELECT id
                FROM public.param_remises
                WHERE id_saison = %s
                ORDER BY priorite ASC NULLS LAST, id ASC
                """,
                (saison_id,),
            )
            ids = [int(row["id"]) for row in cur.fetchall()]

            idx = ids.index(param_remise_id)
            voisin = idx - 1 if direction == "haut" else idx + 1
            if voisin < 0 or voisin >= len(ids):
                return

            ids[idx], ids[voisin] = ids[voisin], ids[idx]

            for rang, pid in enumerate(ids, start=1):
                cur.execute(
                    """
                    UPDATE public.param_remises
                    SET priorite = %s,
                        date_modification = NOW()
                    WHERE id = %s
                    """,
                    (rang, pid),
                )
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