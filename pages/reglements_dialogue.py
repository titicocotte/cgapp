from datetime import date
from decimal import Decimal
from typing import Callable
from nicegui import ui
from db.connexion import get_connexion
from services.mouvements_categories_service import lister_categories_mouvements
from services.mouvements_service import (
    MouvementErreur,
    SENS_RECETTE,
    calculer_synthese_mouvements,
    creer_mouvement,
    lister_mouvements,
    modifier_mouvement,
    obtenir_dernier_cheque_famille,
    supprimer_mouvement,
)
from services.reglements_service import (
    lister_banques,
    lister_modes_reglement,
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


def _lister_options_familles(
    famille_courante_id: int,
    libelle_courant: str,
) -> dict[int, str]:
    options: dict[int, str] = {}
    with get_connexion() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, nom, prenom
                FROM public.familles
                ORDER BY nom ASC, prenom ASC, id ASC
                """
            )
            lignes = cur.fetchall()

    for f in lignes:
        fid = int(f["id"])
        nom = (f.get("nom") or "").strip()
        prenom = (f.get("prenom") or "").strip()
        lib = f"{nom} {prenom}".strip() or f"Famille #{fid}"
        options[fid] = lib

    if int(famille_courante_id) not in options:
        options[int(famille_courante_id)] = libelle_courant
    return options


def _id_categorie_inscription() -> int | None:
    categories = lister_categories_mouvements(
        actifs_uniquement=False,
        sens=SENS_RECETTE,
    )
    for cat in categories:
        if (cat.get("nom") or "").strip().lower() == "inscription / adhésion":
            return int(cat["id"])
    return None


def _est_mode_cheque(libelle_mode: str | None) -> bool:
    texte = (libelle_mode or "").strip().lower()
    return "chèque" in texte or "cheque" in texte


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

    famille_courante_id = int(famille["id"])
    lib_fam = famille.get("libelle") or famille.get("nom") or "Famille"
    titre_saison = f" — {libelle_saison}" if libelle_saison else ""
    categorie_inscription_id = _id_categorie_inscription()

    with ui.dialog() as dlg, ui.card().classes("w-full max-w-2xl p-4"):
        ui.label(f"Règlements — {lib_fam}{titre_saison}").classes(
            "text-lg font-semibold mb-1"
        )

        conteneur_resume = ui.column().classes("w-full mb-3")
        conteneur_liste = ui.column().classes(
            "w-full gap-2 max-h-[55vh] overflow-y-auto"
        )

        def _ouvrir_formulaire_reglement(mouvement: dict | None) -> None:
            est_creation = mouvement is None
            modes = lister_modes_reglement(actifs_uniquement=True)
            options_modes: dict[int, str] = {
                int(m["id"]): m["libelle"] for m in modes
            }

            if not est_creation:
                mode_actuel_id = int(mouvement["id_mode_reglement"])
                if mode_actuel_id not in options_modes:
                    options_modes[mode_actuel_id] = mouvement.get(
                        "mode_reglement_libelle", f"Mode #{mode_actuel_id}"
                    )

            if not options_modes:
                ui.notify("Aucun mode de règlement actif configuré.", type="warning")
                return

            mode_defaut = (
                next(iter(options_modes))
                if est_creation
                else int(mouvement["id_mode_reglement"])
            )

            options_familles = _lister_options_familles(
                famille_courante_id=famille_courante_id,
                libelle_courant=lib_fam,
            )
            famille_defaut = (
                famille_courante_id
                if est_creation
                else int(mouvement.get("id_famille") or famille_courante_id)
            )
            if famille_defaut not in options_familles:
                options_familles[famille_defaut] = f"Famille #{famille_defaut}"

            banques = lister_banques(actifs_uniquement=True)
            options_banques: dict[int | None, str] = {None: "Non précisée"}
            for b in banques:
                options_banques[int(b["id"])] = b["nom"]

            dernier_cheque = (
                obtenir_dernier_cheque_famille(
                    id_famille=famille_courante_id,
                    id_saison=int(saison_id),
                )
                if est_creation
                else None
            )

            dernier_cheque_banque: int | None = None
            if dernier_cheque and dernier_cheque.get("id_banque") is not None:
                bid = int(dernier_cheque["id_banque"])
                if bid in options_banques:
                    dernier_cheque_banque = bid

            dernier_cheque_emetteur: str = (
                (dernier_cheque.get("emetteur") or "").strip()
                if dernier_cheque
                else ""
            )

            banque_defaut: int | None = None
            if not est_creation and mouvement.get("id_banque") is not None:
                banque_actuelle_id = int(mouvement["id_banque"])
                if banque_actuelle_id not in options_banques:
                    options_banques[banque_actuelle_id] = mouvement.get(
                        "banque_nom", f"Banque #{banque_actuelle_id}"
                    )
                banque_defaut = banque_actuelle_id
            elif est_creation and _est_mode_cheque(options_modes.get(mode_defaut)):
                banque_defaut = dernier_cheque_banque

            emetteur_defaut = (
                (
                    dernier_cheque_emetteur
                    if _est_mode_cheque(options_modes.get(mode_defaut))
                    else ""
                )
                if est_creation
                else (mouvement.get("emetteur") or "")
            )

            synthese_courante = calculer_synthese_mouvements(
                id_saison=int(saison_id),
                id_famille=famille_courante_id,
            )
            total_deja_regle = Decimal(
                str(synthese_courante["total_recettes"])
            ).quantize(Decimal("0.01"))
            reste_actuel = Decimal(str(total_apres_remises)) - total_deja_regle
            if est_creation and reste_actuel > Decimal("0.00"):
                montant_defaut = f"{reste_actuel.quantize(Decimal('0.01'))}"
            elif est_creation:
                montant_defaut = ""
            else:
                montant_defaut = (
                    f"{Decimal(str(mouvement['montant'])).quantize(Decimal('0.01'))}"
                )

            date_reg_defaut = (
                formater_date_fr(date.today())
                if est_creation
                else formater_date_fr(mouvement.get("date_operation"))
            )
            date_enc_source = (
                date.today()
                if est_creation
                else (
                    mouvement.get("date_encaissement")
                    or mouvement.get("date_operation")
                )
            )
            date_enc_defaut = formater_date_fr(date_enc_source)
            encaisse_defaut = (
                False if est_creation else bool(mouvement.get("encaisse"))
            )

            titre_form = (
                "Nouveau règlement"
                if est_creation
                else "Modifier le règlement"
            )

            with ui.dialog() as dlg_form, ui.card().classes("w-full max-w-lg p-4"):
                ui.label(titre_form).classes("text-base font-semibold mb-2")

                if not est_creation:
                    c_famille = ui.select(
                        options=options_familles,
                        value=famille_defaut,
                        label="Famille *",
                    ).classes("w-full mb-2")
                else:
                    c_famille = None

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
                    c_banque = ui.select(
                        options=options_banques,
                        value=banque_defaut,
                        label="Banque",
                    ).classes("flex-1")

                with ui.row().classes("w-full gap-3 mt-2"):
                    c_emetteur = ui.input(
                        "Émetteur (si différent)",
                        placeholder=lib_fam,
                        value=emetteur_defaut,
                    ).classes("flex-1")
                    c_ref = ui.input(
                        "Référence (n° chèque, virement...)",
                        value="" if est_creation else (mouvement.get("reference") or ""),
                    ).classes("flex-1")

                with ui.row().classes("w-full gap-3 mt-2 items-center"):
                    c_notes = ui.input(
                        "Notes (optionnel)",
                        value="" if est_creation else (mouvement.get("notes") or ""),
                    ).classes("flex-1")
                    c_encaisse = ui.checkbox(
                        "Encaissé", value=encaisse_defaut
                    ).classes("mt-2")

                if est_creation:
                    def _on_mode_change(e) -> None:
                        lib_mode = options_modes.get(e.value)
                        if _est_mode_cheque(lib_mode):
                            if c_banque.value is None and dernier_cheque_banque is not None:
                                c_banque.value = dernier_cheque_banque
                            if not (c_emetteur.value or "").strip() and dernier_cheque_emetteur:
                                c_emetteur.value = dernier_cheque_emetteur

                    c_mode.on_value_change(_on_mode_change)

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

                    montant_txt = (
                        (c_montant.value or "")
                        .strip()
                        .replace("€", "")
                        .replace(" ", "")
                        .replace(",", ".")
                    )
                    if not montant_txt:
                        ui.notify("Le montant est obligatoire.", type="warning")
                        return

                    emetteur_saisi = (c_emetteur.value or "").strip()
                    emetteur_final = (
                        emetteur_saisi
                        if emetteur_saisi
                        else (lib_fam if est_creation else None)
                    )

                    try:
                        if est_creation:
                            creer_mouvement(
                                sens=SENS_RECETTE,
                                id_saison=int(saison_id),
                                id_mode_reglement=c_mode.value,
                                montant=montant_txt,
                                date_operation=date_reg_val,
                                id_famille=famille_courante_id,
                                id_banque=c_banque.value,
                                id_categorie=categorie_inscription_id,
                                date_encaissement=date_enc_val,
                                encaisse=bool(c_encaisse.value),
                                emetteur=emetteur_final,
                                reference=c_ref.value,
                                notes=c_notes.value,
                            )
                            ui.notify("Règlement ajouté", type="positive")
                        else:
                            nouvelle_famille_id = int(c_famille.value)
                            cat_id = (
                                mouvement.get("id_categorie")
                                if mouvement.get("id_categorie") is not None
                                else categorie_inscription_id
                            )
                            modifier_mouvement(
                                mouvement_id=mouvement["id"],
                                sens=SENS_RECETTE,
                                id_saison=int(saison_id),
                                id_mode_reglement=c_mode.value,
                                montant=montant_txt,
                                date_operation=date_reg_val,
                                id_famille=nouvelle_famille_id,
                                id_banque=c_banque.value,
                                id_remise_cheque=mouvement.get("id_remise_cheque"),
                                id_categorie=cat_id,
                                libelle=mouvement.get("libelle"),
                                date_encaissement=date_enc_val,
                                encaisse=bool(c_encaisse.value),
                                emetteur=emetteur_final,
                                reference=c_ref.value,
                                notes=c_notes.value,
                            )
                            if nouvelle_famille_id != famille_courante_id:
                                ui.notify(
                                    f"Règlement rattaché à {options_familles[nouvelle_famille_id]}",
                                    type="positive",
                                )
                            else:
                                ui.notify("Règlement mis à jour", type="positive")

                        dlg_form.close()
                        _rafraichir_dialogue()
                        if on_change:
                            on_change()
                    except MouvementErreur as exc:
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

        def _confirmer_suppression(mouvement: dict) -> None:
            with ui.dialog() as dlg_sup, ui.card().classes("w-full max-w-sm p-4"):
                ui.label("Supprimer le règlement").classes("text-base font-semibold mb-2")
                montant_txt = _formater_eur(mouvement.get("montant"))
                date_txt = formater_date_fr(mouvement.get("date_operation"))
                ui.label(
                    f"Supprimer le règlement de {montant_txt} du {date_txt} ?"
                ).classes("text-sm text-gray-700")

                def _supprimer() -> None:
                    try:
                        supprimer_mouvement(mouvement["id"])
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

            mouvements = lister_mouvements(
                id_saison=int(saison_id),
                id_famille=famille_courante_id,
                sens=SENS_RECETTE,
            )
            mouvements = sorted(
                mouvements,
                key=lambda m: (
                    m.get("date_encaissement") or m.get("date_operation") or date.min,
                    int(m["id"]),
                ),
            )

            total_regle = sum(
                (Decimal(str(m["montant"])) for m in mouvements),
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
                if not mouvements:
                    ui.label(
                        "Aucun règlement enregistré pour cette famille sur la saison."
                    ).classes("text-sm text-gray-500 italic p-2")
                    return

                for m in mouvements:
                    est_encaisse = bool(m.get("encaisse"))
                    date_reg_str = formater_date_fr(m.get("date_operation"))
                    date_enc_source = (
                        m.get("date_encaissement") or m.get("date_operation")
                    )
                    date_enc_str = formater_date_fr(date_enc_source)
                    emetteur_txt = (m.get("emetteur") or "").strip()
                    banque_txt = (m.get("banque_nom") or "").strip()

                    with ui.card().classes(
                        "w-full p-2.5 bg-white border border-gray-200"
                    ):
                        with ui.row().classes(
                            "w-full items-center justify-between gap-2 no-wrap"
                        ):
                            with ui.column().classes("gap-0.5 min-w-0"):
                                with ui.row().classes("items-center gap-2 flex-wrap"):
                                    ui.label(_formater_eur(m["montant"])).classes(
                                        "font-bold text-sm text-gray-900"
                                    )
                                    ui.badge(
                                        m.get("mode_reglement_libelle") or "Règlement",
                                        color="blue-grey",
                                    )
                                    ui.badge(
                                        "Encaissé" if est_encaisse else "À encaisser",
                                        color="green" if est_encaisse else "amber",
                                    )
                                    if banque_txt:
                                        ui.badge(
                                            f"Banque : {banque_txt}",
                                            color="teal",
                                        ).props("outline")
                                    if emetteur_txt:
                                        ui.badge(
                                            f"Émetteur : {emetteur_txt}",
                                            color="indigo",
                                        ).props("outline")

                                ui.label(
                                    f"Reçu le {date_reg_str}  •  Encaissement : {date_enc_str}"
                                ).classes("text-xs text-gray-600")

                                details = []
                                if m.get("reference"):
                                    details.append(f"Réf. : {m['reference']}")
                                if m.get("notes"):
                                    details.append(f"Notes : {m['notes']}")
                                if details:
                                    ui.label(" • ".join(details)).classes(
                                        "text-xs text-gray-500 truncate"
                                    )

                            with ui.row().classes("items-center gap-1 shrink-0"):
                                ui.button(
                                    icon="edit",
                                    on_click=lambda _e, item=m: _ouvrir_formulaire_reglement(
                                        item
                                    ),
                                ).props("flat round dense").tooltip("Modifier le règlement")
                                ui.button(
                                    icon="delete",
                                    color="negative",
                                    on_click=lambda _e, item=m: _confirmer_suppression(item),
                                ).props("flat round dense").tooltip("Supprimer le règlement")

        with ui.row().classes("w-full justify-end mt-4"):
            ui.button("Fermer", on_click=dlg.close).props("flat")

        _rafraichir_dialogue()

    dlg.open()