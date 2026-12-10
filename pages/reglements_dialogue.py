from datetime import date
from decimal import Decimal
from typing import Callable
from nicegui import ui
from services.reglements_service import (
    ReglementErreur,
    creer_reglement,
    get_total_reglements_famille,
    lister_modes_reglement,
    lister_reglements_famille,
    modifier_reglement,
    supprimer_reglement,
)
from utils.dates_fr import formater_date_fr, parser_date_fr


def _formater_eur(montant: Decimal | float | int | None) -> str:
    if montant is None:
        return "0,00 €"
    val = Decimal(str(montant)).quantize(Decimal("0.01"))
    return f"{str(val).replace('.', ',')} €"


def _champ_date_fr(label: str, value: str = "") -> ui.date_input:
    champ = ui.date_input(label, value=value)
    champ.picker.props('mask="DD/MM/YYYY" first-day-of-week="1"')
    return champ


def ouvrir_dialogue_reglements_famille(
    famille: dict,
    saison_id: int | None,
    libelle_saison: str | None,
    total_apres_remises: Decimal,
    on_change: Callable[[], None] | None = None,
) -> None:
    if saison_id is None:
        ui.notify("Aucune saison courante configurée.", type="warning")
        return

    lib_fam = famille.get("libelle") or famille.get("nom") or "Famille"
    titre_saison = f" — {libelle_saison}" if libelle_saison else ""

    with ui.dialog() as dlg, ui.card().classes("w-full max-w-2xl p-4"):
        ui.label(f"Règlements — {lib_fam}{titre_saison}").classes(
            "text-lg font-semibold mb-1"
        )

        conteneur_resume = ui.column().classes("w-full mb-3")
        conteneur_liste = ui.column().classes(
            "w-full gap-2 max-h-[55vh] overflow-y-auto"
        )

        def _ouvrir_formulaire_reglement(reglement: dict | None) -> None:
            est_creation = reglement is None
            modes = lister_modes_reglement(actifs_uniquement=True)
            options_modes: dict[int, str] = {
                int(m["id"]): m["libelle"] for m in modes
            }

            if not est_creation:
                mode_actuel_id = int(reglement["id_mode_reglement"])
                if mode_actuel_id not in options_modes:
                    options_modes[mode_actuel_id] = reglement.get(
                        "mode_reglement", f"Mode #{mode_actuel_id}"
                    )

            if not options_modes:
                ui.notify("Aucun mode de règlement actif configuré.", type="warning")
                return

            mode_defaut = (
                next(iter(options_modes))
                if est_creation
                else int(reglement["id_mode_reglement"])
            )

            total_deja_regle = get_total_reglements_famille(famille["id"], saison_id)
            reste_actuel = Decimal(str(total_apres_remises)) - total_deja_regle
            if est_creation and reste_actuel > Decimal("0.00"):
                montant_defaut = f"{reste_actuel.quantize(Decimal('0.01'))}"
            elif est_creation:
                montant_defaut = ""
            else:
                montant_defaut = (
                    f"{Decimal(str(reglement['montant'])).quantize(Decimal('0.01'))}"
                )

            date_reg_defaut = (
                formater_date_fr(date.today())
                if est_creation
                else formater_date_fr(reglement.get("date_reglement"))
            )
            date_enc_source = (
                date.today()
                if est_creation
                else (
                    reglement.get("date_encaissement")
                    or reglement.get("date_reglement")
                )
            )
            date_enc_defaut = formater_date_fr(date_enc_source)
            encaisse_defaut = (
                False if est_creation else bool(reglement.get("encaisse"))
            )

            titre_form = (
                "Nouveau règlement"
                if est_creation
                else "Modifier le règlement"
            )

            with ui.dialog() as dlg_form, ui.card().classes("w-full max-w-lg p-4"):
                ui.label(titre_form).classes("text-base font-semibold mb-2")

                with ui.row().classes("w-full gap-3"):
                    c_date_reg = _champ_date_fr(
                        "Date règlement *", value=date_reg_defaut
                    ).classes("flex-1")
                    c_date_enc = _champ_date_fr(
                        "Date encaissement *", value=date_enc_defaut
                    ).classes("flex-1")
                    c_montant = ui.input(
                        "Montant (€) *", value=montant_defaut
                    ).classes("w-36")

                with ui.row().classes("w-full gap-3 mt-2"):
                    c_mode = ui.select(
                        options=options_modes,
                        value=mode_defaut,
                        label="Mode *",
                    ).classes("flex-1")
                    c_ref = ui.input(
                        "Référence (n° chèque, virement...)",
                        value="" if est_creation else (reglement.get("reference") or ""),
                    ).classes("flex-1")

                with ui.row().classes("w-full gap-3 mt-2 items-center"):
                    c_notes = ui.input(
                        "Notes (optionnel)",
                        value="" if est_creation else (reglement.get("notes") or ""),
                    ).classes("flex-1")
                    c_encaisse = ui.checkbox(
                        "Encaissé", value=encaisse_defaut
                    ).classes("mt-2")

                def _valider_form() -> None:
                    date_reg_txt = (c_date_reg.value or "").strip()
                    date_enc_txt = (c_date_enc.value or "").strip()
                    try:
                        date_reg_val = parser_date_fr(date_reg_txt)
                        date_enc_val = (
                            parser_date_fr(date_enc_txt)
                            if date_enc_txt
                            else date_reg_val
                        )
                    except ValueError as exc:
                        ui.notify(str(exc), type="warning")
                        return

                    try:
                        if est_creation:
                            creer_reglement(
                                famille_id=famille["id"],
                                saison_id=saison_id,
                                id_mode_reglement=c_mode.value,
                                date_reglement=date_reg_val,
                                date_encaissement=date_enc_val,
                                encaisse=bool(c_encaisse.value),
                                montant=c_montant.value,
                                reference=c_ref.value,
                                notes=c_notes.value,
                            )
                            ui.notify("Règlement ajouté", type="positive")
                        else:
                            modifier_reglement(
                                reglement_id=reglement["id"],
                                id_mode_reglement=c_mode.value,
                                date_reglement=date_reg_val,
                                date_encaissement=date_enc_val,
                                encaisse=bool(c_encaisse.value),
                                montant=c_montant.value,
                                reference=c_ref.value,
                                notes=c_notes.value,
                            )
                            ui.notify("Règlement mis à jour", type="positive")

                        dlg_form.close()
                        _rafraichir_dialogue()
                        if on_change:
                            on_change()
                    except ReglementErreur as exc:
                        ui.notify(str(exc), type="warning")
                    except Exception as exc:
                        ui.notify(f"Erreur base de données : {exc}", type="negative")

                with ui.row().classes("w-full justify-end gap-2 mt-4"):
                    ui.button("Annuler", on_click=dlg_form.close).props("flat")
                    ui.button(
                        "Ajouter" if est_creation else "Enregistrer",
                        on_click=_valider_form,
                    )

            dlg_form.open()

        def _confirmer_suppression(reglement: dict) -> None:
            with ui.dialog() as dlg_sup, ui.card().classes("w-full max-w-sm p-4"):
                ui.label("Supprimer le règlement").classes("text-base font-semibold mb-2")
                montant_txt = _formater_eur(reglement.get("montant"))
                date_txt = formater_date_fr(reglement.get("date_reglement"))
                ui.label(
                    f"Supprimer le règlement de {montant_txt} du {date_txt} ?"
                ).classes("text-sm text-gray-700")

                def _supprimer() -> None:
                    try:
                        supprimer_reglement(reglement["id"])
                        dlg_sup.close()
                        ui.notify("Règlement supprimé", type="positive")
                        _rafraichir_dialogue()
                        if on_change:
                            on_change()
                    except Exception as exc:
                        dlg_sup.close()
                        ui.notify(f"Erreur base de données : {exc}", type="negative")

                with ui.row().classes("w-full justify-end gap-2 mt-4"):
                    ui.button("Annuler", on_click=dlg_sup.close).props("flat")
                    ui.button("Supprimer", color="negative", on_click=_supprimer)

            dlg_sup.open()

        def _rafraichir_dialogue() -> None:
            conteneur_resume.clear()
            conteneur_liste.clear()

            reglements = lister_reglements_famille(famille["id"], saison_id)
            total_regle = sum(
                (Decimal(str(r["montant"])) for r in reglements),
                Decimal("0.00"),
            ).quantize(Decimal("0.01"))
            reste = (Decimal(str(total_apres_remises)) - total_regle).quantize(
                Decimal("0.01")
            )

            with conteneur_resume:
                with ui.row().classes(
                    "w-full items-center justify-between gap-3 p-3 bg-gray-50 border border-gray-200 rounded-lg flex-wrap"
                ):
                    with ui.column().classes("gap-0.5"):
                        ui.label(
                            f"Total après remises : {_formater_eur(total_apres_remises)}"
                        ).classes("text-xs text-gray-700")
                        ui.label(
                            f"Total réglé : {_formater_eur(total_regle)}"
                        ).classes("text-sm font-semibold text-green-800")
                        reste_color = (
                            "text-green-800"
                            if reste <= Decimal("0.00")
                            else "text-amber-800"
                        )
                        ui.label(
                            f"Reste à payer : {_formater_eur(reste)}"
                        ).classes(f"text-sm font-bold {reste_color}")

                    ui.button(
                        "Ajouter un règlement",
                        icon="add",
                        on_click=lambda: _ouvrir_formulaire_reglement(None),
                    ).props("dense")

            with conteneur_liste:
                if not reglements:
                    ui.label(
                        "Aucun règlement enregistré pour cette famille sur la saison."
                    ).classes("text-sm text-gray-500 italic p-2")
                    return

                for r in reglements:
                    est_encaisse = bool(r.get("encaisse"))
                    date_reg_str = formater_date_fr(r.get("date_reglement"))
                    date_enc_source = (
                        r.get("date_encaissement") or r.get("date_reglement")
                    )
                    date_enc_str = formater_date_fr(date_enc_source)

                    with ui.card().classes(
                        "w-full p-2.5 bg-white border border-gray-200"
                    ):
                        with ui.row().classes(
                            "w-full items-center justify-between gap-2 no-wrap"
                        ):
                            with ui.column().classes("gap-0.5 min-w-0"):
                                with ui.row().classes("items-center gap-2 flex-wrap"):
                                    ui.label(_formater_eur(r["montant"])).classes(
                                        "font-bold text-sm text-gray-900"
                                    )
                                    ui.badge(
                                        r.get("mode_reglement") or "Règlement",
                                        color="blue-grey",
                                    )
                                    ui.badge(
                                        "Encaissé" if est_encaisse else "À encaisser",
                                        color="green" if est_encaisse else "amber",
                                    )

                                ui.label(
                                    f"Reçu le {date_reg_str}  •  Encaissement : {date_enc_str}"
                                ).classes("text-xs text-gray-600")

                                details = []
                                if r.get("reference"):
                                    details.append(f"Réf. : {r['reference']}")
                                if r.get("notes"):
                                    details.append(f"Notes : {r['notes']}")
                                if details:
                                    ui.label(" • ".join(details)).classes(
                                        "text-xs text-gray-500 truncate"
                                    )

                            with ui.row().classes("items-center gap-1 shrink-0"):
                                ui.button(
                                    icon="edit",
                                    on_click=lambda _e, item=r: _ouvrir_formulaire_reglement(
                                        item
                                    ),
                                ).props("flat round dense").tooltip("Modifier le règlement")
                                ui.button(
                                    icon="delete",
                                    color="negative",
                                    on_click=lambda _e, item=r: _confirmer_suppression(item),
                                ).props("flat round dense").tooltip("Supprimer le règlement")

        with ui.row().classes("w-full justify-end mt-4"):
            ui.button("Fermer", on_click=dlg.close).props("flat")

        _rafraichir_dialogue()

    dlg.open()