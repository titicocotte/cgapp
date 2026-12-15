from nicegui import ui
from services.mouvements_categories_service import (
    MouvementCategorieErreur,
    creer_categorie_mouvement,
    deplacer_categorie_mouvement,
    lister_categories_mouvements,
    modifier_categorie_mouvement,
    supprimer_categorie_mouvement,
)

OPTIONS_SENS_FORM: dict[int | None, str] = {
    None: "Recette et dépense",
    1: "Recette uniquement (+)",
    -1: "Dépense uniquement (-)",
}


def _libelle_sens(sens: int | None) -> str:
    if sens == 1:
        return "Recette (+)"
    if sens == -1:
        return "Dépense (-)"
    return "Recette & Dépense"


def _couleur_sens(sens: int | None) -> str:
    if sens == 1:
        return "green"
    if sens == -1:
        return "red"
    return "blue-grey"


def bloc_categories_mouvements():
    def ouvrir_dialogue_categorie(categorie: dict | None = None):
        est_modification = categorie is not None
        titre = (
            f"Modifier — {categorie['nom']}"
            if est_modification
            else "Nouvelle catégorie de mouvement"
        )

        with ui.dialog() as dlg, ui.card().classes("w-full max-w-md p-4"):
            ui.label(titre).classes("text-lg font-semibold mb-2")

            c_nom = ui.input(
                "Nom de la catégorie *",
                value=categorie["nom"] if categorie else "",
            ).classes("w-full")

            c_sens = ui.select(
                options=OPTIONS_SENS_FORM,
                value=categorie["sens"] if categorie else None,
                label="Sens applicable",
            ).classes("w-full mt-2")

            c_actif = ui.checkbox(
                "Catégorie active",
                value=bool(categorie["actif"]) if categorie else True,
            ).classes("mt-2")

            def _enregistrer():
                try:
                    if est_modification:
                        modifier_categorie_mouvement(
                            categorie_id=categorie["id"],
                            nom=c_nom.value or "",
                            sens=c_sens.value,
                            actif=bool(c_actif.value),
                        )
                        message = "Catégorie mise à jour"
                    else:
                        creer_categorie_mouvement(
                            nom=c_nom.value or "",
                            sens=c_sens.value,
                            actif=bool(c_actif.value),
                        )
                        message = "Catégorie ajoutée"
                    dlg.close()
                    ui.notify(message, type="positive")
                    rafraichir_liste()
                except MouvementCategorieErreur as exc:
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

    def ouvrir_dialogue_suppression(categorie: dict):
        with ui.dialog() as dlg, ui.card().classes("w-full max-w-md p-4"):
            ui.label("Confirmer la suppression").classes("text-lg font-semibold mb-2")
            ui.label(
                f"Supprimer la catégorie « {categorie['nom']} » ?"
            ).classes("text-sm text-gray-700")

            def _confirmer():
                try:
                    supprimer_categorie_mouvement(categorie["id"])
                    dlg.close()
                    ui.notify("Catégorie supprimée", type="positive")
                    rafraichir_liste()
                except MouvementCategorieErreur as exc:
                    dlg.close()
                    ui.notify(str(exc), type="warning")
                except Exception as exc:
                    dlg.close()
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button("Supprimer", color="negative", on_click=_confirmer)

        dlg.open()

    def _deplacer(categorie_id: int, direction: str):
        try:
            deplacer_categorie_mouvement(categorie_id, direction)
            rafraichir_liste()
        except MouvementCategorieErreur as exc:
            ui.notify(str(exc), type="warning")
        except Exception as exc:
            ui.notify(f"Erreur base de données : {exc}", type="negative")

    with ui.row().classes("w-full max-w-4xl items-center justify-between mb-4"):
        ui.label("Catégories de mouvements").classes("text-lg font-semibold")
        ui.button(
            "Nouvelle catégorie",
            icon="add",
            on_click=lambda: ouvrir_dialogue_categorie(None),
        )

    conteneur_categories = ui.column().classes("w-full max-w-4xl gap-2")

    def rafraichir_liste():
        conteneur_categories.clear()
        categories = lister_categories_mouvements(actifs_uniquement=False)
        with conteneur_categories:
            if not categories:
                ui.label("Aucune catégorie enregistrée.").classes("text-gray-500")
                return

            total_categories = len(categories)
            for idx, c in enumerate(categories):
                cid = int(c["id"])
                est_premier = idx == 0
                est_dernier = idx == total_categories - 1
                sens_val = c.get("sens")

                with ui.card().classes("w-full p-3"):
                    with ui.row().classes("w-full items-center justify-between"):
                        with ui.row().classes("items-center gap-3"):
                            with ui.column().classes("gap-0"):
                                btn_haut = ui.button(
                                    icon="arrow_upward",
                                    on_click=lambda _e, item_id=cid: _deplacer(
                                        item_id, "haut"
                                    ),
                                ).props("flat round dense").tooltip("Monter")
                                if est_premier:
                                    btn_haut.disable()

                                btn_bas = ui.button(
                                    icon="arrow_downward",
                                    on_click=lambda _e, item_id=cid: _deplacer(
                                        item_id, "bas"
                                    ),
                                ).props("flat round dense").tooltip("Descendre")
                                if est_dernier:
                                    btn_bas.disable()

                            ui.label(c["nom"]).classes("text-base font-semibold")
                            ui.badge(
                                _libelle_sens(sens_val),
                                color=_couleur_sens(sens_val),
                            ).props("outline")

                        with ui.row().classes("items-center gap-2"):
                            ui.badge(
                                "Actif" if c["actif"] else "Inactif",
                                color="green" if c["actif"] else "grey",
                            )
                            ui.button(
                                icon="edit",
                                on_click=lambda _e, item=c: ouvrir_dialogue_categorie(
                                    item
                                ),
                            ).props("flat round dense").tooltip("Modifier")
                            ui.button(
                                icon="delete",
                                color="negative",
                                on_click=lambda _e, item=c: ouvrir_dialogue_suppression(
                                    item
                                ),
                            ).props("flat round dense").tooltip("Supprimer")

    rafraichir_liste()