from datetime import date
from decimal import Decimal, InvalidOperation
from nicegui import ui
from services.activites_service import (
    ActiviteErreur,
    creer_activite,
    lister_activites_avec_tarif_saison,
    modifier_activite,
    supprimer_activite,
)
from services.param_remises_service import (
    ParamRemiseErreur,
    creer_param_remise,
    deplacer_param_remise,
    lister_param_remises,
    modifier_param_remise,
    supprimer_param_remise,
)
from services.reglements_service import (
    ReglementErreur,
    creer_banque,
    creer_mode_reglement,
    deplacer_banque,
    deplacer_mode_reglement,
    lister_banques,
    lister_modes_reglement,
    modifier_banque,
    modifier_mode_reglement,
    supprimer_banque,
    supprimer_mode_reglement,
)
from services.saisons_service import (
    SaisonErreur,
    activer_saison,
    creer_saison,
    lister_saisons,
    modifier_saison,
    supprimer_saison,
)
from utils.dates_fr import formater_date_fr, parser_date_fr


def _champ_date_fr(label: str, value: str) -> ui.date_input:
    champ = ui.date_input(label, value=value)
    champ.picker.props('mask="DD/MM/YYYY" first-day-of-week="1"')
    return champ


def _valider_montant(valeur: float | None, libelle: str = "Le tarif") -> Decimal:
    if valeur is None:
        raise ValueError(f"{libelle} est obligatoire.")
    try:
        montant = Decimal(str(valeur)).quantize(Decimal("0.01"))
    except InvalidOperation as exc:
        raise ValueError(f"{libelle} est invalide.") from exc
    if montant < Decimal("0.00"):
        raise ValueError(f"{libelle} ne peut pas être négatif.")
    return montant


def _valider_saisie_saison(
    code_val: str,
    nom_val: str,
    debut_val: str,
    fin_val: str,
    tarif_val: float | None,
) -> tuple[str, str, date, date, Decimal]:
    code_net = code_val.strip()
    nom_net = nom_val.strip()
    if not code_net or not nom_net:
        raise ValueError("Le code et le nom sont obligatoires.")

    d_debut = parser_date_fr(debut_val)
    d_fin = parser_date_fr(fin_val)

    if d_fin <= d_debut:
        raise ValueError("La date de fin doit être postérieure à la date de début.")

    tarif_dec = _valider_montant(tarif_val, "Le tarif d'adhésion")
    return code_net, nom_net, d_debut, d_fin, tarif_dec


