from decimal import Decimal, InvalidOperation
import psycopg
from db.connexion import get_connexion


class ReglementErreur(Exception):
    """Erreur métier liée aux modes de règlement et banques."""


def _parser_montant(montant: Decimal | float | int | str | None) -> Decimal:
    if isinstance(montant, Decimal):
        val = montant
    else:
        texte = (
            str(montant or "")
            .strip()
            .replace("€", "")
            .replace(" ", "")
            .replace(",", ".")
        )
        if not texte:
            raise ReglementErreur("Le montant est obligatoire.")
        try:
            val = Decimal(texte)
        except InvalidOperation as exc:
            raise ReglementErreur("Montant invalide.") from exc

    val = val.quantize(Decimal("0.01"))
    if val <= Decimal("0.00"):
        raise ReglementErreur("Le montant doit être supérieur à 0,00 €.")
    return val


def _normaliser_texte(valeur: str | None) -> str | None:
    texte = (valeur or "").strip()
    return texte or None


# --- MODES DE RÈGLEMENT ---


def lister_modes_reglement(actifs_uniquement: bool = True) -> list[dict]:
    sql = """
        SELECT id, libelle, actif, ordre_affichage
        FROM public.modes_reglement
    """
    if actifs_uniquement:
        sql += " WHERE actif = TRUE"
    sql += " ORDER BY ordre_affichage ASC, libelle ASC, id ASC"

    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            return cur.fetchall()


def creer_mode_reglement(
    libelle: str,
    actif: bool = True,
) -> int:
    lib_net = (libelle or "").strip()
    if not lib_net:
        raise ReglementErreur("Le libellé du mode de règlement est obligatoire.")

    try:
        with get_connexion() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT COALESCE(MAX(ordre_affichage), 0) + 1 AS prochain_ordre
                    FROM public.modes_reglement
                    """
                )
                prochain_ordre = int(cur.fetchone()["prochain_ordre"])

                cur.execute(
                    """
                    INSERT INTO public.modes_reglement (libelle, actif, ordre_affichage)
                    VALUES (%s, %s, %s)
                    RETURNING id
                    """,
                    (lib_net, bool(actif), prochain_ordre),
                )
                nouvel_id = int(cur.fetchone()["id"])
            conn.commit()
        return nouvel_id
    except psycopg.errors.UniqueViolation as exc:
        raise ReglementErreur("Ce mode de règlement existe déjà.") from exc


def modifier_mode_reglement(
    mode_id: int,
    libelle: str,
    actif: bool = True,
) -> None:
    lib_net = (libelle or "").strip()
    if not lib_net:
        raise ReglementErreur("Le libellé du mode de règlement est obligatoire.")

    sql = """
        UPDATE public.modes_reglement
        SET libelle = %s,
            actif = %s
        WHERE id = %s
    """
    try:
        with get_connexion() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (lib_net, bool(actif), mode_id))
                if cur.rowcount == 0:
                    raise ReglementErreur("Mode de règlement introuvable.")
            conn.commit()
    except psycopg.errors.UniqueViolation as exc:
        raise ReglementErreur("Ce mode de règlement existe déjà.") from exc


def deplacer_mode_reglement(mode_id: int, direction: str) -> None:
    if direction not in ("haut", "bas"):
        raise ReglementErreur("Direction de déplacement invalide.")

    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id
                FROM public.modes_reglement
                ORDER BY ordre_affichage ASC, libelle ASC, id ASC
                """
            )
            ids = [int(row["id"]) for row in cur.fetchall()]

            if mode_id not in ids:
                raise ReglementErreur("Mode de règlement introuvable.")

            idx = ids.index(mode_id)
            cible = idx - 1 if direction == "haut" else idx + 1
            if cible < 0 or cible >= len(ids):
                return

            ids[idx], ids[cible] = ids[cible], ids[idx]

            for position, mid in enumerate(ids, start=1):
                cur.execute(
                    """
                    UPDATE public.modes_reglement
                    SET ordre_affichage = %s
                    WHERE id = %s
                    """,
                    (position, mid),
                )
        conn.commit()


