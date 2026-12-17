from nicegui import ui
from services.saisons_service import lister_saisons


def _get_saison_active() -> dict | None:
    for s in lister_saisons():
        if s["est_active"]:
            return s
    return None


def contenu_accueil():
    saison_active = _get_saison_active()

    with ui.row().classes("w-full items-center justify-between mb-6"):
        with ui.column().classes("gap-0"):
            ui.label("Tableau de bord").classes("text-2xl font-bold")
            if saison_active:
                ui.label(
                    f"Saison active : {saison_active['code']} — {saison_active['nom']}"
                ).classes("text-sm text-green-700 font-medium")
            else:
                ui.label("Aucune saison active définie").classes("text-sm text-orange-700")

        ui.button(
            "Configuration",
            icon="settings",
            on_click=lambda: ui.navigate.to("/configuration"),
        ).props("outline")

    with ui.grid().classes("w-full max-w-5xl grid-cols-1 md:grid-cols-2 gap-4"):
        with ui.card().classes("p-4"):
            ui.label("Familles et membres").classes("text-lg font-semibold")
            ui.label(
                "Gestion des foyers, coordonnées et adhérents rattachés."
            ).classes("text-sm text-gray-600 mt-1")
            ui.button(
                "Gestion des familles et des membres",
                icon="family_restroom",
                on_click=lambda: ui.navigate.to("/familles"),
            ).classes("mt-4")

        with ui.card().classes("p-4"):
            ui.label("Inscriptions").classes("text-lg font-semibold")
            ui.label("Suivi des inscriptions et activités par saison.").classes(
                "text-sm text-gray-600 mt-1"
            )
            ui.button(
                "Ouvrir Inscriptions",
                icon="assignment",
                on_click=lambda: ui.navigate.to("/inscriptions"),
            ).classes("mt-4")

        with ui.card().classes("p-4"):
            ui.label("Remises de chèques").classes("text-lg font-semibold")
            ui.label(
                "Préparation des bordereaux mensuels et suivi des dépôts en banque."
            ).classes("text-sm text-gray-600 mt-1")
            ui.button(
                "Gérer les remises de chèques",
                icon="account_balance",
                on_click=lambda: ui.navigate.to("/remises_cheques"),
            ).classes("mt-4")

        with ui.card().classes("p-4"):
            ui.label("Caisse espèces").classes("text-lg font-semibold")
            ui.label(
                "Suivi du solde en caisse, comptage billets/pièces et bordereaux PDF."
            ).classes("text-sm text-gray-600 mt-1")
            ui.button(
                "Ouvrir la caisse espèces",
                icon="savings",
                on_click=lambda: ui.navigate.to("/caisse_especes"),
            ).classes("mt-4")

        with ui.card().classes("p-4"):
            ui.label("Soldes Familles").classes("text-lg font-semibold")
            ui.label(
                "État des sommes dues, règlements en attente et export CSV."
            ).classes("text-sm text-gray-600 mt-1")
            ui.button(
                "Voir les soldes familles",
                icon="account_balance_wallet",
                on_click=lambda: ui.navigate.to("/soldes_familles"),
            ).classes("mt-4")

        with ui.card().classes("p-4"):
            ui.label("Mouvements / Trésorerie").classes("text-lg font-semibold")
            ui.label(
                "Saisie, modification et suppression des recettes et dépenses."
            ).classes("text-sm text-gray-600 mt-1")
            ui.button(
                "Gérer les mouvements",
                icon="swap_horiz",
                on_click=lambda: ui.navigate.to("/mouvements"),
            ).classes("mt-4")