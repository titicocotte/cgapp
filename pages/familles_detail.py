from datetime import date
from decimal import Decimal
from typing import Callable
from nicegui import ui
from pages.reglements_dialogue import ouvrir_dialogue_reglements_famille
from pages.remises_dialogue import ajouter_bouton_gestion_remises
from services.familles_service import (
    FamilleErreur,
    creer_famille,
    creer_membre,
    get_bilan_financier_famille,
    get_famille,
    lister_membres_famille,
    modifier_famille,
    modifier_membre,
    supprimer_famille,
    supprimer_membre,
)
from services.mouvements_service import calculer_synthese_mouvements
from utils.dates_fr import formater_date_fr, parser_date_fr

STYLE_MEMBRE_BASE = (
    "display: flex; align-items: center; justify-content: space-between; gap: 8px; width: 100%; "
    "padding: 8px 12px; border-radius: 6px; font-size: 13px; font-weight: 500; "
    "cursor: pointer; user-select: none;"
)
STYLE_MEMBRE_ADH_ACTIF = (
    STYLE_MEMBRE_BASE
    + " background-color: #2563eb; color: #ffffff; border: 1px solid #2563eb;"
)
STYLE_MEMBRE_ADH_INACTIF = (
    STYLE_MEMBRE_BASE
    + " background-color: #ffffff; color: #1d4ed8; border: 1px solid #2563eb;"
)
STYLE_MEMBRE_SANS_ADH_ACTIF = (
    STYLE_MEMBRE_BASE
    + " background-color: #4b5563; color: #ffffff; border: 1px solid #4b5563;"
)
STYLE_MEMBRE_SANS_ADH_INACTIF = (
    STYLE_MEMBRE_BASE
    + " background-color: #f3f4f6; color: #6b7280; border: 1px solid #9ca3af;"
)


def _style_puce_membre(est_actif: bool, a_adhesion: bool) -> str:
    if a_adhesion:
        return STYLE_MEMBRE_ADH_ACTIF if est_actif else STYLE_MEMBRE_ADH_INACTIF
    return STYLE_MEMBRE_SANS_ADH_ACTIF if est_actif else STYLE_MEMBRE_SANS_ADH_INACTIF


def _calculer_age(date_naissance: date | None) -> int | None:
    if date_naissance is None:
        return None
    aujourd_hui = date.today()
    age = aujourd_hui.year - date_naissance.year
    if (aujourd_hui.month, aujourd_hui.day) < (date_naissance.month, date_naissance.day):
        age -= 1
    return age


def _formater_tarif_fr(montant: Decimal | float | int | None) -> str:
    if montant is None:
        return "0,00 €"
    val = Decimal(str(montant)).quantize(Decimal("0.01"))
    return f"{str(val).replace('.', ',')} €"


def _champ_date_fr(label: str, value: str = "") -> ui.date_input:
    champ = ui.date_input(label, value=value)
    champ.picker.props('mask="DD/MM/YYYY" first-day-of-week="1"')
    return champ


