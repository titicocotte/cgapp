from typing import Callable
from nicegui import ui
from services.familles_service import lister_familles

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


class ZoneFamillesListe:
    def __init__(
        self,
        conteneur: ui.element,
        etat: dict,
        on_select_famille: Callable[[int], None],
        on_recherche_change: Callable[[], None],
    ) -> None:
        self.conteneur = conteneur
        self.etat = etat
        self.on_select_famille = on_select_famille
        self.on_recherche_change = on_recherche_change
        self.lignes_ui: dict[int, tuple[ui.element, ui.label]] = {}

        with self.conteneur:
            self.champ_recherche = (
                ui.input(placeholder="Rechercher (nom, prénom, ville, tél...)")
                .props("clearable dense outlined debounce=250")
                .classes("w-full mb-2")
            )
            with self.champ_recherche.add_slot("prepend"):
                ui.icon("search")

            self.label_compteur = ui.label("").classes("text-xs text-gray-500 mb-2")

            with ui.scroll_area().classes("w-full h-[76vh] pr-1"):
                self.liste_col = ui.column().classes("w-full gap-1")

        self.champ_recherche.on_value_change(lambda _e: self.on_recherche_change())

    def appliquer_surbrillance(self, ancien_id: int | None, nouvel_id: int | None) -> None:
        if ancien_id is not None and ancien_id in self.lignes_ui:
            ligne_anc, pastille_anc = self.lignes_ui[ancien_id]
            ligne_anc.style(STYLE_LIGNE_INACTIVE)
            pastille_anc.style(STYLE_PASTILLE_INACTIVE)
        if nouvel_id is not None and nouvel_id in self.lignes_ui:
            ligne_nouv, pastille_nouv = self.lignes_ui[nouvel_id]
            ligne_nouv.style(STYLE_LIGNE_ACTIVE)
            pastille_nouv.style(STYLE_PASTILLE_ACTIVE)

    def rafraichir(self) -> None:
        self.liste_col.clear()
        self.lignes_ui.clear()

        familles = lister_familles(self.champ_recherche.value or "")
        nb_total = len(familles)
        self.label_compteur.text = (
            f"{nb_total} famille" if nb_total <= 1 else f"{nb_total} familles"
        )

        ids_disponibles = {f["id"] for f in familles}
        if familles and self.etat["famille_id"] not in ids_disponibles:
            self.etat["famille_id"] = familles[0]["id"]
        elif not familles:
            self.etat["famille_id"] = None

        with self.liste_col:
            if not familles:
                ui.label("Aucune famille trouvée.").classes("text-sm text-gray-500 p-2")
                return

            for f in familles:
                fid = f["id"]
                est_selectionnee = fid == self.etat["famille_id"]

                ligne = ui.element("div").style(
                    STYLE_LIGNE_ACTIVE if est_selectionnee else STYLE_LIGNE_INACTIVE
                )
                ligne.on(
                    "click",
                    lambda _e, target_id=fid: self.on_select_famille(target_id),
                )

                with ligne:
                    with ui.column().classes("gap-0 min-w-0"):
                        ui.label(f.get("libelle") or f["nom"]).classes("text-sm truncate")
                        if f.get("ville"):
                            ui.label(f["ville"]).classes("text-xs text-gray-500 truncate")
                    pastille = ui.label(str(f.get("nb_membres", 0))).style(
                        STYLE_PASTILLE_ACTIVE
                        if est_selectionnee
                        else STYLE_PASTILLE_INACTIVE
                    )

                self.lignes_ui[fid] = (ligne, pastille)
                