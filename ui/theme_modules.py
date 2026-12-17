from nicegui import ui

MODULES_THEME: list[dict] = [
    {
        "cle": "familles",
        "titre": "Familles et membres",
        "titre_page": "Gestion des familles et des membres",
        "description": "Gestion des foyers, coordonnées et adhérents rattachés.",
        "sous_titre_page": "Fiches familles, adhérents, adhésions, inscriptions et bilans par saison",
        "icone": "family_restroom",
        "url": "/familles",
        "tuile_bg": "bg-blue-600 hover:bg-blue-700",
        "tuile_badge": "bg-blue-500/40",
        "bandeau_bg": "bg-blue-700 text-white",
        "bandeau_badge": "bg-blue-500/40 text-white",
        "bandeau_sous_titre": "text-blue-100",
    },
    {
        "cle": "inscriptions",
        "titre": "Inscriptions",
        "titre_page": "Inscriptions",
        "description": "Suivi des inscriptions et activités par saison.",
        "sous_titre_page": "Suivi des inscriptions et activités par saison",
        "icone": "assignment",
        "url": "/inscriptions",
        "tuile_bg": "bg-sky-600 hover:bg-sky-700",
        "tuile_badge": "bg-sky-500/40",
        "bandeau_bg": "bg-sky-700 text-white",
        "bandeau_badge": "bg-sky-500/40 text-white",
        "bandeau_sous_titre": "text-sky-100",
    },
    {
        "cle": "remises_cheques",
        "titre": "Remises de chèques",
        "titre_page": "Remises de chèques",
        "description": "Préparation des bordereaux mensuels et suivi des dépôts en banque.",
        "sous_titre_page": "Préparation des bordereaux mensuels et suivi des dépôts en banque",
        "icone": "account_balance",
        "url": "/remises_cheques",
        "tuile_bg": "bg-emerald-600 hover:bg-emerald-700",
        "tuile_badge": "bg-emerald-500/40",
        "bandeau_bg": "bg-emerald-700 text-white",
        "bandeau_badge": "bg-emerald-500/40 text-white",
        "bandeau_sous_titre": "text-emerald-100",
    },
    {
        "cle": "caisse_especes",
        "titre": "Caisse espèces",
        "titre_page": "Caisse Espèces",
        "description": "Suivi du solde en caisse, comptage billets/pièces et bordereaux PDF.",
        "sous_titre_page": "Suivi continu des espèces, reports de saison, remises banque et bordereaux PDF",
        "icone": "savings",
        "url": "/caisse_especes",
        "tuile_bg": "bg-teal-600 hover:bg-teal-700",
        "tuile_badge": "bg-teal-500/40",
        "bandeau_bg": "bg-teal-700 text-white",
        "bandeau_badge": "bg-teal-500/40 text-white",
        "bandeau_sous_titre": "text-teal-100",
    },
    {
        "cle": "soldes_familles",
        "titre": "Soldes Familles",
        "titre_page": "Soldes Familles",
        "description": "État des sommes dues, règlements en attente et export CSV.",
        "sous_titre_page": "État des sommes dues, règlements en attente et export CSV",
        "icone": "account_balance_wallet",
        "url": "/soldes_familles",
        "tuile_bg": "bg-indigo-600 hover:bg-indigo-700",
        "tuile_badge": "bg-indigo-500/40",
        "bandeau_bg": "bg-indigo-700 text-white",
        "bandeau_badge": "bg-indigo-500/40 text-white",
        "bandeau_sous_titre": "text-indigo-100",
    },
    {
        "cle": "mouvements",
        "titre": "Mouvements / Trésorerie",
        "titre_page": "Mouvements / Trésorerie",
        "description": "Saisie, modification et suppression des recettes et dépenses.",
        "sous_titre_page": "Saisie, modification et suppression des recettes et dépenses",
        "icone": "swap_horiz",
        "url": "/mouvements",
        "tuile_bg": "bg-violet-600 hover:bg-violet-700",
        "tuile_badge": "bg-violet-500/40",
        "bandeau_bg": "bg-violet-700 text-white",
        "bandeau_badge": "bg-violet-500/40 text-white",
        "bandeau_sous_titre": "text-violet-100",
    },
]

MODULES_PAR_CLE: dict[str, dict] = {m["cle"]: m for m in MODULES_THEME}


def afficher_en_tete_module(
    cle_module: str,
    retour_url: str = "/",
    titre_override: str | None = None,
    sous_titre_override: str | None = None,
) -> None:
    """Affiche un bandeau supérieur coloré unifié selon le thème du module."""
    cfg = MODULES_PAR_CLE.get(cle_module, {})
    titre = titre_override or cfg.get("titre_page") or cfg.get("titre") or "Module"
    sous_titre = (
        sous_titre_override
        if sous_titre_override is not None
        else cfg.get("sous_titre_page", "")
    )
    icone = cfg.get("icone", "dashboard")
    bandeau_bg = cfg.get("bandeau_bg", "bg-slate-700 text-white")
    bandeau_badge = cfg.get("bandeau_badge", "bg-slate-500/40 text-white")
    bandeau_sous_titre = cfg.get("bandeau_sous_titre", "text-slate-100")

    with ui.element("div").classes(
        f"w-full px-5 py-4 rounded-xl shadow-sm flex items-center justify-between gap-4 flex-wrap {bandeau_bg}"
    ):
        with ui.row().classes("items-center gap-3.5 min-w-0"):
            with ui.element("div").classes(
                f"w-12 h-12 rounded-xl flex items-center justify-center shrink-0 {bandeau_badge}"
            ):
                ui.icon(icone, size="26px")

            with ui.column().classes("gap-0.5 min-w-0"):
                ui.label(titre).classes("text-2xl font-bold leading-tight text-white")
                if sous_titre:
                    ui.label(sous_titre).classes(f"text-xs leading-snug {bandeau_sous_titre}")

        ui.button(
            "Retour au tableau de bord",
            icon="arrow_back",
            on_click=lambda: ui.navigate.to(retour_url),
        ).props("flat color=white").classes("shrink-0 bg-white/10 hover:bg-white/20 rounded-lg")