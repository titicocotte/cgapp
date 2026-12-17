from decimal import Decimal
from nicegui import ui
from services.adhesions_service import get_saison_courante, lister_saisons
from services.inscriptions_service import (
    compter_inscriptions_par_activite,
    lister_inscrits_activite,
)


def _formater_tarif_fr(montant: Decimal | float | int | None) -> str:
    if montant is None:
        return "0,00 €"
    val = Decimal(str(montant)).quantize(Decimal("0.01"))
    return f"{str(val).replace('.', ',')} €"


def contenu_inscriptions():
    saisons = lister_saisons()
    saison_active = get_saison_courante(saisons)
    options_saisons = {s["id"]: s.get("libelle_affichage") or f"{s['code']} — {s['nom']}" for s in saisons}
    saison_sel_id = saison_active["id"] if saison_active else (saisons[0]["id"] if saisons else None)

    etat = {
        "saison_id": saison_sel_id,
        "activite_id": None,
        "activite_nom": None,
    }

    # En-tête harmonisé
    with ui.column().classes("w-full gap-2 mb-4"):
        with ui.row().classes("w-full items-center justify-between gap-3"):
            with ui.column().classes("gap-0"):
                ui.label("Gestion des inscriptions aux activités").classes("text-2xl font-bold text-slate-900")
                ui.label("Consultation des effectifs et listes des inscrits par activité").classes(
                    "text-xs text-slate-500"
                )

            ui.button(
                "Retour au tableau de bord",
                icon="arrow_back",
                on_click=lambda: ui.navigate.to("/"),
            ).props("flat")

        if options_saisons:
            with ui.row().classes("w-full items-end gap-3 flex-wrap mt-1"):
                select_saison = ui.select(
                    options=options_saisons,
                    value=etat["saison_id"],
                    label="Saison",
                ).classes("w-64")

    # Conteneur principal 2 colonnes
    with ui.row().classes("w-full items-start gap-4 no-wrap"):
        # Colonne gauche : liste des activités avec effectifs
        with ui.card().classes("w-1/3 min-w-[320px] p-3"):
            ui.label("Activités de la saison").classes("font-semibold text-base mb-2")
            with ui.scroll_area().classes("w-full h-[72vh] pr-1"):
                conteneur_liste_activites = ui.column().classes("w-full gap-1")

        # Colonne droite : liste détaillée des inscrits de l'activité sélectionnée
        with ui.column().classes("w-2/3 min-w-0 flex-1 gap-4"):
            conteneur_detail_inscrits = ui.card().classes("w-full min-w-0 p-4")

    def selectionner_activite(act_id: int, act_nom: str):
        etat["activite_id"] = act_id
        etat["activite_nom"] = act_nom
        rafraichir_liste_activites()
        rafraichir_detail_inscrits()

    def rafraichir_liste_activites():
        conteneur_liste_activites.clear()
        sid = etat["saison_id"]
        if sid is None:
            with conteneur_liste_activites:
                ui.label("Aucune saison disponible.").classes("text-sm text-gray-500 italic")
            return

        activites_stats = compter_inscriptions_par_activite(sid)
        if not activites_stats:
            with conteneur_liste_activites:
                ui.label("Aucune activité configurée pour cette saison.").classes(
                    "text-sm text-gray-500 italic"
                )
            return

        # Si aucune sélection ou sélection obsolète, sélectionner la 1ère
        ids_dispos = [a["id_activite"] for a in activites_stats]
        if etat["activite_id"] not in ids_dispos:
            etat["activite_id"] = activites_stats[0]["id_activite"]
            etat["activite_nom"] = activites_stats[0]["activite_nom"]

        with conteneur_liste_activites:
            for act in activites_stats:
                act_id = act["id_activite"]
                est_actif = act_id == etat["activite_id"]

                style_ligne = (
                    "display: flex; align-items: center; justify-content: space-between; "
                    "width: 100%; padding: 8px 12px; border-radius: 6px; cursor: pointer; "
                )
                if est_actif:
                    style_ligne += "background-color: #dbeafe; border-left: 4px solid #2563eb; font-weight: 600;"
                else:
                    style_ligne += "background-color: transparent; border-left: 4px solid transparent;"

                ligne = ui.element("div").style(style_ligne)
                ligne.on("click", lambda _e, a=act_id, n=act["activite_nom"]: selectionner_activite(a, n))

                with ligne:
                    with ui.column().classes("gap-0 min-w-0"):
                        ui.label(act["activite_nom"]).classes("text-sm truncate")
                        ui.label(f"Tarif : {_formater_tarif_fr(act['tarif_catalogue'])}").classes(
                            "text-xs text-gray-500"
                        )

                    with ui.row().classes("items-center gap-1"):
                        badge_color = "primary" if act["nb_inscrits"] > 0 else "grey"
                        ui.badge(f"{act['nb_inscrits']} inscrit(s)", color=badge_color)

    def rafraichir_detail_inscrits():
        conteneur_detail_inscrits.clear()
        act_id = etat["activite_id"]
        act_nom = etat["activite_nom"]

        with conteneur_detail_inscrits:
            if act_id is None:
                ui.label("Sélectionnez une activité à gauche pour consulter les inscrits.").classes(
                    "text-sm text-gray-500 italic"
                )
                return

            inscrits = lister_inscrits_activite(act_id, etat["saison_id"])
            total_cotis = sum((Decimal(str(i["tarif_applique"])) for i in inscrits), Decimal("0.00"))

            with ui.row().classes("w-full items-center justify-between gap-3 mb-2 flex-wrap"):
                with ui.column().classes("gap-0"):
                    ui.label(act_nom).classes("text-xl font-bold")
                    ui.label(
                        f"{len(inscrits)} adhérent(s) inscrit(s)  •  Total cotisations : {_formater_tarif_fr(total_cotis)}"
                    ).classes("text-sm text-gray-600")

                ui.button(
                    "Voir dans Familles",
                    icon="family_restroom",
                    on_click=lambda: ui.navigate.to("/familles"),
                ).props("outline dense")

            ui.separator().classes("my-3")

            if not inscrits:
                ui.label("Aucun inscrit dans cette activité pour le moment.").classes(
                    "text-sm text-gray-500 italic"
                )
                return

            colonnes = [
                {"name": "nom", "label": "Nom & Prénom", "field": "nom_complet", "align": "left", "sortable": True},
                {"name": "famille", "label": "Famille", "field": "nom_famille", "align": "left", "sortable": True},
                {"name": "telephone", "label": "Téléphone", "field": "telephone_1", "align": "left"},
                {"name": "email", "label": "Email", "field": "email", "align": "left"},
                {"name": "tarif", "label": "Tarif appliqué", "field": "tarif_affiche", "align": "right", "sortable": True},
                {"name": "notes", "label": "Notes", "field": "notes", "align": "left"},
            ]

            lignes_tableau = []
            for item in inscrits:
                lignes_tableau.append({
                    "id": item["id_inscription"],
                    "nom_complet": f"{item.get('nom', '')} {item.get('prenom', '')}".strip(),
                    "nom_famille": item.get("nom_famille", ""),
                    "telephone_1": item.get("telephone_1") or "—",
                    "email": item.get("email") or "—",
                    "tarif_affiche": _formater_tarif_fr(item["tarif_applique"]),
                    "notes": item.get("notes") or "",
                })

            ui.table(columns=colonnes, rows=lignes_tableau, row_key="id").classes("w-full").props(
                "dense flat bordered separator=cell"
            )

    if options_saisons:
        def _on_saison_change(e):
            etat["saison_id"] = e.value
            etat["activite_id"] = None
            rafraichir_liste_activites()
            rafraichir_detail_inscrits()

        select_saison.on_value_change(_on_saison_change)

    rafraichir_liste_activites()
    rafraichir_detail_inscrits()