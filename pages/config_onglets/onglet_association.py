from nicegui import ui
from nicegui.events import UploadEventArguments
from services.association_service import (
    AssociationErreur,
    enregistrer_logo_association,
    get_infos_association,
    modifier_infos_association,
    resoudre_chemin_logo,
    supprimer_logo_association,
)


def bloc_association():
    infos = get_infos_association()
    logo_courant: dict[str, str | None] = {"path": infos.get("logo_path")}

    ui.label("Informations de l'association").classes("text-lg font-semibold mb-3")

    with ui.card().classes("w-full max-w-3xl p-4"):
        c_nom = ui.input(
            "Nom de l'association *",
            value=infos.get("nom") or "",
        ).classes("w-full")

        c_adresse = ui.input(
            "Adresse",
            value=infos.get("adresse") or "",
        ).classes("w-full mt-2")

        with ui.row().classes("w-full gap-3 mt-2"):
            c_cp = ui.input(
                "Code postal",
                value=infos.get("code_postal") or "",
            ).classes("w-1/3")
            c_ville = ui.input(
                "Ville",
                value=infos.get("ville") or "",
            ).classes("flex-1")

        with ui.row().classes("w-full gap-3 mt-2"):
            c_tel = ui.input(
                "Téléphone",
                value=infos.get("telephone") or "",
            ).classes("flex-1")
            c_email = ui.input(
                "Email",
                value=infos.get("email") or "",
            ).classes("flex-1")

        ui.separator().classes("my-4")
        ui.label("Logo de l'association").classes("text-sm font-semibold mb-2")

        conteneur_logo = ui.row().classes("w-full items-center gap-4 flex-wrap")

        def _rafraichir_apercu_logo() -> None:
            conteneur_logo.clear()
            ref_path = logo_courant.get("path")
            chemin_abs = resoudre_chemin_logo(ref_path)
            with conteneur_logo:
                if chemin_abs and chemin_abs.exists():
                    ui.image(f"/{ref_path.lstrip('/')}").classes(
                        "w-28 h-28 object-contain border border-gray-200 rounded p-1 bg-white"
                    )
                    with ui.column().classes("gap-1"):
                        ui.label(f"Fichier : {ref_path}").classes(
                            "text-xs text-gray-600 font-mono"
                        )
                        ui.button(
                            "Retirer le logo",
                            icon="delete",
                            color="negative",
                            on_click=_retirer_logo,
                        ).props("flat dense")
                else:
                    ui.label("Aucun logo enregistré.").classes(
                        "text-sm text-gray-500 italic"
                    )

        def _retirer_logo() -> None:
            supprimer_logo_association(logo_courant.get("path"))
            logo_courant["path"] = None
            _rafraichir_apercu_logo()
            ui.notify("Logo retiré", type="info")

        async def _gerer_upload_logo(e: UploadEventArguments) -> None:
            try:
                contenu = await e.file.read()
                chemin_relatif = enregistrer_logo_association(e.file.name, contenu)
                logo_courant["path"] = chemin_relatif
                _rafraichir_apercu_logo()
                ui.notify("Logo chargé", type="positive")
            except AssociationErreur as exc:
                ui.notify(str(exc), type="warning")
            except Exception as exc:
                ui.notify(f"Erreur lors du chargement du logo : {exc}", type="negative")

        _rafraichir_apercu_logo()

        ui.upload(
            label="Choisir un logo (PNG, JPG, WEBP)",
            auto_upload=True,
            max_files=1,
            on_upload=_gerer_upload_logo,
        ).props('accept=".png,.jpg,.jpeg,.webp" flat bordered').classes("w-full mt-2")

        def _enregistrer() -> None:
            try:
                modifier_infos_association(
                    nom=c_nom.value or "",
                    adresse=c_adresse.value,
                    code_postal=c_cp.value,
                    ville=c_ville.value,
                    telephone=c_tel.value,
                    email=c_email.value,
                    logo_path=logo_courant.get("path"),
                )
                ui.notify("Informations de l'association enregistrées", type="positive")
            except AssociationErreur as exc:
                ui.notify(str(exc), type="warning")
            except Exception as exc:
                ui.notify(f"Erreur base de données : {exc}", type="negative")

        with ui.row().classes("w-full justify-end mt-4"):
            ui.button("Enregistrer", icon="save", on_click=_enregistrer)