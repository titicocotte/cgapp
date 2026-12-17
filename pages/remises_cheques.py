from datetime import date
from decimal import Decimal
from nicegui import ui
from services.bordereau_pdf_service import generer_bordereau_pdf
from services.reglements_service import lister_modes_reglement
from services.remises_cheques_service import (
    RemiseChequesErreur,
    creer_remise_cheques,
    lister_cheques_disponibles,
    lister_cheques_remise,
    lister_remises_cheques,
    marquer_remise_deposee,
    modifier_remise_cheques,
    retirer_cheque_de_remise,
    supprimer_remise_cheques,
)
from services.saisons_service import lister_saisons
from utils.dates_fr import formater_date_fr, parser_date_fr

MOIS_FR = {
    "01": "Janvier",
    "02": "Février",
    "03": "Mars",
    "04": "Avril",
    "05": "Mai",
    "06": "Juin",
    "07": "Juillet",
    "08": "Août",
    "09": "Septembre",
    "10": "Octobre",
    "11": "Novembre",
    "12": "Décembre",
}


def _formater_eur(montant: Decimal | float | int | None) -> str:
    if montant is None:
        return "0,00 €"
    val = Decimal(str(montant)).quantize(Decimal("0.01"))
    return f"{str(val).replace('.', ',')} €"


def _formater_mois_label(mois_cle: str) -> str:
    if not mois_cle or "-" not in mois_cle:
        return mois_cle or "Date non définie"
    annee, mois = mois_cle.split("-", 1)
    return f"{MOIS_FR.get(mois, mois)} {annee}"


def _nom_famille(ligne: dict) -> str:
    prenom = (ligne.get("famille_prenom") or "").strip()
    nom = (ligne.get("famille_nom") or "").strip()
    return f"{prenom} {nom}".strip() or f"Famille #{ligne.get('id_famille')}"


def _libelle_payeur(ligne: dict) -> str:
    famille_txt = _nom_famille(ligne)
    emetteur_txt = (ligne.get("emetteur") or "").strip()
    if emetteur_txt:
        return f"{famille_txt} (Émetteur : {emetteur_txt})"
    return famille_txt


def _champ_date_fr(label: str, value: str = "") -> ui.date_input:
    champ = ui.date_input(label, value=value)
    champ.picker.props('mask="DD/MM/YYYY" first-day-of-week="1"')
    return champ


