from decimal import Decimal

from nicegui import ui

from services.familles_service import lister_membres_famille
from services.remises_service import (
    RemiseErreur,
    creer_remise,
    lister_remises,
    modifier_remise,
    supprimer_remise,
)
from services.saisons_service import lister_saisons


def _formater_montant(montant: Decimal | float | int) -> str:
    valeur = Decimal(str(montant)).quantize(Decimal("0.01"))
    return f"{str(valeur).replace('.', ',')} €"


def ajouter_bouton_gestion_remises(
    famille_id: int,
    saison_id: int | None,
    membre_id: int | None = None,
    on_change=None,
) -> None:
    def ouvrir_gestion():
        saisons = lister_saisons()
        membres = lister_membres_famille(famille_id)
        options_saisons = {s["id"]: f"{s['code']} — {s['nom']}" for s in saisons}
        saison_active = next((s for s in saisons if s["est_active"]), None)
        saison_initiale = (
            saison_id
            if saison_id in options_saisons
            else (saison_active or (saisons[0] if saisons else {})).get("id")
        )

        with ui.dialog() as dialogue, ui.card().classes("w-full max-w-3xl p-5"):
            titre = "Remises du membre" if membre_id is not None else "Remises de la famille"
            ui.label(titre).classes("text-lg font-semibold mb-2")

            with ui.row().classes("w-full items-end gap-3 flex-wrap"):
                select_saison = ui.select(
                    {0: "Toutes les saisons", **options_saisons},
                    value=saison_initiale or 0,
                    label="Saison",
                ).classes("w-64")
                bouton_ajouter = ui.button("Nouvelle remise", icon="add").props(
                    "color=primary"
                )
                if not saisons:
                    bouton_ajouter.disable()

            conteneur_liste = ui.column().classes("w-full gap-2 mt-3")

            def fermer_et_actualiser(message: str):
                dialogue.close()
                ui.notify(message, type="positive")
                if on_change:
                    on_change()

            def rafraichir_liste():
                conteneur_liste.clear()
                valeur_saison = select_saison.value
                filtre_saison = (
                    int(valeur_saison)
                    if valeur_saison not in (None, "", 0, "0")
                    else None
                )
                remises = lister_remises(
                    saison_id=filtre_saison,
                    famille_id=famille_id,
                    membre_id=membre_id,
                )
                with conteneur_liste:
                    if not remises:
                        ui.label("Aucune remise pour cette sélection.").classes(
                            "text-sm text-gray-500 italic"
                        )
                        return

                    for remise in remises:
                        with ui.card().classes("w-full p-3 bg-gray-50"):
                            with ui.row().classes(
                                "w-full items-center justify-between gap-3 flex-wrap"
                            ):
                                with ui.column().classes("gap-1 min-w-0"):
                                    ui.label(
                                        _formater_montant(remise["montant_remise"])
                                    ).classes("font-semibold")
                                    ui.label(
                                        f"{remise['saison_code']} — {remise['saison_nom']}  •  "
                                        f"{remise['membre'] or 'Famille entière'}  •  "
                                        f"{remise['type_remise'].capitalize()}"
                                    ).classes("text-sm text-gray-700")
                                    if remise.get("note"):
                                        ui.label(remise["note"]).classes(
                                            "text-sm whitespace-pre-wrap"
                                        )
                                if remise["type_remise"] == "MANUELLE":
                                    with ui.row().classes("items-center gap-1"):
                                        ui.button(
                                            icon="edit",
                                            on_click=lambda r=remise: ouvrir_formulaire(r),
                                        ).props("flat round dense").tooltip("Modifier")
                                        ui.button(
                                            icon="delete",
                                            color="negative",
                                            on_click=lambda r=remise: confirmer_suppression(r),
                                        ).props("flat round dense").tooltip("Supprimer")
                                else:
                                    ui.label(
                                        "Calculée automatiquement — modification et suppression indisponibles."
                                    ).classes("text-xs text-gray-500")

            def ouvrir_formulaire(remise: dict | None = None):
                saison_defaut = (
                    remise["id_saison"]
                    if remise
                    else (
                        int(select_saison.value)
                        if select_saison.value not in (None, "", 0, "0")
                        else saison_initiale
                    )
                )
                if membre_id is not None:
                    membre_courant = next(
                        (m for m in membres if m["id"] == membre_id), None
                    )
                    options_membres = {
                        membre_id: (
                            f"{membre_courant['prenom']} {membre_courant['nom']}".strip()
                            if membre_courant
                            else f"Membre #{membre_id}"
                        )
                    }
                else:
                    options_membres = {0: "Famille entière"}
                    options_membres.update(
                        {
                            m["id"]: f"{m['prenom']} {m['nom']}".strip()
                            for m in membres
                        }
                    )
                membre_defaut = (
                    remise["id_membre"] or 0
                    if remise
                    else (membre_id or 0)
                )

                with ui.dialog() as formulaire, ui.card().classes("w-full max-w-xl p-5"):
                    ui.label("Modifier la remise" if remise else "Nouvelle remise").classes(
                        "text-lg font-semibold mb-2"
                    )
                    saison_select = ui.select(
                        options_saisons,
                        value=saison_defaut,
                        label="Saison",
                    ).classes("w-full")
                    membre_select = ui.select(
                        options_membres,
                        value=membre_defaut,
                        label="Membre (facultatif)",
                    ).classes("w-full mt-2")
                    ui.label(
                        "Le paramètre de remise est facultatif. Saisissez son identifiant PostgreSQL."
                    ).classes("text-xs text-gray-500 mt-3")
                    parametre_input = ui.number(
                        "ID du paramètre de remise",
                        value=remise["id_param_remise"] if remise else None,
                        min=1,
                        step=1,
                        precision=0,
                    ).classes("w-full")
                    montant_input = ui.number(
                        "Montant de la remise",
                        value=float(remise["montant_remise"]) if remise else None,
                        min=0.01,
                        step=1,
                        precision=2,
                        format="%.2f",
                        suffix="€",
                    ).classes("w-full mt-2")
                    note_input = ui.textarea(
                        "Note", value=remise["note"] if remise else ""
                    ).classes("w-full mt-2")

                    def enregistrer():
                        try:
                            valeurs = (
                                famille_id,
                                saison_select.value,
                                membre_select.value,
                                parametre_input.value,
                                "MANUELLE",
                                montant_input.value,
                                note_input.value,
                            )
                            if remise:
                                modifier_remise(remise["id"], *valeurs)
                                message = "Remise modifiée."
                            else:
                                creer_remise(*valeurs)
                                message = "Remise ajoutée."
                            formulaire.close()
                            fermer_et_actualiser(message)
                        except (RemiseErreur, ValueError) as exc:
                            ui.notify(str(exc), type="negative")

                    with ui.row().classes("w-full justify-end gap-2 mt-4"):
                        ui.button("Annuler", on_click=formulaire.close).props("flat")
                        ui.button(
                            "Enregistrer", icon="save", on_click=enregistrer
                        ).props("color=primary")
                formulaire.open()

            def confirmer_suppression(remise: dict):
                with ui.dialog() as confirmation, ui.card().classes("w-full max-w-md p-4"):
                    ui.label("Supprimer cette remise ?").classes("text-lg font-semibold")
                    ui.label(
                        _formater_montant(remise["montant_remise"])
                    ).classes("text-sm text-gray-600")

                    def supprimer():
                        try:
                            supprimer_remise(remise["id"])
                            confirmation.close()
                            fermer_et_actualiser("Remise supprimée.")
                        except RemiseErreur as exc:
                            ui.notify(str(exc), type="negative")

                    with ui.row().classes("w-full justify-end gap-2 mt-4"):
                        ui.button("Annuler", on_click=confirmation.close).props("flat")
                        ui.button(
                            "Supprimer", icon="delete", on_click=supprimer
                        ).props("color=negative")
                confirmation.open()

            bouton_ajouter.on_click(lambda: ouvrir_formulaire())
            select_saison.on_value_change(lambda _e: rafraichir_liste())
            rafraichir_liste()
        dialogue.open()

    libelle = "Gérer les remises" if membre_id is None else "Gérer les remises du membre"
    ui.button(
        libelle,
        icon="sell",
        on_click=ouvrir_gestion,
    ).props("dense outline")