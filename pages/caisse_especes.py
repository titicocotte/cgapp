from datetime import date, datetime
from decimal import Decimal
from nicegui import ui

from pages.comptage_especes import ouvrir_comptage_especes
from services.bordereau_especes_pdf_service import generer_bordereau_especes_pdf
from services.caisse_especes_service import (
    COUPURES_EURO,
    CaisseEspecesErreur,
    calculer_totaux_coupures,
    cloturer_saison_et_reporter,
    creer_mouvement_especes,
    creer_remise_especes,
    enregistrer_caisse_saison,
    lister_mouvements_caisse,
    lister_remises_especes,
    marquer_remise_especes_deposee,
    obtenir_etat_caisse,
    supprimer_remise_especes,
)
from services.mouvements_categories_service import lister_categories_mouvements
from services.saisons_service import lister_saisons
from ui.theme_modules import afficher_en_tete_module
from utils.dates_fr import formater_date_fr, parser_date_fr


def _fmt_eur(val: Decimal | float | int | None) -> str:
    d = Decimal(str(val or 0))
    return f"{d:,.2f} €".replace(",", " ").replace(".", ",")


def _fmt_date(val: date | str | None) -> str:
    if not val:
        return "-"
    if isinstance(val, datetime):
        return val.strftime("%d/%m/%Y")
    if isinstance(val, date):
        return val.strftime("%d/%m/%Y")
    try:
        return date.fromisoformat(str(val)[:10]).strftime("%d/%m/%Y")
    except ValueError:
        return str(val)


def _champ_date_fr(label: str, value: str = "") -> ui.date_input:
    champ = ui.date_input(label, value=value)
    champ.picker.props('mask="DD/MM/YYYY" first-day-of-week="1"')
    return champ


