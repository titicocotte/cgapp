from nicegui import app, ui
from db.connexion import close_pool
from pages.accueil import contenu_accueil
from pages.configuration import contenu_configuration
from pages.familles import contenu_familles
from pages.inscriptions import contenu_inscriptions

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


@ui.page("/configuration")
def page_configuration():
    with ui.column().classes("w-full max-w-6xl mx-auto p-6"):
        contenu_configuration()



ui.run(title="CGDB - Gestion association", language="fr", reload=False)