def _bloc_saisons():
    def ouvrir_dialogue_creation():
        with ui.dialog() as dlg, ui.card().classes("w-full max-w-lg p-4"):
            ui.label("Nouvelle saison").classes("text-lg font-semibold mb-2")

            c_code = ui.input("Code (ex. 2026-2027)").classes("w-full")
            c_nom = ui.input("Nom (ex. Saison 2026 - 2027)").classes("w-full mt-2")

            with ui.row().classes("w-full gap-4 mt-2"):
                c_debut = _champ_date_fr(
                    "Date début (jj/mm/aaaa)",
                    value="01/09/2026",
                ).classes("flex-1")
                c_fin = _champ_date_fr(
                    "Date fin (jj/mm/aaaa)",
                    value="31/08/2027",
                ).classes("flex-1")

            c_tarif = ui.number(
                "Tarif d'adhésion",
                value=0.0,
                min=0,
                step=1,
                precision=2,
                format="%.2f",
                suffix="€",
            ).classes("w-full mt-2")

            c_active = ui.checkbox("Définir comme active", value=False).classes("mt-2")

            def _enregistrer():
                try:
                    c_net, n_net, d_deb, d_fin, tarif_dec = _valider_saisie_saison(
                        c_code.value,
                        c_nom.value,
                        c_debut.value,
                        c_fin.value,
                        c_tarif.value,
                    )
                    creer_saison(
                        code=c_net,
                        nom=n_net,
                        date_debut=d_deb,
                        date_fin=d_fin,
                        tarif=tarif_dec,
                        est_active=c_active.value,
                    )
                    dlg.close()
                    ui.notify("Saison ajoutée", type="positive")
                    rafraichir_liste()
                except ValueError as exc:
                    ui.notify(str(exc), type="warning")
                except Exception as exc:
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button("Ajouter", on_click=_enregistrer)

        dlg.open()

    def ouvrir_dialogue_modification(saison: dict):
        with ui.dialog() as dlg, ui.card().classes("w-full max-w-lg p-4"):
            ui.label(f"Modifier la saison — {saison['code']}").classes(
                "text-lg font-semibold mb-2"
            )

            m_code = ui.input("Code", value=saison["code"]).classes("w-full")
            m_nom = ui.input("Nom", value=saison["nom"]).classes("w-full mt-2")

            with ui.row().classes("w-full gap-4 mt-2"):
                m_debut = _champ_date_fr(
                    "Date début (jj/mm/aaaa)",
                    value=formater_date_fr(saison["date_debut"]),
                ).classes("flex-1")
                m_fin = _champ_date_fr(
                    "Date fin (jj/mm/aaaa)",
                    value=formater_date_fr(saison["date_fin"]),
                ).classes("flex-1")

            m_tarif = ui.number(
                "Tarif d'adhésion",
                value=float(saison["tarif"]),
                min=0,
                step=1,
                precision=2,
                format="%.2f",
                suffix="€",
            ).classes("w-full mt-2")

            m_active = ui.checkbox(
                "Saison active", value=bool(saison["est_active"])
            ).classes("mt-2")

            def _enregistrer():
                try:
                    c_net, n_net, d_deb, d_fin, tarif_dec = _valider_saisie_saison(
                        m_code.value,
                        m_nom.value,
                        m_debut.value,
                        m_fin.value,
                        m_tarif.value,
                    )
                    modifier_saison(
                        saison_id=saison["id"],
                        code=c_net,
                        nom=n_net,
                        date_debut=d_deb,
                        date_fin=d_fin,
                        tarif=tarif_dec,
                        est_active=m_active.value,
                    )
                    dlg.close()
                    ui.notify("Saison mise à jour", type="positive")
                    rafraichir_liste()
                except ValueError as exc:
                    ui.notify(str(exc), type="warning")
                except Exception as exc:
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button("Enregistrer", on_click=_enregistrer)

        dlg.open()

    def ouvrir_dialogue_suppression(saison: dict):
        with ui.dialog() as dlg, ui.card().classes("w-full max-w-md p-4"):
            ui.label("Confirmer la suppression").classes("text-lg font-semibold mb-2")
            ui.label(
                f"Supprimer la saison « {saison['code']} — {saison['nom']} » ?"
            ).classes("text-sm text-gray-700")

            def _confirmer():
                try:
                    supprimer_saison(saison["id"])
                    dlg.close()
                    ui.notify("Saison supprimée", type="positive")
                    rafraichir_liste()
                except SaisonErreur as exc:
                    dlg.close()
                    ui.notify(str(exc), type="warning")
                except Exception as exc:
                    dlg.close()
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button("Supprimer", color="negative", on_click=_confirmer)

        dlg.open()

    with ui.row().classes("w-full max-w-4xl items-center justify-between mb-4"):
        ui.label("Liste des saisons").classes("text-lg font-semibold")
        ui.button(
            "Nouvelle saison",
            icon="add",
            on_click=ouvrir_dialogue_creation,
        )

    conteneur_liste = ui.column().classes("w-full max-w-4xl gap-2")

    def rafraichir_liste():
        conteneur_liste.clear()
        saisons = lister_saisons()
        with conteneur_liste:
            if not saisons:
                ui.label("Aucune saison enregistrée pour le moment.").classes(
                    "text-gray-500"
                )
                return

            for s in saisons:
                with ui.card().classes("w-full p-3"):
                    with ui.row().classes("w-full items-center justify-between"):
                        with ui.column().classes("gap-0"):
                            titre = f"{s['code']} — {s['nom']}"
                            ui.label(titre).classes("text-base font-semibold")
                            debut_fr = formater_date_fr(s["date_debut"])
                            fin_fr = formater_date_fr(s["date_fin"])
                            details = (
                                f"Du {debut_fr} au {fin_fr} "
                                f"• Adhésion : {s['tarif']:.2f} €"
                            )
                            ui.label(details).classes("text-sm text-gray-600")

                        with ui.row().classes("items-center gap-2"):
                            if s["est_active"]:
                                ui.badge("Active", color="green")
                            else:

                                def _activer(sid=s["id"]):
                                    activer_saison(sid)
                                    ui.notify("Saison activée", type="positive")
                                    rafraichir_liste()

                                ui.button("Activer", on_click=_activer).props(
                                    "outline dense"
                                )

                            ui.button(
                                icon="edit",
                                on_click=lambda _e, saison=s: ouvrir_dialogue_modification(
                                    saison
                                ),
                            ).props("flat round dense").tooltip("Modifier")

                            ui.button(
                                icon="delete",
                                color="negative",
                                on_click=lambda _e, saison=s: ouvrir_dialogue_suppression(
                                    saison
                                ),
                            ).props("flat round dense").tooltip("Supprimer")

    rafraichir_liste()


