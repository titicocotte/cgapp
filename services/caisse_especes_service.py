from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from db.connexion import get_connexion

CENTIMES = Decimal("0.01")

COUPURES_EURO: list[tuple[str, Decimal]] = [
    ("billet", Decimal("200.00")),
    ("billet", Decimal("100.00")),
    ("billet", Decimal("50.00")),
    ("billet", Decimal("20.00")),
    ("billet", Decimal("10.00")),
    ("billet", Decimal("5.00")),
    ("piece", Decimal("2.00")),
    ("piece", Decimal("1.00")),
    ("piece", Decimal("0.50")),
    ("piece", Decimal("0.20")),
    ("piece", Decimal("0.10")),
    ("piece", Decimal("0.05")),
    ("piece", Decimal("0.02")),
    ("piece", Decimal("0.01")),
]


class CaisseEspecesErreur(Exception):
    """Erreur métier liée à la caisse espèces."""


def _arrondir_eur(valeur: Decimal | float | int | None) -> Decimal:
    if valeur is None:
        return Decimal("0.00")
    return Decimal(str(valeur)).quantize(CENTIMES, rounding=ROUND_HALF_UP)


def get_mode_especes_id(cur) -> int:
    cur.execute(
        """
        SELECT id
        FROM public.modes_reglement
        WHERE LOWER(libelle) LIKE '%%espèce%%'
           OR LOWER(libelle) LIKE '%%espece%%'
        ORDER BY actif DESC, ordre_affichage ASC, id ASC
        LIMIT 1
        """
    )
    row = cur.fetchone()
    if not row:
        raise CaisseEspecesErreur("Mode de règlement 'Espèces' introuvable dans modes_reglement.")
    return int(row["id"] if isinstance(row, dict) else row[0])


def calculer_totaux_coupures(coupures: dict[Decimal, int] | list[dict]) -> dict:
    """Calcule les sous-totaux et totaux billets / pièces / général."""
    qte_par_valeur: dict[Decimal, int] = {}

    if isinstance(coupures, dict):
        for k, v in coupures.items():
            qte_par_valeur[_arrondir_eur(k)] = max(0, int(v or 0))
    else:
        for item in coupures:
            val = _arrondir_eur(item.get("valeur_unitaire"))
            qte_par_valeur[val] = max(0, int(item.get("quantite") or 0))

    lignes = []
    total_billets = Decimal("0.00")
    total_pieces = Decimal("0.00")
    nb_billets = 0
    nb_pieces = 0

    for type_coupure, valeur in COUPURES_EURO:
        qte = qte_par_valeur.get(valeur, 0)
        sous_total = _arrondir_eur(valeur * Decimal(qte))
        if type_coupure == "billet":
            total_billets = _arrondir_eur(total_billets + sous_total)
            nb_billets += qte
        else:
            total_pieces = _arrondir_eur(total_pieces + sous_total)
            nb_pieces += qte

        lignes.append(
            {
                "type_coupure": type_coupure,
                "valeur_unitaire": valeur,
                "quantite": qte,
                "sous_total": sous_total,
            }
        )

    total_general = _arrondir_eur(total_billets + total_pieces)
    return {
        "lignes": lignes,
        "nb_billets": nb_billets,
        "nb_pieces": nb_pieces,
        "total_billets": total_billets,
        "total_pieces": total_pieces,
        "total_general": total_general,
    }


def _calculer_solde_avant_date(cur, mode_id: int, date_ref: date) -> Decimal:
    cur.execute(
        """
        SELECT COALESCE(SUM(CASE WHEN sens = 1 THEN montant ELSE -montant END), 0) AS solde_mouv
        FROM public.mouvements
        WHERE id_mode_reglement = %s
          AND COALESCE(date_encaissement, date_operation) < %s
        """,
        (mode_id, date_ref),
    )
    solde_mouv = _arrondir_eur((cur.fetchone() or {}).get("solde_mouv"))

    cur.execute(
        """
        SELECT COALESCE(SUM(montant_total), 0) AS total_dep
        FROM public.caisse_remises
        WHERE statut = 'deposee'
          AND COALESCE(date_depot, date_remise) < %s
        """,
        (date_ref,),
    )
    total_dep = _arrondir_eur((cur.fetchone() or {}).get("total_dep"))

    return _arrondir_eur(solde_mouv - total_dep)


