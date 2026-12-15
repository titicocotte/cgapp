from nicegui import ui
from services.reglements_service import (
    ReglementErreur,
    creer_mode_reglement,
    deplacer_mode_reglement,
    lister_modes_reglement,
    modifier_mode_reglement,
    supprimer_mode_reglement,
)


def bloc_modes_reglement():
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