def _bloc_activites():
    saisons = lister_saisons()
    options_saisons = {s["id"]: f"{s['code']} — {s['nom']}" for s in saisons}
    saison_active = next((s for s in saisons if s["est_active"]), None)
    saison_defaut = (
        saison_active["id"] if saison_active else (saisons[0]["id"] if saisons else None)
    )

    with ui.row().classes("w-full max-w-4xl items-center justify-between mb-4 gap-4"):
        ui.label("Activités et tarifs par saison").classes("text-lg font-semibold")

        with ui.row().classes("items-center gap-2"):
            select_saison = ui.select(
                options=options_saisons,
                value=saison_defaut,
                label="Saison",
            ).classes("w-64")
            ui.button(
                "Nouvelle activité",
                icon="add",
                on_click=lambda: ouvrir_dialogue_creation_activite(),
            )

    conteneur_activites = ui.column().classes("w-full max-w-4xl gap-2")

    def ouvrir_dialogue_creation_activite():
        if select_saison.value is None:
            ui.notify("Veuillez d'abord créer une saison.", type="warning")
            return

        with ui.dialog() as dlg, ui.card().classes("w-full max-w-lg p-4"):
            ui.label("Nouvelle activité").classes("text-lg font-semibold mb-2")

            c_nom = ui.input("Nom de l'activité").classes("w-full")
            c_tarif = ui.number(
                "Tarif pour la saison sélectionnée",
                value=0.0,
                min=0,
                step=1,
                precision=2,
                format="%.2f",
                suffix="€",
            ).classes("w-full mt-2")

            def _enregistrer():
                nom_net = (c_nom.value or "").strip()
                if not nom_net:
                    ui.notify("Le nom de l'activité est obligatoire.", type="warning")
                    return
                try:
                    tarif_dec = _valider_montant(c_tarif.value, "Le tarif")
                    creer_activite(
                        nom=nom_net,
                        id_saison=select_saison.value,
                        tarif=tarif_dec,
                    )
                    dlg.close()
                    ui.notify("Activité ajoutée", type="positive")
                    rafraichir_activites()
                except ActiviteErreur as exc:
                    ui.notify(str(exc), type="warning")
                except ValueError as exc:
                    ui.notify(str(exc), type="warning")
                except Exception as exc:
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button("Ajouter", on_click=_enregistrer)

        dlg.open()

    def ouvrir_dialogue_edition_activite(act: dict):
        sid = select_saison.value
        with ui.dialog() as dlg, ui.card().classes("w-full max-w-lg p-4"):
            ui.label(f"Modifier — {act['nom']}").classes(
                "text-lg font-semibold mb-2"
            )

            m_nom = ui.input("Nom de l'activité", value=act["nom"]).classes("w-full")

            valeur_tarif = float(act["tarif"]) if act["tarif"] is not None else 0.0
            label_tarif = (
                f"Tarif ({options_saisons[sid]})"
                if sid is not None and sid in options_saisons
                else "Tarif"
            )
            m_tarif = ui.number(
                label_tarif,
                value=valeur_tarif,
                min=0,
                step=1,
                precision=2,
                format="%.2f",
                suffix="€",
            ).classes("w-full mt-2")

            def _enregistrer():
                nom_net = (m_nom.value or "").strip()
                if not nom_net:
                    ui.notify("Le nom de l'activité est obligatoire.", type="warning")
                    return
                try:
                    tarif_dec = _valider_montant(m_tarif.value, "Le tarif")
                    modifier_activite(
                        activite_id=act["id"],
                        nom=nom_net,
                        tarif=tarif_dec,
                    )
                    dlg.close()
                    ui.notify("Activité mise à jour", type="positive")
                    rafraichir_activites()
                except ActiviteErreur as exc:
                    ui.notify(str(exc), type="warning")
                except ValueError as exc:
                    ui.notify(str(exc), type="warning")
                except Exception as exc:
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button("Enregistrer", on_click=_enregistrer)

        dlg.open()

    def ouvrir_dialogue_suppression_activite(act: dict):
        with ui.dialog() as dlg, ui.card().classes("w-full max-w-md p-4"):
            ui.label("Confirmer la suppression").classes("text-lg font-semibold mb-2")
            ui.label(f"Supprimer l'activité « {act['nom']} » ?").classes(
                "text-sm text-gray-700"
            )

            def _confirmer():
                try:
                    supprimer_activite(act["id"])
                    dlg.close()
                    ui.notify("Activité supprimée", type="positive")
                    rafraichir_activites()
                except ActiviteErreur as exc:
                    dlg.close()
                    ui.notify(str(exc), type="warning")
                except Exception as exc:
                    dlg.close()
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button("Supprimer", color="negative", on_click=_confirmer)

        dlg.open()

    def rafraichir_activites():
        conteneur_activites.clear()
        lignes = lister_activites_avec_tarif_saison(select_saison.value)
        with conteneur_activites:
            if not lignes:
                ui.label("Aucune activité enregistrée pour le moment.").classes(
                    "text-gray-500"
                )
                return

            for act in lignes:
                with ui.card().classes("w-full p-3"):
                    with ui.row().classes("w-full items-center justify-between"):
                        with ui.column().classes("gap-0"):
                            ui.label(act["nom"]).classes("text-base font-semibold")
                            if act["tarif"] is not None:
                                texte_tarif = f"Tarif : {act['tarif']:.2f} €"
                            else:
                                texte_tarif = "Tarif non défini pour cette saison"
                            ui.label(texte_tarif).classes("text-sm text-gray-600")

                        with ui.row().classes("items-center gap-2"):
                            ui.button(
                                icon="edit",
                                on_click=lambda _e, item=act: ouvrir_dialogue_edition_activite(
                                    item
                                ),
                            ).props("flat round dense").tooltip("Modifier")

                            ui.button(
                                icon="delete",
                                color="negative",
                                on_click=lambda _e, item=act: ouvrir_dialogue_suppression_activite(
                                    item
                                ),
                            ).props("flat round dense").tooltip("Supprimer")

    select_saison.on_value_change(lambda _e: rafraichir_activites())
    rafraichir_activites()


