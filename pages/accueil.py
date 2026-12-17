from nicegui import ui
from services.saisons_service import lister_saisons
from ui.theme_modules import MODULES_THEME


def _get_saison_active() -> dict | None:
    for s in lister_saisons():
        if s.get("est_active") or s.get("active") or s.get("courante"):
            return s
    return None


def contenu_accueil():
    saison_active = _get_saison_active()

    with ui.column().classes("w-full max-w-5xl gap-4"):
        with ui.row().classes("w-full items-center justify-between gap-3 mb-2"):
            with ui.column().classes("gap-0"):
                ui.label("Tableau de bord").classes("text-2xl font-bold text-slate-900")
                if saison_active:
                    ui.label(
                        f"Saison active : {saison_active['code']} — {saison_active['nom']}"
                    ).classes("text-sm text-green-700 font-medium")
                else:
                    ui.label("Aucune saison active définie").classes(
                        "text-sm text-orange-700 font-medium"
                    )

            ui.button(
                "Configuration",
                icon="settings",
                on_click=lambda: ui.navigate.to("/configuration"),
            ).props("outline")

        with ui.grid().classes("w-full grid-cols-1 md:grid-cols-2 gap-4 items-stretch"):
            for mod in MODULES_THEME:
                with (
                    ui.card()
                    .classes(
                        f"w-full h-full min-h-[124px] p-5 cursor-pointer text-white "
                        f"flex items-center transition-all duration-150 "
                        f"shadow-sm hover:shadow-md hover:-translate-y-0.5 rounded-xl {mod['tuile_bg']}"
                    )
                    .on("click", lambda _, u=mod["url"]: ui.navigate.to(u))
                ):
                    with ui.row().classes("w-full items-center justify-between gap-4 no-wrap"):
                        with ui.element("div").classes(
                            f"w-14 h-14 rounded-lg flex items-center justify-center shrink-0 {mod['tuile_badge']}"
                        ):
                            ui.icon(mod["icone"], size="28px").classes("text-white")

                        with ui.column().classes("flex-1 gap-1 min-w-0"):
                            ui.label(mod["titre"]).classes(
                                "text-lg font-bold leading-tight"
                            )
                            ui.label(mod["description"]).classes(
                                "text-sm text-white/85 leading-snug"
                            )

                        ui.icon("chevron_right", size="24px").classes(
                            "text-white/80 shrink-0"
                        )