from nicegui import ui
from services.param_remises_service import (
    ParamRemiseErreur,
    creer_param_remise,
    deplacer_param_remise,
    lister_param_remises,
    modifier_param_remise,
    supprimer_param_remise,
)
from services.saisons_service import lister_saisons


def bloc_remises():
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