def _bloc_remises():
    saisons = lister_saisons()
    options_saisons = {s["id"]: f"{s['code']} — {s['nom']}" for s in saisons}
    saison_active = next((s for s in saisons if s["est_active"]), None)
    saison_defaut = (
        saison_active["id"] if saison_active else (saisons[0]["id"] if saisons else None)
    )

    with ui.row().classes("w-full max-w-4xl items-center justify-between mb-4 gap-4"):
        ui.label("Règles de remises automatiques").classes("text-lg font-semibold")
        with ui.row().classes("items-center gap-2"):
            select_saison = ui.select(
                options=options_saisons,
                value=saison_defaut,
                label="Saison",
            ).classes("w-64")
            ui.button(
                "Nouvelle règle",
                icon="add",
                on_click=lambda: ouvrir_dialogue_param_remise(),
            )

    conteneur_param_remises = ui.column().classes("w-full max-w-4xl gap-2")

    def ouvrir_dialogue_param_remise(parametre: dict | None = None):
        if select_saison.value is None:
            ui.notify("Veuillez d'abord créer une saison.", type="warning")
            return

        est_modification = parametre is not None
        titre = (
            "Modifier la règle de remise"
            if est_modification
            else "Nouvelle règle de remise"
        )
        with ui.dialog() as dlg, ui.card().classes("w-full max-w-2xl p-4"):
            ui.label(titre).classes("text-lg font-semibold mb-2")
            nom_input = ui.input(
                "Nom *", value=parametre["nom"] or "" if parametre else ""
            ).classes("w-full")
            regle_input = ui.textarea(
                "Règle", value=parametre["regle"] or "" if parametre else ""
            ).props("rows=2").classes("w-full mt-2")
            formule_input = ui.textarea(
                "Formule", value=parametre["formule"] or "" if parametre else ""
            ).props("rows=2").classes("w-full mt-2")
            actif_input = ui.checkbox(
                "Règle active",
                value=bool(parametre["est_active"]) if parametre else True,
            ).classes("mt-2")

            def _enregistrer():
                try:
                    if est_modification:
                        modifier_param_remise(
                            parametre["id"],
                            parametre["id_saison"],
                            nom_input.value,
                            regle_input.value,
                            formule_input.value,
                            actif_input.value,
                            parametre.get("priorite"),
                        )
                        message = "Paramètre de remise mis à jour"
                    else:
                        creer_param_remise(
                            select_saison.value,
                            nom_input.value,
                            regle_input.value,
                            formule_input.value,
                            actif_input.value,
                            None,
                        )
                        message = "Paramètre de remise ajouté"
                    dlg.close()
                    ui.notify(message, type="positive")
                    rafraichir_liste()
                except ParamRemiseErreur as exc:
                    ui.notify(str(exc), type="warning")
                except Exception as exc:
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button("Enregistrer", on_click=_enregistrer)

        dlg.open()

    def ouvrir_dialogue_suppression(parametre: dict):
        with ui.dialog() as dlg, ui.card().classes("w-full max-w-md p-4"):
            ui.label("Confirmer la suppression").classes("text-lg font-semibold mb-2")
            ui.label(
                f"Supprimer le paramètre de remise « {parametre['nom']} » ?"
            ).classes("text-sm text-gray-700")

            def _confirmer():
                try:
                    supprimer_param_remise(parametre["id"])
                    dlg.close()
                    ui.notify("Paramètre de remise supprimé", type="positive")
                    rafraichir_liste()
                except ParamRemiseErreur as exc:
                    dlg.close()
                    ui.notify(str(exc), type="warning")
                except Exception as exc:
                    dlg.close()
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button("Supprimer", color="negative", on_click=_confirmer)

        dlg.open()

    def _deplacer(param_remise_id: int, direction: str):
        try:
            deplacer_param_remise(param_remise_id, direction)
            rafraichir_liste()
        except ParamRemiseErreur as exc:
            ui.notify(str(exc), type="warning")
        except Exception as exc:
            ui.notify(f"Erreur base de données : {exc}", type="negative")

    def rafraichir_liste():
        conteneur_param_remises.clear()
        parametres = lister_param_remises(select_saison.value)
        with conteneur_param_remises:
            if not parametres:
                ui.label("Aucun paramètre de remise enregistré.").classes("text-gray-500")
                return

            total_params = len(parametres)
            for idx, parametre in enumerate(parametres):
                pid = int(parametre["id"])
                est_premier = idx == 0
                est_dernier = idx == total_params - 1

                with ui.card().classes("w-full p-3"):
                    with ui.row().classes("w-full items-start justify-between gap-2"):
                        with ui.row().classes("items-center gap-3 min-w-0"):
                            with ui.column().classes("gap-0 shrink-0"):
                                btn_haut = ui.button(
                                    icon="arrow_upward",
                                    on_click=lambda _e, item_id=pid: _deplacer(
                                        item_id, "haut"
                                    ),
                                ).props("flat round dense").tooltip("Monter")
                                if est_premier:
                                    btn_haut.disable()

                                btn_bas = ui.button(
                                    icon="arrow_downward",
                                    on_click=lambda _e, item_id=pid: _deplacer(
                                        item_id, "bas"
                                    ),
                                ).props("flat round dense").tooltip("Descendre")
                                if est_dernier:
                                    btn_bas.disable()

                            ui.label(parametre["nom"] or "Sans nom").classes(
                                "text-base font-semibold truncate"
                            )

                        with ui.row().classes("items-center gap-2 shrink-0"):
                            ui.badge(
                                "Active" if parametre["est_active"] else "Inactive",
                                color="green" if parametre["est_active"] else "grey",
                            )
                            ui.button(
                                icon="edit",
                                on_click=lambda _e, item=parametre: ouvrir_dialogue_param_remise(
                                    item
                                ),
                            ).props("flat round dense").tooltip("Modifier")
                            ui.button(
                                icon="delete",
                                color="negative",
                                on_click=lambda _e, item=parametre: ouvrir_dialogue_suppression(
                                    item
                                ),
                            ).props("flat round dense").tooltip("Supprimer")

                    if parametre["regle"] or parametre["formule"]:
                        ui.separator().classes("my-2")
                        with ui.grid().classes("w-full grid-cols-1 md:grid-cols-2 gap-3"):
                            if parametre["regle"]:
                                with ui.column().classes(
                                    "gap-0.5 p-2 bg-gray-50 rounded border border-gray-100"
                                ):
                                    ui.label("Règle").classes(
                                        "text-xs font-semibold uppercase text-gray-500"
                                    )
                                    ui.label(parametre["regle"]).classes(
                                        "text-sm font-mono whitespace-pre-wrap break-words"
                                    )
                            if parametre["formule"]:
                                with ui.column().classes(
                                    "gap-0.5 p-2 bg-gray-50 rounded border border-gray-100"
                                ):
                                    ui.label("Formule").classes(
                                        "text-xs font-semibold uppercase text-gray-500"
                                    )
                                    ui.label(parametre["formule"]).classes(
                                        "text-sm font-mono whitespace-pre-wrap break-words"
                                    )

    select_saison.on_value_change(lambda _e: rafraichir_liste())
    rafraichir_liste()