def supprimer_mode_reglement(mode_id: int) -> None:
    try:
        with get_connexion() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "DELETE FROM public.modes_reglement WHERE id = %s",
                    (mode_id,),
                )
                if cur.rowcount == 0:
                    raise ReglementErreur("Mode de règlement introuvable.")
            conn.commit()
    except psycopg.errors.ForeignKeyViolation as exc:
        raise ReglementErreur(
            "Suppression impossible : ce mode est déjà utilisé par au moins un mouvement. Vous pouvez le passer en « Inactif »."
        ) from exc


# --- BANQUES ---


def lister_banques(actifs_uniquement: bool = True) -> list[dict]:
    sql = """
        SELECT id, nom, actif, ordre_affichage
        FROM public.banques
    """
    if actifs_uniquement:
        sql += " WHERE actif = TRUE"
    sql += " ORDER BY ordre_affichage ASC, nom ASC, id ASC"

    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            return cur.fetchall()


def creer_banque(
    nom: str,
    actif: bool = True,
) -> int:
    nom_net = (nom or "").strip()
    if not nom_net:
        raise ReglementErreur("Le nom de la banque est obligatoire.")

    try:
        with get_connexion() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT COALESCE(MAX(ordre_affichage), 0) + 1 AS prochain_ordre
                    FROM public.banques
                    """
                )
                prochain_ordre = int(cur.fetchone()["prochain_ordre"])

                cur.execute(
                    """
                    INSERT INTO public.banques (nom, actif, ordre_affichage)
                    VALUES (%s, %s, %s)
                    RETURNING id
                    """,
                    (nom_net, bool(actif), prochain_ordre),
                )
                nouvel_id = int(cur.fetchone()["id"])
            conn.commit()
        return nouvel_id
    except psycopg.errors.UniqueViolation as exc:
        raise ReglementErreur("Cette banque existe déjà.") from exc


def modifier_banque(
    banque_id: int,
    nom: str,
    actif: bool = True,
) -> None:
    nom_net = (nom or "").strip()
    if not nom_net:
        raise ReglementErreur("Le nom de la banque est obligatoire.")

    sql = """
        UPDATE public.banques
        SET nom = %s,
            actif = %s
        WHERE id = %s
    """
    try:
        with get_connexion() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, (nom_net, bool(actif), banque_id))
                if cur.rowcount == 0:
                    raise ReglementErreur("Banque introuvable.")
            conn.commit()
    except psycopg.errors.UniqueViolation as exc:
        raise ReglementErreur("Cette banque existe déjà.") from exc


def deplacer_banque(banque_id: int, direction: str) -> None:
    if direction not in ("haut", "bas"):
        raise ReglementErreur("Direction de déplacement invalide.")

    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id
                FROM public.banques
                ORDER BY ordre_affichage ASC, nom ASC, id ASC
                """
            )
            ids = [int(row["id"]) for row in cur.fetchall()]

            if banque_id not in ids:
                raise ReglementErreur("Banque introuvable.")

            idx = ids.index(banque_id)
            cible = idx - 1 if direction == "haut" else idx + 1
            if cible < 0 or cible >= len(ids):
                return

            ids[idx], ids[cible] = ids[cible], ids[idx]

            for position, bid in enumerate(ids, start=1):
                cur.execute(
                    """
                    UPDATE public.banques
                    SET ordre_affichage = %s
                    WHERE id = %s
                    """,
                    (position, bid),
                )
        conn.commit()


def supprimer_banque(banque_id: int) -> None:
    try:
        with get_connexion() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "DELETE FROM public.banques WHERE id = %s",
                    (banque_id,),
                )
                if cur.rowcount == 0:
                    raise ReglementErreur("Banque introuvable.")
            conn.commit()
    except psycopg.errors.ForeignKeyViolation as exc:
        raise ReglementErreur(
            "Suppression impossible : cette banque est déjà utilisée par au moins un mouvement. Vous pouvez la passer en « Inactif »."
        ) from exc
