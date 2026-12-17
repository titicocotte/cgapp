from decimal import Decimal

from nicegui import ui

from services.familles_service import lister_membres_famille
from services.remises_service import (
    RemiseErreur,
    creer_remise,
    lister_remises,
    modifier_remise,
    recalculer_remises_famille,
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

        with ui.dialog() as dialogue, ui.card().classes("w-full max-w-3xl p-6 rounded-xl shadow-xl"):
            # En-tête de la boîte de dialogue
            with ui.row().classes("w-full items-center justify-between pb-2 border-b border-gray-100"):
                with ui.row().classes("items-center gap-2"):
                    ui.icon("sell", color="primary", size="sm")
                    titre = "Remises du membre" if membre_id is not None else "Remises de la famille"
                    ui.label(titre).classes("text-xl font-bold text-slate-800")
                ui.button(icon="close", on_click=dialogue.close).props("flat round dense").classes("text-gray-400")

            # Barre de filtre et d'action
            with ui.row().classes("w-full items-center justify-between gap-3 flex-wrap mt-2"):
                with ui.row().classes("items-center gap-2 flex-grow"):
                    select_saison = ui.select(
                        {0: "Toutes les saisons", **options_saisons},
                        value=saison_initiale or 0,
                        label="Saison",
                    ).classes("w-64").props("outlined dense")
                    select_saison.add_slot("prepend", '<q-icon name="calendar_today" />')

                with ui.row().classes("items-center gap-2 flex-wrap"):
                    bouton_recalculer = ui.button(
                        "Recalculer remises auto",
                        icon="sync",
                        on_click=lambda: recalculer_auto(),
                    ).props("outline color=primary").tooltip(
                        "Recalculer les remises automatiques de cette famille"
                    )
                    bouton_ajouter = ui.button(
                        "Nouvelle remise",
                        icon="add_circle",
                        on_click=lambda: ouvrir_formulaire(),
                    ).props("unelevated color=primary")
                    if not saisons:
                        bouton_recalculer.disable()
                        bouton_ajouter.disable()

            conteneur_liste = ui.column().classes("w-full gap-3 mt-4")

            def fermer_et_actualiser(message: str):
                dialogue.close()
                ui.notify(message, type="positive", icon="check_circle")
                if on_change:
                    on_change()

            def _saison_cible_recalcul() -> int | None:
                valeur_saison = select_saison.value
                if valeur_saison not in (None, "", 0, "0"):
                    return int(valeur_saison)
                return int(saison_id) if saison_id is not None else None

            def recalculer_auto():
                try:
                    cible_saison = _saison_cible_recalcul()
                    recalculer_remises_famille(
                        famille_id=int(famille_id),
                        saison_id=cible_saison,
                    )
                    ui.notify(
                        "Remises automatiques recalculées.",
                        type="positive",
                        icon="check_circle",
                    )
                    rafraichir_liste()
                    if on_change:
                        on_change()
                except (RemiseErreur, ValueError) as exc:
                    ui.notify(str(exc), type="negative", icon="error")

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

                total_saison = sum((Decimal(str(r["montant_remise"])) for r in remises), Decimal("0.00"))

                with conteneur_liste:
                    # Résumé global du montant total des remises affichées
                    if remises:
                        with ui.row().classes("w-full justify-between items-center px-3 py-2 bg-emerald-50 border border-emerald-200 rounded-lg text-emerald-900"):
                            ui.label("Total des remises sur la sélection :").classes("text-sm font-medium")
                            ui.label(f"-{_formater_montant(total_saison)}").classes("text-base font-bold text-emerald-700")

                    if not remises:
                        with ui.column().classes("w-full items-center justify-center p-8 border border-dashed border-gray-200 rounded-xl bg-gray-50/50"):
                            ui.icon("local_offer", size="md", color="gray")
                            ui.label("Aucune remise pour cette sélection.").classes("text-sm text-gray-500 italic mt-2")
                        return

                    for remise in remises:
                        est_auto = remise["type_remise"] == "AUTOMATIQUE"
                        border_color = "border-l-4 border-l-emerald-500" if est_auto else "border-l-4 border-l-indigo-500"

                        with ui.card().classes(f"w-full p-4 bg-white border border-slate-100 shadow-sm rounded-lg {border_color}"):
                            with ui.row().classes("w-full items-start justify-between gap-3 flex-wrap"):
                                with ui.column().classes("gap-1 min-w-0 flex-grow"):
                                    # Entête de la remise avec badges (sans la saison qui est implicite)
                                    with ui.row().classes("items-center gap-2 flex-wrap"):
                                        if est_auto:
                                            ui.badge("⚡ Automatique", color="teal-6").props("rounded text-caption")
                                        else:
                                            ui.badge("✍️ Manuelle", color="indigo-6").props("rounded text-caption")

                                        # Chip Membre vs Famille
                                        if remise["membre"]:
                                            ui.badge(f"👤 {remise['membre']}", color="blue-1").classes("text-blue-900 font-medium")
                                        else:
                                            ui.badge("👨‍👩‍👧‍👦 Famille entière", color="purple-1").classes("text-purple-900 font-medium")

                                    # Montant et détails
                                    with ui.row().classes("items-baseline gap-2 mt-1"):
                                        ui.label(f"-{_formater_montant(remise['montant_remise'])}").classes("text-xl font-bold text-emerald-700")
                                        if remise.get("id_param_remise"):
                                            ui.label(f"(Règle #{remise['id_param_remise']})").classes("text-xs text-gray-400")

                                    # Note / motif si disponible
                                    if remise.get("note"):
                                        with ui.row().classes("w-full mt-2 p-2 bg-amber-50/60 border-l-2 border-amber-300 rounded-r text-xs text-amber-900 items-start gap-1"):
                                            ui.icon("notes", size="xs").classes("mt-0.5 text-amber-600")
                                            ui.label(remise["note"]).classes("whitespace-pre-wrap")

                                # Actions sur la remise
                                if not est_auto:
                                    with ui.row().classes("items-center gap-1"):
                                        ui.button(
                                            icon="edit",
                                            on_click=lambda r=remise: ouvrir_formulaire(r),
                                        ).props("flat round dense color=primary").tooltip("Modifier cette remise")
                                        ui.button(
                                            icon="delete",
                                            on_click=lambda r=remise: confirmer_suppression(r),
                                        ).props("flat round dense color=negative").tooltip("Supprimer cette remise")
                                else:
                                    with ui.row().classes("items-center px-2 py-1 bg-gray-100 rounded text-gray-500 gap-1"):
                                        ui.icon("lock", size="xs")
                                        ui.label("Calculée auto").classes("text-xs")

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
                    options_membres = {0: "👨‍👩‍👧‍👦 Famille entière"}
                    options_membres.update(
                        {
                            m["id"]: f"👤 {m['prenom']} {m['nom']}".strip()
                            for m in membres
                        }
                    )
                membre_defaut = (
                    remise["id_membre"] or 0
                    if remise
                    else (membre_id or 0)
                )

                with ui.dialog() as formulaire, ui.card().classes("w-full max-w-lg p-6 rounded-xl shadow-xl"):
                    with ui.row().classes("w-full items-center justify-between pb-2 border-b border-gray-100 mb-3"):
                        with ui.row().classes("items-center gap-2"):
                            ui.icon("edit_note" if remise else "post_add", color="primary", size="sm")
                            ui.label("Modifier la remise" if remise else "Saisie d'une remise manuelle").classes("text-lg font-bold text-slate-800")
                        ui.button(icon="close", on_click=formulaire.close).props("flat round dense").classes("text-gray-400")

                    with ui.column().classes("w-full gap-3"):
                        saison_select = ui.select(
                            options_saisons,
                            value=saison_defaut,
                            label="Saison concernée",
                        ).classes("w-full").props("outlined dense")
                        saison_select.add_slot("prepend", '<q-icon name="calendar_month" />')

                        membre_select = ui.select(
                            options_membres,
                            value=membre_defaut,
                            label="Bénéficiaire de la remise",
                        ).classes("w-full").props("outlined dense")
                        membre_select.add_slot("prepend", '<q-icon name="person" />')

                        montant_input = ui.number(
                            "Montant de la remise",
                            value=float(remise["montant_remise"]) if remise else None,
                            min=0.01,
                            step=1,
                            precision=2,
                            format="%.2f",
                            suffix="€",
                        ).classes("w-full").props("outlined dense")
                        montant_input.add_slot("prepend", '<q-icon name="euro" />')

                        parametre_input = ui.number(
                            "ID Règle de remise (Facultatif)",
                            value=remise["id_param_remise"] if remise else None,
                            min=1,
                            step=1,
                            precision=0,
                        ).classes("w-full").props("outlined dense")
                        parametre_input.add_slot("prepend", '<q-icon name="numbers" />')

                        note_input = ui.textarea(
                            "Motif / Remarque", value=remise["note"] if remise else ""
                        ).classes("w-full").props("outlined dense placeholder='Ex: Remise exceptionnelle accordée par le bureau'")
                        note_input.add_slot("prepend", '<q-icon name="notes" />')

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
                                message = "Remise modifiée avec succès."
                            else:
                                creer_remise(*valeurs)
                                message = "Remise ajoutée avec succès."
                            formulaire.close()
                            fermer_et_actualiser(message)
                        except (RemiseErreur, ValueError) as exc:
                            ui.notify(str(exc), type="negative", icon="error")

                    with ui.row().classes("w-full justify-end gap-2 mt-4 pt-2 border-t border-gray-100"):
                        ui.button("Annuler", on_click=formulaire.close).props("flat color=gray")
                        ui.button(
                            "Enregistrer", icon="save", on_click=enregistrer
                        ).props("unelevated color=primary")
                formulaire.open()

            def confirmer_suppression(remise: dict):
                with ui.dialog() as confirmation, ui.card().classes("w-full max-w-md p-5 rounded-xl"):
                    with ui.row().classes("items-center gap-2 text-red-600 mb-2"):
                        ui.icon("warning", size="md")
                        ui.label("Confirmer la suppression").classes("text-lg font-bold")

                    ui.label(
                        f"Voulez-vous vraiment supprimer la remise de {_formater_montant(remise['montant_remise'])} ?"
                    ).classes("text-sm text-gray-700")

                    def supprimer():
                        try:
                            supprimer_remise(remise["id"])
                            confirmation.close()
                            fermer_et_actualiser("Remise supprimée.")
                        except RemiseErreur as exc:
                            ui.notify(str(exc), type="negative", icon="error")

                    with ui.row().classes("w-full justify-end gap-2 mt-4"):
                        ui.button("Annuler", on_click=confirmation.close).props("flat color=gray")
                        ui.button(
                            "Supprimer", icon="delete", on_click=supprimer
                        ).props("unelevated color=negative")
                confirmation.open()

            select_saison.on_value_change(lambda _e: rafraichir_liste())
            rafraichir_liste()
        dialogue.open()

    libelle = "Gérer les remises" if membre_id is None else "Gérer les remises du membre"
    ui.button(
        libelle,
        icon="sell",
        on_click=ouvrir_gestion,
    ).props("dense outline color=primary").classes("rounded-lg")
