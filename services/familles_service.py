from collections import defaultdict
from datetime import date
from decimal import Decimal
import psycopg
from db.connexion import get_connexion


class FamilleErreur(Exception):
    pass


# --- FAMILLES ---


def _libelle_famille(ligne: dict) -> str:
    parties = [
        p
        for p in (ligne.get("civilite"), ligne.get("nom"), ligne.get("prenom"))
        if p
    ]
    return " ".join(parties) if parties else ligne["nom"]


def lister_familles(recherche: str = "") -> list[dict]:
    terme = (recherche or "").strip()
    if not terme:
        sql = """
            SELECT
                f.id,
                f.civilite,
                f.nom,
                f.prenom,
                f.adresse,
                f.complement_adresse,
                f.code_postal,
                f.ville,
                f.telephone,
                f.email,
                f.notes,
                COUNT(m.id) AS nb_membres
            FROM public.familles f
            LEFT JOIN public.membres m ON m.id_famille = f.id
            GROUP BY f.id
            ORDER BY f.nom ASC, f.prenom ASC NULLS LAST, f.id ASC
        """
        params = ()
    else:
        motif = f"%{terme}%"
        sql = """
            SELECT
                f.id,
                f.civilite,
                f.nom,
                f.prenom,
                f.adresse,
                f.complement_adresse,
                f.code_postal,
                f.ville,
                f.telephone,
                f.email,
                f.notes,
                COUNT(m.id) AS nb_membres
            FROM public.familles f
            LEFT JOIN public.membres m ON m.id_famille = f.id
            WHERE f.nom ILIKE %s
               OR COALESCE(f.prenom, '') ILIKE %s
               OR COALESCE(f.ville, '') ILIKE %s
               OR COALESCE(f.email, '') ILIKE %s
               OR COALESCE(f.telephone, '') ILIKE %s
               OR EXISTS (
                   SELECT 1
                   FROM public.membres m2
                   WHERE m2.id_famille = f.id
                     AND (
                         m2.nom ILIKE %s
                         OR m2.prenom ILIKE %s
                         OR COALESCE(m2.representant, '') ILIKE %s
                         OR COALESCE(m2.telephone_1, '') ILIKE %s
                         OR COALESCE(m2.telephone_2, '') ILIKE %s
                         OR COALESCE(m2.email, '') ILIKE %s
                     )
               )
            GROUP BY f.id
            ORDER BY f.nom ASC, f.prenom ASC NULLS LAST, f.id ASC
        """
        params = (motif,) * 11

    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            lignes = cur.fetchall()
            for ligne in lignes:
                ligne["libelle"] = _libelle_famille(ligne)
            return lignes


def lister_familles_avec_membres(recherche: str = "") -> list[dict]:
    familles = lister_familles(recherche)
    if not familles:
        return []

    ids_familles = [f["id"] for f in familles]
    membres_par_famille: dict[int, list[dict]] = defaultdict(list)

    sql = """
        SELECT
            id,
            id_famille,
            civilite,
            nom,
            prenom,
            date_naissance,
            representant,
            telephone_1,
            telephone_2,
            email,
            personne_prevenir,
            tel_prevenir_1,
            tel_prevenir_2,
            tel_prevenir_3,
            notes
        FROM public.membres
        WHERE id_famille = ANY(%s)
        ORDER BY date_naissance ASC NULLS LAST, prenom ASC, id ASC
    """
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (ids_familles,))
            for m in cur.fetchall():
                membres_par_famille[m["id_famille"]].append(m)

    for f in familles:
        f["membres"] = membres_par_famille.get(f["id"], [])
        f["nb_membres"] = len(f["membres"])

    return familles


def get_famille(famille_id: int) -> dict | None:
    sql = """
        SELECT
            id,
            civilite,
            nom,
            prenom,
            adresse,
            complement_adresse,
            code_postal,
            ville,
            telephone,
            email,
            notes
        FROM public.familles
        WHERE id = %s
    """
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (famille_id,))
            ligne = cur.fetchone()
            if ligne:
                ligne["libelle"] = _libelle_famille(ligne)
            return ligne