def _calculer_flux_periode(cur, mode_id: int, date_debut: date, date_fin: date | None = None) -> dict:
    if date_fin is not None:
        cur.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN sens = 1 THEN montant ELSE 0 END), 0) AS entrees,
                COALESCE(SUM(CASE WHEN sens = -1 THEN montant ELSE 0 END), 0) AS depenses
            FROM public.mouvements
            WHERE id_mode_reglement = %s
              AND COALESCE(date_encaissement, date_operation) >= %s
              AND COALESCE(date_encaissement, date_operation) <= %s
            """,
            (mode_id, date_debut, date_fin),
        )
        m = cur.fetchone() or {}

        cur.execute(
            """
            SELECT COALESCE(SUM(montant_total), 0) AS depose
            FROM public.caisse_remises
            WHERE statut = 'deposee'
              AND COALESCE(date_depot, date_remise) >= %s
              AND COALESCE(date_depot, date_remise) <= %s
            """,
            (date_debut, date_fin),
        )
        d = cur.fetchone() or {}
    else:
        cur.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN sens = 1 THEN montant ELSE 0 END), 0) AS entrees,
                COALESCE(SUM(CASE WHEN sens = -1 THEN montant ELSE 0 END), 0) AS depenses
            FROM public.mouvements
            WHERE id_mode_reglement = %s
              AND COALESCE(date_encaissement, date_operation) >= %s
            """,
            (mode_id, date_debut),
        )
        m = cur.fetchone() or {}

        cur.execute(
            """
            SELECT COALESCE(SUM(montant_total), 0) AS depose
            FROM public.caisse_remises
            WHERE statut = 'deposee'
              AND COALESCE(date_depot, date_remise) >= %s
            """,
            (date_debut,),
        )
        d = cur.fetchone() or {}

    return {
        "entrees": _arrondir_eur(m.get("entrees")),
        "depenses": _arrondir_eur(m.get("depenses")),
        "depose": _arrondir_eur(d.get("depose")),
    }