class ZoneFamilleDetail:
    def __init__(
        self,
        conteneur: ui.element,
        etat: dict,
        on_select_membre: Callable[[int], None],
        on_membre_change: Callable[[dict | None, dict | None], None],
        on_structure_change: Callable[[], None],
    ) -> None:
        self.conteneur = conteneur
        self.etat = etat
        self.on_select_membre = on_select_membre
        self.on_membre_change = on_membre_change
        self.on_structure_change = on_structure_change
        self.puces_membres_ui: dict[int, ui.element] = {}
        self.conteneur_total: ui.element | None = None

    @property
    def saison_id(self) -> int | None:
        val = self.etat.get("saison_id")
        return int(val) if val is not None else None

    @property
    def libelle_saison(self) -> str | None:
        saison = self.etat.get("saison_courante")
        if not saison:
            return None
        return saison.get("libelle_affichage") or f"{saison.get('code', '')} — {saison.get('nom', '')}".strip(" —")

    def maj_style_puce_membre(self, membre_id: int) -> None:
        if membre_id not in self.puces_membres_ui:
            return
        est_actif = membre_id == self.etat["membre_id"]
        a_adhesion = membre_id in self.etat["adherents_saison"]
        self.puces_membres_ui[membre_id].style(
            _style_puce_membre(est_actif=est_actif, a_adhesion=a_adhesion)
        )

    def rafraichir_total_famille(self) -> None:
        famille = self.etat.get("famille_courante")
        if self.conteneur_total is None or not famille:
            return

        sid = self.saison_id
        lib_saison = self.libelle_saison

        self.conteneur_total.clear()
        bilan = get_bilan_financier_famille(famille["id"], sid)
        total_apres_remises = Decimal(str(bilan["total_general"])).quantize(
            Decimal("0.01")
        )
        if sid is not None:
            synthese_reglements = calculer_synthese_mouvements(
                id_saison=sid,
                id_famille=int(famille["id"]),
            )
            total_regle = Decimal(
                str(synthese_reglements["total_recettes"])
            ).quantize(Decimal("0.01"))
        else:
            total_regle = Decimal("0.00")
        reste_a_payer = (total_apres_remises - total_regle).quantize(Decimal("0.01"))
        est_solde = reste_a_payer <= Decimal("0.00")

        with self.conteneur_total:
            if sid is None:
                ui.label("Aucune saison sélectionnée.").classes(
                    "text-sm text-gray-500 italic"
                )
                ajouter_bouton_gestion_remises(
                    famille["id"],
                    sid,
                    on_change=self.on_structure_change,
                )
                return

            with ui.column().classes(
                "w-full gap-2 p-3 bg-blue-50 border border-blue-200 rounded-lg"
            ):
                with ui.row().classes("w-full items-center justify-between"):
                    titre_bilan = (
                        f"Total après remises ({lib_saison})"
                        if lib_saison
                        else "Total après remises (saison)"
                    )
                    ui.label(titre_bilan).classes("text-sm font-semibold text-blue-900")
                    ui.label(_formater_tarif_fr(total_apres_remises)).classes(
                        "text-lg font-bold text-blue-900"
                    )
                ui.label(
                    f"Adhésions : {_formater_tarif_fr(bilan['total_adhesions'])}  •  "
                    f"Activités : {_formater_tarif_fr(bilan['total_activites'])}"
                ).classes("text-xs text-blue-800")
                ui.label(
                    f"Total des remises : {_formater_tarif_fr(bilan['total_remises'])}"
                ).classes("text-xs text-green-800 font-semibold")

                with ui.column().classes(
                    "w-full gap-1.5 p-2.5 mt-1 bg-white border border-gray-200 rounded-md"
                ):
                    with ui.row().classes("w-full items-center justify-between"):
                        ui.label("Réglé").classes("text-sm font-medium text-gray-700")
                        ui.label(_formater_tarif_fr(total_regle)).classes(
                            "text-base font-bold text-green-700"
                        )

                    ui.separator()

                    with ui.row().classes("w-full items-center justify-between"):
                        if est_solde:
                            ui.label("État du compte").classes(
                                "text-sm font-medium text-gray-700"
                            )
                            ui.label("Soldé").style(
                                "background-color: #dcfce7; color: #166534; padding: 2px 10px; "
                                "border-radius: 6px; font-size: 13px; font-weight: 700;"
                            )
                        else:
                            ui.label("Reste à régler").classes(
                                "text-sm font-semibold text-amber-900"
                            )
                            ui.label(_formater_tarif_fr(reste_a_payer)).classes(
                                "text-base font-bold text-amber-800"
                            )

                with ui.row().classes(
                    "w-full justify-between items-center gap-2 pt-1 flex-wrap"
                ):
                    ajouter_bouton_gestion_remises(
                        famille["id"],
                        sid,
                        on_change=self.on_structure_change,
                    )
                    ui.button(
                        "Règlements",
                        icon="payments",
                        on_click=lambda: ouvrir_dialogue_reglements_famille(
                            famille=famille,
                            saison_id=sid,
                            libelle_saison=lib_saison,
                            total_apres_remises=total_apres_remises,
                            on_change=self.rafraichir_total_famille,
                        ),
                    ).props("dense outline")

    def ouvrir_dialogue_famille(self, famille: dict | None) -> None:
        est_creation = famille is None
        titre = (
            "Nouvelle famille"
            if est_creation
            else f"Modifier — {famille.get('libelle', famille.get('nom', ''))}"
        )

        with ui.dialog() as dlg, ui.card().classes("w-full max-w-lg p-4"):
            ui.label(titre).classes("text-lg font-semibold mb-2")

            with ui.row().classes("w-full gap-3"):
                f_civilite = ui.select(
                    options={
                        "": "Non précisé",
                        "M.": "M.",
                        "Mme": "Mme",
                        "Famille": "Famille",
                    },
                    value="" if est_creation else (famille.get("civilite") or ""),
                    label="Civilité",
                ).classes("w-36")
                f_nom = ui.input(
                    "Nom *",
                    value="" if est_creation else (famille.get("nom") or ""),
                ).classes("flex-1")
                f_prenom = ui.input(
                    "Prénom",
                    value="" if est_creation else (famille.get("prenom") or ""),
                ).classes("flex-1")

            f_adresse = ui.input(
                "Adresse",
                value="" if est_creation else (famille.get("adresse") or ""),
            ).classes("w-full mt-2")

            f_complement = ui.input(
                "Complément d'adresse",
                value="" if est_creation else (famille.get("complement_adresse") or ""),
            ).classes("w-full mt-2")

            with ui.row().classes("w-full gap-3 mt-2"):
                f_cp = ui.input(
                    "Code postal",
                    value="" if est_creation else (famille.get("code_postal") or ""),
                ).classes("w-1/3")
                f_ville = ui.input(
                    "Ville",
                    value="" if est_creation else (famille.get("ville") or ""),
                ).classes("flex-1")

            with ui.row().classes("w-full gap-3 mt-2"):
                f_tel = ui.input(
                    "Téléphone",
                    value="" if est_creation else (famille.get("telephone") or ""),
                ).classes("flex-1")
                f_email = ui.input(
                    "Email",
                    value="" if est_creation else (famille.get("email") or ""),
                ).classes("flex-1")

            f_notes = (
                ui.textarea(
                    "Notes",
                    value="" if est_creation else (famille.get("notes") or ""),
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
                    if est_creation:
                        nouvel_id = creer_famille(
                            nom=nom_net,
                            civilite=f_civilite.value or None,
                            prenom=f_prenom.value,
                            adresse=f_adresse.value,
                            complement_adresse=f_complement.value,
                            code_postal=f_cp.value,
                            ville=f_ville.value,
                            telephone=f_tel.value,
                            email=f_email.value,
                            notes=f_notes.value,
                        )
                        self.etat["famille_id"] = nouvel_id
                        self.etat["membre_id"] = None
                        ui.notify("Famille créée", type="positive")
                    else:
                        modifier_famille(
                            famille_id=famille["id"],
                            nom=nom_net,
                            civilite=f_civilite.value or None,
                            prenom=f_prenom.value,
                            adresse=f_adresse.value,
                            complement_adresse=f_complement.value,
                            code_postal=f_cp.value,
                            ville=f_ville.value,
                            telephone=f_tel.value,
                            email=f_email.value,
                            notes=f_notes.value,
                        )
                        ui.notify("Famille mise à jour", type="positive")

                    dlg.close()
                    self.on_structure_change()
                except Exception as exc:
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button(
                    "Créer" if est_creation else "Enregistrer", on_click=_enregistrer
                )

        dlg.open()

    def ouvrir_suppression_famille(self, famille: dict) -> None:
        with ui.dialog() as dlg, ui.card().classes("w-full max-w-md p-4"):
            ui.label("Supprimer la famille").classes("text-lg font-semibold mb-2")
            lib = famille.get("libelle") or famille.get("nom") or ""
            ui.label(f"Confirmer la suppression de « {lib} » ?").classes(
                "text-sm text-gray-700"
            )

            def _confirmer() -> None:
                try:
                    supprimer_famille(famille["id"])
                    if self.etat["famille_id"] == famille["id"]:
                        self.etat["famille_id"] = None
                        self.etat["membre_id"] = None
                    dlg.close()
                    ui.notify("Famille supprimée", type="positive")
                    self.on_structure_change()
                except FamilleErreur as exc:
                    dlg.close()
                    ui.notify(str(exc), type="warning")
                except Exception as exc:
                    dlg.close()
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button("Supprimer", color="negative", on_click=_confirmer)

        dlg.open()

    def ouvrir_dialogue_membre(self, famille: dict, membre: dict | None) -> None:
        est_creation = membre is None
        lib_fam = famille.get("libelle") or famille.get("nom") or ""
        titre = (
            f"Nouveau membre ({lib_fam})"
            if est_creation
            else f"Modifier — {membre.get('prenom', '')} {membre.get('nom', '')}"
        )

        with ui.dialog() as dlg, ui.card().classes("w-full max-w-xl p-4"):
            ui.label(titre).classes("text-lg font-semibold mb-2")

            with ui.row().classes("w-full gap-3"):
                m_civilite = ui.select(
                    options={"": "Non précisé", "M.": "M.", "Mme": "Mme"},
                    value="" if est_creation else (membre.get("civilite") or ""),
                    label="Civilité",
                ).classes("w-36")
                m_nom = ui.input(
                    "Nom *",
                    value=(famille.get("nom") or "")
                    if est_creation
                    else (membre.get("nom") or ""),
                ).classes("flex-1")
                m_prenom = ui.input(
                    "Prénom *",
                    value="" if est_creation else (membre.get("prenom") or ""),
                ).classes("flex-1")

            with ui.row().classes("w-full gap-3 mt-2 items-center"):
                val_dn = (
                    "" if est_creation else formater_date_fr(membre.get("date_naissance"))
                )
                m_naissance = _champ_date_fr(
                    "Date de naissance (jj/mm/aaaa)",
                    value=val_dn,
                ).classes("flex-1")
                m_representant = ui.input(
                    "Représentant légal",
                    value="" if est_creation else (membre.get("representant") or ""),
                ).classes("flex-1")

            with ui.row().classes("w-full gap-3 mt-2"):
                m_tel1 = ui.input(
                    "Téléphone 1",
                    value="" if est_creation else (membre.get("telephone_1") or ""),
                ).classes("flex-1")
                m_tel2 = ui.input(
                    "Téléphone 2",
                    value="" if est_creation else (membre.get("telephone_2") or ""),
                ).classes("flex-1")
                m_email = ui.input(
                    "Email",
                    value="" if est_creation else (membre.get("email") or ""),
                ).classes("flex-1")

            m_pers_prev = ui.input(
                "Personne à prévenir",
                value="" if est_creation else (membre.get("personne_prevenir") or ""),
            ).classes("w-full mt-2")

            with ui.row().classes("w-full gap-3 mt-2"):
                m_prev_tel1 = ui.input(
                    "Tél. urgence 1",
                    value="" if est_creation else (membre.get("tel_prevenir_1") or ""),
                ).classes("flex-1")
                m_prev_tel2 = ui.input(
                    "Tél. urgence 2",
                    value="" if est_creation else (membre.get("tel_prevenir_2") or ""),
                ).classes("flex-1")
                m_prev_tel3 = ui.input(
                    "Tél. urgence 3",
                    value="" if est_creation else (membre.get("tel_prevenir_3") or ""),
                ).classes("flex-1")

            m_notes = (
                ui.textarea(
                    "Notes (médical, remarques...)",
                    value="" if est_creation else (membre.get("notes") or ""),
                )
                .props("rows=2")
                .classes("w-full mt-2")
            )

            def _enregistrer() -> None:
                nom_net = (m_nom.value or "").strip()
                prenom_net = (m_prenom.value or "").strip()
                if not nom_net or not prenom_net:
                    ui.notify("Le nom et le prénom sont obligatoires.", type="warning")
                    return

                dn_texte = (m_naissance.value or "").strip()
                dn_val = None
                if dn_texte:
                    try:
                        dn_val = parser_date_fr(dn_texte)
                    except ValueError as exc:
                        ui.notify(str(exc), type="warning")
                        return

                try:
                    if est_creation:
                        nouvel_id = creer_membre(
                            id_famille=famille["id"],
                            nom=nom_net,
                            prenom=prenom_net,
                            civilite=m_civilite.value or None,
                            date_naissance=dn_val,
                            representant=m_representant.value,
                            telephone_1=m_tel1.value,
                            telephone_2=m_tel2.value,
                            email=m_email.value,
                            personne_prevenir=m_pers_prev.value,
                            tel_prevenir_1=m_prev_tel1.value,
                            tel_prevenir_2=m_prev_tel2.value,
                            tel_prevenir_3=m_prev_tel3.value,
                            notes=m_notes.value,
                        )
                        self.etat["membre_id"] = nouvel_id
                        ui.notify("Membre ajouté", type="positive")
                    else:
                        modifier_membre(
                            membre_id=membre["id"],
                            nom=nom_net,
                            prenom=prenom_net,
                            civilite=m_civilite.value or None,
                            date_naissance=dn_val,
                            representant=m_representant.value,
                            telephone_1=m_tel1.value,
                            telephone_2=m_tel2.value,
                            email=m_email.value,
                            personne_prevenir=m_pers_prev.value,
                            tel_prevenir_1=m_prev_tel1.value,
                            tel_prevenir_2=m_prev_tel2.value,
                            tel_prevenir_3=m_prev_tel3.value,
                            notes=m_notes.value,
                        )
                        ui.notify("Membre mis à jour", type="positive")

                    dlg.close()
                    self.on_structure_change()
                except Exception as exc:
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button(
                    "Ajouter" if est_creation else "Enregistrer", on_click=_enregistrer
                )

        dlg.open()

    def ouvrir_suppression_membre(self, membre: dict) -> None:
        with ui.dialog() as dlg, ui.card().classes("w-full max-w-md p-4"):
            ui.label("Supprimer le membre").classes("text-lg font-semibold mb-2")
            nom_complet = f"{membre.get('prenom', '')} {membre.get('nom', '')}".strip()
            ui.label(f"Confirmer la suppression de « {nom_complet} » ?").classes(
                "text-sm text-gray-700"
            )

            def _confirmer() -> None:
                try:
                    supprimer_membre(membre["id"])
                    if self.etat["membre_id"] == membre["id"]:
                        self.etat["membre_id"] = None
                    dlg.close()
                    ui.notify("Membre supprimé", type="positive")
                    self.on_structure_change()
                except FamilleErreur as exc:
                    dlg.close()
                    ui.notify(str(exc), type="warning")
                except Exception as exc:
                    dlg.close()
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button("Supprimer", color="negative", on_click=_confirmer)

        dlg.open()

    def rafraichir(self) -> None:
        self.conteneur.clear()
        self.puces_membres_ui.clear()
        self.conteneur_total = None

        fid = self.etat["famille_id"]
        famille = get_famille(fid) if fid is not None else None
        self.etat["famille_courante"] = famille

        if not famille:
            self.etat["membres_courants"] = []
            with self.conteneur:
                ui.label("Sélectionnez une famille dans la liste de gauche.").classes(
                    "text-sm text-gray-500 italic"
                )
            self.on_membre_change(None, None)
            return

        membres = lister_membres_famille(famille["id"])
        self.etat["membres_courants"] = membres

        ids_membres = [m["id"] for m in membres]
        if membres and self.etat["membre_id"] not in ids_membres:
            self.etat["membre_id"] = membres[0]["id"]
        elif not membres:
            self.etat["membre_id"] = None

        membre_actif = next(
            (m for m in membres if m["id"] == self.etat["membre_id"]),
            None,
        )

        with self.conteneur:
            with ui.row().classes("w-full items-start justify-between gap-4"):
                with ui.column().classes("gap-1"):
                    with ui.row().classes("items-center gap-2"):
                        ui.icon("home", color="primary").classes("text-xl")
                        ui.label(famille.get("libelle") or famille["nom"]).classes(
                            "text-xl font-bold"
                        )

                    adresse_parts = [
                        p
                        for p in (
                            famille.get("adresse"),
                            famille.get("complement_adresse"),
                            " ".join(
                                x
                                for x in (famille.get("code_postal"), famille.get("ville"))
                                if x
                            ),
                        )
                        if p
                    ]
                    if adresse_parts:
                        ui.label(" — ".join(adresse_parts)).classes("text-sm text-gray-700")

                    infos_contact = []
                    if famille.get("telephone"):
                        infos_contact.append(f"Tél. : {famille['telephone']}")
                    if famille.get("email"):
                        infos_contact.append(f"Email : {famille['email']}")
                    if infos_contact:
                        ui.label(" • ".join(infos_contact)).classes("text-sm text-gray-600")

                    if famille.get("notes"):
                        ui.label(f"Notes : {famille['notes']}").classes(
                            "text-xs text-gray-500 italic"
                        )

                with ui.row().classes("items-center gap-1"):
                    ui.button(
                        "Modifier famille",
                        icon="edit",
                        on_click=lambda: self.ouvrir_dialogue_famille(famille),
                    ).props("dense flat")
                    ui.button(
                        icon="delete",
                        color="negative",
                        on_click=lambda: self.ouvrir_suppression_famille(famille),
                    ).props("flat round dense").tooltip("Supprimer la famille")

            ui.separator().classes("my-3")

            with ui.row().classes("w-full items-center justify-between mb-2"):
                ui.label(f"Membres de la famille ({len(membres)})").classes(
                    "text-base font-semibold"
                )
                ui.button(
                    "Ajouter un membre",
                    icon="person_add",
                    on_click=lambda: self.ouvrir_dialogue_membre(famille, None),
                ).props("dense outline")

            if not membres:
                ui.label("Aucun membre rattaché à cette famille.").classes(
                    "text-sm text-gray-500 italic"
                )
            else:
                with ui.column().classes("w-full gap-2"):
                    for m in membres:
                        mid = int(m["id"])
                        est_actif = mid == self.etat["membre_id"]
                        a_adhesion = mid in self.etat["adherents_saison"]
                        age = _calculer_age(m.get("date_naissance"))
                        lib_age = f" ({age} ans)" if age is not None else ""
                        label_texte = (
                            f"{m.get('prenom', '')} {m.get('nom', '')}{lib_age}".strip()
                        )

                        puce = ui.element("div").style(
                            _style_puce_membre(est_actif=est_actif, a_adhesion=a_adhesion)
                        )
                        puce.on(
                            "click",
                            lambda _e, target_mid=mid: self.on_select_membre(target_mid),
                        )
                        with puce:
                            with ui.row().classes("items-center gap-2 min-w-0"):
                                ui.icon("person").classes("text-base shrink-0")
                                ui.label(label_texte).classes("truncate")
                            ui.icon("chevron_right").classes(
                                "text-base opacity-60 shrink-0"
                            )

                        self.puces_membres_ui[mid] = puce

            ui.separator().classes("my-3")
            self.conteneur_total = ui.column().classes("w-full")

        self.rafraichir_total_famille()
        self.on_membre_change(famille, membre_actif)