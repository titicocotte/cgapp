from pathlib import Path
from typing import Any
from db.connexion import get_connexion

RACINE_PROJET = Path(__file__).resolve().parent.parent
DOSSIER_ASSETS_ASSOC = RACINE_PROJET / "assets" / "association"
SOUS_DOSSIER_RELATIF = Path("assets/association")


class AssociationErreur(Exception):
    """Erreur métier liée aux informations de l'association."""


def resoudre_chemin_logo(logo_path: str | None) -> Path | None:
    if not logo_path:
        return None
    chemin = Path(logo_path)
    if not chemin.is_absolute():
        chemin = RACINE_PROJET / chemin
    return chemin.resolve()


def get_infos_association() -> dict[str, Any]:
    sql = """
        SELECT
            id,
            nom,
            adresse,
            code_postal,
            ville,
            telephone,
            email,
            logo_path
        FROM public.association_infos
        WHERE id = 1
    """
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            row = cur.fetchone()
            if row:
                return dict(row)

    return {
        "id": 1,
        "nom": "Association",
        "adresse": None,
        "code_postal": None,
        "ville": None,
        "telephone": None,
        "email": None,
        "logo_path": None,
    }


def enregistrer_logo_association(nom_fichier: str, contenu: bytes) -> str:
    if not contenu:
        raise AssociationErreur("Le fichier logo est vide.")

    ext = Path(nom_fichier or "logo.png").suffix.lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp"):
        raise AssociationErreur(
            "Format de logo non supporté (utilisez PNG, JPG ou WEBP)."
        )

    DOSSIER_ASSETS_ASSOC.mkdir(parents=True, exist_ok=True)

    for ancien in DOSSIER_ASSETS_ASSOC.glob("logo_association.*"):
        try:
            ancien.unlink()
        except OSError:
            pass

    nom_cible = f"logo_association{ext}"
    cible_absolue = DOSSIER_ASSETS_ASSOC / nom_cible
    cible_absolue.write_bytes(contenu)

    # Référence relative à la racine du projet enregistrée en base
    return (SOUS_DOSSIER_RELATIF / nom_cible).as_posix()


def supprimer_logo_association(logo_path: str | None = None) -> None:
    cible = resoudre_chemin_logo(logo_path)
    if cible and cible.exists():
        try:
            cible.unlink()
        except OSError:
            pass

    if DOSSIER_ASSETS_ASSOC.exists():
        for fichier in DOSSIER_ASSETS_ASSOC.glob("logo_association.*"):
            try:
                fichier.unlink()
            except OSError:
                pass


def modifier_infos_association(
    nom: str,
    adresse: str | None = None,
    code_postal: str | None = None,
    ville: str | None = None,
    telephone: str | None = None,
    email: str | None = None,
    logo_path: str | None = None,
) -> None:
    nom_net = (nom or "").strip()
    if not nom_net:
        raise AssociationErreur("Le nom de l'association est obligatoire.")

    sql = """
        INSERT INTO public.association_infos (
            id,
            nom,
            adresse,
            code_postal,
            ville,
            telephone,
            email,
            logo_path,
            updated_at
        )
        VALUES (1, %s, %s, %s, %s, %s, %s, %s, NOW())
        ON CONFLICT (id) DO UPDATE SET
            nom = EXCLUDED.nom,
            adresse = EXCLUDED.adresse,
            code_postal = EXCLUDED.code_postal,
            ville = EXCLUDED.ville,
            telephone = EXCLUDED.telephone,
            email = EXCLUDED.email,
            logo_path = EXCLUDED.logo_path,
            updated_at = NOW()
    """
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(
                sql,
                (
                    nom_net,
                    (adresse or "").strip() or None,
                    (code_postal or "").strip() or None,
                    (ville or "").strip() or None,
                    (telephone or "").strip() or None,
                    (email or "").strip() or None,
                    (logo_path or "").strip() or None,
                ),
            )
        conn.commit()