def enregistrer_caisse_saison(
    saison_id: int,
    report_ouverture: Decimal | float | int,
    cloturee: bool = False,
    notes: str | None = None,
) -> None:
    """Crée ou met à jour le report d'ouverture et l'état de clôture d'une saison."""
    montant_report = _arrondir_eur(report_ouverture)
    notes_clean = (notes or "").strip() or None

    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.caisse_saisons (
                    id_saison, report_ouverture, cloturee, date_cloture, notes, date_modification
                )
                VALUES (
                    %s, %s, %s, CASE WHEN %s THEN NOW() ELSE NULL END, %s, NOW()
                )
                ON CONFLICT (id_saison) DO UPDATE SET
                    report_ouverture = EXCLUDED.report_ouverture,
                    cloturee = EXCLUDED.cloturee,
                    date_cloture = CASE
                        WHEN EXCLUDED.cloturee THEN COALESCE(public.caisse_saisons.date_cloture, NOW())
                        ELSE NULL
                    END,
                    notes = EXCLUDED.notes,
                    date_modification = NOW()
                """,
                (int(saison_id), montant_report, bool(cloturee), bool(cloturee), notes_clean),
            )
            conn.commit()


def cloturer_saison_et_reporter(saison_id: int, notes: str | None = None) -> Decimal:
    """Fige la saison courante et reporte son solde de fin vers la saison suivante."""
    etat = obtenir_etat_caisse(saison_id=saison_id)
    solde_fin = _arrondir_eur(etat["solde_fin_saison"])

    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, date_fin FROM public.saisons WHERE id = %s", (int(saison_id),))
            saison_courante = cur.fetchone()
            if not saison_courante:
                raise CaisseEspecesErreur("Saison introuvable.")

            cur.execute(
                """
                INSERT INTO public.caisse_saisons (
                    id_saison, report_ouverture, cloturee, date_cloture, notes, date_modification
                )
                VALUES (%s, %s, TRUE, NOW(), %s, NOW())
                ON CONFLICT (id_saison) DO UPDATE SET
                    cloturee = TRUE,
                    date_cloture = COALESCE(public.caisse_saisons.date_cloture, NOW()),
                    notes = COALESCE(EXCLUDED.notes, public.caisse_saisons.notes),
                    date_modification = NOW()
                """,
                (int(saison_id), _arrondir_eur(etat["report_ouverture"]), (notes or "").strip() or None),
            )

            cur.execute(
                """
                SELECT id FROM public.saisons
                WHERE date_debut > %s
                ORDER BY date_debut ASC, id ASC
                LIMIT 1
                """,
                (saison_courante["date_fin"],),
            )
            saison_suivante = cur.fetchone()
            if saison_suivante:
                cur.execute(
                    """
                    INSERT INTO public.caisse_saisons (
                        id_saison, report_ouverture, cloturee, date_modification
                    )
                    VALUES (%s, %s, FALSE, NOW())
                    ON CONFLICT (id_saison) DO UPDATE SET
                        report_ouverture = EXCLUDED.report_ouverture,
                        date_modification = NOW()
                    """,
                    (int(saison_suivante["id"]), solde_fin),
                )

            conn.commit()
            return solde_fin


def obtenir_etat_caisse(saison_id: int | None = None) -> dict:
    """
    Calcule le solde continu de la caisse espèces (report d'ouverture inclus)
    ainsi que le détail de la saison sélectionnée (report d'ouverture auto ou figé,
    et solde de fin).
    """
    with get_connexion() as conn:
        with conn.cursor() as cur:
            mode_id = get_mode_especes_id(cur)

            cur.execute(
                """
                SELECT
                    COALESCE(SUM(CASE WHEN sens = 1 THEN montant ELSE 0 END), 0) AS total_entrees,
                    COALESCE(SUM(CASE WHEN sens = -1 THEN montant ELSE 0 END), 0) AS total_depenses
                FROM public.mouvements
                WHERE id_mode_reglement = %s
                """,
                (mode_id,),
            )
            mouv = cur.fetchone() or {}

            cur.execute(
                """
                SELECT
                    COALESCE(SUM(CASE WHEN statut = 'deposee' THEN montant_total ELSE 0 END), 0) AS total_depose,
                    COALESCE(SUM(CASE WHEN statut = 'en_preparation' THEN montant_total ELSE 0 END), 0) AS total_en_preparation
                FROM public.caisse_remises
                """
            )
            dep = cur.fetchone() or {}

            total_entrees = _arrondir_eur(mouv.get("total_entrees"))
            total_depenses = _arrondir_eur(mouv.get("total_depenses"))
            total_depose = _arrondir_eur(dep.get("total_depose"))
            total_en_preparation = _arrondir_eur(dep.get("total_en_preparation"))

            report_ouv: Decimal | None = None
            report_fige = False
            saison_cloturee = False
            solde_fin: Decimal | None = None

            if saison_id is not None:
                cur.execute(
                    """
                    SELECT
                        s.id,
                        s.date_debut,
                        s.date_fin,
                        cs.report_ouverture AS report_enregistre,
                        cs.cloturee
                    FROM public.saisons s
                    LEFT JOIN public.caisse_saisons cs ON cs.id_saison = s.id
                    WHERE s.id = %s
                    """,
                    (int(saison_id),),
                )
                saison = cur.fetchone()
                if saison:
                    saison_cloturee = bool(saison.get("cloturee"))
                    report_enregistre = saison.get("report_enregistre")

                    if report_enregistre is not None:
                        report_ouv = _arrondir_eur(report_enregistre)
                        report_fige = True
                    else:
                        report_ouv = _calculer_solde_avant_date(cur, mode_id, saison["date_debut"])
                        report_fige = False

                    flux_saison = _calculer_flux_periode(
                        cur, mode_id, saison["date_debut"], saison["date_fin"]
                    )
                    solde_fin = _arrondir_eur(
                        report_ouv
                        + flux_saison["entrees"]
                        - flux_saison["depenses"]
                        - flux_saison["depose"]
                    )

            base_report = report_ouv if report_ouv is not None else Decimal("0.00")
            solde_actuel = _arrondir_eur(
                base_report + total_entrees - total_depenses - total_depose
            )
            disponible_depot = max(
                Decimal("0.00"), _arrondir_eur(solde_actuel - total_en_preparation)
            )

            return {
                "mode_reglement_id": mode_id,
                "total_entrees": total_entrees,
                "total_depenses": total_depenses,
                "total_depose_banque": total_depose,
                "total_en_preparation": total_en_preparation,
                "solde_actuel": solde_actuel,
                "disponible_depot": disponible_depot,
                "report_ouverture": report_ouv,
                "report_fige": report_fige,
                "saison_cloturee": saison_cloturee,
                "solde_fin_saison": solde_fin,
            }


def creer_mouvement_especes(
    sens: int,
    montant: Decimal | float | int,
    date_operation: date,
    saison_id: int | None = None,
    tiers: str | None = None,
    id_categorie: int | None = None,
    libelle: str | None = None,
    reference: str | None = None,
    notes: str | None = None,
    encaisse: bool = True,
    verifier_solde_depense: bool = False,
) -> int:
    """
    Crée un mouvement en espèces (sens = 1 pour entrée, sens = -1 pour dépense).
    Retourne l'id du mouvement créé.
    """
    del libelle  # champ supprimé sur public.mouvements
    sens_val = int(sens)
    if sens_val not in (1, -1):
        raise CaisseEspecesErreur("Le sens du mouvement doit être 1 (entrée) ou -1 (dépense).")

    montant_val = _arrondir_eur(montant)
    if montant_val <= Decimal("0.00"):
        raise CaisseEspecesErreur("Le montant doit être supérieur à 0,00 €.")

    tiers_clean = (tiers or "").strip()
    if not tiers_clean:
        raise CaisseEspecesErreur("Le tiers est obligatoire.")

    if id_categorie is None:
        raise CaisseEspecesErreur("La catégorie est obligatoire.")

    if sens_val == -1 and verifier_solde_depense:
        etat = obtenir_etat_caisse(saison_id=saison_id)
        if montant_val > etat["solde_actuel"]:
            raise CaisseEspecesErreur(
                f"Dépense ({montant_val:.2f} €) supérieure au solde actuel en caisse "
                f"({etat['solde_actuel']:.2f} €)."
            )

    with get_connexion() as conn:
        with conn.cursor() as cur:
            mode_id = get_mode_especes_id(cur)
            cur.execute(
                """
                INSERT INTO public.mouvements (
                    sens,
                    id_saison,
                    id_mode_reglement,
                    id_categorie,
                    tiers,
                    date_operation,
                    date_encaissement,
                    encaisse,
                    montant,
                    reference,
                    notes
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    sens_val,
                    saison_id,
                    mode_id,
                    int(id_categorie),
                    tiers_clean,
                    date_operation,
                    date_operation if encaisse else None,
                    bool(encaisse),
                    montant_val,
                    (reference or "").strip() or None,
                    (notes or "").strip() or None,
                ),
            )
            row = cur.fetchone()
            conn.commit()
            return int(row["id"] if isinstance(row, dict) else row[0])