def contenu_caisse_especes() -> None:
    """Contenu principal de la page / onglet Caisse Espèces."""
    saisons = lister_saisons()
    saison_options: dict[int | None, str] = {None: "Toutes saisons (global)"}
    saison_active_id: int | None = None

    for s in saisons:
        sid = int(s["id"])
        saison_options[sid] = (
            s.get("libelle_affichage") or f"{s.get('code', '')} — {s.get('nom', '')}".strip(" —")
        )
        if (s.get("est_active") or s.get("active") or s.get("courante")) and saison_active_id is None:
            saison_active_id = sid

    if saison_active_id is None and saisons:
        saison_active_id = int(saisons[0]["id"])

    categories_toutes = lister_categories_mouvements(actifs_uniquement=False)
    categories_par_id: dict[int, str] = {
        int(c["id"]): c["nom"] for c in categories_toutes
    }

    state = {
        "saison_id": saison_active_id,
        "date_remise": formater_date_fr(date.today()),
        "reference": "",
        "libelle": "",
        "notes": "",
        "coupures": {val: 0 for _, val in COUPURES_EURO},
    }

    # --- 1. Bandeau supérieur coloré & barre de saison / actions ---
    with ui.column().classes("w-full gap-2 mb-2"):
        afficher_en_tete_module("caisse_especes")

        with ui.row().classes("w-full items-center justify-between flex-wrap gap-2 mt-1"):
            with ui.row().classes("items-center gap-2 flex-wrap"):
                saison_select = ui.select(
                    options=saison_options,
                    value=state["saison_id"],
                    label="Saison",
                ).classes("w-64")

                btn_nouveau_mouvement = ui.button(
                    "Nouveau mouvement",
                    icon="add_circle_outline",
                ).props("color=primary")

                btn_comptage_especes = ui.button(
                    "Compter les espèces",
                    icon="calculate",
                    on_click=ouvrir_comptage_especes,
                ).props("outline color=primary")

                btn_config_saison = ui.button(
                    "Report / Clôture",
                    icon="lock_clock",
                ).props("outline color=primary")

                btn_actualiser = ui.button(
                    "Actualiser",
                    icon="refresh",
                ).props("flat color=slate")

            saison_resume_label = ui.label("").classes("text-sm text-slate-600")

    # --- 2. Indicateurs clés ---
    with ui.grid().classes("w-full grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3"):
        def _kpi_card(titre: str, sous_titre: str, accent: str = "text-slate-800"):
            with ui.card().classes("p-3"):
                ui.label(titre).classes("text-xs uppercase tracking-wide text-slate-500")
                val_lbl = ui.label("0,00 €").classes(f"text-lg font-bold mt-1 {accent}")
                sub_lbl = ui.label(sous_titre).classes("text-xs text-slate-400 mt-0.5")
            return val_lbl, sub_lbl

        kpi_solde_val, kpi_solde_sub = _kpi_card(
            "Solde actuel en caisse",
            "Report + entrées − dépenses − dépôts",
            "text-emerald-700",
        )
        kpi_dispo_val, kpi_dispo_sub = _kpi_card(
            "Disponible pour dépôt",
            "Hors remises en préparation",
            "text-blue-700",
        )
        kpi_entrees_val, _ = _kpi_card(
            "Total entrées espèces",
            "Mouvements sens = +1",
            "text-slate-800",
        )
        kpi_depenses_val, _ = _kpi_card(
            "Total dépenses espèces",
            "Mouvements sens = -1",
            "text-rose-700",
        )
        kpi_depose_val, kpi_depose_sub = _kpi_card(
            "Déposé en banque",
            "Remises au statut 'deposee'",
            "text-slate-800",
        )

    # --- 3. Nouvelle remise espèces & saisie des coupures ---
    with ui.card().classes("w-full p-4"):
        ui.label("Nouvelle remise d'espèces (comptage billets & pièces)").classes(
            "text-base font-semibold text-slate-800 mb-3"
        )

        with ui.grid().classes("w-full grid-cols-1 md:grid-cols-4 gap-3 mb-4 items-end"):
            inp_date_remise = _champ_date_fr(
                "Date de remise (jj/mm/aaaa)",
                value=state["date_remise"],
            ).classes("w-full")
            inp_reference = ui.input(
                label="Référence bordereau / enveloppe",
                placeholder="Ex. ESP-2026-01",
            ).classes("w-full")
            inp_libelle = ui.input(
                label="Libellé",
                placeholder="Ex. Dépôt espèces décembre",
            ).classes("w-full")
            inp_notes = ui.input(
                label="Notes",
                placeholder="Optionnel",
            ).classes("w-full")

        inputs_coupures: dict[Decimal, ui.number] = {}
        labels_sous_totaux: dict[Decimal, ui.label] = {}

        def _on_coupure_change(valeur: Decimal, e):
            try:
                qte = max(0, int(e.value or 0))
            except (TypeError, ValueError):
                qte = 0
            state["coupures"][valeur] = qte
            _rafraichir_totaux_coupures()

        with ui.grid().classes("w-full grid-cols-1 lg:grid-cols-2 gap-4"):
            with ui.card().classes("p-3 bg-slate-50 border border-slate-200"):
                ui.label("Billets").classes("text-sm font-bold text-slate-700 mb-2")
                for type_c, val in COUPURES_EURO:
                    if type_c != "billet":
                        continue
                    with ui.row().classes("w-full items-center justify-between py-1 border-b border-slate-100"):
                        ui.label(_fmt_eur(val)).classes("w-24 font-medium text-slate-700")
                        num = ui.number(
                            value=0,
                            min=0,
                            step=1,
                            format="%.0f",
                            on_change=lambda e, v=val: _on_coupure_change(v, e),
                        ).props("dense outlined").classes("w-28")
                        inputs_coupures[val] = num
                        st_lbl = ui.label("0,00 €").classes("w-24 text-right font-mono text-sm text-slate-600")
                        labels_sous_totaux[val] = st_lbl

            with ui.card().classes("p-3 bg-slate-50 border border-slate-200"):
                ui.label("Pièces").classes("text-sm font-bold text-slate-700 mb-2")
                for type_c, val in COUPURES_EURO:
                    if type_c != "piece":
                        continue
                    with ui.row().classes("w-full items-center justify-between py-1 border-b border-slate-100"):
                        ui.label(_fmt_eur(val)).classes("w-24 font-medium text-slate-700")
                        num = ui.number(
                            value=0,
                            min=0,
                            step=1,
                            format="%.0f",
                            on_change=lambda e, v=val: _on_coupure_change(v, e),
                        ).props("dense outlined").classes("w-28")
                        inputs_coupures[val] = num
                        st_lbl = ui.label("0,00 €").classes("w-24 text-right font-mono text-sm text-slate-600")
                        labels_sous_totaux[val] = st_lbl

        with ui.row().classes("w-full items-center justify-between flex-wrap gap-3 mt-4 pt-3 border-t border-slate-200"):
            with ui.row().classes("items-center gap-6 flex-wrap"):
                lbl_total_billets = ui.label("Billets : 0,00 € (0)").classes("text-sm text-slate-700")
                lbl_total_pieces = ui.label("Pièces : 0,00 € (0)").classes("text-sm text-slate-700")
                lbl_total_remise = ui.label("Total remise : 0,00 €").classes(
                    "text-base font-bold text-blue-900"
                )

            with ui.row().classes("items-center gap-2"):
                btn_vider_coupures = ui.button("Réinitialiser", icon="clear").props("flat color=slate")
                btn_creer_remise = ui.button("Enregistrer la remise", icon="add_card").props("color=primary")

    # --- 4. Onglets Remises & Mouvements Espèces ---
    with ui.card().classes("w-full p-4"):
        with ui.tabs().classes("w-full") as tabs:
            tab_remises = ui.tab("Remises & Bordereaux PDF", icon="receipt_long")
            tab_mouvements = ui.tab("Mouvements espèces", icon="list_alt")

        remises_cols = [
            {"name": "id", "label": "N°", "field": "id", "align": "left"},
            {"name": "date_remise_fmt", "label": "Date remise", "field": "date_remise_fmt", "align": "left"},
            {"name": "saison_code", "label": "Saison", "field": "saison_code", "align": "left"},
            {"name": "reference", "label": "Référence", "field": "reference", "align": "left"},
            {"name": "libelle", "label": "Libellé", "field": "libelle", "align": "left"},
            {"name": "coupures_resume", "label": "Billets / Pièces", "field": "coupures_resume", "align": "right"},
            {"name": "montant_fmt", "label": "Montant", "field": "montant_fmt", "align": "right"},
            {"name": "statut_lbl", "label": "Statut", "field": "statut_lbl", "align": "left"},
            {"name": "date_depot_fmt", "label": "Date dépôt", "field": "date_depot_fmt", "align": "left"},
            {"name": "actions", "label": "Actions", "field": "actions", "align": "right"},
        ]

        mouvements_cols = [
            {"name": "date_fmt", "label": "Date", "field": "date_fmt", "align": "left"},
            {"name": "sens_lbl", "label": "Type", "field": "sens_lbl", "align": "left"},
            {"name": "saison_code", "label": "Saison", "field": "saison_code", "align": "left"},
            {"name": "tiers", "label": "Tiers", "field": "tiers", "align": "left"},
            {"name": "categorie", "label": "Catégorie", "field": "categorie", "align": "left"},
            {"name": "montant_fmt", "label": "Montant", "field": "montant_fmt", "align": "right"},
        ]

        with ui.tab_panels(tabs, value=tab_remises).classes("w-full mt-2"):
            with ui.tab_panel(tab_remises):
                tbl_remises = ui.table(columns=remises_cols, rows=[], row_key="id").classes("w-full")
                tbl_remises.add_slot(
                    "body-cell-actions",
                    """
                    <q-td :props="props" class="q-gutter-xs">
                        <q-btn flat dense round icon="picture_as_pdf" color="primary"
                            @click="$parent.$emit('pdf', props.row.id)">
                            <q-tooltip>Télécharger le bordereau PDF</q-tooltip>
                        </q-btn>
                        <q-btn v-if="props.row.statut === 'en_preparation'" flat dense round
                            icon="check_circle" color="positive"
                            @click="$parent.$emit('deposer', props.row.id)">
                            <q-tooltip>Marquer comme déposée en banque</q-tooltip>
                        </q-btn>
                        <q-btn v-if="props.row.statut === 'en_preparation'" flat dense round
                            icon="delete" color="negative"
                            @click="$parent.$emit('supprimer', props.row.id)">
                            <q-tooltip>Supprimer la remise</q-tooltip>
                        </q-btn>
                    </q-td>
                    """,
                )

            with ui.tab_panel(tab_mouvements):
                tbl_mouvements = ui.table(columns=mouvements_cols, rows=[], row_key="id").classes("w-full")

    # --- Helpers de rafraîchissement ---
    def _rafraichir_totaux_coupures() -> dict:
        resume = calculer_totaux_coupures(state["coupures"])
        for l in resume["lignes"]:
            val = l["valeur_unitaire"]
            if val in labels_sous_totaux:
                labels_sous_totaux[val].set_text(_fmt_eur(l["sous_total"]))

        lbl_total_billets.set_text(
            f"Billets : {_fmt_eur(resume['total_billets'])} ({resume['nb_billets']})"
        )
        lbl_total_pieces.set_text(
            f"Pièces : {_fmt_eur(resume['total_pieces'])} ({resume['nb_pieces']})"
        )
        lbl_total_remise.set_text(f"Total remise : {_fmt_eur(resume['total_general'])}")
        return resume

    def _reinitialiser_formulaire_remise() -> None:
        for val, qte in list(state["coupures"].items()):
            state["coupures"][val] = 0
            if val in inputs_coupures:
                inputs_coupures[val].value = 0
        inp_reference.value = ""
        inp_libelle.value = ""
        inp_notes.value = ""
        _rafraichir_totaux_coupures()

    def _rafraichir_tout() -> None:
        try:
            etat = obtenir_etat_caisse(saison_id=state["saison_id"])
        except CaisseEspecesErreur as exc:
            ui.notify(str(exc), type="warning")
            return

        kpi_solde_val.set_text(_fmt_eur(etat["solde_actuel"]))
        kpi_solde_sub.set_text(
            "Report + entrées − dépenses − dépôts"
            if etat["report_ouverture"] is not None
            else "Entrées − dépenses − dépôts"
        )
        kpi_dispo_val.set_text(_fmt_eur(etat["disponible_depot"]))
        kpi_dispo_sub.set_text(
            f"En préparation : {_fmt_eur(etat['total_en_preparation'])}"
        )
        kpi_entrees_val.set_text(_fmt_eur(etat["total_entrees"]))
        kpi_depenses_val.set_text(_fmt_eur(etat["total_depenses"]))
        kpi_depose_val.set_text(_fmt_eur(etat["total_depose_banque"]))

        if etat["report_ouverture"] is not None:
            mode_report = "figé" if etat["report_fige"] else "calculé auto"
            statut_saison = "Clôturée" if etat["saison_cloturee"] else "Ouverte"
            saison_resume_label.set_text(
                f"Saison ({statut_saison}) • Report d'ouverture ({mode_report}) : "
                f"{_fmt_eur(etat['report_ouverture'])}  |  "
                f"Solde fin de saison : {_fmt_eur(etat['solde_fin_saison'])}"
            )
        else:
            saison_resume_label.set_text("Vue globale toutes saisons confondues.")

        remises = lister_remises_especes()
        rows_remises = []
        for r in remises:
            rows_remises.append(
                {
                    "id": r["id"],
                    "date_remise_fmt": _fmt_date(r.get("date_remise")),
                    "date_depot_fmt": _fmt_date(r.get("date_depot")),
                    "saison_code": r.get("saison_code") or "-",
                    "reference": r.get("reference") or "-",
                    "libelle": r.get("libelle") or "-",
                    "coupures_resume": f"{r.get('nb_billets', 0)} B / {r.get('nb_pieces', 0)} P",
                    "montant_fmt": _fmt_eur(r.get("montant_total")),
                    "statut": r.get("statut"),
                    "statut_lbl": "Déposée" if r.get("statut") == "deposee" else "En préparation",
                }
            )
        tbl_remises.rows = rows_remises
        tbl_remises.update()

        mouvs = lister_mouvements_caisse(saison_id=state["saison_id"], limite=150)
        rows_mouvs = []
        for m in mouvs:
            tiers = (
                (m.get("tiers") or "").strip()
                or " ".join(
                    p for p in [m.get("famille_nom"), m.get("famille_prenom")] if p
                )
                or (m.get("reference") or "-")
            )
            cat_nom = (
                (m.get("categorie_nom") or "").strip()
                or (
                    categories_par_id.get(int(m["id_categorie"]))
                    if m.get("id_categorie") is not None
                    else ""
                )
                or "-"
            )
            rows_mouvs.append(
                {
                    "id": m["id"],
                    "date_fmt": _fmt_date(m.get("date_effective")),
                    "sens_lbl": "Entrée (+)" if int(m.get("sens", 1)) == 1 else "Dépense (-)",
                    "saison_code": m.get("saison_code") or "-",
                    "tiers": tiers,
                    "categorie": cat_nom,
                    "montant_fmt": _fmt_eur(m.get("montant")),
                }
            )
        tbl_mouvements.rows = rows_mouvs
        tbl_mouvements.update()

    # --- Actions ---
    def _on_saison_change(e):
        state["saison_id"] = e.value
        _rafraichir_tout()

    saison_select.on_value_change(_on_saison_change)
    btn_actualiser.on_click(_rafraichir_tout)
    btn_vider_coupures.on_click(_reinitialiser_formulaire_remise)

    def _ouvrir_dialogue_mouvement():
        categories_actives = lister_categories_mouvements(actifs_uniquement=True)
        options_categories: dict[int, str] = {
            int(c["id"]): c["nom"] for c in categories_actives
        }
        if not options_categories:
            ui.notify("Aucune catégorie de mouvement active configurée.", type="warning")
            return

        categorie_defaut = next(iter(options_categories))
        sens_courant = {"val": -1}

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
            ui.label("Nouveau mouvement d'espèces").classes(
                "text-lg font-semibold text-slate-900 mb-2"
            )

            with ui.row().classes("w-full gap-2 mb-3"):
                btn_sens_depense = ui.button(
                    "Dépense (-)",
                    icon="remove_circle",
                    on_click=lambda: _definir_sens(-1),
                ).props("flat no-caps").classes(classes_depense_actif)

                btn_sens_recette = ui.button(
                    "Recette (+)",
                    icon="add_circle",
                    on_click=lambda: _definir_sens(1),
                ).props("flat no-caps").classes(classes_recette_inactif)

            with ui.row().classes("w-full gap-3 items-end"):
                num_montant = ui.number(
                    label="Montant (€) *",
                    value=None,
                    min=0.01,
                    step=0.01,
                    format="%.2f",
                ).classes("flex-1")

                inp_date_op = _champ_date_fr(
                    "Date opération *",
                    value=formater_date_fr(date.today()),
                ).classes("flex-1")

            with ui.row().classes("w-full gap-3 mt-2 items-end"):
                inp_tiers_mouv = ui.input(
                    label="Tiers *",
                    placeholder="Ex. Fournisseur, membre, banque...",
                ).classes("flex-1")

                sel_categorie_mouv = ui.select(
                    options=options_categories,
                    value=categorie_defaut,
                    label="Catégorie *",
                ).classes("flex-1")

            with ui.row().classes("w-full gap-3 mt-2 items-end"):
                inp_ref_mouv = ui.input(
                    label="Référence / justificatif",
                    placeholder="Optionnel",
                ).classes("flex-1")

                inp_notes_mouv = ui.input(
                    label="Notes / Particularité",
                    placeholder="Optionnel",
                ).classes("flex-1")

            def _definir_sens(nouveau_sens: int) -> None:
                sens_courant["val"] = int(nouveau_sens)
                if sens_courant["val"] == -1:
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

            _definir_sens(-1)

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")

                def _valider_mouvement():
                    tiers_txt = (inp_tiers_mouv.value or "").strip()
                    if not tiers_txt:
                        ui.notify("Le champ tiers est obligatoire.", type="warning")
                        return

                    if sel_categorie_mouv.value is None:
                        ui.notify("La catégorie est obligatoire.", type="warning")
                        return

                    try:
                        d_op = parser_date_fr((inp_date_op.value or "").strip())
                        mouv_id = creer_mouvement_especes(
                            sens=int(sens_courant["val"]),
                            montant=Decimal(str(num_montant.value or 0)),
                            date_operation=d_op,
                            saison_id=state["saison_id"],
                            tiers=tiers_txt,
                            id_categorie=int(sel_categorie_mouv.value),
                            libelle=None,
                            reference=inp_ref_mouv.value,
                            notes=inp_notes_mouv.value,
                            verifier_solde_depense=False,
                        )
                        dlg.close()
                        ui.notify(f"Mouvement espèces n° {mouv_id} enregistré.", type="positive")
                        _rafraichir_tout()
                    except ValueError as exc:
                        ui.notify(str(exc), type="warning")
                    except (TypeError, CaisseEspecesErreur) as exc:
                        ui.notify(str(exc), type="warning")

                ui.button("Enregistrer", on_click=_valider_mouvement)

        dlg.open()

    btn_nouveau_mouvement.on_click(_ouvrir_dialogue_mouvement)

    def _on_creer_remise():
        try:
            d_remise = parser_date_fr((inp_date_remise.value or "").strip())
        except ValueError as exc:
            ui.notify(str(exc), type="warning")
            return

        try:
            remise_id = creer_remise_especes(
                saison_id=state["saison_id"],
                date_remise=d_remise,
                coupures=state["coupures"],
                reference=inp_reference.value,
                libelle=inp_libelle.value,
                notes=inp_notes.value,
            )
            ui.notify(f"Remise espèces n° {remise_id} enregistrée.", type="positive")
            _reinitialiser_formulaire_remise()
            _rafraichir_tout()
        except CaisseEspecesErreur as exc:
            ui.notify(str(exc), type="warning")

    btn_creer_remise.on_click(_on_creer_remise)

    def _ouvrir_dialogue_saison():
        if state["saison_id"] is None:
            ui.notify("Sélectionne d'abord une saison précise.", type="info")
            return

        etat = obtenir_etat_caisse(saison_id=state["saison_id"])
        with ui.dialog() as dlg, ui.card().classes("w-full max-w-md p-4"):
            ui.label("Report & clôture de saison").classes("text-lg font-semibold text-slate-900")
            ui.label(
                f"Solde estimé en fin de saison : {_fmt_eur(etat['solde_fin_saison'])}"
            ).classes("text-sm text-slate-600 mt-1")

            num_report = ui.number(
                label="Report d'ouverture (€)",
                value=float(etat["report_ouverture"] or 0),
                step=0.01,
                format="%.2f",
            ).classes("w-full mt-3")

            chk_cloture = ui.checkbox(
                "Marquer la saison comme clôturée (figée)",
                value=bool(etat["saison_cloturee"]),
            ).classes("mt-2")

            txt_notes_saison = ui.input(
                label="Notes de saison",
                placeholder="Ex. Clôture saison et report vers saison suivante",
            ).classes("w-full mt-2")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")

                def _sauver_saison():
                    enregistrer_caisse_saison(
                        saison_id=int(state["saison_id"]),
                        report_ouverture=Decimal(str(num_report.value or 0)),
                        cloturee=bool(chk_cloture.value),
                        notes=txt_notes_saison.value,
                    )
                    dlg.close()
                    ui.notify("Paramètres de caisse de la saison enregistrés.", type="positive")
                    _rafraichir_tout()

                def _cloturer_et_reporter():
                    try:
                        report_suivant = cloturer_saison_et_reporter(
                            saison_id=int(state["saison_id"]),
                            notes=txt_notes_saison.value,
                        )
                        dlg.close()
                        ui.notify(
                            f"Saison clôturée. Report vers saison suivante : {_fmt_eur(report_suivant)}.",
                            type="positive",
                        )
                        _rafraichir_tout()
                    except CaisseEspecesErreur as exc:
                        ui.notify(str(exc), type="warning")

                ui.button("Enregistrer", on_click=_sauver_saison).props("outline color=primary")
                ui.button("Clôturer & reporter", on_click=_cloturer_et_reporter).props("color=positive")

        dlg.open()

    btn_config_saison.on_click(_ouvrir_dialogue_saison)

    def _on_pdf(e):
        remise_id = int(e.args)
        try:
            pdf_bytes = generer_bordereau_especes_pdf(remise_id)
            ui.download(pdf_bytes, filename=f"bordereau_especes_{remise_id}.pdf")
        except CaisseEspecesErreur as exc:
            ui.notify(str(exc), type="warning")

    def _on_deposer(e):
        remise_id = int(e.args)
        with ui.dialog() as dlg, ui.card().classes("w-full max-w-sm p-4"):
            ui.label(f"Valider le dépôt — Remise n° {remise_id}").classes("text-base font-semibold text-slate-900")
            inp_date_dep = _champ_date_fr(
                "Date de dépôt en banque *",
                value=formater_date_fr(date.today()),
            ).classes("w-full mt-3")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")

                def _confirmer_depot():
                    try:
                        d_dep = parser_date_fr((inp_date_dep.value or "").strip())
                        marquer_remise_especes_deposee(remise_id, d_dep)
                        dlg.close()
                        ui.notify(f"Remise n° {remise_id} marquée comme déposée.", type="positive")
                        _rafraichir_tout()
                    except ValueError as exc:
                        ui.notify(str(exc), type="warning")
                    except CaisseEspecesErreur as exc:
                        ui.notify(str(exc), type="warning")

                ui.button("Valider", on_click=_confirmer_depot).props("color=positive")
        dlg.open()

    def _on_supprimer(e):
        remise_id = int(e.args)
        try:
            supprimer_remise_especes(remise_id)
            ui.notify(f"Remise n° {remise_id} supprimée.", type="positive")
            _rafraichir_tout()
        except CaisseEspecesErreur as exc:
            ui.notify(str(exc), type="warning")

    tbl_remises.on("pdf", _on_pdf)
    tbl_remises.on("deposer", _on_deposer)
    tbl_remises.on("supprimer", _on_supprimer)

    _rafraichir_totaux_coupures()
    _rafraichir_tout()