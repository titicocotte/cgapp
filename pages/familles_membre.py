from decimal import Decimal
from typing import Callable
from nicegui import ui
from pages.familles_detail import _calculer_age, _formater_tarif_fr
from services.adhesions_service import (
    AdhesionErreur,
    enregistrer_adhesion,
    get_adhesion_membre,
    supprimer_adhesion,
)
from services.familles_service import (
    FamilleErreur,
    detacher_membre_vers_nouvelle_famille,
)
from services.inscriptions_service import (
    InscriptionErreur,
    inscrire_membre,
    lister_activites_disponibles_pour_inscription,
    lister_inscriptions_membre,
    modifier_inscription,
    supprimer_inscription,
)
from services.remises_service import get_total_remises_membre
from utils.dates_fr import formater_date_fr

STYLE_PASTILLE_INACTIVE = (
    "background-color: #e5e7eb; color: #374151; padding: 2px 8px; "
    "border-radius: 6px; font-size: 12px; font-weight: 600; text-align: center;"
)
STYLE_PASTILLE_OK = (
    "background-color: #dcfce7; color: #166534; padding: 2px 8px; "
    "border-radius: 6px; font-size: 12px; font-weight: 600; text-align: center;"
)


class ZoneMembreDetail:
    def __init__(
        self,
        conteneur: ui.element,
        etat: dict,
        on_edit_membre: Callable[[dict, dict], None],
        on_delete_membre: Callable[[dict], None],
        on_adhesion_change: Callable[[int, dict], None],
        on_finances_change: Callable[[dict], None],
        on_structure_change: Callable[[], None] | None = None,
    ) -> None:
        self.conteneur = conteneur
        self.etat = etat
        self.on_edit_membre = on_edit_membre
        self.on_delete_membre = on_delete_membre
        self.on_adhesion_change = on_adhesion_change
        self.on_finances_change = on_finances_change
        self.on_structure_change = on_structure_change

    @property
    def saison_courante(self) -> dict | None:
        return self.etat.get("saison_courante")

    @property
    def saison_id(self) -> int | None:
        val = self.etat.get("saison_id")
        return int(val) if val is not None else None

    @property
    def libelle_saison(self) -> str | None:
        saison = self.saison_courante
        if not saison:
            return None
        return saison.get("libelle_affichage") or f"{saison.get('code', '')} — {saison.get('nom', '')}".strip(" —")

    def ouvrir_dialogue_nouvelle_famille_membre(
        self, famille: dict, membre: dict
    ) -> None:
        nom_complet = f"{membre.get('prenom', '')} {membre.get('nom', '')}".strip()
        fam_actuelle_lib = famille.get("libelle") or famille.get("nom") or ""

        with ui.dialog() as dlg, ui.card().classes("w-full max-w-lg p-4"):
            ui.label(f"Créer sa propre famille — {nom_complet}").classes(
                "text-lg font-semibold mb-1"
            )
            ui.label(
                f"Actuellement rattaché(e) à : {fam_actuelle_lib}. "
                "Son profil, son adhésion et ses inscriptions sont conservés."
            ).classes("text-xs text-gray-600 mb-3")

            with ui.row().classes("w-full gap-3"):
                f_civilite = ui.select(
                    options={
                        "": "Non précisé",
                        "M.": "M.",
                        "Mme": "Mme",
                        "Famille": "Famille",
                    },
                    value=membre.get("civilite") or "",
                    label="Civilité",
                ).classes("w-36")
                f_nom = ui.input(
                    "Nom *",
                    value=membre.get("nom") or "",
                ).classes("flex-1")
                f_prenom = ui.input(
                    "Prénom",
                    value=membre.get("prenom") or "",
                ).classes("flex-1")

            f_adresse = ui.input(
                "Nouvelle adresse",
                value="",
            ).classes("w-full mt-2")

            f_complement = ui.input(
                "Complément d'adresse",
                value="",
            ).classes("w-full mt-2")

            with ui.row().classes("w-full gap-3 mt-2"):
                f_cp = ui.input(
                    "Code postal",
                    value="",
                ).classes("w-1/3")
                f_ville = ui.input(
                    "Ville",
                    value="",
                ).classes("flex-1")

            with ui.row().classes("w-full gap-3 mt-2"):
                f_tel = ui.input(
                    "Téléphone",
                    value=membre.get("telephone_1") or "",
                ).classes("flex-1")
                f_email = ui.input(
                    "Email",
                    value=membre.get("email") or "",
                ).classes("flex-1")

            f_notes = (
                ui.textarea(
                    "Notes",
                    value="",
                )
                .props("rows=2")
                .classes("w-full mt-2")
            )

            def _enregistrer() -> None:
                nom_net = (f_nom.value or "").strip()
                if not nom_net:
                    ui.notify("Le nom est obligatoire.", type="warning")
                    return
                try:
                    nouvelle_famille_id = detacher_membre_vers_nouvelle_famille(
                        membre_id=int(membre["id"]),
                        nom_famille=nom_net,
                        civilite_famille=f_civilite.value or None,
                        prenom_famille=f_prenom.value,
                        adresse=f_adresse.value,
                        complement_adresse=f_complement.value,
                        code_postal=f_cp.value,
                        ville=f_ville.value,
                        telephone=f_tel.value,
                        email=f_email.value,
                        notes_famille=f_notes.value,
                    )
                    self.etat["famille_id"] = nouvelle_famille_id
                    self.etat["membre_id"] = int(membre["id"])
                    dlg.close()
                    ui.notify(
                        f"Nouvelle famille créée et rattachée à {nom_complet}",
                        type="positive",
                    )
                    if self.on_structure_change:
                        self.on_structure_change()
                except FamilleErreur as exc:
                    ui.notify(str(exc), type="warning")
                except Exception as exc:
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button("Créer la famille", on_click=_enregistrer)

        dlg.open()

    def ouvrir_dialogue_adhesion(
        self, famille: dict, membre: dict, adhesion: dict | None
    ) -> None:
        sid = self.saison_id
        saison = self.saison_courante
        lib_saison = self.libelle_saison

        if sid is None:
            ui.notify("Aucune saison sélectionnée.", type="warning")
            return

        est_creation = adhesion is None
        nom_complet = f"{membre.get('prenom', '')} {membre.get('nom', '')}".strip()
        titre = (
            f"Créer l'adhésion ({lib_saison}) — {nom_complet}"
            if est_creation
            else f"Modifier l'adhésion ({lib_saison}) — {nom_complet}"
        )
        tarif_saison = saison.get("tarif") if saison else None
        tarif_initial = (
            f"{Decimal(str(tarif_saison)).quantize(Decimal('0.01'))}"
            if (est_creation and tarif_saison is not None)
            else (
                "0.00"
                if est_creation
                else f"{Decimal(str(adhesion.get('tarif_applique', '0.00'))).quantize(Decimal('0.01'))}"
            )
        )
        cert_initial = False if est_creation else bool(adhesion.get("b_certificat"))

        with ui.dialog() as dlg, ui.card().classes("w-full max-w-md p-4"):
            ui.label(titre).classes("text-lg font-semibold mb-2")

            label_tarif = (
                f"Tarif appliqué (€) * (tarif saison : {_formater_tarif_fr(tarif_saison)})"
                if tarif_saison is not None
                else "Tarif appliqué (€) *"
            )
            a_tarif = ui.input(label_tarif, value=tarif_initial).classes("w-full mt-2")
            a_certificat = ui.checkbox(
                "Certificat médical / attestation à jour",
                value=cert_initial,
            ).classes("mt-3")

            def _enregistrer() -> None:
                try:
                    enregistrer_adhesion(
                        adhesion_id=None if est_creation else adhesion["id"],
                        membre_id=membre["id"],
                        saison_id=sid,
                        b_certificat=bool(a_certificat.value),
                        tarif_applique=a_tarif.value or "0.00",
                    )
                    self.etat["adherents_saison"].add(int(membre["id"]))
                    dlg.close()
                    ui.notify(
                        "Adhésion enregistrée" if est_creation else "Adhésion mise à jour",
                        type="positive",
                    )
                    self.on_adhesion_change(int(membre["id"]), membre)
                except AdhesionErreur as exc:
                    ui.notify(str(exc), type="warning")
                except Exception as exc:
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button("Créer" if est_creation else "Enregistrer", on_click=_enregistrer)

        dlg.open()

    def ouvrir_suppression_adhesion(
        self, famille: dict, membre: dict, adhesion: dict
    ) -> None:
        nom_complet = f"{membre.get('prenom', '')} {membre.get('nom', '')}".strip()
        lib_saison = self.libelle_saison or "saison sélectionnée"

        with ui.dialog() as dlg, ui.card().classes("w-full max-w-md p-4"):
            ui.label("Retirer l'adhésion").classes("text-lg font-semibold mb-2")
            ui.label(
                f"Retirer l'adhésion de {nom_complet} ({lib_saison}) ?"
            ).classes("text-sm text-gray-700")

            def _confirmer() -> None:
                try:
                    supprimer_adhesion(adhesion["id"])
                    self.etat["adherents_saison"].discard(int(membre["id"]))
                    dlg.close()
                    ui.notify("Adhésion retirée", type="positive")
                    self.on_adhesion_change(int(membre["id"]), membre)
                except Exception as exc:
                    dlg.close()
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button("Retirer", color="negative", on_click=_confirmer)

        dlg.open()

    def ouvrir_dialogue_ajouter_inscription(self, famille: dict, membre: dict) -> None:
        sid = self.saison_id
        if sid is None:
            ui.notify("Aucune saison sélectionnée.", type="warning")
            return

        activites_dispos = lister_activites_disponibles_pour_inscription(
            membre["id"], sid
        )
        if not activites_dispos:
            ui.notify(
                "Toutes les activités de cette saison sont déjà attribuées à ce membre.",
                type="info",
            )
            return

        nom_complet = f"{membre.get('prenom', '')} {membre.get('nom', '')}".strip()
        options_acts = {
            act["id_activite"]: f"{act['activite_nom']} — {_formater_tarif_fr(act['tarif_catalogue'])}"
            for act in activites_dispos
        }
        tarifs_par_act = {
            act["id_activite"]: act["tarif_catalogue"] for act in activites_dispos
        }
        premier_id = activites_dispos[0]["id_activite"]

        with ui.dialog() as dlg, ui.card().classes("w-full max-w-md p-4"):
            ui.label(f"Inscrire à une activité — {nom_complet}").classes(
                "text-lg font-semibold mb-2"
            )

            sel_activite = ui.select(
                options=options_acts,
                value=premier_id,
                label="Activité *",
            ).classes("w-full")

            tarif_initial = (
                f"{Decimal(str(tarifs_par_act[premier_id])).quantize(Decimal('0.01'))}"
            )
            champ_tarif = ui.input("Tarif appliqué (€) *", value=tarif_initial).classes(
                "w-full mt-2"
            )

            def _on_activite_change(e) -> None:
                act_sel = e.value
                if act_sel in tarifs_par_act:
                    t_cat = tarifs_par_act[act_sel]
                    champ_tarif.value = (
                        f"{Decimal(str(t_cat)).quantize(Decimal('0.01'))}"
                    )

            sel_activite.on_value_change(_on_activite_change)

            champ_notes = ui.input(
                "Notes (optionnel)",
                placeholder="Ex. réduction famille, créneau...",
            ).classes("w-full mt-2")

            def _enregistrer() -> None:
                try:
                    inscrire_membre(
                        membre_id=membre["id"],
                        id_activite=sel_activite.value,
                        id_saison=sid,
                        tarif_applique=champ_tarif.value or "0.00",
                        notes=champ_notes.value,
                    )
                    dlg.close()
                    ui.notify("Inscription enregistrée", type="positive")
                    self.on_finances_change(membre)
                except InscriptionErreur as exc:
                    ui.notify(str(exc), type="warning")
                except Exception as exc:
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button("Inscrire", on_click=_enregistrer)

        dlg.open()

    def ouvrir_dialogue_modifier_inscription(
        self, famille: dict, membre: dict, inscription: dict
    ) -> None:
        nom_complet = f"{membre.get('prenom', '')} {membre.get('nom', '')}".strip()
        act_nom = inscription.get("activite_nom", "Activité")
        tarif_actuel = f"{Decimal(str(inscription.get('tarif_applique', '0.00'))).quantize(Decimal('0.01'))}"

        with ui.dialog() as dlg, ui.card().classes("w-full max-w-md p-4"):
            ui.label(f"Modifier l'inscription — {act_nom}").classes(
                "text-lg font-semibold mb-1"
            )
            ui.label(f"Membre : {nom_complet}").classes("text-xs text-gray-500 mb-2")

            champ_tarif = ui.input("Tarif appliqué (€) *", value=tarif_actuel).classes(
                "w-full mt-2"
            )
            champ_notes = ui.input(
                "Notes (optionnel)",
                value=inscription.get("notes") or "",
            ).classes("w-full mt-2")

            def _enregistrer() -> None:
                try:
                    modifier_inscription(
                        inscription_id=inscription["id"],
                        tarif_applique=champ_tarif.value or "0.00",
                        notes=champ_notes.value,
                    )
                    dlg.close()
                    ui.notify("Inscription modifiée", type="positive")
                    self.on_finances_change(membre)
                except InscriptionErreur as exc:
                    ui.notify(str(exc), type="warning")
                except Exception as exc:
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button("Enregistrer", on_click=_enregistrer)

        dlg.open()

    def ouvrir_suppression_inscription(
        self, famille: dict, membre: dict, inscription: dict
    ) -> None:
        nom_complet = f"{membre.get('prenom', '')} {membre.get('nom', '')}".strip()
        act_nom = inscription.get("activite_nom", "cette activité")

        with ui.dialog() as dlg, ui.card().classes("w-full max-w-md p-4"):
            ui.label("Désinscrire de l'activité").classes("text-lg font-semibold mb-2")
            ui.label(
                f"Retirer l'inscription de {nom_complet} à « {act_nom} » ?"
            ).classes("text-sm text-gray-700")

            def _confirmer() -> None:
                try:
                    supprimer_inscription(inscription["id"])
                    dlg.close()
                    ui.notify("Inscription supprimée", type="positive")
                    self.on_finances_change(membre)
                except Exception as exc:
                    dlg.close()
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button("Supprimer", color="negative", on_click=_confirmer)

        dlg.open()

    def rafraichir(self, famille: dict | None, membre: dict | None) -> None:
        self.conteneur.clear()
        with self.conteneur:
            if not famille or not membre:
                ui.label(
                    "Sélectionnez un membre pour afficher sa fiche, son adhésion et ses inscriptions."
                ).classes("text-sm text-gray-500 italic")
                return

            sid = self.saison_id
            lib_saison = self.libelle_saison

            # --- 1. IDENTITÉ & COORDONNÉES ---
            with ui.row().classes("w-full items-start justify-between gap-2"):
                with ui.column().classes("gap-1 min-w-0 flex-1"):
                    identite = " ".join(
                        p
                        for p in (
                            membre.get("civilite"),
                            membre.get("prenom"),
                            membre.get("nom"),
                        )
                        if p
                    )
                    with ui.row().classes("items-center gap-2"):
                        ui.icon("badge", color="secondary").classes("text-xl shrink-0")
                        ui.label(identite).classes("text-lg font-bold")

                    if membre.get("date_naissance"):
                        dn_fr = formater_date_fr(membre["date_naissance"])
                        age = _calculer_age(membre["date_naissance"])
                        ui.label(f"Né(e) le {dn_fr} ({age} ans)").classes(
                            "text-sm text-gray-700"
                        )

                with ui.row().classes("items-center gap-1 shrink-0"):
                    ui.button(
                        "Sa propre famille",
                        icon="home",
                        on_click=lambda: self.ouvrir_dialogue_nouvelle_famille_membre(
                            famille, membre
                        ),
                    ).props("dense outline").tooltip(
                        "Créer une nouvelle famille pour ce membre"
                    )
                    ui.button(
                        "Modifier",
                        icon="edit",
                        on_click=lambda: self.on_edit_membre(famille, membre),
                    ).props("dense flat")
                    ui.button(
                        icon="delete",
                        color="negative",
                        on_click=lambda: self.on_delete_membre(membre),
                    ).props("flat round dense").tooltip("Supprimer le membre")

            with ui.grid(columns=2).classes("w-full gap-3 mt-3 text-sm"):
                with ui.column().classes("gap-1"):
                    ui.label("Coordonnées").classes(
                        "text-xs font-semibold uppercase text-gray-500"
                    )
                    if membre.get("representant"):
                        ui.label(f"Représentant légal : {membre['representant']}")
                    tels = [
                        t
                        for t in (membre.get("telephone_1"), membre.get("telephone_2"))
                        if t
                    ]
                    ui.label(
                        f"Téléphone : {' / '.join(tels)}" if tels else "Téléphone : —"
                    )
                    ui.label(
                        f"Email : {membre['email']}" if membre.get("email") else "Email : —"
                    )

                with ui.column().classes("gap-1"):
                    ui.label("Urgence & remarques").classes(
                        "text-xs font-semibold uppercase text-gray-500"
                    )
                    urg_tels = [
                        t
                        for t in (
                            membre.get("tel_prevenir_1"),
                            membre.get("tel_prevenir_2"),
                            membre.get("tel_prevenir_3"),
                        )
                        if t
                    ]
                    if membre.get("personne_prevenir") or urg_tels:
                        txt_urg = membre.get("personne_prevenir") or ""
                        if urg_tels:
                            txt_urg += (
                                f" ({' / '.join(urg_tels)})"
                                if txt_urg
                                else " / ".join(urg_tels)
                            )
                        ui.label(f"À prévenir : {txt_urg}")
                    else:
                        ui.label("À prévenir : —")

                    if membre.get("notes"):
                        ui.label(f"Notes : {membre['notes']}").classes(
                            "italic text-gray-600"
                        )

            # --- 2. ADHÉSION ---
            ui.separator().classes("my-4")

            adhesion = (
                get_adhesion_membre(membre["id"], sid)
                if sid is not None
                else None
            )

            with ui.row().classes(
                "w-full items-center justify-between gap-3 flex-wrap"
            ):
                with ui.row().classes("items-center gap-2"):
                    titre_adh = (
                        f"Adhésion ({lib_saison})"
                        if lib_saison
                        else "Adhésion"
                    )
                    ui.label(titre_adh).classes("text-base font-semibold")
                    if adhesion is not None:
                        ui.label("À jour").style(STYLE_PASTILLE_OK)
                    else:
                        ui.label("Non adhéré").style(STYLE_PASTILLE_INACTIVE)

                with ui.row().classes("items-center gap-2"):
                    if adhesion is None:
                        ui.button(
                            "Créer l'adhésion",
                            icon="card_membership",
                            on_click=lambda: self.ouvrir_dialogue_adhesion(
                                famille, membre, None
                            ),
                        ).props("dense outline")
                    else:
                        ui.button(
                            "Modifier",
                            icon="edit",
                            on_click=lambda: self.ouvrir_dialogue_adhesion(
                                famille, membre, adhesion
                            ),
                        ).props("dense flat")
                        ui.button(
                            icon="delete",
                            color="negative",
                            on_click=lambda: self.ouvrir_suppression_adhesion(
                                famille, membre, adhesion
                            ),
                        ).props("flat round dense").tooltip("Retirer l'adhésion")

            if sid is None:
                ui.label("Aucune saison sélectionnée.").classes(
                    "text-sm text-gray-500 italic mt-1"
                )
            elif adhesion is None:
                ui.label(
                    "Aucune adhésion enregistrée pour ce membre sur cette saison."
                ).classes("text-sm text-gray-500 italic mt-1")
            else:
                cert_txt = (
                    "Certificat médical : Oui"
                    if adhesion.get("b_certificat")
                    else "Certificat médical : Non"
                )
                tarif_txt = f"Tarif : {_formater_tarif_fr(adhesion.get('tarif_applique'))}"
                ui.label(f"{tarif_txt}  •  {cert_txt}").classes(
                    "text-sm text-gray-700 mt-1"
                )

            # --- 3. INSCRIPTIONS AUX ACTIVITÉS ---
            ui.separator().classes("my-4")

            inscriptions = (
                lister_inscriptions_membre(membre["id"], sid)
                if sid is not None
                else []
            )
            total_activites = sum(
                (Decimal(str(i["tarif_applique"])) for i in inscriptions),
                Decimal("0.00"),
            )

            with ui.row().classes(
                "w-full items-center justify-between gap-3 flex-wrap"
            ):
                with ui.row().classes("items-center gap-2"):
                    ui.label("Inscriptions aux activités").classes(
                        "text-base font-semibold"
                    )
                    badge_color = "positive" if inscriptions else "grey"
                    ui.badge(f"{len(inscriptions)} activité(s)", color=badge_color)

                ui.button(
                    "Ajouter une activité",
                    icon="add",
                    on_click=lambda: self.ouvrir_dialogue_ajouter_inscription(
                        famille, membre
                    ),
                ).props("dense outline")

            if sid is None:
                ui.label("Aucune saison sélectionnée.").classes(
                    "text-sm text-gray-500 italic mt-1"
                )
            elif not inscriptions:
                ui.label(
                    "Aucune inscription à une activité pour ce membre sur cette saison."
                ).classes("text-sm text-gray-500 italic mt-1")
            else:
                with ui.column().classes("w-full gap-2 mt-2"):
                    for insc in inscriptions:
                        with ui.card().classes(
                            "w-full p-2.5 bg-gray-50 border border-gray-200"
                        ):
                            with ui.row().classes(
                                "w-full items-center justify-between no-wrap gap-2"
                            ):
                                with ui.column().classes("gap-0 min-w-0"):
                                    with ui.row().classes("items-center gap-2"):
                                        ui.icon("sports", color="primary").classes(
                                            "text-base"
                                        )
                                        ui.label(insc["activite_nom"]).classes(
                                            "font-semibold text-sm truncate"
                                        )

                                    details_tarifs = [
                                        f"Tarif appliqué : {_formater_tarif_fr(insc['tarif_applique'])}"
                                    ]
                                    if (
                                        insc.get("tarif_catalogue") is not None
                                        and insc["tarif_applique"]
                                        != insc["tarif_catalogue"]
                                    ):
                                        details_tarifs.append(
                                            f"(catalogue : {_formater_tarif_fr(insc['tarif_catalogue'])})"
                                        )
                                    if insc.get("notes"):
                                        details_tarifs.append(f"• Notes : {insc['notes']}")

                                    ui.label(" ".join(details_tarifs)).classes(
                                        "text-xs text-gray-600"
                                    )

                                with ui.row().classes("items-center gap-1 shrink-0"):
                                    ui.button(
                                        icon="edit",
                                        on_click=lambda _e, item=insc: self.ouvrir_dialogue_modifier_inscription(
                                            famille, membre, item
                                        ),
                                    ).props("flat round dense").tooltip(
                                        "Modifier l'inscription"
                                    )
                                    ui.button(
                                        icon="delete",
                                        color="negative",
                                        on_click=lambda _e, item=insc: self.ouvrir_suppression_inscription(
                                            famille, membre, item
                                        ),
                                    ).props("flat round dense").tooltip("Désinscrire")

            # --- 4. REMISES DU MEMBRE & SYNTHÈSE FINANCIÈRE ---
            total_remises_membre = get_total_remises_membre(
                famille["id"], membre["id"], sid
            )
            tarif_adh = (
                Decimal(str(adhesion["tarif_applique"]))
                if adhesion is not None
                else Decimal("0.00")
            )
            total_brut_membre = tarif_adh + total_activites
            total_net_membre = total_brut_membre - Decimal(str(total_remises_membre))

            with ui.column().classes(
                "w-full gap-1.5 p-3 mt-3 bg-blue-50 border border-blue-200 rounded-lg"
            ):
                with ui.row().classes("w-full items-center justify-between"):
                    ui.label("Cotisations du membre").classes(
                        "text-sm font-semibold text-blue-900"
                    )
                    ui.label(_formater_tarif_fr(total_brut_membre)).classes(
                        "text-base font-bold text-blue-900"
                    )

                ui.label(
                    f"Adhésion : {_formater_tarif_fr(tarif_adh)}  +  Activités : {_formater_tarif_fr(total_activites)}"
                ).classes("text-xs text-blue-800")

                ui.separator().classes("my-1")

                with ui.row().classes("w-full items-center justify-between gap-2"):
                    ui.label("Remises du membre").classes(
                        "text-xs text-green-800 font-semibold"
                    )
                    ui.label(_formater_tarif_fr(total_remises_membre)).classes(
                        "text-xs text-green-800 font-bold"
                    )

                with ui.row().classes("w-full items-center justify-between pt-1"):
                    ui.label("Net estimé membre (après remises)").classes(
                        "text-xs font-semibold text-gray-700"
                    )
                    ui.label(_formater_tarif_fr(total_net_membre)).classes(
                        "text-sm font-bold text-gray-900"
                    )