from nicegui import ui
from pages.config_onglets.onglet_activites import bloc_activites
from pages.config_onglets.onglet_association import bloc_association
from pages.config_onglets.onglet_banques import bloc_banques
from pages.config_onglets.onglet_categories_mouvements import bloc_categories_mouvements
from pages.config_onglets.onglet_modes_reglement import bloc_modes_reglement
from pages.config_onglets.onglet_remises import bloc_remises
from pages.config_onglets.onglet_saisons import bloc_saisons


def contenu_configuration():
    with ui.row().classes("w-full items-center justify-between mb-4"):
        ui.label("Configuration").classes("text-2xl font-bold")
        ui.button(
            "Retour au tableau de bord",
            icon="arrow_back",
            on_click=lambda: ui.navigate.to("/"),
        ).props("flat")

    with ui.tabs().classes("w-full max-w-4xl") as onglets:
        tab_association = ui.tab("Association", icon="groups")
        tab_saisons = ui.tab("Saisons", icon="calendar_month")
        tab_activites = ui.tab("Activités", icon="sports_gymnastics")
        tab_remises = ui.tab("Remises", icon="percent")
        tab_modes_reglement = ui.tab("Modes de règlements", icon="payments")
        tab_banques = ui.tab("Banques", icon="account_balance")
        tab_categories = ui.tab("Catégories", icon="category")
        tab_autres = ui.tab("Autres", icon="tune")

    with ui.tab_panels(onglets, value=tab_association).classes(
        "w-full max-w-4xl mt-4"
    ):
        with ui.tab_panel(tab_association):
            bloc_association()

        with ui.tab_panel(tab_saisons):
            bloc_saisons()

        with ui.tab_panel(tab_activites):
            bloc_activites()

        with ui.tab_panel(tab_remises):
            bloc_remises()

        with ui.tab_panel(tab_modes_reglement):
            bloc_modes_reglement()

        with ui.tab_panel(tab_banques):
            bloc_banques()

        with ui.tab_panel(tab_categories):
            bloc_categories_mouvements()

        with ui.tab_panel(tab_autres):
            ui.label("Autres paramètres de l'association à venir.").classes(
                "text-gray-600"
            )