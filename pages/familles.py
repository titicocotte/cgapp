from datetime import date
from decimal import Decimal
from nicegui import ui
from pages.remises_dialogue import ajouter_bouton_gestion_remises
from services.adhesions_service import (
    AdhesionErreur,
    enregistrer_adhesion,
    get_adhesion_membre,
    get_saison_courante,
    lister_ids_adherents_saison,
    supprimer_adhesion,
)
from services.inscriptions_service import (
    InscriptionErreur,
    inscrire_membre,
    lister_activites_disponibles_pour_inscription,
    lister_inscriptions_membre,
    modifier_inscription,
    supprimer_inscription,
)
from services.familles_service import (
    FamilleErreur,
    creer_famille,
    creer_membre,
    get_bilan_financier_famille,
    get_famille,
    lister_familles,
    lister_membres_famille,
    modifier_famille,
    modifier_membre,
    supprimer_famille,
    supprimer_membre,
)
from services.remises_service import get_total_remises_membre
from utils.dates_fr import formater_date_fr, parser_date_fr


STYLE_LIGNE_BASE = (
    "display: grid; grid-template-columns: minmax(0, 1fr) auto; "
    "align-items: center; gap: 8px; width: 100%; padding: 8px 12px; "
    "border-radius: 6px; border-left: 4px solid transparent; cursor: pointer;"
)
STYLE_LIGNE_ACTIVE = (
    STYLE_LIGNE_BASE
    + " background-color: #dbeafe; border-left-color: #2563eb; font-weight: 600;"
)
STYLE_LIGNE_INACTIVE = (
    STYLE_LIGNE_BASE
    + " background-color: transparent; border-left-color: transparent; font-weight: 400;"
)

STYLE_PASTILLE_ACTIVE = (
    "background-color: #2563eb; color: #ffffff; padding: 2px 8px; "
    "border-radius: 6px; font-size: 12px; font-weight: 600; text-align: center;"
)
STYLE_PASTILLE_INACTIVE = (
    "background-color: #e5e7eb; color: #374151; padding: 2px 8px; "
    "border-radius: 6px; font-size: 12px; font-weight: 600; text-align: center;"
)
STYLE_PASTILLE_OK = (
    "background-color: #dcfce7; color: #166534; padding: 2px 8px; "
    "border-radius: 6px; font-size: 12px; font-weight: 600; text-align: center;"
)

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


def _champ_date_fr(label: str, value: str = "") -> ui.date_input:
    champ = ui.date_input(label, value=value)
    champ.picker.props('mask="DD/MM/YYYY" first-day-of-week="1"')
    return champ


def _calculer_age(date_naissance: date | None) -> int | None:
    if date_naissance is None:
        return None
    aujourd_hui = date.today()
    age = aujourd_hui.year - date_naissance.year
    if (aujourd_hui.month, aujourd_hui.day) < (
        date_naissance.month,
        date_naissance.day,
    ):
        age -= 1
    return age


def _formater_tarif_fr(montant: Decimal | float | int | None) -> str:
    if montant is None:
        return "0,00 €"
    val = Decimal(str(montant)).quantize(Decimal("0.01"))
    return f"{str(val).replace('.', ',')} €"