def _bloc_modes_reglement():
    def ouvrir_dialogue_mode(mode: dict | None = None):
        est_modification = mode is not None
        titre = (
            f"Modifier — {mode['libelle']}"
            if est_modification
            else "Nouveau mode de règlement"
        )

        with ui.dialog() as dlg, ui.card().classes("w-full max-w-md p-4"):
            ui.label(titre).classes("text-lg font-semibold mb-2")

            m_libelle = ui.input(
                "Libellé *",
                value=mode["libelle"] if mode else "",
            ).classes("w-full")

            m_actif = ui.checkbox(
                "Mode actif",
                value=bool(mode["actif"]) if mode else True,
            ).classes("mt-2")

            def _enregistrer():
                try:
                    if est_modification:
                        modifier_mode_reglement(
                            mode_id=mode["id"],
                            libelle=m_libelle.value or "",
                            actif=bool(m_actif.value),
                        )
                        message = "Mode de règlement mis à jour"
                    else:
                        creer_mode_reglement(
                            libelle=m_libelle.value or "",
                            actif=bool(m_actif.value),
                        )
                        message = "Mode de règlement ajouté"
                    dlg.close()
                    ui.notify(message, type="positive")
                    rafraichir_liste()
                except ReglementErreur as exc:
                    ui.notify(str(exc), type="warning")
                except Exception as exc:
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button(
                    "Enregistrer" if est_modification else "Ajouter",
                    on_click=_enregistrer,
                )

        dlg.open()

    def ouvrir_dialogue_suppression(mode: dict):
        with ui.dialog() as dlg, ui.card().classes("w-full max-w-md p-4"):
            ui.label("Confirmer la suppression").classes("text-lg font-semibold mb-2")
            ui.label(
                f"Supprimer le mode de règlement « {mode['libelle']} » ?"
            ).classes("text-sm text-gray-700")

            def _confirmer():
                try:
                    supprimer_mode_reglement(mode["id"])
                    dlg.close()
                    ui.notify("Mode de règlement supprimé", type="positive")
                    rafraichir_liste()
                except ReglementErreur as exc:
                    dlg.close()
                    ui.notify(str(exc), type="warning")
                except Exception as exc:
                    dlg.close()
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button("Supprimer", color="negative", on_click=_confirmer)

        dlg.open()

    def _deplacer(mode_id: int, direction: str):
        try:
            deplacer_mode_reglement(mode_id, direction)
            rafraichir_liste()
        except ReglementErreur as exc:
            ui.notify(str(exc), type="warning")
        except Exception as exc:
            ui.notify(f"Erreur base de données : {exc}", type="negative")

    with ui.row().classes("w-full max-w-4xl items-center justify-between mb-4"):
        ui.label("Modes de règlements").classes("text-lg font-semibold")
        ui.button(
            "Nouveau mode",
            icon="add",
            on_click=lambda: ouvrir_dialogue_mode(None),
        )

    conteneur_modes = ui.column().classes("w-full max-w-4xl gap-2")

    def rafraichir_liste():
        conteneur_modes.clear()
        modes = lister_modes_reglement(actifs_uniquement=False)
        with conteneur_modes:
            if not modes:
                ui.label("Aucun mode de règlement enregistré.").classes("text-gray-500")
                return

            total_modes = len(modes)
            for idx, m in enumerate(modes):
                mid = int(m["id"])
                est_premier = idx == 0
                est_dernier = idx == total_modes - 1

                with ui.card().classes("w-full p-3"):
                    with ui.row().classes("w-full items-center justify-between"):
                        with ui.row().classes("items-center gap-3"):
                            with ui.column().classes("gap-0"):
                                btn_haut = ui.button(
                                    icon="arrow_upward",
                                    on_click=lambda _e, item_id=mid: _deplacer(
                                        item_id, "haut"
                                    ),
                                ).props("flat round dense").tooltip("Monter")
                                if est_premier:
                                    btn_haut.disable()

                                btn_bas = ui.button(
                                    icon="arrow_downward",
                                    on_click=lambda _e, item_id=mid: _deplacer(
                                        item_id, "bas"
                                    ),
                                ).props("flat round dense").tooltip("Descendre")
                                if est_dernier:
                                    btn_bas.disable()

                            ui.label(m["libelle"]).classes("text-base font-semibold")

                        with ui.row().classes("items-center gap-2"):
                            ui.badge(
                                "Actif" if m["actif"] else "Inactif",
                                color="green" if m["actif"] else "grey",
                            )
                            ui.button(
                                icon="edit",
                                on_click=lambda _e, item=m: ouvrir_dialogue_mode(item),
                            ).props("flat round dense").tooltip("Modifier")
                            ui.button(
                                icon="delete",
                                color="negative",
                                on_click=lambda _e, item=m: ouvrir_dialogue_suppression(item),
                            ).props("flat round dense").tooltip("Supprimer")

    rafraichir_liste()