def lister_mouvements_caisse(saison_id: int | None = None, limite: int = 200) -> list[dict]:
    """Liste les mouvements espèces (entrées sens=1 et dépenses sens=-1)."""
    params: list = []
    filtre_saison = ""
    if saison_id is not None:
        filtre_saison = "AND m.id_saison = %s"
        params.append(int(saison_id))
    params.append(int(limite))

    sql = f"""
        SELECT
            m.id,
            m.id_saison,
            s.code AS saison_code,
            m.id_famille,
            f.nom AS famille_nom,
            f.prenom AS famille_prenom,
            m.id_categorie,
            mc.nom AS categorie_nom,
            m.sens,
            m.montant,
            m.date_operation,
            m.date_encaissement,
            COALESCE(m.date_encaissement, m.date_operation) AS date_effective,
            m.encaisse,
            m.tiers,
            m.reference,
            m.notes
        FROM public.mouvements m
        JOIN public.modes_reglement mr ON mr.id = m.id_mode_reglement
        LEFT JOIN public.saisons s ON s.id = m.id_saison
        LEFT JOIN public.familles f ON f.id = m.id_famille
        LEFT JOIN public.mouvements_categories mc ON mc.id = m.id_categorie
        WHERE (LOWER(mr.libelle) LIKE '%%espèce%%' OR LOWER(mr.libelle) LIKE '%%espece%%')
          {filtre_saison}
        ORDER BY COALESCE(m.date_encaissement, m.date_operation) DESC, m.id DESC
        LIMIT %s
    """
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, tuple(params))
            return cur.fetchall()