def contenu_familles():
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
        "conteneur_total_famille": None,
    }
    lignes_familles_ui: dict[int, tuple[ui.element, ui.label]] = {}
    puces_membres_ui: dict[int, ui.element] = {}

    def _maj_style_puce_membre(membre_id: int):
        if membre_id not in puces_membres_ui:
            return
        est_actif = membre_id == etat["membre_id"]
        a_adhesion = membre_id in etat["adherents_saison"]
        puces_membres_ui[membre_id].style(
            _style_puce_membre(est_actif=est_actif, a_adhesion=a_adhesion)
        )

    def rafraichir_total_famille():
        conteneur = etat.get("conteneur_total_famille")
        famille = etat.get("famille_courante")
        if conteneur is None or not famille:
            return

        conteneur.clear()
        bilan = get_bilan_financier_famille(famille["id"], saison_courante_id)
        with conteneur:
            if saison_courante_id is None:
                ui.label("Aucune saison courante configurée.").classes(
                    "text-sm text-gray-500 italic"
                )
                ajouter_bouton_gestion_remises(
                    famille["id"],
                    saison_courante_id,
                    on_change=rafraichir_remises_famille,
                )
                return
            with ui.column().classes(
                "w-full gap-1 p-3 bg-blue-50 border border-blue-200 rounded-lg"
            ):
                with ui.row().classes("w-full items-center justify-between"):
                    titre_bilan = (
                        f"Total après remises ({libelle_saison_courante})"
                        if libelle_saison_courante
                        else "Total après remises (saison)"
                    )
                    ui.label(titre_bilan).classes(
                        "text-sm font-semibold text-blue-900"
                    )
                    ui.label(
                        _formater_tarif_fr(bilan["total_general"])
                    ).classes("text-lg font-bold text-blue-900")
                ui.label(
                    f"Adhésions : {_formater_tarif_fr(bilan['total_adhesions'])}  •  "
                    f"Activités : {_formater_tarif_fr(bilan['total_activites'])}"
                ).classes("text-xs text-blue-800")
                ui.label(
                    f"Total des remises : {_formater_tarif_fr(bilan['total_remises'])}"
                ).classes("text-xs text-green-800 font-semibold")
                ajouter_bouton_gestion_remises(
                    famille["id"],
                    saison_courante_id,
                    on_change=rafraichir_remises_famille,
                )

    def rafraichir_remises_famille():
        rafraichir_total_famille()
        famille = etat.get("famille_courante")
        if not famille:
            return
        membre = next(
            (m for m in etat["membres_courants"] if m["id"] == etat["membre_id"]),
            None,
        )
        rafraichir_detail_membre(famille, membre)

    # --- EN-TÊTE ---
    with ui.row().classes("w-full items-center justify-between mb-3"):
        ui.label("Gestion des familles et des membres").classes("text-2xl font-bold")
        with ui.row().classes("items-center gap-2"):
            ui.button(
                "Nouvelle famille",
                icon="add",
                on_click=lambda: ouvrir_dialogue_famille(None),
            )
            ui.button(
                "Tableau de bord",
                icon="arrow_back",
                on_click=lambda: ui.navigate.to("/"),
            ).props("flat")

    # --- DISPOSITION PRINCIPALE EN 3 COLONNES ---
    with ui.grid().classes("w-full grid-cols-1 lg:grid-cols-12 gap-4 items-start"):
        # =========================================================
        # ZONE 1 (GAUCHE) : RECHERCHE + LISTE COMPACTE DES FAMILLES
        # =========================================================
        with ui.card().classes("lg:col-span-3 w-full min-w-0 p-3"):
            champ_recherche = ui.input(
                placeholder="Rechercher (nom, prénom, ville, tél...)",
            ).props("clearable dense outlined debounce=250").classes("w-full mb-2")
            with champ_recherche.add_slot("prepend"):
                ui.icon("search")

            label_compteur = ui.label("").classes("text-xs text-gray-500 mb-2")

            with ui.scroll_area().classes("w-full h-[76vh] pr-1"):
                conteneur_liste_familles = ui.column().classes("w-full gap-1")

        # =========================================================
        # ZONE 2 (MILIEU) : DÉTAIL FAMILLE + BOUTONS DES MEMBRES
        # =========================================================
        conteneur_detail_famille = ui.card().classes("lg:col-span-4 w-full min-w-0 p-4")

        # =========================================================
        # ZONE 3 (DROITE) : DÉTAIL MEMBRE + ADHÉSION + INSCRIPTIONS
        # =========================================================
        conteneur_detail_membre = ui.card().classes("lg:col-span-5 w-full min-w-0 p-4")

    # --- DIALOGUES CRUD FAMILLE ---

    def ouvrir_dialogue_famille(famille: dict | None):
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

            f_notes = ui.textarea(
                "Notes",
                value="" if est_creation else (famille.get("notes") or ""),
            ).props("rows=2").classes("w-full mt-2")

            def _enregistrer():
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
                        etat["famille_id"] = nouvel_id
                        etat["membre_id"] = None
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
                    rafraichir_tout()
                except Exception as exc:
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button(
                    "Créer" if est_creation else "Enregistrer",
                    on_click=_enregistrer,
                )

        dlg.open()

    def ouvrir_suppression_famille(famille: dict):
        with ui.dialog() as dlg, ui.card().classes("w-full max-w-md p-4"):
            ui.label("Supprimer la famille").classes("text-lg font-semibold mb-2")
            lib = famille.get("libelle") or famille.get("nom") or ""
            ui.label(f"Confirmer la suppression de « {lib} » ?").classes(
                "text-sm text-gray-700"
            )

            def _confirmer():
                try:
                    supprimer_famille(famille["id"])
                    if etat["famille_id"] == famille["id"]:
                        etat["famille_id"] = None
                        etat["membre_id"] = None
                    dlg.close()
                    ui.notify("Famille supprimée", type="positive")
                    rafraichir_tout()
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

    # --- DIALOGUES CRUD MEMBRE ---

    def ouvrir_dialogue_membre(famille: dict, membre: dict | None):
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
                    ""
                    if est_creation
                    else formater_date_fr(membre.get("date_naissance"))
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

            m_notes = ui.textarea(
                "Notes (médical, remarques...)",
                value="" if est_creation else (membre.get("notes") or ""),
            ).props("rows=2").classes("w-full mt-2")

            def _enregistrer():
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
                        etat["membre_id"] = nouvel_id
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
                    rafraichir_tout()
                except Exception as exc:
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button(
                    "Ajouter" if est_creation else "Enregistrer",
                    on_click=_enregistrer,
                )

        dlg.open()

    def ouvrir_suppression_membre(membre: dict):
        with ui.dialog() as dlg, ui.card().classes("w-full max-w-md p-4"):
            ui.label("Supprimer le membre").classes("text-lg font-semibold mb-2")
            nom_complet = f"{membre.get('prenom', '')} {membre.get('nom', '')}".strip()
            ui.label(f"Confirmer la suppression de « {nom_complet} » ?").classes(
                "text-sm text-gray-700"
            )

            def _confirmer():
                try:
                    supprimer_membre(membre["id"])
                    if etat["membre_id"] == membre["id"]:
                        etat["membre_id"] = None
                    dlg.close()
                    ui.notify("Membre supprimé", type="positive")
                    rafraichir_tout()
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

    # --- DIALOGUES CRUD ADHÉSION (SAISON COURANTE UNIQUEMENT) ---

    def ouvrir_dialogue_adhesion(membre: dict, adhesion: dict | None):
        if saison_courante_id is None:
            ui.notify("Aucune saison courante configurée.", type="warning")
            return

        est_creation = adhesion is None
        nom_complet = f"{membre.get('prenom', '')} {membre.get('nom', '')}".strip()
        titre = (
            f"Créer l'adhésion ({libelle_saison_courante}) — {nom_complet}"
            if est_creation
            else f"Modifier l'adhésion ({libelle_saison_courante}) — {nom_complet}"
        )
        tarif_saison = saison_courante.get("tarif") if saison_courante else None
        tarif_initial = (
            f"{Decimal(str(tarif_saison)).quantize(Decimal('0.01'))}"
            if (est_creation and tarif_saison is not None)
            else (
                "0.00"
                if est_creation
                else f"{Decimal(str(adhesion.get('tarif_applique', '0.00'))).quantize(Decimal('0.01'))}"
            )
        )
        cert_initial = (
            False if est_creation else bool(adhesion.get("b_certificat"))
        )

        with ui.dialog() as dlg, ui.card().classes("w-full max-w-md p-4"):
            ui.label(titre).classes("text-lg font-semibold mb-2")

            label_tarif = (
                f"Tarif appliqué (€) * (tarif saison : {_formater_tarif_fr(tarif_saison)})"
                if tarif_saison is not None
                else "Tarif appliqué (€) *"
            )
            a_tarif = ui.input(
                label_tarif,
                value=tarif_initial,
            ).classes("w-full mt-2")

            a_certificat = ui.checkbox(
                "Certificat médical / attestation à jour",
                value=cert_initial,
            ).classes("mt-3")

            def _enregistrer():
                try:
                    enregistrer_adhesion(
                        adhesion_id=None if est_creation else adhesion["id"],
                        membre_id=membre["id"],
                        saison_id=saison_courante_id,
                        b_certificat=bool(a_certificat.value),
                        tarif_applique=a_tarif.value or "0.00",
                    )
                    etat["adherents_saison"].add(int(membre["id"]))
                    _maj_style_puce_membre(int(membre["id"]))
                    dlg.close()
                    ui.notify(
                        "Adhésion enregistrée"
                        if est_creation
                        else "Adhésion mise à jour",
                        type="positive",
                    )
                    rafraichir_total_famille()
                    rafraichir_detail_membre(
                        etat["famille_courante"],
                        membre,
                    )
                except AdhesionErreur as exc:
                    ui.notify(str(exc), type="warning")
                except Exception as exc:
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button(
                    "Créer" if est_creation else "Enregistrer",
                    on_click=_enregistrer,
                )

        dlg.open()

    def ouvrir_suppression_adhesion(membre: dict, adhesion: dict):
        nom_complet = f"{membre.get('prenom', '')} {membre.get('nom', '')}".strip()

        with ui.dialog() as dlg, ui.card().classes("w-full max-w-md p-4"):
            ui.label("Retirer l'adhésion").classes("text-lg font-semibold mb-2")
            ui.label(
                f"Retirer l'adhésion de {nom_complet} ({libelle_saison_courante or 'saison courante'}) ?"
            ).classes("text-sm text-gray-700")

            def _confirmer():
                try:
                    supprimer_adhesion(adhesion["id"])
                    etat["adherents_saison"].discard(int(membre["id"]))
                    _maj_style_puce_membre(int(membre["id"]))
                    dlg.close()
                    ui.notify("Adhésion retirée", type="positive")
                    rafraichir_total_famille()
                    rafraichir_detail_membre(
                        etat["famille_courante"],
                        membre,
                    )
                except Exception as exc:
                    dlg.close()
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button("Retirer", color="negative", on_click=_confirmer)

        dlg.open()

    # --- DIALOGUES CRUD INSCRIPTIONS AUX ACTIVITÉS ---

    def ouvrir_dialogue_ajouter_inscription(membre: dict):
        if saison_courante_id is None:
            ui.notify("Aucune saison courante configurée.", type="warning")
            return

        activites_dispos = lister_activites_disponibles_pour_inscription(
            membre["id"], saison_courante_id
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
            act["id_activite"]: act["tarif_catalogue"]
            for act in activites_dispos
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

            tarif_initial = f"{Decimal(str(tarifs_par_act[premier_id])).quantize(Decimal('0.01'))}"
            champ_tarif = ui.input(
                "Tarif appliqué (€) *",
                value=tarif_initial,
            ).classes("w-full mt-2")

            def _on_activite_change(e):
                act_sel = e.value
                if act_sel in tarifs_par_act:
                    t_cat = tarifs_par_act[act_sel]
                    champ_tarif.value = f"{Decimal(str(t_cat)).quantize(Decimal('0.01'))}"

            sel_activite.on_value_change(_on_activite_change)

            champ_notes = ui.input(
                "Notes (optionnel)",
                placeholder="Ex. réduction famille, créneau...",
            ).classes("w-full mt-2")

            def _enregistrer():
                try:
                    inscrire_membre(
                        membre_id=membre["id"],
                        id_activite=sel_activite.value,
                        id_saison=saison_courante_id,
                        tarif_applique=champ_tarif.value or "0.00",
                        notes=champ_notes.value,
                    )
                    dlg.close()
                    ui.notify("Inscription enregistrée", type="positive")
                    rafraichir_total_famille()
                    rafraichir_detail_membre(etat["famille_courante"], membre)
                except InscriptionErreur as exc:
                    ui.notify(str(exc), type="warning")
                except Exception as exc:
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button("Inscrire", on_click=_enregistrer)

        dlg.open()

    def ouvrir_dialogue_modifier_inscription(membre: dict, inscription: dict):
        nom_complet = f"{membre.get('prenom', '')} {membre.get('nom', '')}".strip()
        act_nom = inscription.get("activite_nom", "Activité")
        tarif_actuel = f"{Decimal(str(inscription.get('tarif_applique', '0.00'))).quantize(Decimal('0.01'))}"

        with ui.dialog() as dlg, ui.card().classes("w-full max-w-md p-4"):
            ui.label(f"Modifier l'inscription — {act_nom}").classes(
                "text-lg font-semibold mb-1"
            )
            ui.label(f"Membre : {nom_complet}").classes("text-xs text-gray-500 mb-2")

            champ_tarif = ui.input(
                "Tarif appliqué (€) *",
                value=tarif_actuel,
            ).classes("w-full mt-2")

            champ_notes = ui.input(
                "Notes (optionnel)",
                value=inscription.get("notes") or "",
            ).classes("w-full mt-2")

            def _enregistrer():
                try:
                    modifier_inscription(
                        inscription_id=inscription["id"],
                        tarif_applique=champ_tarif.value or "0.00",
                        notes=champ_notes.value,
                    )
                    dlg.close()
                    ui.notify("Inscription modifiée", type="positive")
                    rafraichir_total_famille()
                    rafraichir_detail_membre(etat["famille_courante"], membre)
                except InscriptionErreur as exc:
                    ui.notify(str(exc), type="warning")
                except Exception as exc:
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button("Enregistrer", on_click=_enregistrer)

        dlg.open()

    def ouvrir_suppression_inscription(membre: dict, inscription: dict):
        nom_complet = f"{membre.get('prenom', '')} {membre.get('nom', '')}".strip()
        act_nom = inscription.get("activite_nom", "cette activité")

        with ui.dialog() as dlg, ui.card().classes("w-full max-w-md p-4"):
            ui.label("Désinscrire de l'activité").classes("text-lg font-semibold mb-2")
            ui.label(
                f"Retirer l'inscription de {nom_complet} à « {act_nom} » ?"
            ).classes("text-sm text-gray-700")

            def _confirmer():
                try:
                    supprimer_inscription(inscription["id"])
                    dlg.close()
                    ui.notify("Inscription supprimée", type="positive")
                    rafraichir_total_famille()
                    rafraichir_detail_membre(etat["famille_courante"], membre)
                except Exception as exc:
                    dlg.close()
                    ui.notify(f"Erreur base de données : {exc}", type="negative")

            with ui.row().classes("w-full justify-end gap-2 mt-4"):
                ui.button("Annuler", on_click=dlg.close).props("flat")
                ui.button("Supprimer", color="negative", on_click=_confirmer)

        dlg.open()


    # --- SÉLECTION INSTANTANÉE SANS RECHARGER LA LISTE ---

    def _appliquer_surbrillance_famille(ancien_id: int | None, nouvel_id: int | None):
        if ancien_id is not None and ancien_id in lignes_familles_ui:
            ligne_anc, pastille_anc = lignes_familles_ui[ancien_id]
            ligne_anc.style(STYLE_LIGNE_INACTIVE)
            pastille_anc.style(STYLE_PASTILLE_INACTIVE)
        if nouvel_id is not None and nouvel_id in lignes_familles_ui:
            ligne_nouv, pastille_nouv = lignes_familles_ui[nouvel_id]
            ligne_nouv.style(STYLE_LIGNE_ACTIVE)
            pastille_nouv.style(STYLE_PASTILLE_ACTIVE)

    def selectionner_famille(famille_id: int):
        if etat["famille_id"] == famille_id:
            return
        ancien_id = etat["famille_id"]
        etat["famille_id"] = famille_id
        etat["membre_id"] = None
        _appliquer_surbrillance_famille(ancien_id, famille_id)
        rafraichir_detail_famille()

    def selectionner_membre(membre_id: int):
        if etat["membre_id"] == membre_id:
            return
        ancien_mid = etat["membre_id"]
        etat["membre_id"] = membre_id

        if ancien_mid is not None:
            _maj_style_puce_membre(ancien_mid)
        _maj_style_puce_membre(membre_id)

        membre_actif = next(
            (m for m in etat["membres_courants"] if m["id"] == membre_id),
            None,
        )
        rafraichir_detail_membre(etat["famille_courante"], membre_actif)

    # --- RENDU ZONE 1 : LISTE GAUCHE ---

    def rafraichir_liste_familles():
        conteneur_liste_familles.clear()
        lignes_familles_ui.clear()

        familles = lister_familles(champ_recherche.value or "")
        nb_total = len(familles)
        label_compteur.text = (
            f"{nb_total} famille" if nb_total <= 1 else f"{nb_total} familles"
        )

        ids_disponibles = {f["id"] for f in familles}
        if familles and etat["famille_id"] not in ids_disponibles:
            etat["famille_id"] = familles[0]["id"]
        elif not familles:
            etat["famille_id"] = None

        with conteneur_liste_familles:
            if not familles:
                ui.label("Aucune famille trouvée.").classes(
                    "text-sm text-gray-500 p-2"
                )
                return

            for f in familles:
                fid = f["id"]
                est_selectionnee = fid == etat["famille_id"]

                ligne = ui.element("div").style(
                    STYLE_LIGNE_ACTIVE if est_selectionnee else STYLE_LIGNE_INACTIVE
                )
                ligne.on(
                    "click",
                    lambda _e, target_id=fid: selectionner_famille(target_id),
                )

                with ligne:
                    with ui.column().classes("gap-0 min-w-0"):
                        ui.label(f.get("libelle") or f["nom"]).classes(
                            "text-sm truncate"
                        )
                        if f.get("ville"):
                            ui.label(f["ville"]).classes(
                                "text-xs text-gray-500 truncate"
                            )
                    pastille = ui.label(str(f.get("nb_membres", 0))).style(
                        STYLE_PASTILLE_ACTIVE
                        if est_selectionnee
                        else STYLE_PASTILLE_INACTIVE
                    )

                lignes_familles_ui[fid] = (ligne, pastille)

    # --- RENDU ZONE 2 : DÉTAIL FAMILLE + MEMBRES ---

    def rafraichir_detail_famille():
        conteneur_detail_famille.clear()
        puces_membres_ui.clear()

        fid = etat["famille_id"]
        famille = get_famille(fid) if fid is not None else None
        etat["famille_courante"] = famille

        if not famille:
            etat["membres_courants"] = []
            etat["conteneur_total_famille"] = None
            with conteneur_detail_famille:
                ui.label("Sélectionnez une famille dans la liste de gauche.").classes(
                    "text-sm text-gray-500 italic"
                )
            rafraichir_detail_membre(None, None)
            return

        membres = lister_membres_famille(famille["id"])
        etat["membres_courants"] = membres

        ids_membres = [m["id"] for m in membres]
        if membres and etat["membre_id"] not in ids_membres:
            etat["membre_id"] = membres[0]["id"]
        elif not membres:
            etat["membre_id"] = None

        membre_actif = next(
            (m for m in membres if m["id"] == etat["membre_id"]),
            None,
        )

        with conteneur_detail_famille:
            with ui.row().classes("w-full items-start justify-between gap-4"):
                with ui.column().classes("gap-1"):
                    with ui.row().classes("items-center gap-2"):
                        ui.icon("home", color="primary").classes("text-xl")
                        ui.label(
                            famille.get("libelle") or famille["nom"]
                        ).classes("text-xl font-bold")

                    adresse_parts = [
                        p
                        for p in (
                            famille.get("adresse"),
                            famille.get("complement_adresse"),
                            " ".join(
                                x
                                for x in (
                                    famille.get("code_postal"),
                                    famille.get("ville"),
                                )
                                if x
                            ),
                        )
                        if p
                    ]
                    if adresse_parts:
                        ui.label(" — ".join(adresse_parts)).classes(
                            "text-sm text-gray-700"
                        )

                    infos_contact = []
                    if famille.get("telephone"):
                        infos_contact.append(f"Tél. : {famille['telephone']}")
                    if famille.get("email"):
                        infos_contact.append(f"Email : {famille['email']}")
                    if infos_contact:
                        ui.label(" • ".join(infos_contact)).classes(
                            "text-sm text-gray-600"
                        )

                    if famille.get("notes"):
                        ui.label(f"Notes : {famille['notes']}").classes(
                            "text-xs text-gray-500 italic"
                        )

                with ui.row().classes("items-center gap-1"):
                    ui.button(
                        "Modifier famille",
                        icon="edit",
                        on_click=lambda: ouvrir_dialogue_famille(famille),
                    ).props("dense flat")
                    ui.button(
                        icon="delete",
                        color="negative",
                        on_click=lambda: ouvrir_suppression_famille(famille),
                    ).props("flat round dense").tooltip("Supprimer la famille")

            ui.separator().classes("my-3")

            with ui.row().classes("w-full items-center justify-between mb-2"):
                ui.label(f"Membres de la famille ({len(membres)})").classes(
                    "text-base font-semibold"
                )
                ui.button(
                    "Ajouter un membre",
                    icon="person_add",
                    on_click=lambda: ouvrir_dialogue_membre(famille, None),
                ).props("dense outline")

            if not membres:
                ui.label("Aucun membre rattaché à cette famille.").classes(
                    "text-sm text-gray-500 italic"
                )
            else:
                with ui.column().classes("w-full gap-2"):
                    for m in membres:
                        mid = int(m["id"])
                        est_actif = mid == etat["membre_id"]
                        a_adhesion = mid in etat["adherents_saison"]
                        age = _calculer_age(m.get("date_naissance"))
                        lib_age = f" ({age} ans)" if age is not None else ""
                        label_texte = (
                            f"{m.get('prenom', '')} {m.get('nom', '')}{lib_age}".strip()
                        )

                        puce = ui.element("div").style(
                            _style_puce_membre(
                                est_actif=est_actif,
                                a_adhesion=a_adhesion,
                            )
                        )
                        puce.on(
                            "click",
                            lambda _e, target_mid=mid: selectionner_membre(target_mid),
                        )
                        with puce:
                            with ui.row().classes("items-center gap-2 min-w-0"):
                                ui.icon("person").classes("text-base shrink-0")
                                ui.label(label_texte).classes("truncate")
                            ui.icon("chevron_right").classes("text-base opacity-60 shrink-0")

                        puces_membres_ui[mid] = puce

            ui.separator().classes("my-3")
            conteneur_total = ui.column().classes("w-full")
            etat["conteneur_total_famille"] = conteneur_total

        rafraichir_total_famille()
        rafraichir_detail_membre(famille, membre_actif)

    # --- RENDU ZONE 3 : DÉTAIL MEMBRE + ADHÉSION + INSCRIPTIONS ---

    def rafraichir_detail_membre(famille: dict | None, membre: dict | None):
        conteneur_detail_membre.clear()
        with conteneur_detail_membre:
            if not famille or not membre:
                ui.label(
                    "Sélectionnez un membre pour afficher sa fiche, son adhésion et ses inscriptions."
                ).classes("text-sm text-gray-500 italic")
                return

            with ui.row().classes("w-full items-start justify-between gap-4"):
                with ui.column().classes("gap-1"):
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
                        ui.icon("badge", color="secondary").classes("text-xl")
                        ui.label(identite).classes("text-lg font-bold")

                    if membre.get("date_naissance"):
                        dn_fr = formater_date_fr(membre["date_naissance"])
                        age = _calculer_age(membre["date_naissance"])
                        ui.label(f"Né(e) le {dn_fr} ({age} ans)").classes(
                            "text-sm text-gray-700"
                        )

                with ui.row().classes("items-center gap-1"):
                    ui.button(
                        "Modifier membre",
                        icon="edit",
                        on_click=lambda: ouvrir_dialogue_membre(famille, membre),
                    ).props("dense flat")
                    ui.button(
                        icon="delete",
                        color="negative",
                        on_click=lambda: ouvrir_suppression_membre(membre),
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
                        for t in (
                            membre.get("telephone_1"),
                            membre.get("telephone_2"),
                        )
                        if t
                    ]
                    ui.label(
                        f"Téléphone : {' / '.join(tels)}"
                        if tels
                        else "Téléphone : —"
                    )
                    ui.label(
                        f"Email : {membre['email']}"
                        if membre.get("email")
                        else "Email : —"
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

            # --- BLOC ADHÉSION (SAISON COURANTE UNIQUEMENT) ---
            ui.separator().classes("my-4")

            adhesion = (
                get_adhesion_membre(membre["id"], saison_courante_id)
                if saison_courante_id is not None
                else None
            )
            total_remises_membre = get_total_remises_membre(
                famille["id"], membre["id"], saison_courante_id
            )

            with ui.row().classes("w-full items-center justify-between gap-3 flex-wrap"):
                with ui.row().classes("items-center gap-2"):
                    titre_adh = (
                        f"Adhésion ({libelle_saison_courante})"
                        if libelle_saison_courante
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
                            on_click=lambda: ouvrir_dialogue_adhesion(membre, None),
                        ).props("dense outline")
                    else:
                        ui.button(
                            "Modifier",
                            icon="edit",
                            on_click=lambda: ouvrir_dialogue_adhesion(membre, adhesion),
                        ).props("dense flat")
                        ui.button(
                            icon="delete",
                            color="negative",
                            on_click=lambda: ouvrir_suppression_adhesion(membre, adhesion),
                        ).props("flat round dense").tooltip("Retirer l'adhésion")

            if saison_courante_id is None:
                ui.label("Aucune saison courante configurée dans la base.").classes(
                    "text-sm text-gray-500 italic mt-1"
                )
            elif adhesion is None:
                ui.label(
                    "Aucune adhésion enregistrée pour ce membre sur la saison courante."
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

            with ui.row().classes("w-full items-center justify-between gap-2 mt-2"):
                ui.label(
                    f"Remises du membre : {_formater_tarif_fr(total_remises_membre)}"
                ).classes("text-sm text-green-800 font-semibold")

                def rafraichir_remises_membre():
                    rafraichir_total_famille()
                    rafraichir_detail_membre(etat["famille_courante"], membre)

                ajouter_bouton_gestion_remises(
                    famille["id"],
                    saison_courante_id,
                    membre_id=membre["id"],
                    on_change=rafraichir_remises_membre,
                )

            # --- BLOC INSCRIPTIONS AUX ACTIVITÉS ---
            ui.separator().classes("my-4")

            inscriptions = (
                lister_inscriptions_membre(membre["id"], saison_courante_id)
                if saison_courante_id is not None
                else []
            )
            total_activites = sum(
                (Decimal(str(i["tarif_applique"])) for i in inscriptions),
                Decimal("0.00"),
            )

            with ui.row().classes("w-full items-center justify-between gap-3 flex-wrap"):
                with ui.row().classes("items-center gap-2"):
                    ui.label("Inscriptions aux activités").classes(
                        "text-base font-semibold"
                    )
                    badge_color = "positive" if inscriptions else "grey"
                    ui.badge(f"{len(inscriptions)} activité(s)", color=badge_color)

                ui.button(
                    "Ajouter une activité",
                    icon="add",
                    on_click=lambda: ouvrir_dialogue_ajouter_inscription(membre),
                ).props("dense outline")

            if saison_courante_id is None:
                ui.label("Aucune saison courante configurée.").classes(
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
                                        ui.icon("sports", color="primary").classes("text-base")
                                        ui.label(insc["activite_nom"]).classes(
                                            "font-semibold text-sm truncate"
                                        )

                                    details_tarifs = [
                                        f"Tarif appliqué : {_formater_tarif_fr(insc['tarif_applique'])}"
                                    ]
                                    if insc.get("tarif_catalogue") is not None and insc["tarif_applique"] != insc["tarif_catalogue"]:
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
                                        on_click=lambda _e, item=insc: ouvrir_dialogue_modifier_inscription(
                                            membre, item
                                        ),
                                    ).props("flat round dense").tooltip("Modifier l'inscription")
                                    ui.button(
                                        icon="delete",
                                        color="negative",
                                        on_click=lambda _e, item=insc: ouvrir_suppression_inscription(
                                            membre, item
                                        ),
                                    ).props("flat round dense").tooltip("Désinscrire")

                # Synthèse financière du membre (Adhésion + Activités)
                tarif_adh = (
                    Decimal(str(adhesion["tarif_applique"]))
                    if adhesion is not None
                    else Decimal("0.00")
                )
                total_membre = tarif_adh + total_activites

                with ui.row().classes(
                    "w-full items-center justify-between p-2 mt-2 bg-blue-50 border border-blue-200 rounded text-sm font-medium"
                ):
                    ui.label(
                        f"Total cotisations du membre : {_formater_tarif_fr(total_membre)}"
                    ).classes("text-blue-900 font-semibold")
                    ui.label(
                        f"Adhésion : {_formater_tarif_fr(tarif_adh)}  +  Activités : {_formater_tarif_fr(total_activites)}"
                    ).classes("text-xs text-blue-800")


    def rafraichir_tout():
        etat["adherents_saison"] = lister_ids_adherents_saison(saison_courante_id)
        rafraichir_liste_familles()
        rafraichir_detail_famille()

    champ_recherche.on_value_change(lambda _e: rafraichir_tout())
    rafraichir_tout()