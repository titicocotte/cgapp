from datetime import date
from decimal import Decimal
from nicegui import ui
from db.connexion import get_connexion
from services.mouvements_categories_service import lister_categories_mouvements
from services.mouvements_service import (
    MouvementErreur,
    SENS_DEPENSE,
    SENS_RECETTE,
    creer_mouvement,
    lister_mouvements,
    modifier_mouvement,
    supprimer_mouvement,
)
from services.reglements_service import lister_banques, lister_modes_reglement
from services.saisons_service import lister_saisons
from ui.theme_modules import afficher_en_tete_module
from utils.dates_fr import formater_date_fr, parser_date_fr


def _formater_eur(montant: Decimal | float | int | None) -> str:
    if montant is None:
        return "0,00 €"
    val = Decimal(str(montant)).quantize(Decimal("0.01"))
    return f"{str(val).replace('.', ',')} €"


def _champ_date_fr(label: str, value: str = "") -> ui.date_input:
    champ = ui.date_input(label, value=value)
    champ.picker.props('mask="DD/MM/YYYY" first-day-of-week="1"')
    return champ


def _lister_options_familles() -> dict[int, str]:
    options: dict[int, str] = {}
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, nom, prenom
                FROM public.familles
                ORDER BY nom ASC, prenom ASC, id ASC
                """
            )
            lignes = cur.fetchall()

    for f in lignes:
        fid = int(f["id"])
        nom = (f.get("nom") or "").strip()
        prenom = (f.get("prenom") or "").strip()
        options[fid] = f"{nom} {prenom}".strip() or f"Famille #{fid}"
    return options


def contenu_mouvements() -> None:
    saisons = lister_saisons()
    options_saisons = {s["id"]: f"{s['code']} — {s['nom']}" for s in saisons}
    saison_active = next((s for s in saisons if s["est_active"]), None)
    saison_defaut = (
        saison_active["id"] if saison_active else (saisons[0]["id"] if saisons else None)
    )

    options_familles = _lister_options_familles()
    categories_toutes = lister_categories_mouvements(actifs_uniquement=False)
    modes_tous = lister_modes_reglement(actifs_uniquement=False)
    banques_toutes = lister_banques(actifs_uniquement=False)

    options_filtre_categories: dict[str, str] = {"toutes": "Toutes les catégories"}
    for c in categories_toutes:
        options_filtre_categories[str(c["id"])] = c["nom"]

    options_filtre_modes: dict[str, str] = {"tous": "Tous les modes"}
    for m in modes_tous:
        options_filtre_modes[str(m["id"])] = m["libelle"]

    options_filtre_banques: dict[str, str] = {"toutes": "Toutes les banques"}
    for b in banques_toutes:
        options_filtre_banques[str(b["id"])] = b["nom"]

    options_filtre_familles: dict[str, str] = {
        "toutes": "Toutes (avec et hors famille)",
        "hors_famille": "Hors famille uniquement",
        **{str(fid): lib for fid, lib in options_familles.items()},
    }

    with ui.column().classes("w-full max-w-5xl gap-2 mb-4"):
        afficher_en_tete_module("mouvements")

        with ui.row().classes("w-full items-center justify-between flex-wrap gap-2 mt-1"):
            with ui.row().classes("items-center gap-2 flex-wrap"):
                select_saison = ui.select(
                    options=options_saisons,
                    value=saison_defaut,
                    label="Saison",
                ).classes("w-64")
                ui.button(
                    "Nouveau mouvement",
                    icon="add",
                    on_click=lambda: _ouvrir_formulaire_mouvement(None),
                )

    if saison_defaut is None and not options_saisons:
        ui.label("Aucune saison configurée.").classes("text-gray-500 italic")
        return

    with ui.card().classes(
        "w-full max-w-5xl p-3 mb-4 bg-gray-50 border border-gray-200"
    ):
        with ui.row().classes("w-full items-end gap-3 flex-wrap"):
            champ_recherche = ui.input(
                "Recherche",
                placeholder="Tiers, catégorie, famille, réf., notes...",
            ).classes("flex-1 min-w-56")

            select_sens = ui.select(
                options={
                    "tous": "Tous les sens",
                    "recette": "Recettes (+)",
                    "depense": "Dépenses (-)",
                },
                value="tous",
                label="Sens",
            ).classes("w-44")

            select_encaisse = ui.select(
                options={
                    "tous": "Tous statuts",
                    "oui": "Encaissés",
                    "non": "À encaisser",
                },
                value="tous",
                label="Encaissement",
            ).classes("w-40")

            select_famille = ui.select(
                options=options_filtre_familles,
                value="toutes",
                label="Famille / Périmètre",
            ).classes("w-56")

        with ui.row().classes("w-full items-end gap-3 mt-2 flex-wrap"):
            select_categorie = ui.select(
                options=options_filtre_categories,
                value="toutes",
                label="Catégorie",
            ).classes("w-52")

            select_mode = ui.select(
                options=options_filtre_modes,
                value="tous",
                label="Mode de règlement",
            ).classes("w-48")

            select_banque = ui.select(
                options=options_filtre_banques,
                value="toutes",
                label="Banque",
            ).classes("w-48")

            champ_date_debut = _champ_date_fr("Du (jj/mm/aaaa)").classes("w-40")
            champ_date_fin = _champ_date_fr("Au (jj/mm/aaaa)").classes("w-40")

            ui.button(
                "Réinitialiser",
                icon="filter_alt_off",
                on_click=lambda: _reinitialiser_filtres(),
            ).props("flat dense")

    conteneur_synthese = ui.row().classes("w-full max-w-5xl gap-3 mb-3 flex-wrap")
    conteneur_compteur = ui.row().classes(
        "w-full max-w-5xl items-center justify-between mb-2"
    )
    conteneur_liste = ui.column().classes("w-full max-w-5xl gap-2.5")

    def _reinitialiser_filtres() -> None:
        champ_recherche.value = ""
        select_sens.value = "tous"
        select_encaisse.value = "tous"
        select_famille.value = "toutes"
        select_categorie.value = "toutes"
        select_mode.value = "tous"
        select_banque.value = "toutes"
        champ_date_debut.value = ""
        champ_date_fin.value = ""
        rafraichir()

    def _ouvrir_formulaire_mouvement(mouvement: dict | None) -> None:
        est_creation = mouvement is None
        saison_cible = (
            int(mouvement["id_saison"])
            if not est_creation and mouvement.get("id_saison") is not None
            else select_saison.value
        )
        if saison_cible is None:
            ui.notify("Aucune saison sélectionnée.", type="warning")
            return

        modes = lister_modes_reglement(actifs_uniquement=True)
        options_modes: dict[int, str] = {int(m["id"]): m["libelle"] for m in modes}
        if not est_creation and mouvement.get("id_mode_reglement") is not None:
            mid = int(mouvement["id_mode_reglement"])
            if mid not in options_modes:
                options_modes[mid] = mouvement.get(
                    "mode_reglement_libelle", f"Mode #{mid}"
                )

        if not options_modes:
            ui.notify("Aucun mode de règlement actif configuré.", type="warning")
            return

        banques = lister_banques(actifs_uniquement=True)
        options_banques: dict[int | None, str] = {None: "Non précisée"}
        for b in banques:
            options_banques[int(b["id"])] = b["nom"]
        if not est_creation and mouvement.get("id_banque") is not None:
            bid = int(mouvement["id_banque"])
            if bid not in options_banques:
                options_banques[bid] = mouvement.get("banque_nom", f"Banque #{bid}")

        categories = lister_categories_mouvements(actifs_uniquement=True)
        options_categories: dict[int, str] = {
            int(c["id"]): c["nom"] for c in categories
        }
        if not est_creation and mouvement.get("id_categorie") is not None:
            cid = int(mouvement["id_categorie"])
            if cid not in options_categories:
                options_categories[cid] = mouvement.get(
                    "categorie_nom", f"Catégorie #{cid}"
                )

        if not options_categories:
            ui.notify("Aucune catégorie de mouvement active configurée.", type="warning")
            return

        options_familles_form: dict[int | None, str] = {
            None: "Aucune (hors famille)",
            **options_familles,
        }
        if not est_creation and mouvement.get("id_famille") is not None:
            fid = int(mouvement["id_famille"])
            if fid not in options_familles_form:
                options_familles_form[fid] = (
                    mouvement.get("famille_nom") or f"Famille #{fid}"
                )

        sens_courant = {
            "val": (
                SENS_RECETTE
                if est_creation
                else int(mouvement.get("sens", SENS_RECETTE))
            )
        }
        mode_defaut = (
            next(iter(options_modes))
            if est_creation
            else int(mouvement["id_mode_reglement"])
        )
        banque_defaut = (
            None
            if est_creation or mouvement.get("id_banque") is None
            else int(mouvement["id_banque"])
        )
        categorie_defaut = (
            next(iter(options_categories))
            if est_creation or mouvement.get("id_categorie") is None
            else int(mouvement["id_categorie"])
        )
        famille_defaut = (
            None
            if est_creation or mouvement.get("id_famille") is None
            else int(mouvement["id_famille"])
        )
        montant_defaut = (
            ""
            if est_creation
            else f"{Decimal(str(mouvement['montant'])).quantize(Decimal('0.01'))}"
        )
        date_op_defaut = (
            formater_date_fr(date.today())
            if est_creation
            else formater_date_fr(mouvement.get("date_operation"))
        )
        date_enc_defaut = (
            ""
            if est_creation or not mouvement.get("date_encaissement")
            else formater_date_fr(mouvement.get("date_encaissement"))
        )
        encaisse_defaut = (
            False if est_creation else bool(mouvement.get("encaisse"))
        )

        titre = (
            "Nouveau mouvement"
            if est_creation
            else f"Modifier le mouvement #{mouvement['id']}"
        )

        classes_depense_actif = (
            "flex-1 !bg-rose-600 !text-white border-2 border-rose-700 font-semibold shadow-sm"
        )
        classes_depense_inactif = (
            "flex-1 !bg-rose-50 !text-rose-700 border border-rose-200 font-medium"
        )
        classes_recette_actif = (
            "flex-1 !bg-emerald-600 !text-white border-2 border-emerald-700 font-semibold shadow-sm"
        )
        classes_recette_inactif = (
            "flex-1 !bg-emerald-50 !text-emerald-700 border border-emerald-200 font-medium"
        )

        with ui.dialog() as dlg, ui.card().classes("w-full max-w-xl p-4"):
            ui.label(titre).classes("text-lg font-semibold text-slate-900 mb-2")

            with ui.row().classes("w-full gap-2 mb-3"):
                btn_sens_depense = ui.button(
                    "Dépense (-)",
                    icon="remove_circle",
                    on_click=lambda: _definir_sens(SENS_DEPENSE),
                ).props("flat no-caps").classes(classes_depense_inactif)

                btn_sens_recette = ui.button(
                    "Recette (+)",
                    icon="add_circle",
                    on_click=lambda: _definir_sens(SENS_RECETTE),
                ).props("flat no-caps").classes(classes_recette_actif)

            with ui.row().classes("w-full gap-3 items-end"):
                c_montant = ui.input(
                    "Montant (€) *", value=montant_defaut
                ).classes("w-36")
                c_date_op = _champ_date_fr(
                    "Date opération *", value=date_op_defaut
                ).classes("flex-1")

            with ui.row().classes("w-full gap-3 mt-2 items-end"):
                c_tiers = ui.input(
                    "Tiers *",
                    placeholder="Ex. Fournisseur, membre, banque...",
                    value="" if est_creation else (mouvement.get("tiers") or ""),
                ).classes("flex-1")
                c_categorie = ui.select(
                    options=options_categories,
                    value=categorie_defaut,
                    label="Catégorie *",
                ).classes("flex-1")

            with ui.row().classes("w-full gap-3 mt-2 items-end"):
                c_famille = ui.select(
                    options=options_familles_form,
                    value=famille_defaut,
                    label="Famille (optionnel)",
                ).classes("flex-1")
                c_mode = ui.select(
                    options=options_modes,
                    value=mode_defaut,
                    label="Mode de règlement *",
                ).classes("flex-1")

            with ui.row().classes("w-full gap-3 mt-2 items-end"):
                c_banque = ui.select(
                    options=options_banques,
                    value=banque_defaut,
                    label="Banque",
                ).classes("flex-1")
                c_ref = ui.input(
                    "Référence",
                    value="" if est_creation else (mouvement.get("reference") or ""),
                ).classes("flex-1")

            with ui.row().classes("w-full gap-3 mt-2 items-center"):
                c_date_enc = _champ_date_fr(
                    "Date encaissement", value=date_enc_defaut
                ).classes("w-44")
                c_notes = ui.input(
                    "Notes / Particularité (optionnel)",
                    value="" if est_creation else (mouvement.get("notes") or ""),
                ).classes("flex-1")
                c_encaisse = ui.checkbox(
                    "Encaissé", value=encaisse_defaut
                ).classes("mt-2")

            def _definir_sens(nouveau_sens: int) -> None:
                sens_courant["val"] = int(nouveau_sens)
                if sens_courant["val"] == SENS_DEPENSE:
                    btn_sens_depense.classes(
                        replace=classes_depense_actif
                    ).update()
                    btn_sens_recette.classes(
                        replace=classes_recette_inactif
                    ).update()
                else:
                    btn_sens_recette.classes(
                        replace=classes_recette_actif
                    ).update()
                    btn_sens_depense.classes(
                        replace=classes_depense_inactif
                    ).update()

            _definir_sens(sens_courant["val"])

            def _enregistrer() -> None:
                date_op_txt = (c_date_op.value or "").strip()
                date_enc_txt = (c_date_enc.value or "").strip()
                try:
                    date_op_val = parser_date_fr(date_op_txt)
                    date_enc_val = (
                        parser_date_fr(date_enc_txt) if date_enc_txt else None
                    )
                except ValueError as exc:
                    ui.notify(str(exc), type="warning")
                    return

                tiers_txt = (c_tiers.value or "").strip()
                if not tiers_txt:
                    ui.notify("Le champ tiers est obligatoire.", type="warning")
                    return

                if c_categorie.value is None:
                    ui.notify("La catégorie est obligatoire.", type="warning")
                    return

                montant_txt = (
                    (c_montant.value or "")
                    .strip()
                    .replace("€", "")
                    .replace(" ", "")
                    .replace(",", ".")
                )
                if not montant_txt:
                    ui.notify("Le montant est obligatoire.", type="warning")
                    return

                try:
                    if est_creation:
                        creer_mouvement(
                            sens=int(sens_courant["val"]),
                            id_saison=int(saison_cible),
                            id_mode_reglement=int(c_mode.value),
                            montant=montant_txt,
                            date_operation=date_op_val,
                            tiers=tiers_txt,
                            id_famille=c_famille.value,
                            id_banque=c_banque.value,
                            id_categorie=int(c_categorie.value),
                            date_encaissement=date_enc_val,
                            encaisse=bool(c_encaisse.value),
                            reference=c_ref.value,
                            notes=c_notes.value,
                        )
                        ui.notify("Mouvement ajouté", type="positive")
                    else:
                        modifier_mouvement(
                            mouvement_id=int(mouvement["id"]),
                            sens=int(sens_courant["val"]),
                            id_saison=int(saison_cible),
                            id_mode_reglement=int(c_mode.value),
                            montant=montant_txt,
                            date_operation=date_op_val,
                            tiers=tiers_txt,
                            id_famille=c_famille.value,
                            id_banque=c_banque.value,
                            id_remise_cheque=mouvement.get("id_remise_cheque"),
                            id_categorie=int(c_categorie.value),
                            date_encaissement=date_enc_val,
                            encaisse=bool(c_encaisse.value),
                            reference=c_ref.value,
                            notes=c_notes.value,
                        )
                        ui.notify("Mouvement mis à jour", type="positive")

                    dlg.close()
                    rafraichir()
                except MouvementErreur as exc:
                    ui.notify(str(exc), type="warning")
                except Exception as exc:
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button(
                    "Ajouter" if est_creation else "Enregistrer",
                    on_click=_enregistrer,
                )

        dlg.open()

    def _confirmer_suppression(mouvement: dict) -> None:
        with ui.dialog() as dlg_sup, ui.card().classes("w-full max-w-sm p-4"):
            ui.label("Supprimer le mouvement").classes(
                "text-base font-semibold mb-2"
            )
            montant_txt = _formater_eur(mouvement.get("montant"))
            date_txt = formater_date_fr(mouvement.get("date_operation"))
            ui.label(
                f"Supprimer le mouvement de {montant_txt} du {date_txt} ?"
            ).classes("text-sm text-gray-700")

            def _supprimer() -> None:
                try:
                    supprimer_mouvement(int(mouvement["id"]))
                    dlg_sup.close()
                    ui.notify("Mouvement supprimé", type="positive")
                    rafraichir()
                except MouvementErreur as exc:
                    dlg_sup.close()
                    ui.notify(str(exc), type="warning")
                except Exception as exc:
                    dlg_sup.close()
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg_sup.close).props("flat")
                ui.button("Supprimer", color="negative", on_click=_supprimer)

        dlg_sup.open()

    def _afficher_synthese(mouvements: list[dict]) -> None:
        total_recettes = Decimal("0.00")
        total_depenses = Decimal("0.00")
        total_encaisse = Decimal("0.00")
        total_a_encaisser = Decimal("0.00")

        for m in mouvements:
            montant = Decimal(str(m.get("montant", "0.00"))).quantize(Decimal("0.01"))
            est_recette = int(m.get("sens", SENS_RECETTE)) == SENS_RECETTE
            est_enc = bool(m.get("encaisse"))

            if est_recette:
                total_recettes += montant
                if est_enc:
                    total_encaisse += montant
                else:
                    total_a_encaisser += montant
            else:
                total_depenses += montant
                if est_enc:
                    total_encaisse -= montant
                else:
                    total_a_encaisser -= montant

        solde_net = (total_recettes - total_depenses).quantize(Decimal("0.01"))
        total_recettes = total_recettes.quantize(Decimal("0.01"))
        total_depenses = total_depenses.quantize(Decimal("0.01"))
        total_encaisse = total_encaisse.quantize(Decimal("0.01"))
        total_a_encaisser = total_a_encaisser.quantize(Decimal("0.01"))

        couleur_solde = (
            "text-green-800"
            if solde_net > Decimal("0.00")
            else ("text-red-800" if solde_net < Decimal("0.00") else "text-gray-900")
        )
        prefixe_solde = "+" if solde_net > Decimal("0.00") else ""

        with conteneur_synthese:
            with ui.card().classes("p-3 bg-green-50 border border-green-200"):
                ui.label("Recettes").classes("text-xs font-semibold text-green-900")
                ui.label(f"+{_formater_eur(total_recettes)}").classes(
                    "text-lg font-bold text-green-800"
                )

            with ui.card().classes("p-3 bg-red-50 border border-red-200"):
                ui.label("Dépenses").classes("text-xs font-semibold text-red-900")
                ui.label(f"-{_formater_eur(total_depenses)}").classes(
                    "text-lg font-bold text-red-800"
                )

            with ui.card().classes("p-3 bg-blue-50 border border-blue-200"):
                ui.label("Solde net").classes("text-xs font-semibold text-blue-900")
                ui.label(f"{prefixe_solde}{_formater_eur(solde_net)}").classes(
                    f"text-lg font-bold {couleur_solde}"
                )

            with ui.card().classes("p-3 bg-teal-50 border border-teal-200"):
                ui.label("Encaissé (net)").classes(
                    "text-xs font-semibold text-teal-900"
                )
                ui.label(_formater_eur(total_encaisse)).classes(
                    "text-lg font-bold text-teal-800"
                )

            with ui.card().classes("p-3 bg-amber-50 border border-amber-200"):
                ui.label("À encaisser (net)").classes(
                    "text-xs font-semibold text-amber-900"
                )
                ui.label(_formater_eur(total_a_encaisser)).classes(
                    "text-lg font-bold text-amber-800"
                )

    def rafraichir() -> None:
        conteneur_synthese.clear()
        conteneur_compteur.clear()
        conteneur_liste.clear()
        sid = select_saison.value
        if sid is None:
            with conteneur_liste:
                ui.label("Aucune saison sélectionnée.").classes(
                    "text-gray-500 italic"
                )
            return

        date_debut_val: date | None = None
        date_fin_val: date | None = None
        d_deb_txt = (champ_date_debut.value or "").strip()
        d_fin_txt = (champ_date_fin.value or "").strip()
        if d_deb_txt:
            try:
                date_debut_val = parser_date_fr(d_deb_txt)
            except ValueError as exc:
                ui.notify(f"Date de début invalide : {exc}", type="warning")
                return
        if d_fin_txt:
            try:
                date_fin_val = parser_date_fr(d_fin_txt)
            except ValueError as exc:
                ui.notify(f"Date de fin invalide : {exc}", type="warning")
                return

        sens_param: int | None = None
        if select_sens.value == "recette":
            sens_param = SENS_RECETTE
        elif select_sens.value == "depense":
            sens_param = SENS_DEPENSE

        encaisse_param: bool | None = None
        if select_encaisse.value == "oui":
            encaisse_param = True
        elif select_encaisse.value == "non":
            encaisse_param = False

        id_famille_param: int | None = None
        hors_famille_param = False
        if select_famille.value == "hors_famille":
            hors_famille_param = True
        elif select_famille.value and select_famille.value != "toutes":
            id_famille_param = int(select_famille.value)

        id_categorie_param: int | None = (
            int(select_categorie.value)
            if select_categorie.value and select_categorie.value != "toutes"
            else None
        )
        id_mode_param: int | None = (
            int(select_mode.value)
            if select_mode.value and select_mode.value != "tous"
            else None
        )
        id_banque_param: int | None = (
            int(select_banque.value)
            if select_banque.value and select_banque.value != "toutes"
            else None
        )

        mouvements = lister_mouvements(
            id_saison=int(sid),
            id_famille=id_famille_param,
            uniquement_hors_famille=hors_famille_param,
            sens=sens_param,
            id_categorie=id_categorie_param,
            id_mode_reglement=id_mode_param,
            id_banque=id_banque_param,
            encaisse=encaisse_param,
            date_debut=date_debut_val,
            date_fin=date_fin_val,
            recherche=champ_recherche.value,
        )

        _afficher_synthese(mouvements)

        with conteneur_compteur:
            ui.label(
                f"{len(mouvements)} mouvement(s) affiché(s)"
            ).classes("text-xs font-medium text-gray-600")

        with conteneur_liste:
            if not mouvements:
                ui.label(
                    "Aucun mouvement ne correspond aux filtres sélectionnés."
                ).classes("text-sm text-gray-500 italic p-2")
                return

            for m in mouvements:
                est_recette = int(m.get("sens", SENS_RECETTE)) == SENS_RECETTE
                signe = "+" if est_recette else "-"
                couleur_montant = (
                    "text-green-700" if est_recette else "text-red-700"
                )
                tiers_txt = (m.get("tiers") or "").strip()
                titre_mvt = (
                    tiers_txt
                    or (m.get("categorie_nom") or "").strip()
                    or f"Mouvement #{m['id']}"
                )
                date_op_str = formater_date_fr(m.get("date_operation"))
                est_enc = bool(m.get("encaisse"))

                with ui.card().classes(
                    "w-full p-2.5 bg-white border border-gray-200"
                ):
                    with ui.row().classes(
                        "w-full items-center justify-between gap-2 no-wrap"
                    ):
                        with ui.column().classes("gap-0.5 min-w-0"):
                            with ui.row().classes("items-center gap-2 flex-wrap"):
                                ui.label(
                                    f"{signe}{_formater_eur(m['montant'])}"
                                ).classes(
                                    f"font-bold text-sm {couleur_montant}"
                                )
                                ui.label(titre_mvt).classes(
                                    "font-semibold text-sm text-gray-900"
                                )
                                ui.badge(
                                    "Recette" if est_recette else "Dépense",
                                    color="green" if est_recette else "red",
                                ).props("outline")
                                ui.badge(
                                    "Encaissé" if est_enc else "À encaisser",
                                    color="teal" if est_enc else "amber",
                                )
                                if m.get("categorie_nom"):
                                    ui.badge(
                                        m["categorie_nom"], color="blue-grey"
                                    ).props("outline")
                                if m.get("famille_nom"):
                                    ui.badge(
                                        f"Famille : {m['famille_nom']}",
                                        color="indigo",
                                    ).props("outline")

                            infos = [f"Opération : {date_op_str}"]
                            if m.get("mode_reglement_libelle"):
                                infos.append(m["mode_reglement_libelle"])
                            if m.get("banque_nom"):
                                infos.append(f"Banque : {m['banque_nom']}")
                            if m.get("reference"):
                                infos.append(f"Réf. : {m['reference']}")
                            if m.get("notes"):
                                infos.append(f"Notes : {m['notes']}")
                            ui.label("  •  ".join(infos)).classes(
                                "text-xs text-gray-600 truncate"
                            )

                        with ui.row().classes("items-center gap-1 shrink-0"):
                            ui.button(
                                icon="edit",
                                on_click=lambda _e, item=m: _ouvrir_formulaire_mouvement(
                                    item
                                ),
                            ).props("flat round dense").tooltip("Modifier")
                            ui.button(
                                icon="delete",
                                color="negative",
                                on_click=lambda _e, item=m: _confirmer_suppression(
                                    item
                                ),
                            ).props("flat round dense").tooltip("Supprimer")

    select_saison.on_value_change(lambda _e: rafraichir())
    select_sens.on_value_change(lambda _e: rafraichir())
    select_encaisse.on_value_change(lambda _e: rafraichir())
    select_famille.on_value_change(lambda _e: rafraichir())
    select_categorie.on_value_change(lambda _e: rafraichir())
    select_mode.on_value_change(lambda _e: rafraichir())
    select_banque.on_value_change(lambda _e: rafraichir())
    champ_date_debut.on_value_change(lambda _e: rafraichir())
    champ_date_fin.on_value_change(lambda _e: rafraichir())
    champ_recherche.on("update:model-value", lambda _e: rafraichir())

    rafraichir()