def creer_famille(
    nom: str,
    civilite: str | None = None,
    prenom: str | None = None,
    adresse: str | None = None,
    complement_adresse: str | None = None,
    code_postal: str | None = None,
    ville: str | None = None,
    telephone: str | None = None,
    email: str | None = None,
    notes: str | None = None,
) -> int:
    sql = """
        INSERT INTO public.familles (
            civilite,
            nom,
            prenom,
            adresse,
            complement_adresse,
            code_postal,
            ville,
            telephone,
            email,
            notes
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING id
    """
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(
                sql,
                (
                    civilite if civilite in ("M.", "Mme", "Famille") else None,
                    nom.strip().upper(),
                    (prenom or "").strip().title() or None,
                    (adresse or "").strip() or None,
                    (complement_adresse or "").strip() or None,
                    (code_postal or "").strip() or None,
                    (ville or "").strip().upper() or None,
                    (telephone or "").strip() or None,
                    (email or "").strip() or None,
                    (notes or "").strip() or None,
                ),
            )
            nouvel_id = cur.fetchone()["id"]
        conn.commit()
    return nouvel_id


def modifier_famille(
    famille_id: int,
    nom: str,
    civilite: str | None = None,
    prenom: str | None = None,
    adresse: str | None = None,
    complement_adresse: str | None = None,
    code_postal: str | None = None,
    ville: str | None = None,
    telephone: str | None = None,
    email: str | None = None,
    notes: str | None = None,
) -> None:
    sql = """
        UPDATE public.familles
        SET civilite = %s,
            nom = %s,
            prenom = %s,
            adresse = %s,
            complement_adresse = %s,
            code_postal = %s,
            ville = %s,
            telephone = %s,
            email = %s,
            notes = %s
        WHERE id = %s
    """
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(
                sql,
                (
                    civilite if civilite in ("M.", "Mme", "Famille") else None,
                    nom.strip().upper(),
                    (prenom or "").strip().title() or None,
                    (adresse or "").strip() or None,
                    (complement_adresse or "").strip() or None,
                    (code_postal or "").strip() or None,
                    (ville or "").strip().upper() or None,
                    (telephone or "").strip() or None,
                    (email or "").strip() or None,
                    (notes or "").strip() or None,
                    famille_id,
                ),
            )
        conn.commit()


def supprimer_famille(famille_id: int) -> None:
    try:
        with get_connexion() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM public.familles WHERE id = %s", (famille_id,))
            conn.commit()
    except psycopg.errors.ForeignKeyViolation as exc:
        raise FamilleErreur(
            "Suppression impossible : supprimez d'abord les membres rattachés à cette famille."
        ) from exc


# --- MEMBRES ---


def lister_membres_famille(famille_id: int) -> list[dict]:
    sql = """
        SELECT
            id,
            id_famille,
            civilite,
            nom,
            prenom,
            date_naissance,
            representant,
            telephone_1,
            telephone_2,
            email,
            personne_prevenir,
            tel_prevenir_1,
            tel_prevenir_2,
            tel_prevenir_3,
            notes
        FROM public.membres
        WHERE id_famille = %s
        ORDER BY date_naissance ASC NULLS LAST, prenom ASC, id ASC
    """
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (famille_id,))
            return cur.fetchall()


