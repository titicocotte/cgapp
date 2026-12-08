from decimal import Decimal, InvalidOperation
from psycopg.rows import dict_row
from db.connexion import get_connexion


class AdhesionErreur(Exception):
    """Erreur métier liée aux adhésions."""


def _formater_libelle_saison(row: dict) -> str:
    for cle in ("libelle", "nom", "titre", "annee"):
        val = row.get(cle)
        if val is not None and str(val).strip():
            return str(val).strip()
    return f"Saison #{row['id']}"


def lister_saisons() -> list[dict]:
    with get_connexion() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT * FROM public.saisons ORDER BY id DESC")
            rows = cur.fetchall()

    saisons: list[dict] = []
    for r in rows:
        item = dict(r)
        item["libelle_affichage"] = _formater_libelle_saison(item)
        saisons.append(item)
    return saisons


def get_saison_courante(saisons: list[dict] | None = None) -> dict | None:
    """Retourne la saison courante (colonne est_active = True) ou la première de la liste.

    La colonne de référence dans la table saisons est est_active. Les noms
    obsolètes active et courante ne sont plus testés pour éviter toute incohérence.
    """
    liste = saisons if saisons is not None else lister_saisons()
    if not liste:
        return None
    for s in liste:
        if s.get("est_active") is True:
            return s
    return liste[0]


def lister_ids_adherents_saison(saison_id: int | None) -> set[int]:
    if saison_id is None:
        return set()
    with get_connexion() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                SELECT DISTINCT id_membre
                FROM public.adhesions
                WHERE id_saison = %s
                """,
                (saison_id,),
            )
            rows = cur.fetchall()
    return {int(r["id_membre"]) for r in rows if r.get("id_membre") is not None}

def get_adhesion_membre(membre_id: int, saison_id: int) -> dict | None:
    with get_connexion() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(
                """
                SELECT
                    id,
                    id_membre,
                    id_saison,
                    b_certificat,
                    tarif_applique,
                    date_creation,
                    date_modification
                FROM public.adhesions
                WHERE id_membre = %s
                  AND id_saison = %s
                """,
                (membre_id, saison_id),
            )
            row = cur.fetchone()
    return dict(row) if row else None


def enregistrer_adhesion(
    adhesion_id: int | None,
    membre_id: int,
    saison_id: int,
    b_certificat: bool,
    tarif_applique: Decimal | float | str,
) -> int:
    try:
        tarif_val = Decimal(str(tarif_applique).replace(",", ".").strip())
    except (InvalidOperation, AttributeError) as exc:
        raise AdhesionErreur("Le tarif saisi n'est pas un montant valide.") from exc

    if tarif_val < Decimal("0.00"):
        raise AdhesionErreur("Le tarif ne peut pas être négatif.")

    cert_val = bool(b_certificat)

    with get_connexion() as conn:
        with conn.cursor() as cur:
            if adhesion_id is None:
                cur.execute(
                    """
                    SELECT id
                    FROM public.adhesions
                    WHERE id_membre = %s
                      AND id_saison = %s
                    """,
                    (membre_id, saison_id),
                )
                existant = cur.fetchone()
                if existant is not None:
                    raise AdhesionErreur(
                        "Ce membre possède déjà une adhésion pour cette saison."
                    )

                cur.execute(
                    """
                    INSERT INTO public.adhesions (
                        id_membre,
                        id_saison,
                        b_certificat,
                        tarif_applique
                    )
                    VALUES (%s, %s, %s, %s)
                    RETURNING id
                    """,
                    (membre_id, saison_id, cert_val, tarif_val),
                )
                nouvel_id = cur.fetchone()["id"]
                return int(nouvel_id)

            cur.execute(
                """
                UPDATE public.adhesions
                SET
                    id_saison = %s,
                    b_certificat = %s,
                    tarif_applique = %s
                WHERE id = %s
                  AND id_membre = %s
                """,
                (saison_id, cert_val, tarif_val, adhesion_id, membre_id),
            )
            return int(adhesion_id)


def supprimer_adhesion(adhesion_id: int) -> None:
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM public.adhesions WHERE id = %s",
                (adhesion_id,),
            )