def _bloc_banques():
    def ouvrir_dialogue_banque(banque: dict | None = None):
        est_modification = banque is not None
        titre = (
            f"Modifier — {banque['nom']}"
            if est_modification
            else "Nouvelle banque"
        )

        with ui.dialog() as dlg, ui.card().classes("w-full max-w-md p-4"):
            ui.label(titre).classes("text-lg font-semibold mb-2")

            b_nom = ui.input(
                "Nom de la banque *",
                value=banque["nom"] if banque else "",
            ).classes("w-full")

            b_actif = ui.checkbox(
                "Banque active",
                value=bool(banque["actif"]) if banque else True,
            ).classes("mt-2")

            def _enregistrer():
                try:
                    if est_modification:
                        modifier_banque(
                            banque_id=banque["id"],
                            nom=b_nom.value or "",
                            actif=bool(b_actif.value),
                        )
                        message = "Banque mise à jour"
                    else:
                        creer_banque(
                            nom=b_nom.value or "",
                            actif=bool(b_actif.value),
                        )
                        message = "Banque ajoutée"
                    dlg.close()
                    ui.notify(message, type="positive")
                    rafraichir_liste()
                except ReglementErreur as exc:
                    ui.notify(str(exc), type="warning")
                except Exception as exc:
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button(
                    "Enregistrer" if est_modification else "Ajouter",
                    on_click=_enregistrer,
                )

        dlg.open()

    def ouvrir_dialogue_suppression(banque: dict):
        with ui.dialog() as dlg, ui.card().classes("w-full max-w-md p-4"):
            ui.label("Confirmer la suppression").classes("text-lg font-semibold mb-2")
            ui.label(
                f"Supprimer la banque « {banque['nom']} » ?"
            ).classes("text-sm text-gray-700")

            def _confirmer():
                try:
                    supprimer_banque(banque["id"])
                    dlg.close()
                    ui.notify("Banque supprimée", type="positive")
                    rafraichir_liste()
                except ReglementErreur as exc:
                    dlg.close()
                    ui.notify(str(exc), type="warning")
                except Exception as exc:
                    dlg.close()
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button("Supprimer", color="negative", on_click=_confirmer)

        dlg.open()

    def _deplacer(banque_id: int, direction: str):
        try:
            deplacer_banque(banque_id, direction)
            rafraichir_liste()
        except ReglementErreur as exc:
            ui.notify(str(exc), type="warning")
        except Exception as exc:
            ui.notify(f"Erreur base de données : {exc}", type="negative")

    with ui.row().classes("w-full max-w-4xl items-center justify-between mb-4"):
        ui.label("Banques").classes("text-lg font-semibold")
        ui.button(
            "Nouvelle banque",
            icon="add",
            on_click=lambda: ouvrir_dialogue_banque(None),
        )

    conteneur_banques = ui.column().classes("w-full max-w-4xl gap-2")

    def rafraichir_liste():
        conteneur_banques.clear()
        banques = lister_banques(actifs_uniquement=False)
        with conteneur_banques:
            if not banques:
                ui.label("Aucune banque enregistrée.").classes("text-gray-500")
                return

            total_banques = len(banques)
            for idx, b in enumerate(banques):
                bid = int(b["id"])
                est_premier = idx == 0
                est_dernier = idx == total_banques - 1

                with ui.card().classes("w-full p-3"):
                    with ui.row().classes("w-full items-center justify-between"):
                        with ui.row().classes("items-center gap-3"):
                            with ui.column().classes("gap-0"):
                                btn_haut = ui.button(
                                    icon="arrow_upward",
                                    on_click=lambda _e, item_id=bid: _deplacer(
                                        item_id, "haut"
                                    ),
                                ).props("flat round dense").tooltip("Monter")
                                if est_premier:
                                    btn_haut.disable()

                                btn_bas = ui.button(
                                    icon="arrow_downward",
                                    on_click=lambda _e, item_id=bid: _deplacer(
                                        item_id, "bas"
                                    ),
                                ).props("flat round dense").tooltip("Descendre")
                                if est_dernier:
                                    btn_bas.disable()

                            ui.label(b["nom"]).classes("text-base font-semibold")

                        with ui.row().classes("items-center gap-2"):
                            ui.badge(
                                "Actif" if b["actif"] else "Inactif",
                                color="green" if b["actif"] else "grey",
                            )
                            ui.button(
                                icon="edit",
                                on_click=lambda _e, item=b: ouvrir_dialogue_banque(item),
                            ).props("flat round dense").tooltip("Modifier")
                            ui.button(
                                icon="delete",
                                color="negative",
                                on_click=lambda _e, item=b: ouvrir_dialogue_suppression(item),
                            ).props("flat round dense").tooltip("Supprimer")

    rafraichir_liste()


