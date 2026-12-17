from nicegui import ui
from pages.familles_detail import ZoneFamilleDetail
from pages.familles_liste import ZoneFamillesListe
from pages.familles_membre import ZoneMembreDetail
from services.adhesions_service import (
    get_saison_courante,
    lister_ids_adherents_saison,
)


def contenu_familles() -> None:
    saison_courante = get_saison_courante()
    saison_courante_id = saison_courante["id"] if saison_courante else None
    libelle_saison_courante = (
        saison_courante["libelle_affichage"] if saison_courante else None
    )

    etat = {
        "famille_id": None,
        "membre_id": None,
        "famille_courante": None,
        "membres_courants": [],
        "adherents_saison": lister_ids_adherents_saison(saison_courante_id),
    }

    with ui.row().classes("w-full items-center justify-between mb-3"):
        ui.label("Gestion des familles et des membres").classes("text-2xl font-bold")
        with ui.row().classes("items-center gap-2"):
            ui.button(
                "Nouvelle famille",
                icon="add",
                on_click=lambda: zone_detail.ouvrir_dialogue_famille(None),
            )
            ui.button(
                "Tableau de bord",
                icon="arrow_back",
                on_click=lambda: ui.navigate.to("/"),
            ).props("flat")

    with ui.grid().classes("w-full grid-cols-1 lg:grid-cols-12 gap-4 items-start"):
        conteneur_liste = ui.card().classes("lg:col-span-3 w-full min-w-0 p-3")
        conteneur_detail = ui.card().classes("lg:col-span-4 w-full min-w-0 p-4")
        conteneur_membre = ui.card().classes("lg:col-span-5 w-full min-w-0 p-4")

    def on_select_famille(famille_id: int) -> None:
        if etat["famille_id"] == famille_id:
            return
        ancien_id = etat["famille_id"]
        etat["famille_id"] = famille_id
        etat["membre_id"] = None
        zone_liste.appliquer_surbrillance(ancien_id, famille_id)
        zone_detail.rafraichir()

    def on_select_membre(membre_id: int) -> None:
        if etat["membre_id"] == membre_id:
            return
        ancien_mid = etat["membre_id"]
        etat["membre_id"] = membre_id
        if ancien_mid is not None:
            zone_detail.maj_style_puce_membre(ancien_mid)
        zone_detail.maj_style_puce_membre(membre_id)
        membre_actif = next(
            (m for m in etat["membres_courants"] if m["id"] == membre_id),
            None,
        )
        zone_membre.rafraichir(etat["famille_courante"], membre_actif)

    def on_adhesion_change(membre_id: int, membre: dict) -> None:
        zone_detail.maj_style_puce_membre(membre_id)
        zone_detail.rafraichir_total_famille()
        zone_membre.rafraichir(etat["famille_courante"], membre)

    def on_finances_change(membre: dict) -> None:
        zone_detail.rafraichir_total_famille()
        zone_membre.rafraichir(etat["famille_courante"], membre)

    def rafraichir_tout() -> None:
        etat["adherents_saison"] = lister_ids_adherents_saison(saison_courante_id)
        zone_liste.rafraichir()
        zone_detail.rafraichir()

    zone_liste = ZoneFamillesListe(
        conteneur=conteneur_liste,
        etat=etat,
        on_select_famille=on_select_famille,
        on_recherche_change=rafraichir_tout,
    )
    zone_detail = ZoneFamilleDetail(
        conteneur=conteneur_detail,
        etat=etat,
        saison_courante_id=saison_courante_id,
        libelle_saison_courante=libelle_saison_courante,
        on_select_membre=on_select_membre,
        on_membre_change=lambda fam, mem: zone_membre.rafraichir(fam, mem),
        on_structure_change=rafraichir_tout,
    )
    zone_membre = ZoneMembreDetail(
        conteneur=conteneur_membre,
        etat=etat,
        saison_courante=saison_courante,
        on_edit_membre=zone_detail.ouvrir_dialogue_membre,
        on_delete_membre=zone_detail.ouvrir_suppression_membre,
        on_adhesion_change=on_adhesion_change,
        on_finances_change=on_finances_change,
        on_structure_change=rafraichir_tout,
    )

    rafraichir_tout()