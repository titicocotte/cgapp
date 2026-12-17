import csv
import io
from decimal import Decimal
from nicegui import ui
from pages.reglements_dialogue import ouvrir_dialogue_reglements_famille
from services.saisons_service import lister_saisons
from services.soldes_familles_service import lister_soldes_familles


def _formater_eur(montant: Decimal | float | int | None) -> str:
    if montant is None:
        return "0,00 €"
    val = Decimal(str(montant)).quantize(Decimal("0.01"))
    return f"{str(val).replace('.', ',')} €"


def _nom_complet_famille(ligne: dict) -> str:
    prenom = (ligne.get("prenom") or "").strip()
    nom = (ligne.get("nom") or "").strip()
    civ = (ligne.get("civilite") or "").strip()
    base = f"{prenom} {nom}".strip() or f"Famille #{ligne.get('famille_id')}"
    return f"{civ} {base}".strip() if civ else base


def contenu_soldes_familles() -> None:
    saisons = lister_saisons()
    options_saisons = {s["id"]: f"{s['code']} — {s['nom']}" for s in saisons}
    saison_active = next((s for s in saisons if s["est_active"]), None)
    saison_defaut = (
        saison_active["id"] if saison_active else (saisons[0]["id"] if saisons else None)
    )

    lignes_courantes: list[dict] = []

    with ui.column().classes("w-full max-w-5xl gap-1 mb-3"):
        with ui.row().classes("w-full items-center justify-between gap-3"):
            with ui.column().classes("gap-0"):
                ui.label("Soldes Familles").classes("text-2xl font-bold text-slate-900")
                ui.label(
                    "État des sommes dues, règlements en attente et export CSV"
                ).classes("text-xs text-slate-500")

            ui.button(
                "Retour au tableau de bord",
                icon="arrow_back",
                on_click=lambda: ui.navigate.to("/"),
            ).props("flat")

    if saison_defaut is None and not options_saisons:
        ui.label("Aucune saison configurée.").classes("text-gray-500 italic")
        return

    with ui.row().classes(
        "w-full max-w-5xl items-end justify-between gap-3 mb-4 flex-wrap"
    ):
        with ui.row().classes("items-end gap-3 flex-wrap"):
            select_saison = ui.select(
                options=options_saisons,
                value=saison_defaut,
                label="Saison",
            ).classes("w-60")

            champ_recherche = ui.input(
                "Recherche (nom, tél., email)",
                placeholder="Ex. Dupont...",
            ).classes("w-56")

            select_filtre = ui.select(
                options={
                    "a_regler": "Reste à régler (> 0)",
                    "en_attente": "Avec chèques en attente",
                    "avoir": "Avoir / trop-perçu (< 0)",
                    "tous": "Toutes les familles avec activité",
                },
                value="a_regler",
                label="Affichage",
            ).classes("w-56")

        def _exporter_csv() -> None:
            if not lignes_courantes:
                ui.notify("Aucune ligne à exporter.", type="warning")
                return

            buf = io.StringIO()
            writer = csv.writer(buf, delimiter=";", lineterminator="\n")
            writer.writerow(
                [
                    "Famille",
                    "Téléphone",
                    "Email",
                    "Total dû après remises",
                    "Total réglé",
                    "En attente d'encaissement",
                    "Reste à régler",
                ]
            )
            for l in lignes_courantes:
                writer.writerow(
                    [
                        _nom_complet_famille(l),
                        l.get("telephone") or "",
                        l.get("email") or "",
                        f"{Decimal(str(l.get('total_du', '0.00'))).quantize(Decimal('0.01'))}".replace(
                            ".", ","
                        ),
                        f"{Decimal(str(l.get('total_regle', '0.00'))).quantize(Decimal('0.01'))}".replace(
                            ".", ","
                        ),
                        f"{Decimal(str(l.get('en_attente_encaissement', '0.00'))).quantize(Decimal('0.01'))}".replace(
                            ".", ","
                        ),
                        f"{Decimal(str(l.get('reste_a_regler', '0.00'))).quantize(Decimal('0.01'))}".replace(
                            ".", ","
                        ),
                    ]
                )

            contenu_bytes = buf.getvalue().encode("utf-8-sig")
            saison_obj = next(
                (s for s in saisons if s["id"] == select_saison.value), None
            )
            code_saison = (saison_obj.get("code") if saison_obj else "saison").replace(
                " ", "_"
            )
            ui.download(contenu_bytes, filename=f"soldes_familles_{code_saison}.csv")

        ui.button(
            "Export CSV",
            icon="download",
            on_click=_exporter_csv,
        ).props("outline")

    conteneur_resume = ui.row().classes("w-full max-w-5xl gap-3 mb-4 flex-wrap")
    conteneur_liste = ui.column().classes("w-full max-w-5xl gap-2.5")

    def rafraichir() -> None:
        nonlocal lignes_courantes
        conteneur_resume.clear()
        conteneur_liste.clear()

        sid = select_saison.value
        if sid is None:
            with conteneur_liste:
                ui.label("Aucune saison sélectionnée.").classes(
                    "text-gray-500 italic"
                )
            return

        saison_obj = next((s for s in saisons if s["id"] == sid), None)
        lib_saison = (
            f"{saison_obj['code']} — {saison_obj['nom']}" if saison_obj else None
        )

        lignes_courantes = lister_soldes_familles(
            saison_id=sid,
            recherche=champ_recherche.value,
            filtre_solde=select_filtre.value,
        )

        total_reste = sum(
            (Decimal(str(l.get("reste_a_regler", "0.00"))) for l in lignes_courantes),
            Decimal("0.00"),
        ).quantize(Decimal("0.01"))
        total_attente = sum(
            (
                Decimal(str(l.get("en_attente_encaissement", "0.00")))
                for l in lignes_courantes
            ),
            Decimal("0.00"),
        ).quantize(Decimal("0.01"))

        with conteneur_resume:
            with ui.card().classes("p-3 bg-amber-50 border border-amber-200"):
                ui.label("Reste à régler (sélection)").classes(
                    "text-xs font-semibold text-amber-900"
                )
                ui.label(_formater_eur(total_reste)).classes(
                    "text-lg font-bold text-amber-800"
                )

            with ui.card().classes("p-3 bg-blue-50 border border-blue-200"):
                ui.label("En attente d'encaissement").classes(
                    "text-xs font-semibold text-blue-900"
                )
                ui.label(_formater_eur(total_attente)).classes(
                    "text-lg font-bold text-blue-800"
                )

            with ui.card().classes("p-3 bg-gray-50 border border-gray-200"):
                ui.label("Familles affichées").classes(
                    "text-xs font-semibold text-gray-700"
                )
                ui.label(str(len(lignes_courantes))).classes(
                    "text-lg font-bold text-gray-900"
                )

        with conteneur_liste:
            if not lignes_courantes:
                ui.label(
                    "Aucune famille ne correspond aux critères sélectionnés."
                ).classes("text-sm text-gray-500 italic p-2")
                return

            for l in lignes_courantes:
                reste = Decimal(str(l.get("reste_a_regler", "0.00"))).quantize(
                    Decimal("0.01")
                )
                attente = Decimal(
                    str(l.get("en_attente_encaissement", "0.00"))
                ).quantize(Decimal("0.01"))
                total_du = Decimal(str(l.get("total_du", "0.00"))).quantize(
                    Decimal("0.01")
                )
                total_regle = Decimal(str(l.get("total_regle", "0.00"))).quantize(
                    Decimal("0.01")
                )

                famille_dict = {
                    "id": int(l["famille_id"]),
                    "libelle": _nom_complet_famille(l),
                    "nom": l.get("nom") or "",
                }

                with ui.card().classes("w-full p-3 bg-white border border-gray-200"):
                    with ui.row().classes(
                        "w-full items-center justify-between gap-3 flex-wrap"
                    ):
                        with ui.column().classes("gap-0.5 min-w-0"):
                            with ui.row().classes("items-center gap-2 flex-wrap"):
                                ui.label(_nom_complet_famille(l)).classes(
                                    "text-base font-bold text-gray-900"
                                )
                                if reste > Decimal("0.00"):
                                    ui.badge(
                                        f"Reste : {_formater_eur(reste)}",
                                        color="amber",
                                    )
                                elif reste == Decimal("0.00"):
                                    ui.badge("Soldé", color="green")
                                else:
                                    ui.badge(
                                        f"Avoir : {_formater_eur(abs(reste))}",
                                        color="blue",
                                    )

                                if attente > Decimal("0.00"):
                                    ui.badge(
                                        f"Dont {_formater_eur(attente)} à encaisser",
                                        color="blue-grey",
                                    )

                            ui.label(
                                f"Dû après remises : {_formater_eur(total_du)}  •  "
                                f"Réglé : {_formater_eur(total_regle)}"
                            ).classes("text-xs text-gray-700 font-medium")

                            contacts = []
                            if l.get("telephone"):
                                contacts.append(f"Tél. : {l['telephone']}")
                            if l.get("email"):
                                contacts.append(f"Email : {l['email']}")
                            if contacts:
                                ui.label("  •  ".join(contacts)).classes(
                                    "text-xs text-gray-500"
                                )

                        ui.button(
                            "Règlements",
                            icon="payments",
                            on_click=lambda _e, f_obj=famille_dict, t_du=total_du: ouvrir_dialogue_reglements_famille(
                                famille=f_obj,
                                saison_id=sid,
                                libelle_saison=lib_saison,
                                total_apres_remises=t_du,
                                on_change=rafraichir,
                            ),
                        ).props("dense outline")

    select_saison.on_value_change(lambda _e: rafraichir())
    select_filtre.on_value_change(lambda _e: rafraichir())
    champ_recherche.on("update:model-value", lambda _e: rafraichir())

    rafraichir()