def creer_remise_especes(
    saison_id: int | None,
    date_remise: date,
    coupures: dict[Decimal, int] | list[dict],
    reference: str | None = None,
    libelle: str | None = None,
    notes: str | None = None,
) -> int:
    """Crée une remise espèces en préparation avec son comptage billets/pièces."""
    resume_coupures = calculer_totaux_coupures(coupures)
    montant_depot = resume_coupures["total_general"]

    if montant_depot <= Decimal("0.00"):
        raise CaisseEspecesErreur("Le montant du dépôt espèces doit être supérieur à 0,00 €.")

    etat = obtenir_etat_caisse(saison_id=saison_id)
    if montant_depot > etat["disponible_depot"]:
        raise CaisseEspecesErreur(
            f"Le montant compté ({montant_depot:.2f} €) dépasse le disponible en caisse ({etat['disponible_depot']:.2f} €)."
        )

    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.caisse_remises (
                    id_saison, date_remise, reference, libelle, montant_total, statut, notes
                )
                VALUES (%s, %s, %s, %s, %s, 'en_preparation', %s)
                RETURNING id
                """,
                (
                    saison_id,
                    date_remise,
                    (reference or "").strip() or None,
                    (libelle or "").strip() or None,
                    montant_depot,
                    (notes or "").strip() or None,
                ),
            )
            remise_id = int(cur.fetchone()["id"])

            for ligne in resume_coupures["lignes"]:
                cur.execute(
                    """
                    INSERT INTO public.caisse_remise_coupures (
                        id_remise, type_coupure, valeur_unitaire, quantite
                    )
                    VALUES (%s, %s, %s, %s)
                    """,
                    (
                        remise_id,
                        ligne["type_coupure"],
                        ligne["valeur_unitaire"],
                        ligne["quantite"],
                    ),
                )

            conn.commit()
            return remise_id


def lister_remises_especes() -> list[dict]:
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    r.id,
                    r.id_saison,
                    s.code AS saison_code,
                    r.date_remise,
                    r.date_depot,
                    r.reference,
                    r.libelle,
                    r.montant_total,
                    r.statut,
                    r.notes,
                    COALESCE(SUM(CASE WHEN c.type_coupure = 'billet' THEN c.quantite ELSE 0 END), 0) AS nb_billets,
                    COALESCE(SUM(CASE WHEN c.type_coupure = 'piece' THEN c.quantite ELSE 0 END), 0) AS nb_pieces
                FROM public.caisse_remises r
                LEFT JOIN public.saisons s ON s.id = r.id_saison
                LEFT JOIN public.caisse_remise_coupures c ON c.id_remise = r.id
                GROUP BY r.id, s.code
                ORDER BY r.date_remise DESC, r.id DESC
                """
            )
            return cur.fetchall()


def obtenir_remise_especes(remise_id: int) -> dict:
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    r.*,
                    s.code AS saison_code,
                    s.nom AS saison_nom
                FROM public.caisse_remises r
                LEFT JOIN public.saisons s ON s.id = r.id_saison
                WHERE r.id = %s
                """,
                (int(remise_id),),
            )
            remise = cur.fetchone()
            if not remise:
                raise CaisseEspecesErreur("Remise d'espèces introuvable.")
            return remise


def obtenir_coupures_remise(remise_id: int) -> dict:
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT type_coupure, valeur_unitaire, quantite
                FROM public.caisse_remise_coupures
                WHERE id_remise = %s
                """,
                (int(remise_id),),
            )
            return calculer_totaux_coupures(cur.fetchall())


def marquer_remise_especes_deposee(remise_id: int, date_depot: date) -> None:
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, statut FROM public.caisse_remises WHERE id = %s", (int(remise_id),))
            rem = cur.fetchone()
            if not rem:
                raise CaisseEspecesErreur("Remise d'espèces introuvable.")
            if rem["statut"] == "deposee":
                raise CaisseEspecesErreur("Cette remise est déjà marquée comme déposée.")

            cur.execute(
                """
                UPDATE public.caisse_remises
                SET statut = 'deposee',
                    date_depot = %s,
                    date_modification = NOW()
                WHERE id = %s
                """,
                (date_depot, int(remise_id)),
            )
            conn.commit()


def supprimer_remise_especes(remise_id: int) -> None:
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, statut FROM public.caisse_remises WHERE id = %s", (int(remise_id),))
            rem = cur.fetchone()
            if not rem:
                raise CaisseEspecesErreur("Remise d'espèces introuvable.")
            if rem["statut"] == "deposee":
                raise CaisseEspecesErreur("Impossible de supprimer une remise déjà déposée en banque.")

            cur.execute("DELETE FROM public.caisse_remises WHERE id = %s", (int(remise_id),))
            conn.commit()