def contenu_remises_cheques() -> None:
    saisons = lister_saisons()
    options_saisons = {s["id"]: f"{s['code']} — {s['nom']}" for s in saisons}
    saison_active = next((s for s in saisons if s["est_active"]), None)
    saison_defaut = (
        saison_active["id"] if saison_active else (saisons[0]["id"] if saisons else None)
    )

    modes = lister_modes_reglement(actifs_uniquement=True)
    options_modes = {int(m["id"]): m["libelle"] for m in modes}
    mode_cheque = next(
        (m for m in modes if "chèque" in (m.get("libelle") or "").lower()),
        None,
    )
    mode_defaut = (
        int(mode_cheque["id"])
        if mode_cheque
        else (int(modes[0]["id"]) if modes else None)
    )

    with ui.column().classes("w-full max-w-5xl gap-2 mb-3"):
        with ui.row().classes("w-full items-center justify-between gap-3"):
            with ui.column().classes("gap-0"):
                ui.label("Remises").classes("text-2xl font-bold text-slate-900")
                ui.label(
                    "Préparation des bordereaux et suivi des dépôts en banque"
                ).classes("text-xs text-slate-500")

            ui.button(
                "Retour au tableau de bord",
                icon="arrow_back",
                on_click=lambda: ui.navigate.to("/"),
            ).props("flat")

        with ui.row().classes("w-full items-end gap-3 flex-wrap mt-1"):
            select_saison = ui.select(
                options=options_saisons,
                value=saison_defaut,
                label="Saison",
            ).classes("w-64")
            select_mode = ui.select(
                options=options_modes,
                value=mode_defaut,
                label="Mode de règlement",
            ).classes("w-56")

    if saison_defaut is None and not options_saisons:
        ui.label("Aucune saison configurée.").classes("text-gray-500 italic")
        return

    if mode_defaut is None and not options_modes:
        ui.label("Aucun mode de règlement actif configuré.").classes(
            "text-gray-500 italic"
        )
        return

    with ui.tabs().classes("w-full max-w-5xl") as onglets:
        tab_preparer = ui.tab("Préparer une remise", icon="playlist_add_check")
        tab_bordereaux = ui.tab("Bordereaux / Dépôts", icon="account_balance")

    with ui.tab_panels(onglets, value=tab_preparer).classes("w-full max-w-5xl mt-4"):
        # --- ONGLET 1 : PRÉPARER UNE REMISE ---
        with ui.tab_panel(tab_preparer):
            cheques_coches: set[int] = set()
            cheques_courants: list[dict] = []

            with ui.row().classes(
                "w-full items-end justify-between gap-3 mb-3 flex-wrap"
            ):
                select_mois = ui.select(
                    options={"tous": "Tous les mois"},
                    value="tous",
                    label="Mois d'encaissement",
                ).classes("w-52")

                with ui.row().classes("items-center gap-2"):
                    ui.button(
                        "Tout cocher",
                        icon="check_box",
                        on_click=lambda: _cocher_tout(True),
                    ).props("flat dense")
                    ui.button(
                        "Tout décocher",
                        icon="check_box_outline_blank",
                        on_click=lambda: _cocher_tout(False),
                    ).props("flat dense")

            conteneur_selection = ui.row().classes(
                "w-full items-center justify-between gap-3 p-3 mb-3 bg-blue-50 border border-blue-200 rounded-lg flex-wrap"
            )
            conteneur_cheques = ui.column().classes("w-full gap-2")

            def _synchroniser_mois() -> None:
                prev = select_mois.value
                tous = lister_cheques_disponibles(
                    select_saison.value,
                    select_mode.value,
                    mois_yyyymm="tous",
                )
                cles: list[str] = []
                for c in tous:
                    mc = c.get("mois_cle")
                    if mc and mc not in cles:
                        cles.append(mc)
                opts = {"tous": "Tous les mois"}
                for mc in cles:
                    opts[mc] = _formater_mois_label(mc)
                select_mois.options = opts
                select_mois.value = prev if prev in opts else "tous"
                select_mois.update()

            def _maj_resume_selection() -> None:
                conteneur_selection.clear()
                selectionnes = [
                    c for c in cheques_courants if int(c["id"]) in cheques_coches
                ]
                total_sel = sum(
                    (Decimal(str(c["montant"])) for c in selectionnes),
                    Decimal("0.00"),
                ).quantize(Decimal("0.01"))
                lib_mode = (
                    options_modes.get(int(select_mode.value), "")
                    if select_mode.value is not None
                    else ""
                )

                with conteneur_selection:
                    with ui.column().classes("gap-0.5"):
                        ui.label(
                            f"Sélection ({lib_mode}) : {len(selectionnes)} opération(s)  •  Total : {_formater_eur(total_sel)}"
                        ).classes("text-sm font-bold text-blue-900")
                        ui.label(
                            "Cochez les règlements à regrouper dans le bordereau de remise."
                        ).classes("text-xs text-blue-800")

                    ui.button(
                        "Créer la remise",
                        icon="post_add",
                        on_click=lambda: _ouvrir_dialogue_creation_remise(
                            selectionnes, total_sel
                        ),
                    ).props("dense").set_enabled(len(selectionnes) > 0)

            def _cocher_tout(etat: bool) -> None:
                cheques_coches.clear()
                if etat:
                    for c in cheques_courants:
                        cheques_coches.add(int(c["id"]))
                rafraichir_cheques()

            def _basculer_coche(cheque_id: int, coche: bool) -> None:
                if coche:
                    cheques_coches.add(cheque_id)
                else:
                    cheques_coches.discard(cheque_id)
                _maj_resume_selection()

            def _ouvrir_dialogue_creation_remise(
                selectionnes: list[dict], total_sel: Decimal
            ) -> None:
                if (
                    not selectionnes
                    or select_saison.value is None
                    or select_mode.value is None
                ):
                    return

                mid_courant = int(select_mode.value)
                lib_mode = options_modes.get(mid_courant, "")

                with ui.dialog() as dlg, ui.card().classes("w-full max-w-md p-4"):
                    ui.label("Nouvelle remise").classes("text-lg font-semibold mb-1")
                    ui.label(
                        f"Mode : {lib_mode}  •  {len(selectionnes)} opération(s) pour {_formater_eur(total_sel)}"
                    ).classes("text-sm text-gray-700 mb-3")

                    c_date = _champ_date_fr(
                        "Date de remise *", value=formater_date_fr(date.today())
                    ).classes("w-full")
                    c_reference = ui.input(
                        "N° / Référence de remise",
                        placeholder="Ex. REM-2026-12-01",
                    ).classes("w-full mt-2")
                    c_libelle = ui.input(
                        "Libellé du bordereau",
                        placeholder=f"Ex. Remise {lib_mode} Décembre 2026",
                    ).classes("w-full mt-2")
                    c_notes = ui.input(
                        "Notes (optionnel)",
                    ).classes("w-full mt-2")

                    def _valider() -> None:
                        try:
                            d_rem = parser_date_fr((c_date.value or "").strip())
                        except ValueError as exc:
                            ui.notify(str(exc), type="warning")
                            return

                        try:
                            creer_remise_cheques(
                                saison_id=int(select_saison.value),
                                mode_reglement_id=mid_courant,
                                reglement_ids=[int(c["id"]) for c in selectionnes],
                                date_remise=d_rem,
                                reference=c_reference.value,
                                libelle=c_libelle.value,
                                notes=c_notes.value,
                            )
                            cheques_coches.clear()
                            dlg.close()
                            ui.notify("Remise créée", type="positive")
                            rafraichir_tout()
                        except RemiseChequesErreur as exc:
                            ui.notify(str(exc), type="warning")
                        except Exception as exc:
                            ui.notify(f"Erreur base de données : {exc}", type="negative")

                    with ui.row().classes("w-full justify-end gap-2 mt-4"):
                        ui.button("Annuler", on_click=dlg.close).props("flat")
                        ui.button("Créer la remise", on_click=_valider)

                dlg.open()

            def rafraichir_cheques() -> None:
                nonlocal cheques_courants
                conteneur_cheques.clear()
                cheques_courants = lister_cheques_disponibles(
                    select_saison.value,
                    select_mode.value,
                    mois_yyyymm=select_mois.value,
                )
                ids_dispos = {int(c["id"]) for c in cheques_courants}
                cheques_coches.intersection_update(ids_dispos)

                _maj_resume_selection()

                with conteneur_cheques:
                    if not cheques_courants:
                        ui.label(
                            "Aucune opération en attente de remise pour cette sélection."
                        ).classes("text-sm text-gray-500 italic p-2")
                        return

                    for c in cheques_courants:
                        cid = int(c["id"])
                        est_coche = cid in cheques_coches
                        date_enc_str = formater_date_fr(c.get("date_encaissement"))
                        date_reg_str = formater_date_fr(c.get("date_reglement"))
                        banque_txt = (c.get("banque") or "").strip()

                        with ui.card().classes(
                            "w-full p-2.5 bg-white border border-gray-200"
                        ):
                            with ui.row().classes(
                                "w-full items-center justify-between gap-2 no-wrap"
                            ):
                                with ui.row().classes("items-center gap-3 min-w-0"):
                                    ui.checkbox(
                                        value=est_coche,
                                        on_change=lambda e, item_id=cid: _basculer_coche(
                                            item_id, bool(e.value)
                                        ),
                                    )
                                    with ui.column().classes("gap-0.5 min-w-0"):
                                        with ui.row().classes("items-center gap-2 flex-wrap"):
                                            ui.label(date_enc_str).classes(
                                                "text-sm font-bold text-blue-900"
                                            )
                                            ui.label(_libelle_payeur(c)).classes(
                                                "text-sm font-semibold text-gray-900"
                                            )
                                            ui.label(_formater_eur(c["montant"])).classes(
                                                "text-sm font-bold text-gray-900"
                                            )
                                            if banque_txt:
                                                ui.badge(
                                                    f"Banque : {banque_txt}",
                                                    color="teal",
                                                ).props("outline")
                                            if c.get("reference"):
                                                ui.badge(
                                                    f"Réf. {c['reference']}",
                                                    color="blue-grey",
                                                )

                                        infos = [f"Reçu le {date_reg_str}"]
                                        if c.get("notes"):
                                            infos.append(f"Notes : {c['notes']}")
                                        ui.label("  •  ".join(infos)).classes(
                                            "text-xs text-gray-600 truncate"
                                        )

        # --- ONGLET 2 : BORDEREAUX / DÉPÔTS ---
        with ui.tab_panel(tab_bordereaux):
            conteneur_bordereaux = ui.column().classes("w-full gap-3")

            def _telecharger_pdf_remise(remise: dict) -> None:
                try:
                    pdf_bytes, nom_fichier = generer_bordereau_pdf(
                        remise_id=int(remise["id"]),
                        saison_id=select_saison.value,
                    )
                    ui.download(pdf_bytes, filename=nom_fichier)
                except RemiseChequesErreur as exc:
                    ui.notify(str(exc), type="warning")
                except Exception as exc:
                    ui.notify(f"Erreur génération PDF : {exc}", type="negative")

            def _ouvrir_dialogue_edition_remise(remise: dict) -> None:
                titre_bord = remise.get("libelle") or f"Remise #{remise['id']}"
                with ui.dialog() as dlg_edit, ui.card().classes("w-full max-w-md p-4"):
                    ui.label(f"Modifier — {titre_bord}").classes(
                        "text-lg font-semibold mb-2"
                    )

                    c_date = _champ_date_fr(
                        "Date de remise *",
                        value=formater_date_fr(remise.get("date_remise")),
                    ).classes("w-full")
                    c_reference = ui.input(
                        "N° / Référence de remise",
                        placeholder="Ex. REM-2026-12-01",
                        value=remise.get("reference") or "",
                    ).classes("w-full mt-2")
                    c_libelle = ui.input(
                        "Libellé du bordereau",
                        placeholder="Ex. Remise chèques Décembre 2026",
                        value=remise.get("libelle") or "",
                    ).classes("w-full mt-2")
                    c_notes = ui.input(
                        "Notes (optionnel)",
                        value=remise.get("notes") or "",
                    ).classes("w-full mt-2")

                    def _enregistrer() -> None:
                        try:
                            d_rem = parser_date_fr((c_date.value or "").strip())
                        except ValueError as exc:
                            ui.notify(str(exc), type="warning")
                            return

                        try:
                            modifier_remise_cheques(
                                remise_id=int(remise["id"]),
                                date_remise=d_rem,
                                reference=c_reference.value,
                                libelle=c_libelle.value,
                                notes=c_notes.value,
                            )
                            dlg_edit.close()
                            ui.notify("Bordereau mis à jour", type="positive")
                            rafraichir_tout()
                        except RemiseChequesErreur as exc:
                            ui.notify(str(exc), type="warning")
                        except Exception as exc:
                            ui.notify(f"Erreur base de données : {exc}", type="negative")

                    with ui.row().classes("w-full justify-end gap-2 mt-4"):
                        ui.button("Annuler", on_click=dlg_edit.close).props("flat")
                        ui.button("Enregistrer", on_click=_enregistrer)

                dlg_edit.open()

            def _ouvrir_detail_remise(remise: dict) -> None:
                cheques_lies = lister_cheques_remise(int(remise["id"]))
                est_deposee = remise.get("statut") == "deposee"
                titre_bord = remise.get("libelle") or f"Remise #{remise['id']}"
                ref_bord = (remise.get("reference") or "").strip()
                mode_bord = (remise.get("mode_reglement") or "").strip()

                with ui.dialog() as dlg_det, ui.card().classes(
                    "w-full max-w-2xl p-4"
                ):
                    ui.label(f"{titre_bord} — Détail des opérations").classes(
                        "text-lg font-semibold mb-1"
                    )
                    parts_info = []
                    if mode_bord:
                        parts_info.append(f"Mode : {mode_bord}")
                    if ref_bord:
                        parts_info.append(f"Réf. : {ref_bord}")
                    parts_info.append(
                        f"Date de remise : {formater_date_fr(remise.get('date_remise'))}"
                    )
                    parts_info.append(f"{remise.get('nb_cheques', 0)} opération(s)")
                    parts_info.append(f"Total : {_formater_eur(remise.get('montant_total'))}")
                    ui.label("  •  ".join(parts_info)).classes(
                        "text-xs text-gray-600 mb-3"
                    )

                    with ui.column().classes(
                        "w-full gap-2 max-h-[55vh] overflow-y-auto"
                    ):
                        for ch in cheques_lies:
                            banque_txt = (ch.get("banque") or "").strip()
                            with ui.card().classes(
                                "w-full p-2 bg-gray-50 border border-gray-200"
                            ):
                                with ui.row().classes(
                                    "w-full items-center justify-between gap-2"
                                ):
                                    with ui.column().classes("gap-0"):
                                        ui.label(
                                            f"{_libelle_payeur(ch)} — {_formater_eur(ch['montant'])}"
                                        ).classes("text-sm font-semibold")
                                        d_enc = formater_date_fr(
                                            ch.get("date_encaissement")
                                        )
                                        details = [f"Encaissement : {d_enc}"]
                                        if banque_txt:
                                            details.append(f"Banque : {banque_txt}")
                                        if ch.get("reference"):
                                            details.append(f"Réf. {ch['reference']}")
                                        ui.label("  •  ".join(details)).classes(
                                            "text-xs text-gray-600"
                                        )

                                    if not est_deposee:
                                        ui.button(
                                            icon="remove_circle_outline",
                                            color="negative",
                                            on_click=lambda _e, rid=int(ch["id"]): (
                                                retirer_cheque_de_remise(
                                                    int(remise["id"]), rid
                                                ),
                                                dlg_det.close(),
                                                ui.notify(
                                                    "Opération retirée de la remise",
                                                    type="positive",
                                                ),
                                                rafraichir_tout(),
                                            ),
                                        ).props("flat round dense").tooltip(
                                            "Retirer de cette remise"
                                        )

                    with ui.row().classes("w-full justify-end mt-4"):
                        ui.button("Fermer", on_click=dlg_det.close).props("flat")

                dlg_det.open()

            def _ouvrir_dialogue_depot(remise: dict) -> None:
                titre_bord = remise.get("libelle") or f"Remise #{remise['id']}"
                ref_bord = (remise.get("reference") or "").strip()
                with ui.dialog() as dlg_dep, ui.card().classes("w-full max-w-sm p-4"):
                    ui.label("Valider le dépôt en banque").classes(
                        "text-lg font-semibold mb-1"
                    )
                    ref_txt = f" [{ref_bord}]" if ref_bord else ""
                    ui.label(
                        f"{titre_bord}{ref_txt} ({remise.get('nb_cheques', 0)} opération(s), "
                        f"{_formater_eur(remise.get('montant_total'))})"
                    ).classes("text-sm text-gray-700 mb-3")
                    ui.label(
                        "Toutes les opérations de cette remise seront marquées comme encaissées."
                    ).classes("text-xs text-green-800 mb-2")

                    c_date_depot = _champ_date_fr(
                        "Date de dépôt *", value=formater_date_fr(date.today())
                    ).classes("w-full")

                    def _confirmer_depot() -> None:
                        try:
                            d_dep = parser_date_fr((c_date_depot.value or "").strip())
                        except ValueError as exc:
                            ui.notify(str(exc), type="warning")
                            return

                        try:
                            marquer_remise_deposee(int(remise["id"]), d_dep)
                            dlg_dep.close()
                            ui.notify(
                                "Remise marquée comme déposée et opérations encaissées",
                                type="positive",
                            )
                            rafraichir_tout()
                        except RemiseChequesErreur as exc:
                            ui.notify(str(exc), type="warning")
                        except Exception as exc:
                            ui.notify(f"Erreur base de données : {exc}", type="negative")

                    with ui.row().classes("w-full justify-end gap-2 mt-4"):
                        ui.button("Annuler", on_click=dlg_dep.close).props("flat")
                        ui.button(
                            "Marquer déposée",
                            color="positive",
                            on_click=_confirmer_depot,
                        )

                dlg_dep.open()

            def _confirmer_suppression_remise(remise: dict) -> None:
                titre_bord = remise.get("libelle") or f"Remise #{remise['id']}"
                with ui.dialog() as dlg_sup, ui.card().classes("w-full max-w-sm p-4"):
                    ui.label("Supprimer le bordereau").classes(
                        "text-lg font-semibold mb-2"
                    )
                    ui.label(
                        f"Supprimer « {titre_bord} » ? Les opérations redeviendront disponibles."
                    ).classes("text-sm text-gray-700")

                    def _supprimer() -> None:
                        try:
                            supprimer_remise_cheques(int(remise["id"]))
                            dlg_sup.close()
                            ui.notify("Bordereau supprimé", type="positive")
                            rafraichir_tout()
                        except RemiseChequesErreur as exc:
                            dlg_sup.close()
                            ui.notify(str(exc), type="warning")
                        except Exception as exc:
                            dlg_sup.close()
                            ui.notify(f"Erreur base de données : {exc}", type="negative")

                    with ui.row().classes("w-full justify-end gap-2 mt-4"):
                        ui.button("Annuler", on_click=dlg_sup.close).props("flat")
                        ui.button("Supprimer", color="negative", on_click=_supprimer)

                dlg_sup.open()

            def rafraichir_bordereaux() -> None:
                conteneur_bordereaux.clear()
                remises = lister_remises_cheques(select_saison.value)

                with conteneur_bordereaux:
                    if not remises:
                        ui.label(
                            "Aucune remise enregistrée pour cette saison."
                        ).classes("text-sm text-gray-500 italic p-2")
                        return

                    for rem in remises:
                        est_deposee = rem.get("statut") == "deposee"
                        titre_bord = rem.get("libelle") or f"Remise #{rem['id']}"
                        ref_bord = (rem.get("reference") or "").strip()
                        mode_bord = (rem.get("mode_reglement") or "").strip()
                        d_rem = formater_date_fr(rem.get("date_remise"))
                        d_dep = (
                            formater_date_fr(rem.get("date_depot"))
                            if rem.get("date_depot")
                            else None
                        )

                        with ui.card().classes(
                            "w-full p-3 bg-white border border-gray-200"
                        ):
                            with ui.row().classes(
                                "w-full items-center justify-between gap-2 flex-wrap"
                            ):
                                with ui.column().classes("gap-0.5"):
                                    with ui.row().classes("items-center gap-2 flex-wrap"):
                                        ui.label(titre_bord).classes(
                                            "text-base font-bold text-gray-900"
                                        )
                                        if mode_bord:
                                            ui.badge(
                                                mode_bord,
                                                color="indigo",
                                            ).props("outline")
                                        if ref_bord:
                                            ui.badge(
                                                f"Réf. {ref_bord}",
                                                color="blue-grey",
                                            )
                                        ui.badge(
                                            "Déposée" if est_deposee else "En préparation",
                                            color="green" if est_deposee else "amber",
                                        )
                                        ui.label(
                                            _formater_eur(rem.get("montant_total"))
                                        ).classes("text-base font-bold text-blue-900")
                                        ui.label(
                                            f"({rem.get('nb_cheques', 0)} opération(s))"
                                        ).classes("text-sm text-gray-600")

                                    infos = [f"Remise du {d_rem}"]
                                    if d_dep:
                                        infos.append(f"Déposée le {d_dep}")
                                    if rem.get("notes"):
                                        infos.append(f"Notes : {rem['notes']}")
                                    ui.label("  •  ".join(infos)).classes(
                                        "text-xs text-gray-600"
                                    )

                                with ui.row().classes("items-center gap-2 flex-wrap"):
                                    ui.button(
                                        "PDF",
                                        icon="picture_as_pdf",
                                        on_click=lambda _e, item=rem: _telecharger_pdf_remise(
                                            item
                                        ),
                                    ).props("dense outline").tooltip(
                                        "Télécharger le bordereau PDF"
                                    )
                                    ui.button(
                                        icon="edit",
                                        on_click=lambda _e, item=rem: _ouvrir_dialogue_edition_remise(
                                            item
                                        ),
                                    ).props("flat round dense").tooltip(
                                        "Modifier le bordereau"
                                    )
                                    ui.button(
                                        "Détail",
                                        icon="visibility",
                                        on_click=lambda _e, item=rem: _ouvrir_detail_remise(
                                            item
                                        ),
                                    ).props("dense flat")

                                    if not est_deposee:
                                        ui.button(
                                            "Déposer en banque",
                                            icon="account_balance",
                                            color="positive",
                                            on_click=lambda _e, item=rem: _ouvrir_dialogue_depot(
                                                item
                                            ),
                                        ).props("dense outline")

                                        ui.button(
                                            icon="delete",
                                            color="negative",
                                            on_click=lambda _e, item=rem: _confirmer_suppression_remise(
                                                item
                                            ),
                                        ).props("flat round dense").tooltip(
                                            "Supprimer le bordereau"
                                        )

    def rafraichir_tout() -> None:
        _synchroniser_mois()
        rafraichir_cheques()
        rafraichir_bordereaux()

    select_saison.on_value_change(lambda _e: rafraichir_tout())
    select_mode.on_value_change(lambda _e: rafraichir_tout())
    select_mois.on_value_change(lambda _e: rafraichir_cheques())

    rafraichir_tout()