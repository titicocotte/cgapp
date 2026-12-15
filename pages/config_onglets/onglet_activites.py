from nicegui import ui
from pages.config_onglets.commun import valider_montant
from services.activites_service import (
    ActiviteErreur,
    creer_activite,
    lister_activites_avec_tarif_saison,
    modifier_activite,
    supprimer_activite,
)
from services.saisons_service import lister_saisons


def bloc_activites():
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
                    tarif_dec = valider_montant(c_tarif.value, "Le tarif")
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
                    tarif_dec = valider_montant(m_tarif.value, "Le tarif")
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