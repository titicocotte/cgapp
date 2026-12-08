from decimal import Decimal

from nicegui import ui

from services.familles_service import lister_familles
from services.remises_service import (
    RemiseErreur,
    creer_remise,
    lister_membres_famille,
    lister_remises,
    modifier_remise,
    supprimer_remise,
)
from services.saisons_service import lister_saisons


def _formater_montant(montant: Decimal | float | int) -> str:
    valeur = Decimal(str(montant)).quantize(Decimal("0.01"))
    return f"{str(valeur).replace('.', ',')} €"


def _formater_date(date_calcul) -> str:
    if date_calcul is None:
        return "—"
    return date_calcul.strftime("%d/%m/%Y %H:%M")


def contenu_remises():
    familles = lister_familles()
    saisons = lister_saisons()
    options_familles = {f["id"]: f["libelle"] for f in familles}
    options_saisons = {s["id"]: f"{s['code']} — {s['nom']}" for s in saisons}
    saison_active = next((s for s in saisons if s["est_active"]), None)

    with ui.row().classes("w-full items-center justify-between mb-4 flex-wrap gap-2"):
        with ui.column().classes("gap-0"):
            ui.label("Gestion des remises").classes("text-2xl font-bold")
            ui.label(
                "Remises associées aux familles, membres et saisons."
            ).classes("text-sm text-gray-500")
        ui.button(
            "Tableau de bord",
            icon="arrow_back",
            on_click=lambda: ui.navigate.to("/"),
        ).props("flat")

    with ui.row().classes("w-full items-end gap-3 flex-wrap mb-4"):
        select_saison = ui.select(
            {"": "Toutes les saisons", **options_saisons},
            value=saison_active["id"] if saison_active else "",
            label="Saison",
        ).classes("w-64")
        select_famille = ui.select(
            {"": "Toutes les familles", **options_familles},
            value="",
            label="Famille",
        ).classes("w-64")
        bouton_ajouter = ui.button(
            "Nouvelle remise",
            icon="add",
        ).props("color=primary")
        bouton_ajouter.disable() if not familles or not saisons else None

    conteneur_liste = ui.column().classes("w-full gap-3")

    def rafraichir_liste():
        conteneur_liste.clear()
        saison_id = int(select_saison.value) if select_saison.value not in (None, "") else None
        famille_id = int(select_famille.value) if select_famille.value not in (None, "") else None
        remises = lister_remises(saison_id=saison_id, famille_id=famille_id)
        with conteneur_liste:
            if not remises:
                ui.label("Aucune remise ne correspond à ces critères.").classes(
                    "text-sm text-gray-500 italic"
                )
                return

            for remise in remises:
                with ui.card().classes("w-full p-4"):
                    with ui.row().classes(
                        "w-full items-start justify-between gap-3 flex-wrap"
                    ):
                        with ui.column().classes("gap-1 min-w-0"):
                            ui.label(_formater_montant(remise["montant_remise"])).classes(
                                "text-xl font-bold"
                            )
                            ui.label(
                                f"Famille : {remise['famille']}  •  Saison : "
                                f"{remise['saison_code']} — {remise['saison_nom']}"
                            ).classes("text-sm")
                            ui.label(
                                f"Membre : {remise['membre'] or 'Famille entière'}  •  "
                                f"Type : {remise['type_remise'].capitalize()}  •  "
                                f"Calculée le : {_formater_date(remise['date_calcul'])}"
                            ).classes("text-xs text-gray-500")
                            if remise["id_param_remise"] is not None:
                                ui.label(
                                    f"Paramètre de remise : #{remise['id_param_remise']}"
                                ).classes("text-xs text-gray-500")
                            if remise["note"]:
                                ui.label(remise["note"]).classes(
                                    "text-sm whitespace-pre-wrap mt-1"
                                )
                        with ui.row().classes("items-center gap-2"):
                            ui.button(
                                "Modifier",
                                icon="edit",
                                on_click=lambda r=remise: ouvrir_formulaire(r),
                            ).props("outline dense")
                            ui.button(
                                "Supprimer",
                                icon="delete",
                                on_click=lambda r=remise: confirmer_suppression(r),
                            ).props("outline dense color=negative")

    def ouvrir_formulaire(remise: dict | None = None):
        with ui.dialog() as dialogue, ui.card().classes("w-full max-w-xl p-5"):
            ui.label("Modifier la remise" if remise else "Nouvelle remise").classes(
                "text-lg font-semibold mb-2"
            )
            famille_select = ui.select(
                options_familles,
                value=remise["id_famille"] if remise else familles[0]["id"],
                label="Famille",
            ).classes("w-full")
            saison_select = ui.select(
                options_saisons,
                value=remise["id_saison"] if remise else (saison_active or saisons[0])["id"],
                label="Saison",
            ).classes("w-full mt-2")

            membres_initiaux = lister_membres_famille(famille_select.value)
            options_membres = {0: "Aucun membre — remise à la famille"}
            options_membres.update(
                {
                    m["id"]: f"{m['prenom']} {m['nom']}".strip()
                    for m in membres_initiaux
                }
            )
            membre_initial = remise["id_membre"] if remise and remise["id_membre"] else 0
            membre_select = ui.select(
                options_membres,
                value=membre_initial,
                label="Membre (facultatif)",
            ).classes("w-full mt-2")

            def actualiser_membres(e):
                famille_id = int(e.value)
                membres = lister_membres_famille(famille_id)
                membre_select.options = {0: "Aucun membre — remise à la famille"}
                membre_select.options.update(
                    {
                        m["id"]: f"{m['prenom']} {m['nom']}".strip()
                        for m in membres
                    }
                )
                membre_select.value = 0
                membre_select.update()

            famille_select.on_value_change(actualiser_membres)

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
            type_select = ui.select(
                {"AUTOMATIQUE": "Automatique", "MANUELLE": "Manuelle"},
                value=remise["type_remise"] if remise else "MANUELLE",
                label="Type de remise",
            ).classes("w-full mt-2")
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
                "Note",
                value=remise["note"] if remise else "",
            ).classes("w-full mt-2")
            ui.label("La date de calcul est renseignée automatiquement à l’enregistrement.").classes(
                "text-xs text-gray-500 mt-2"
            )

            def enregistrer():
                try:
                    valeurs = (
                        famille_select.value,
                        saison_select.value,
                        membre_select.value,
                        parametre_input.value,
                        type_select.value,
                        montant_input.value,
                        note_input.value,
                    )
                    if remise:
                        modifier_remise(remise["id"], *valeurs)
                        message = "Remise modifiée."
                    else:
                        creer_remise(*valeurs)
                        message = "Remise ajoutée."
                    dialogue.close()
                    ui.notify(message, type="positive")
                    rafraichir_liste()
                except (RemiseErreur, ValueError) as exc:
                    ui.notify(str(exc), type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dialogue.close).props("flat")
                ui.button("Enregistrer", icon="save", on_click=enregistrer).props(
                    "color=primary"
                )
        dialogue.open()

    def confirmer_suppression(remise: dict):
        with ui.dialog() as dialogue, ui.card().classes("w-full max-w-md p-4"):
            ui.label("Supprimer cette remise ?").classes("text-lg font-semibold")
            ui.label(
                f"{_formater_montant(remise['montant_remise'])} — {remise['famille']}"
            ).classes("text-sm text-gray-600")

            def supprimer():
                try:
                    supprimer_remise(remise["id"])
                    dialogue.close()
                    ui.notify("Remise supprimée.", type="positive")
                    rafraichir_liste()
                except RemiseErreur as exc:
                    ui.notify(str(exc), type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dialogue.close).props("flat")
                ui.button("Supprimer", icon="delete", on_click=supprimer).props(
                    "color=negative"
                )
        dialogue.open()

    bouton_ajouter.on_click(lambda: ouvrir_formulaire())
    select_saison.on_value_change(lambda _e: rafraichir_liste())
    select_famille.on_value_change(lambda _e: rafraichir_liste())
    rafraichir_liste()