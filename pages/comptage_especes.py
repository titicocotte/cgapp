from nicegui import ui

BILLETS = [
    ("200 €", 20000),
    ("100 €", 10000),
    ("50 €", 5000),
    ("20 €", 2000),
    ("10 €", 1000),
    ("5 €", 500),
]

PIECES = [
    ("2 €", 200, 25),     # rouleau = 50,00 €
    ("1 €", 100, 25),     # rouleau = 25,00 €
    ("0,50 €", 50, 40),   # rouleau = 20,00 €
    ("0,20 €", 20, 40),   # rouleau = 8,00 €
    ("0,10 €", 10, 40),   # rouleau = 4,00 €
    ("0,05 €", 5, 40),    # rouleau = 2,00 €
    ("0,02 €", 2, 50),    # rouleau = 1,00 €
    ("0,01 €", 1, 50),    # rouleau = 0,50 €
]


def _fmt_eur(centimes: int) -> str:
    return f"{centimes / 100:,.2f} €".replace(",", " ").replace(".", ",")


def ouvrir_comptage_especes() -> None:
    """Ouvre l'utilitaire autonome de comptage des espèces dans une fenêtre modale."""
    with ui.dialog() as dialog, ui.card().classes("w-full max-w-4xl p-6"):
        with ui.row().classes("w-full items-center justify-between mb-2"):
            with ui.column().classes("gap-0"):
                ui.label("Comptage des espèces").classes("text-xl font-bold")
                ui.label("Outil autonome — aucune donnée enregistrée.").classes(
                    "text-xs text-gray-500"
                )
            ui.button(icon="close", on_click=dialog.close).props("flat round dense")

        inputs_billets: dict[int, ui.number] = {}
        labels_billets: dict[int, ui.label] = {}
        inputs_pieces: dict[int, ui.number] = {}
        inputs_rouleaux: dict[int, ui.number] = {}
        labels_pieces: dict[int, ui.label] = {}

        def _int_val(champ: ui.number) -> int:
            try:
                return max(0, int(champ.value or 0))
            except (TypeError, ValueError):
                return 0

        def _recalculer() -> None:
            total_billets = 0
            for _, val_c in BILLETS:
                st = _int_val(inputs_billets[val_c]) * val_c
                labels_billets[val_c].text = _fmt_eur(st)
                total_billets += st

            total_pieces = 0
            total_rouleaux = 0
            for _, val_c, nb_par_rouleau in PIECES:
                st_p = _int_val(inputs_pieces[val_c]) * val_c
                st_r = _int_val(inputs_rouleaux[val_c]) * val_c * nb_par_rouleau
                labels_pieces[val_c].text = _fmt_eur(st_p + st_r)
                total_pieces += st_p
                total_rouleaux += st_r

            lbl_total_billets.text = _fmt_eur(total_billets)
            lbl_total_pieces.text = _fmt_eur(total_pieces)
            lbl_total_rouleaux.text = _fmt_eur(total_rouleaux)
            lbl_total_general.text = _fmt_eur(
                total_billets + total_pieces + total_rouleaux
            )

        def _reinitialiser() -> None:
            for champ in inputs_billets.values():
                champ.value = 0
            for champ in inputs_pieces.values():
                champ.value = 0
            for champ in inputs_rouleaux.values():
                champ.value = 0
            _recalculer()

        with ui.row().classes("w-full gap-4 items-start flex-wrap mt-2"):
            with ui.card().classes("p-3 min-w-[260px] flex-1"):
                ui.label("Billets").classes("text-base font-semibold mb-2")
                with ui.grid(columns="70px 1fr 90px").classes(
                    "w-full items-center gap-2"
                ):
                    ui.label("Valeur").classes("text-xs text-gray-500")
                    ui.label("Quantité").classes("text-xs text-gray-500")
                    ui.label("Sous-total").classes(
                        "text-xs text-gray-500 text-right"
                    )
                    for libelle, val_c in BILLETS:
                        ui.label(libelle).classes("font-medium")
                        inp = ui.number(
                            value=0, min=0, step=1, format="%.0f", on_change=_recalculer
                        ).props("dense outlined").classes("w-20")
                        lbl = ui.label("0,00 €").classes("text-right font-mono")
                        inputs_billets[val_c] = inp
                        labels_billets[val_c] = lbl

            with ui.card().classes("p-3 min-w-[360px] flex-[1.5]"):
                ui.label("Pièces et rouleaux").classes("text-base font-semibold mb-2")
                with ui.grid(columns="70px 1fr 1fr 90px").classes(
                    "w-full items-center gap-2"
                ):
                    ui.label("Valeur").classes("text-xs text-gray-500")
                    ui.label("Pièces").classes("text-xs text-gray-500")
                    ui.label("Rouleaux").classes("text-xs text-gray-500")
                    ui.label("Sous-total").classes(
                        "text-xs text-gray-500 text-right"
                    )
                    for libelle, val_c, nb_par_rouleau in PIECES:
                        val_rouleau = _fmt_eur(val_c * nb_par_rouleau)
                        ui.label(libelle).classes("font-medium")
                        inp_p = ui.number(
                            value=0, min=0, step=1, format="%.0f", on_change=_recalculer
                        ).props("dense outlined").classes("w-20")
                        inp_r = ui.number(
                            value=0, min=0, step=1, format="%.0f", on_change=_recalculer
                        ).props("dense outlined").classes("w-20")
                        inp_r.tooltip(
                            f"1 rouleau = {nb_par_rouleau} pièces ({val_rouleau})"
                        )
                        lbl = ui.label("0,00 €").classes("text-right font-mono")
                        inputs_pieces[val_c] = inp_p
                        inputs_rouleaux[val_c] = inp_r
                        labels_pieces[val_c] = lbl

        with ui.row().classes(
            "w-full mt-4 pt-3 border-t items-center justify-between flex-wrap gap-4"
        ):
            with ui.row().classes("gap-5 flex-wrap"):
                with ui.column().classes("gap-0"):
                    ui.label("Billets").classes("text-xs text-gray-500")
                    lbl_total_billets = ui.label("0,00 €").classes(
                        "text-lg font-semibold font-mono"
                    )
                with ui.column().classes("gap-0"):
                    ui.label("Pièces").classes("text-xs text-gray-500")
                    lbl_total_pieces = ui.label("0,00 €").classes(
                        "text-lg font-semibold font-mono"
                    )
                with ui.column().classes("gap-0"):
                    ui.label("Rouleaux").classes("text-xs text-gray-500")
                    lbl_total_rouleaux = ui.label("0,00 €").classes(
                        "text-lg font-semibold font-mono"
                    )

            with ui.row().classes("items-center gap-4"):
                with ui.column().classes("gap-0 items-end"):
                    ui.label("TOTAL").classes("text-xs font-bold text-gray-600")
                    lbl_total_general = ui.label("0,00 €").classes(
                        "text-2xl font-bold text-primary font-mono"
                    )
                ui.button(
                    "RAZ", icon="restart_alt", on_click=_reinitialiser
                ).props("outline")
                ui.button("Fermer", on_click=dialog.close)

    dialog.open()