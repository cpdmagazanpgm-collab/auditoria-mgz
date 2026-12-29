import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src import auditoria_magazan as app_module
from src.auditoria_magazan import (
    AuditoriaApp,
    aggregate_scans,
    find_product,
    generate_report,
    normalize_search,
    parse_bank_line,
    parse_bank_text,
    parse_quantity,
    read_json,
    write_json,
)


class BankParserTests(unittest.TestCase):
    def test_parse_rms_line_with_empty_columns_and_decimal_comma(self):
        product = parse_bank_line(
            "7891529286357| |3467797-6| |KIT REL ACO ANALOG FEM LINCE DOUR| |    1,000"
        )
        self.assertEqual(
            product,
            {
                "ean": "7891529286357",
                "codigo": "3467797-6",
                "descricao": "KIT REL ACO ANALOG FEM LINCE DOUR",
                "qtd": 1,
            },
        )

    def test_parse_bank_skips_headers_and_empty_lines(self):
        products = parse_bank_text(
            "EAN|Código|Descrição|Qtd\n"
            "7891529286357|3467797-6|Produto teste|2,000\n\n"
        )
        self.assertEqual(len(products), 1)
        self.assertEqual(products[0]["qtd"], 2)

    def test_quantity_rounds_like_existing_application(self):
        self.assertEqual(parse_quantity("1.500"), 2)
        self.assertEqual(parse_quantity("1,000"), 1)
        self.assertEqual(parse_quantity(""), 0)

    def test_find_product_accepts_code_without_punctuation(self):
        products = [{"ean": "7891529286357", "codigo": "3467797-6", "descricao": "Produto", "qtd": 1}]
        self.assertIs(find_product(products, "34677976"), products[0])