def creer_membre(
    id_famille: int,
    nom: str,
    prenom: str,
    civilite: str | None = None,
    date_naissance: date | None = None,
    representant: str | None = None,
    telephone_1: str | None = None,
    telephone_2: str | None = None,
    email: str | None = None,
    personne_prevenir: str | None = None,
    tel_prevenir_1: str | None = None,
    tel_prevenir_2: str | None = None,
    tel_prevenir_3: str | None = None,
    notes: str | None = None,
) -> int:
    sql = """
        INSERT INTO public.membres (
            id_famille,
            civilite,
            nom,
            prenom,
            date_naissance,
            representant,
            telephone_1,
            telephone_2,
            email,
            personne_prevenir,
            tel_prevenir_1,
            tel_prevenir_2,
            tel_prevenir_3,
            notes
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING id
    """
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(
                sql,
                (
                    id_famille,
                    civilite if civilite in ("M.", "Mme") else None,
                    nom.strip().upper(),
                    prenom.strip().title(),
                    date_naissance,
                    (representant or "").strip() or None,
                    (telephone_1 or "").strip() or None,
                    (telephone_2 or "").strip() or None,
                    (email or "").strip() or None,
                    (personne_prevenir or "").strip() or None,
                    (tel_prevenir_1 or "").strip() or None,
                    (tel_prevenir_2 or "").strip() or None,
                    (tel_prevenir_3 or "").strip() or None,
                    (notes or "").strip() or None,
                ),
            )
            nouvel_id = cur.fetchone()["id"]
        conn.commit()
    return nouvel_id


def modifier_membre(
    membre_id: int,
    nom: str,
    prenom: str,
    civilite: str | None = None,
    date_naissance: date | None = None,
    representant: str | None = None,
    telephone_1: str | None = None,
    telephone_2: str | None = None,
    email: str | None = None,
    personne_prevenir: str | None = None,
    tel_prevenir_1: str | None = None,
    tel_prevenir_2: str | None = None,
    tel_prevenir_3: str | None = None,
    notes: str | None = None,
) -> None:
    sql = """
        UPDATE public.membres
        SET civilite = %s,
            nom = %s,
            prenom = %s,
            date_naissance = %s,
            representant = %s,
            telephone_1 = %s,
            telephone_2 = %s,
            email = %s,
            personne_prevenir = %s,
            tel_prevenir_1 = %s,
            tel_prevenir_2 = %s,
            tel_prevenir_3 = %s,
            notes = %s
        WHERE id = %s
    """
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(
                sql,
                (
                    civilite if civilite in ("M.", "Mme") else None,
                    nom.strip().upper(),
                    prenom.strip().title(),
                    date_naissance,
                    (representant or "").strip() or None,
                    (telephone_1 or "").strip() or None,
                    (telephone_2 or "").strip() or None,
                    (email or "").strip() or None,
                    (personne_prevenir or "").strip() or None,
                    (tel_prevenir_1 or "").strip() or None,
                    (tel_prevenir_2 or "").strip() or None,
                    (tel_prevenir_3 or "").strip() or None,
                    (notes or "").strip() or None,
                    membre_id,
                ),
            )
        conn.commit()


