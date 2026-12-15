from datetime import date
from decimal import Decimal
from nicegui import ui
from pages.config_onglets.commun import champ_date_fr, valider_montant
from services.saisons_service import (
    SaisonErreur,
    activer_saison,
    creer_saison,
    lister_saisons,
    modifier_saison,
    supprimer_saison,
)
from utils.dates_fr import formater_date_fr, parser_date_fr


def _valider_saisie_saison(
    code_val: str,
    nom_val: str,
    debut_val: str,
    fin_val: str,
    tarif_val: float | None,
) -> tuple[str, str, date, date, Decimal]:
    code_net = code_val.strip()
    nom_net = nom_val.strip()
    if not code_net or not nom_net:
        raise ValueError("Le code et le nom sont obligatoires.")

    d_debut = parser_date_fr(debut_val)
    d_fin = parser_date_fr(fin_val)

    if d_fin <= d_debut:
        raise ValueError("La date de fin doit être postérieure à la date de début.")

    tarif_dec = valider_montant(tarif_val, "Le tarif d'adhésion")
    return code_net, nom_net, d_debut, d_fin, tarif_dec


def bloc_saisons():
    def ouvrir_dialogue_creation():
        with ui.dialog() as dlg, ui.card().classes("w-full max-w-lg p-4"):
            ui.label("Nouvelle saison").classes("text-lg font-semibold mb-2")

            c_code = ui.input("Code (ex. 2026-2027)").classes("w-full")
            c_nom = ui.input("Nom (ex. Saison 2026 - 2027)").classes("w-full mt-2")

            with ui.row().classes("w-full gap-4 mt-2"):
                c_debut = champ_date_fr(
                    "Date début (jj/mm/aaaa)",
                    value="01/09/2026",
                ).classes("flex-1")
                c_fin = champ_date_fr(
                    "Date fin (jj/mm/aaaa)",
                    value="31/08/2027",
                ).classes("flex-1")

            c_tarif = ui.number(
                "Tarif d'adhésion",
                value=0.0,
                min=0,
                step=1,
                precision=2,
                format="%.2f",
                suffix="€",
            ).classes("w-full mt-2")

            c_active = ui.checkbox("Définir comme active", value=False).classes("mt-2")

            def _enregistrer():
                try:
                    c_net, n_net, d_deb, d_fin, tarif_dec = _valider_saisie_saison(
                        c_code.value,
                        c_nom.value,
                        c_debut.value,
                        c_fin.value,
                        c_tarif.value,
                    )
                    creer_saison(
                        code=c_net,
                        nom=n_net,
                        date_debut=d_deb,
                        date_fin=d_fin,
                        tarif=tarif_dec,
                        est_active=c_active.value,
                    )
                    dlg.close()
                    ui.notify("Saison ajoutée", type="positive")
                    rafraichir_liste()
                except ValueError as exc:
                    ui.notify(str(exc), type="warning")
                except Exception as exc:
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button("Ajouter", on_click=_enregistrer)

        dlg.open()

    def ouvrir_dialogue_modification(saison: dict):
        with ui.dialog() as dlg, ui.card().classes("w-full max-w-lg p-4"):
            ui.label(f"Modifier la saison — {saison['code']}").classes(
                "text-lg font-semibold mb-2"
            )

            m_code = ui.input("Code", value=saison["code"]).classes("w-full")
            m_nom = ui.input("Nom", value=saison["nom"]).classes("w-full mt-2")

            with ui.row().classes("w-full gap-4 mt-2"):
                m_debut = champ_date_fr(
                    "Date début (jj/mm/aaaa)",
                    value=formater_date_fr(saison["date_debut"]),
                ).classes("flex-1")
                m_fin = champ_date_fr(
                    "Date fin (jj/mm/aaaa)",
                    value=formater_date_fr(saison["date_fin"]),
                ).classes("flex-1")

            m_tarif = ui.number(
                "Tarif d'adhésion",
                value=float(saison["tarif"]),
                min=0,
                step=1,
                precision=2,
                format="%.2f",
                suffix="€",
            ).classes("w-full mt-2")

            m_active = ui.checkbox(
                "Saison active", value=bool(saison["est_active"])
            ).classes("mt-2")

            def _enregistrer():
                try:
                    c_net, n_net, d_deb, d_fin, tarif_dec = _valider_saisie_saison(
                        m_code.value,
                        m_nom.value,
                        m_debut.value,
                        m_fin.value,
                        m_tarif.value,
                    )
                    modifier_saison(
                        saison_id=saison["id"],
                        code=c_net,
                        nom=n_net,
                        date_debut=d_deb,
                        date_fin=d_fin,
                        tarif=tarif_dec,
                        est_active=m_active.value,
                    )
                    dlg.close()
                    ui.notify("Saison mise à jour", type="positive")
                    rafraichir_liste()
                except ValueError as exc:
                    ui.notify(str(exc), type="warning")
                except Exception as exc:
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button("Enregistrer", on_click=_enregistrer)

        dlg.open()

    def ouvrir_dialogue_suppression(saison: dict):
        with ui.dialog() as dlg, ui.card().classes("w-full max-w-md p-4"):
            ui.label("Confirmer la suppression").classes("text-lg font-semibold mb-2")
            ui.label(
                f"Supprimer la saison « {saison['code']} — {saison['nom']} » ?"
            ).classes("text-sm text-gray-700")

            def _confirmer():
                try:
                    supprimer_saison(saison["id"])
                    dlg.close()
                    ui.notify("Saison supprimée", type="positive")
                    rafraichir_liste()
                except SaisonErreur as exc:
                    dlg.close()
                    ui.notify(str(exc), type="warning")
                except Exception as exc:
                    dlg.close()
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button("Supprimer", color="negative", on_click=_confirmer)

        dlg.open()

    with ui.row().classes("w-full max-w-4xl items-center justify-between mb-4"):
        ui.label("Liste des saisons").classes("text-lg font-semibold")
        ui.button(
            "Nouvelle saison",
            icon="add",
            on_click=ouvrir_dialogue_creation,
        )

    conteneur_liste = ui.column().classes("w-full max-w-4xl gap-2")

    def rafraichir_liste():
        conteneur_liste.clear()
        saisons = lister_saisons()
        with conteneur_liste:
            if not saisons:
                ui.label("Aucune saison enregistrée pour le moment.").classes(
                    "text-gray-500"
                )
                return

            for s in saisons:
                with ui.card().classes("w-full p-3"):
                    with ui.row().classes("w-full items-center justify-between"):
                        with ui.column().classes("gap-0"):
                            titre = f"{s['code']} — {s['nom']}"
                            ui.label(titre).classes("text-base font-semibold")
                            debut_fr = formater_date_fr(s["date_debut"])
                            fin_fr = formater_date_fr(s["date_fin"])
                            details = (
                                f"Du {debut_fr} au {fin_fr} "
                                f"• Adhésion : {s['tarif']:.2f} €"
                            )
                            ui.label(details).classes("text-sm text-gray-600")

                        with ui.row().classes("items-center gap-2"):
                            if s["est_active"]:
                                ui.badge("Active", color="green")
                            else:

                                def _activer(sid=s["id"]):
                                    activer_saison(sid)
                                    ui.notify("Saison activée", type="positive")
                                    rafraichir_liste()

                                ui.button("Activer", on_click=_activer).props(
                                    "outline dense"
                                )

                            ui.button(
                                icon="edit",
                                on_click=lambda _e, saison=s: ouvrir_dialogue_modification(
                                    saison
                                ),
                            ).props("flat round dense").tooltip("Modifier")

                            ui.button(
                                icon="delete",
                                color="negative",
                                on_click=lambda _e, saison=s: ouvrir_dialogue_suppression(
                                    saison
                                ),
                            ).props("flat round dense").tooltip("Supprimer")

    rafraichir_liste()