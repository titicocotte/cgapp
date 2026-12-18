from pathlib import Path
from nicegui import app, ui
from db.connexion import close_pool
from pages.accueil import contenu_accueil
from pages.caisse_especes import contenu_caisse_especes
from pages.configuration import contenu_configuration
from pages.familles import contenu_familles
from pages.inscriptions import contenu_inscriptions
from pages.mouvements import contenu_mouvements
from pages.remises_cheques import contenu_remises_cheques
from pages.soldes_familles import contenu_soldes_familles

BASE_DIR = Path(__file__).resolve().parent
app.add_static_files("/assets", str(BASE_DIR / "assets"))
app.on_shutdown(close_pool)


@ui.page("/")
def page_accueil():
    with ui.column().classes("w-full max-w-6xl mx-auto p-6"):
        contenu_accueil()


@ui.page("/familles")
def page_familles():
    with ui.column().classes("w-full max-w-[1600px] mx-auto p-6"):
        contenu_familles()


@ui.page("/inscriptions")
def page_inscriptions():
    with ui.column().classes("w-full max-w-6xl mx-auto p-6"):
        contenu_inscriptions()


@ui.page("/mouvements")
def page_mouvements():
    with ui.column().classes("w-full max-w-6xl mx-auto p-6"):
        contenu_mouvements()


@ui.page("/remises_cheques")
def page_remises_cheques():
    with ui.column().classes("w-full max-w-6xl mx-auto p-6"):
        contenu_remises_cheques()


@ui.page("/caisse_especes")
def page_caisse_especes():
    with ui.column().classes("w-full max-w-6xl mx-auto p-6"):
        contenu_caisse_especes()


@ui.page("/soldes_familles")
def page_soldes_familles():
    with ui.column().classes("w-full max-w-6xl mx-auto p-6"):
        contenu_soldes_familles()


@ui.page("/configuration")
def page_configuration():
    with ui.column().classes("w-full max-w-6xl mx-auto p-6"):
        contenu_configuration()


ui.run(title="CGDB - Gestion association", language="fr", reload=False)