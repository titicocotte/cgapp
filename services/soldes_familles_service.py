from decimal import Decimal
from db.connexion import get_connexion


def lister_soldes_familles(
    saison_id: int | None,
    recherche: str | None = None,
    filtre_solde: str = "a_regler",
) -> list[dict]:
    if saison_id is None:
        return []

    sql = """
        WITH adh_par_famille AS (
            SELECT
                m.id_famille,
                COALESCE(SUM(a.tarif_applique), 0.00) AS total_adhesions
            FROM public.adhesions a
            JOIN public.membres m ON m.id = a.id_membre
            WHERE a.id_saison = %s
            GROUP BY m.id_famille
        ),
        insc_par_famille AS (
            SELECT
                m.id_famille,
                COALESCE(SUM(i.tarif_applique), 0.00) AS total_activites
            FROM public.inscriptions i
            JOIN public.membres m ON m.id = i.id_membre
            WHERE i.id_saison = %s
            GROUP BY m.id_famille
        ),
        rem_par_famille AS (
            SELECT
                id_famille,
                COALESCE(SUM(montant_remise), 0.00) AS total_remises
            FROM public.remises
            WHERE id_saison = %s
            GROUP BY id_famille
        ),
        reg_par_famille AS (
            SELECT
                id_famille,
                COALESCE(SUM(montant), 0.00) AS total_regle,
                COALESCE(
                    SUM(CASE WHEN COALESCE(encaisse, FALSE) = FALSE THEN montant ELSE 0.00 END),
                    0.00
                ) AS en_attente_encaissement
            FROM public.mouvements
            WHERE id_saison = %s
              AND sens = 1
              AND id_famille IS NOT NULL
            GROUP BY id_famille
        ),
        bilan AS (
            SELECT
                f.id AS famille_id,
                f.civilite,
                f.nom,
                f.prenom,
                f.telephone,
                f.email,
                COALESCE(adh.total_adhesions, 0.00) AS total_adhesions,
                COALESCE(insc.total_activites, 0.00) AS total_activites,
                COALESCE(rem.total_remises, 0.00) AS total_remises,
                GREATEST(
                    COALESCE(adh.total_adhesions, 0.00)
                    + COALESCE(insc.total_activites, 0.00)
                    - COALESCE(rem.total_remises, 0.00),
                    0.00
                ) AS total_du,
                COALESCE(reg.total_regle, 0.00) AS total_regle,
                COALESCE(reg.en_attente_encaissement, 0.00) AS en_attente_encaissement,
                (
                    GREATEST(
                        COALESCE(adh.total_adhesions, 0.00)
                        + COALESCE(insc.total_activites, 0.00)
                        - COALESCE(rem.total_remises, 0.00),
                        0.00
                    ) - COALESCE(reg.total_regle, 0.00)
                ) AS reste_a_regler
            FROM public.familles f
            LEFT JOIN adh_par_famille adh ON adh.id_famille = f.id
            LEFT JOIN insc_par_famille insc ON insc.id_famille = f.id
            LEFT JOIN rem_par_famille rem ON rem.id_famille = f.id
            LEFT JOIN reg_par_famille reg ON reg.id_famille = f.id
            WHERE (
                COALESCE(adh.total_adhesions, 0.00) > 0
                OR COALESCE(insc.total_activites, 0.00) > 0
                OR COALESCE(rem.total_remises, 0.00) > 0
                OR COALESCE(reg.total_regle, 0.00) > 0
            )
        )
        SELECT *
        FROM bilan
        ORDER BY LOWER(nom) ASC NULLS LAST, LOWER(prenom) ASC NULLS LAST, famille_id ASC
    """

    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (saison_id, saison_id, saison_id, saison_id))
            lignes = cur.fetchall()

    texte_rech = (recherche or "").strip().lower()
    resultat: list[dict] = []

    for l in lignes:
        reste = Decimal(str(l.get("reste_a_regler", "0.00"))).quantize(Decimal("0.01"))
        attente = Decimal(str(l.get("en_attente_encaissement", "0.00"))).quantize(
            Decimal("0.01")
        )

        if filtre_solde == "a_regler" and reste <= Decimal("0.00"):
            continue
        if filtre_solde == "avoir" and reste >= Decimal("0.00"):
            continue
        if filtre_solde == "en_attente" and attente <= Decimal("0.00"):
            continue

        if texte_rech:
            libelle_rech = " ".join(
                part
                for part in (
                    l.get("nom"),
                    l.get("prenom"),
                    l.get("email"),
                    l.get("telephone"),
                )
                if part
            ).lower()
            if texte_rech not in libelle_rech:
                continue

        resultat.append(l)

    return resultat