class ReportTests(unittest.TestCase):
    def test_table_has_native_cell_text_editor(self):
        from tkinter import Frame, Tk

        root = Tk()
        root.withdraw()
        app = object.__new__(AuditoriaApp)
        app.root = root
        app.content = Frame(root)
        app.content.pack()
        tree = app._table((("descricao", "DESCRIÇÃO", 300),), "lupa", selectable=False)
        root.update()

        editors = [
            child for child in tree.winfo_children()
            if isinstance(child, app_module.Entry)
        ]
        self.assertEqual(len(editors), 1)
        root.destroy()

    def test_report_classifies_all_statuses_and_unknown_scans(self):
        products = [
            {"ean": "ean-ok", "codigo": "A", "descricao": "OK", "qtd": 2},
            {"ean": "ean-falta", "codigo": "B", "descricao": "Falta", "qtd": 5},
            {"ean": "ean-nao", "codigo": "C", "descricao": "Não bipado", "qtd": 1},
            {"ean": "ean-sobra", "codigo": "D", "descricao": "Sobra", "qtd": 2},
        ]
        scans = [
            {"ean": "ean-ok", "qtd": 2},
            {"ean": "ean-falta", "qtd": 3},
            {"ean": "ean-sobra", "qtd": 3},
            {"ean": "ean-fora", "qtd": 1},
        ]
        report = generate_report(products, scans)
        by_ean = {row["ean"]: row for row in report}
        self.assertEqual(by_ean["ean-ok"]["status"], "ok")
        self.assertEqual(by_ean["ean-falta"]["status"], "falta")
        self.assertEqual(by_ean["ean-nao"]["status"], "não bipado")
        self.assertEqual(by_ean["ean-sobra"]["status"], "sobra")
        self.assertEqual(by_ean["ean-fora"]["obs"], "fora do banco")

    def test_aggregate_scans_keeps_latest_product_first(self):
        scans = [
            {"ean": "1", "qtd": 1},
            {"ean": "2", "qtd": 1},
            {"ean": "1", "qtd": 2},
        ]
        grouped = aggregate_scans(scans)
        self.assertEqual([row["ean"] for row in grouped], ["1", "2"])
        self.assertEqual(grouped[0]["qtd"], 3)

    def test_search_ignores_accents_and_case(self):
        self.assertIn(normalize_search("NAO BIPADO"), normalize_search("Não bipado"))

    def test_pdf_export_creates_a_pdf_file(self):
        app = object.__new__(AuditoriaApp)
        app.config = {"loja": "LOJA 36 - PARAGOMINAS"}
        app.report = [
            {
                "codigo": "A-1",
                "ean": "7890000000000",
                "descricao": "Produto de teste",
                "qtd_dig": 1,
                "qtd_rms": 1,
                "divergencia": 0,
                "status": "ok",
                "obs": "",
            }
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "relatorio.pdf"
            app.create_pdf(path, app.report)
            self.assertTrue(path.read_bytes().startswith(b"%PDF-"))

    def test_pdf_rows_use_their_report_filter_colors(self):
        from reportlab.lib.colors import HexColor

        statuses = ("sobra", "falta", "ok", "não bipado")
        rows = [{"status": status} for status in statuses]
        app = object.__new__(AuditoriaApp)
        app.config = {"loja": "LOJA 36 - PARAGOMINAS"}
        app.report = rows

        with tempfile.TemporaryDirectory() as directory:
            with (
                patch("reportlab.platypus.TableStyle", side_effect=lambda commands: commands) as make_table_style,
                patch("reportlab.platypus.Table") as table,
                patch("reportlab.platypus.SimpleDocTemplate"),
            ):
                app.create_pdf(Path(directory) / "relatorio.pdf", rows)

        style_commands = make_table_style.call_args.args[0]
        row_backgrounds = {
            command[1][1]: command[3]
            for command in style_commands
            if command[0] == "BACKGROUND" and command[1][0] == 0 and command[2][0] == -1
        }
        table_rows = table.call_args.args[0]
        button_kinds = dict(app_module.REPORT_FILTER_BUTTONS)

        for row_number, status in enumerate(statuses, start=1):
            color = app_module.ui.CORES_BOTAO[button_kinds[status]][1]
            expected_background = HexColor(app_module.ui.mix(color, app_module.ui.BRANCO, 0.9))
            self.assertEqual(row_backgrounds[row_number].hexval(), expected_background.hexval())
            expected_text = HexColor(app_module.ui.mix(color, "#000000", 0.25))
            self.assertEqual(table_rows[row_number][2].style.textColor.hexval(), expected_text.hexval())
            self.assertEqual(table_rows[row_number][6].style.textColor.hexval(), expected_text.hexval())

    def test_print_report_opens_pdf_when_print_verb_is_unavailable(self):
        class NoPrintVerbError(OSError):
            winerror = 1155

        app = object.__new__(AuditoriaApp)
        app.root = object()
        rows = [{"codigo": "A-1"}]
        print_path = app_module.APP_DIR / "relatorio_impressao.pdf"
        with (
            patch.object(app, "_filtered_report", return_value=rows),
            patch.object(app, "create_pdf") as create_pdf,
            patch.object(
                app_module.os,
                "startfile",
                create=True,
                side_effect=[NoPrintVerbError(), None],
            ) as startfile,
            patch.object(app_module.sys, "platform", "win32"),
            patch.object(app_module.messagebox, "showinfo") as showinfo,
            patch.object(app_module.messagebox, "showerror") as showerror,
        ):
            app.print_report()

        create_pdf.assert_called_once_with(print_path, rows)
        self.assertEqual(startfile.call_count, 2)
        self.assertEqual(startfile.call_args_list[0].args, (str(print_path), "print"))
        self.assertEqual(startfile.call_args_list[1].args, (str(print_path),))
        showinfo.assert_called_once()
        showerror.assert_not_called()

    def test_print_report_does_not_hide_other_print_errors(self):
        app = object.__new__(AuditoriaApp)
        app.root = object()
        with (
            patch.object(app, "_filtered_report", return_value=[{"codigo": "A-1"}]),
            patch.object(app, "create_pdf"),
            patch.object(
                app_module.os,
                "startfile",
                create=True,
                side_effect=OSError("Falha de impressão"),
            ) as startfile,
            patch.object(app_module.sys, "platform", "win32"),
            patch.object(app_module.messagebox, "showinfo") as showinfo,
            patch.object(app_module.messagebox, "showerror") as showerror,
        ):
            app.print_report()

        startfile.assert_called_once()
        showinfo.assert_not_called()
        showerror.assert_called_once()


class PersistenceTests(unittest.TestCase):
    def test_corrupt_primary_uses_valid_backup(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            write_json(path, {"loja": "antiga"})
            write_json(path, {"loja": "atual"})
            path.write_text("{quebrado", encoding="utf-8")
            self.assertEqual(read_json(path, {}), {"loja": "antiga"})


if __name__ == "__main__":
    unittest.main()