def contenu_configuration():
    with ui.row().classes("w-full items-center justify-between mb-4"):
        ui.label("Configuration").classes("text-2xl font-bold")
        ui.button(
            "Retour au tableau de bord",
            icon="arrow_back",
            on_click=lambda: ui.navigate.to("/"),
        ).props("flat")

    with ui.tabs().classes("w-full max-w-4xl") as onglets:
        tab_saisons = ui.tab("Saisons", icon="calendar_month")
        tab_activites = ui.tab("Activités", icon="sports_gymnastics")
        tab_remises = ui.tab("Remises", icon="percent")
        tab_modes_reglement = ui.tab("Modes de règlements", icon="payments")
        tab_banques = ui.tab("Banques", icon="account_balance")
        tab_autres = ui.tab("Autres", icon="tune")

    with ui.tab_panels(onglets, value=tab_saisons).classes("w-full max-w-4xl mt-4"):
        with ui.tab_panel(tab_saisons):
            _bloc_saisons()

        with ui.tab_panel(tab_activites):
            _bloc_activites()

        with ui.tab_panel(tab_remises):
            _bloc_remises()

        with ui.tab_panel(tab_modes_reglement):
            _bloc_modes_reglement()

        with ui.tab_panel(tab_banques):
            _bloc_banques()

        with ui.tab_panel(tab_autres):
            ui.label("Autres paramètres de l'association à venir.").classes(
                "text-gray-600"
            )