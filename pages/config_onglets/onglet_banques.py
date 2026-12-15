from nicegui import ui
from services.reglements_service import (
    ReglementErreur,
    creer_banque,
    deplacer_banque,
    lister_banques,
    modifier_banque,
    supprimer_banque,
)


def bloc_banques():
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