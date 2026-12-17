from nicegui import ui
from pages.familles_detail import ZoneFamilleDetail
from pages.familles_liste import ZoneFamillesListe
from pages.familles_membre import ZoneMembreDetail
from services.adhesions_service import (
    get_saison_courante,
    lister_ids_adherents_saison,
)
from services.saisons_service import lister_saisons


def _trouver_saison(saisons: list[dict], saison_id: int | None) -> dict | None:
    if saison_id is None:
        return None
    return next((s for s in saisons if int(s["id"]) == int(saison_id)), None)


def contenu_familles() -> None:
    saisons = lister_saisons()
    options_saisons = {
        int(s["id"]): s.get("libelle_affichage") or f"{s['code']} — {s['nom']}"
        for s in saisons
    }
    saison_active = get_saison_courante(saisons)
    saison_defaut_id = (
        int(saison_active["id"])
        if saison_active
        else (int(saisons[0]["id"]) if saisons else None)
    )

    etat = {
        "famille_id": None,
        "membre_id": None,
        "famille_courante": None,
        "membres_courants": [],
        "saison_id": saison_defaut_id,
        "saison_courante": _trouver_saison(saisons, saison_defaut_id),
        "adherents_saison": lister_ids_adherents_saison(saison_defaut_id),
    }

    with ui.column().classes("w-full gap-2 mb-3"):
        with ui.row().classes("w-full items-center justify-between gap-3"):
            with ui.column().classes("gap-0"):
                ui.label("Gestion des familles et des membres").classes(
                    "text-2xl font-bold text-slate-900"
                )
                ui.label(
                    "Fiches familles, adhérents, adhésions, inscriptions et bilans par saison"
                ).classes("text-xs text-slate-500")

            ui.button(
                "Retour au tableau de bord",
                icon="arrow_back",
                on_click=lambda: ui.navigate.to("/"),
            ).props("flat")

        with ui.row().classes("w-full items-end gap-3 flex-wrap mt-1"):
            if options_saisons:
                select_saison = ui.select(
                    options=options_saisons,
                    value=etat["saison_id"],
                    label="Saison",
                ).classes("w-64")
            ui.button(
                "Nouvelle famille",
                icon="add",
                on_click=lambda: zone_detail.ouvrir_dialogue_famille(None),
            )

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

    def rafraichir_saison_et_zones() -> None:
        sid = etat["saison_id"]
        etat["saison_courante"] = _trouver_saison(saisons, sid)
        etat["adherents_saison"] = lister_ids_adherents_saison(sid)
        zone_detail.rafraichir()

    def rafraichir_tout() -> None:
        sid = etat["saison_id"]
        etat["saison_courante"] = _trouver_saison(saisons, sid)
        etat["adherents_saison"] = lister_ids_adherents_saison(sid)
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
        on_select_membre=on_select_membre,
        on_membre_change=lambda fam, mem: zone_membre.rafraichir(fam, mem),
        on_structure_change=rafraichir_tout,
    )
    zone_membre = ZoneMembreDetail(
        conteneur=conteneur_membre,
        etat=etat,
        on_edit_membre=zone_detail.ouvrir_dialogue_membre,
        on_delete_membre=zone_detail.ouvrir_suppression_membre,
        on_adhesion_change=on_adhesion_change,
        on_finances_change=on_finances_change,
        on_structure_change=rafraichir_tout,
    )

    if options_saisons:
        def _on_saison_change(e) -> None:
            etat["saison_id"] = int(e.value) if e.value is not None else None
            rafraichir_saison_et_zones()

        select_saison.on_value_change(_on_saison_change)

    rafraichir_tout()