def detacher_membre_vers_nouvelle_famille(
    membre_id: int,
    nom_famille: str,
    civilite_famille: str | None = None,
    prenom_famille: str | None = None,
    adresse: str | None = None,
    complement_adresse: str | None = None,
    code_postal: str | None = None,
    ville: str | None = None,
    telephone: str | None = None,
    email: str | None = None,
    notes_famille: str | None = None,
) -> int:
    """Crée une nouvelle famille et y rattache le membre existant en conservant son historique."""
    nom_net = (nom_famille or "").strip().upper()
    if not nom_net:
        raise FamilleErreur("Le nom de la nouvelle famille est obligatoire.")

    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT m.id, m.id_famille, m.prenom, m.nom, m.notes,
                       f.nom AS nom_ancienne_famille, f.prenom AS prenom_ancienne_famille
                FROM public.membres m
                LEFT JOIN public.familles f ON f.id = m.id_famille
                WHERE m.id = %s
                FOR UPDATE OF m
                """,
                (int(membre_id),),
            )
            membre = cur.fetchone()
            if membre is None:
                raise FamilleErreur("Membre introuvable.")

            ancienne_fam_lib = " ".join(
                p
                for p in (
                    membre.get("nom_ancienne_famille"),
                    membre.get("prenom_ancienne_famille"),
                )
                if p
            )
            mention_hist = (
                f"Précédemment rattaché à la famille « {ancienne_fam_lib} »."
                if ancienne_fam_lib
                else None
            )

            notes_fam_net = (notes_famille or "").strip()
            if mention_hist and mention_hist.lower() not in notes_fam_net.lower():
                notes_fam_net = (
                    f"{notes_fam_net}\n{mention_hist}".strip()
                    if notes_fam_net
                    else mention_hist
                )

            cur.execute(
                """
                INSERT INTO public.familles (
                    civilite,
                    nom,
                    prenom,
                    adresse,
                    complement_adresse,
                    code_postal,
                    ville,
                    telephone,
                    email,
                    notes
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    civilite_famille
                    if civilite_famille in ("M.", "Mme", "Famille")
                    else None,
                    nom_net,
                    (prenom_famille or "").strip().title() or None,
                    (adresse or "").strip() or None,
                    (complement_adresse or "").strip() or None,
                    (code_postal or "").strip() or None,
                    (ville or "").strip().upper() or None,
                    (telephone or "").strip() or None,
                    (email or "").strip() or None,
                    notes_fam_net or None,
                ),
            )
            nouvelle_famille_id = int(cur.fetchone()["id"])

            notes_membre_net = (membre.get("notes") or "").strip()
            if mention_hist and mention_hist.lower() not in notes_membre_net.lower():
                notes_membre_net = (
                    f"{notes_membre_net}\n{mention_hist}".strip()
                    if notes_membre_net
                    else mention_hist
                )

            cur.execute(
                """
                UPDATE public.membres
                SET id_famille = %s,
                    notes = %s
                WHERE id = %s
                """,
                (nouvelle_famille_id, notes_membre_net or None, int(membre_id)),
            )
        conn.commit()

    return nouvelle_famille_id


def supprimer_membre(membre_id: int) -> None:
    try:
        with get_connexion() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM public.membres WHERE id = %s", (membre_id,))
            conn.commit()
    except psycopg.errors.ForeignKeyViolation as exc:
        raise FamilleErreur(
            "Suppression impossible : ce membre possède déjà des inscriptions."
        ) from exc


def get_bilan_financier_famille(famille_id: int, saison_id: int | None) -> dict:
    """Calcule le bilan saisonnier d'une famille, remises déduites."""
    if saison_id is None:
        return {
            "total_adhesions": Decimal("0.00"),
            "total_activites": Decimal("0.00"),
            "total_remises": Decimal("0.00"),
            "total_general": Decimal("0.00"),
        }

    sql = """
        SELECT
            COALESCE((
                SELECT SUM(a.tarif_applique)
                FROM public.adhesions a
                JOIN public.membres m ON m.id = a.id_membre
                WHERE m.id_famille = %s
                  AND a.id_saison = %s
            ), 0.00) AS total_adhesions,
            COALESCE((
                SELECT SUM(i.tarif_applique)
                FROM public.inscriptions i
                JOIN public.membres m ON m.id = i.id_membre
                WHERE m.id_famille = %s
                  AND i.id_saison = %s
            ), 0.00) AS total_activites,
            COALESCE((
                SELECT SUM(r.montant_remise)
                FROM public.remises r
                WHERE r.id_famille = %s
                  AND r.id_saison = %s
            ), 0.00) AS total_remises
    """
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(
                sql,
                (famille_id, saison_id, famille_id, saison_id, famille_id, saison_id),
            )
            ligne = cur.fetchone()

    total_adh = Decimal(str(ligne["total_adhesions"] or "0.00")).quantize(Decimal("0.01"))
    total_act = Decimal(str(ligne["total_activites"] or "0.00")).quantize(Decimal("0.01"))
    total_remises = Decimal(str(ligne["total_remises"] or "0.00")).quantize(Decimal("0.01"))
    return {
        "total_adhesions": total_adh,
        "total_activites": total_act,
        "total_remises": total_remises,
        "total_general": total_adh + total_act - total_remises,
    }