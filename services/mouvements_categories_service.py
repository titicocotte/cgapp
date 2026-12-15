import psycopg
from db.connexion import get_connexion


class MouvementCategorieErreur(Exception):
    """Erreur métier liée aux catégories de mouvements."""


def _normaliser_sens(sens: int | str | None) -> int | None:
    if sens is None or str(sens).strip() == "":
        return None
    val = int(sens)
    if val not in (1, -1):
        raise MouvementCategorieErreur(
            "Le sens de la catégorie doit être 1 (recette), -1 (dépense) ou vide (les deux)."
        )
    return val


def lister_categories_mouvements(
    actifs_uniquement: bool = True,
    sens: int | None = None,
) -> list[dict]:
    sql = """
        SELECT id, nom, sens, actif, ordre_affichage
        FROM public.mouvements_categories
    """
    conditions: list[str] = []
    params: list[object] = []

    if actifs_uniquement:
        conditions.append("actif = TRUE")

    if sens is not None:
        sens_val = _normaliser_sens(sens)
        conditions.append("(sens = %s OR sens IS NULL)")
        params.append(sens_val)

    if conditions:
        sql += " WHERE " + " AND ".join(conditions)

    sql += " ORDER BY ordre_affichage ASC, nom ASC, id ASC"

    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()


def creer_categorie_mouvement(
    nom: str,
    sens: int | str | None = None,
    actif: bool = True,
) -> int:
    nom_net = (nom or "").strip()
    if not nom_net:
        raise MouvementCategorieErreur("Le nom de la catégorie est obligatoire.")

    sens_val = _normaliser_sens(sens)

    try:
        with get_connexion() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT COALESCE(MAX(ordre_affichage), 0) + 1 AS prochain_ordre
                    FROM public.mouvements_categories
                    """
                )
                prochain_ordre = int(cur.fetchone()["prochain_ordre"])

                cur.execute(
                    """
                    INSERT INTO public.mouvements_categories (
                        nom, sens, actif, ordre_affichage
                    )
                    VALUES (%s, %s, %s, %s)
                    RETURNING id
                    """,
                    (nom_net, sens_val, bool(actif), prochain_ordre),
                )
                nouvel_id = int(cur.fetchone()["id"])
            conn.commit()
        return nouvel_id
    except psycopg.errors.UniqueViolation as exc:
        raise MouvementCategorieErreur("Cette catégorie existe déjà.") from exc


def modifier_categorie_mouvement(
    categorie_id: int,
    nom: str,
    sens: int | str | None = None,
    actif: bool = True,
) -> None:
    nom_net = (nom or "").strip()
    if not nom_net:
        raise MouvementCategorieErreur("Le nom de la catégorie est obligatoire.")

    sens_val = _normaliser_sens(sens)

    sql = """
        UPDATE public.mouvements_categories
        SET nom = %s,
            sens = %s,
            actif = %s
        WHERE id = %s
    """
    try:
        with get_connexion() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (nom_net, sens_val, bool(actif), categorie_id))
                if cur.rowcount == 0:
                    raise MouvementCategorieErreur("Catégorie introuvable.")
            conn.commit()
    except psycopg.errors.UniqueViolation as exc:
        raise MouvementCategorieErreur("Cette catégorie existe déjà.") from exc


def deplacer_categorie_mouvement(categorie_id: int, direction: str) -> None:
    if direction not in ("haut", "bas"):
        raise MouvementCategorieErreur("Direction de déplacement invalide.")

    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id
                FROM public.mouvements_categories
                ORDER BY ordre_affichage ASC, nom ASC, id ASC
                """
            )
            ids = [int(row["id"]) for row in cur.fetchall()]

            if categorie_id not in ids:
                raise MouvementCategorieErreur("Catégorie introuvable.")

            idx = ids.index(categorie_id)
            cible = idx - 1 if direction == "haut" else idx + 1
            if cible < 0 or cible >= len(ids):
                return

            ids[idx], ids[cible] = ids[cible], ids[idx]

            for position, cid in enumerate(ids, start=1):
                cur.execute(
                    """
                    UPDATE public.mouvements_categories
                    SET ordre_affichage = %s
                    WHERE id = %s
                    """,
                    (position, cid),
                )
        conn.commit()


def supprimer_categorie_mouvement(categorie_id: int) -> None:
    try:
        with get_connexion() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT COUNT(*) AS nb
                    FROM public.mouvements
                    WHERE id_categorie = %s
                    """,
                    (categorie_id,),
                )
                if int(cur.fetchone()["nb"]) > 0:
                    raise MouvementCategorieErreur(
                        "Suppression impossible : cette catégorie est utilisée par au moins un mouvement. Vous pouvez la passer en « Inactif »."
                    )

                cur.execute(
                    "DELETE FROM public.mouvements_categories WHERE id = %s",
                    (categorie_id,),
                )
                if cur.rowcount == 0:
                    raise MouvementCategorieErreur("Catégorie introuvable.")
            conn.commit()
    except psycopg.errors.ForeignKeyViolation as exc:
        raise MouvementCategorieErreur(
            "Suppression impossible : cette catégorie est utilisée par au moins un mouvement. Vous pouvez la passer en « Inactif »."
        ) from exc