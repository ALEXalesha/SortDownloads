"""Законы кнопок: что делает каждая кнопка, галочка и пункт меню окна - и что она
НЕ запускает поиск того, что надо перенести (скан папки и построение плана).

Недочёт 4.2.0 (Алексей, 30.10): «🧹 Очистить» и «🕘 История» обе запускали поиск.
«Очистить» была подключена к построению плана (так она называлась с первой версии:
«очистить загрузки» = показать, что куда поедет), а «История» после закрытия окна
истории всегда строила план заново, даже если ничего не отменяли. С 4.2.1 поиск
запускает только «🔍 Найти»; всё остальное пересобирает план, только если он уже
показан и его входы изменились. Кнопки «Очистить» нет совсем: Алексей 30.10 -
«кнопку очистить убрать, просто её надо было переименовать в найти». Первая сборка
4.2.1 оставила её как «убрать план» - законы ниже стерегут, что её нет ни в одном окне.

Сканер подменяется счётчиком (`ui_qt.build_plan`): от него нужно число вызовов.
Окна сообщений, выбор папки, окна «История» и «Правила» тоже подменены: тесты
не показывают ни одного окна (QT_QPA_PLATFORM=offscreen) и не трогают настоящих
папок - только временную.
"""
import ast
import json
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

from PyQt6.QtWidgets import QApplication, QCheckBox, QDialog, QMessageBox, QPushButton

from sorter import ui_qt, ui_rules, util
from sorter import user_rules as ur

RULES = {
    "categories": {"Медиа": ["клип"], "Документы": ["отчёт"]},
    "type_map": {"Videos": ["mp4"], "Documents": ["pdf"]},
    "managed_folders": ["Медиа", "Документы", "Videos", "Documents",
                        "Others", "Misc"],
    "fallback_category": "Others",
    "fallback_type": "Misc",
}

# Каждая кнопка главного окна и что она обязана делать. Новая кнопка без строки
# здесь роняет `test_every_button_has_a_law` - так закон не пропустит её молча.
FIND = "🔍 Найти"
HISTORY = "🕘 История"
RULES_BTN = "⚙ Правила"
OPEN = "📂"
BROWSE = "Обзор…"
APPLY = "Применить"
MINI = "—"
CLOSE = "✕"
BUTTONS = {FIND, HISTORY, RULES_BTN, OPEN, BROWSE, APPLY, MINI, CLOSE}
CHECKBOXES = {"Перемещать файлы", "Переразложить старое",
              "3D-модели → отдельная папка"}


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def env(app, tmp_path, monkeypatch):
    """Окно на временной папке; все модальные окна и сканер подменены."""
    downloads = tmp_path / "загрузки"
    downloads.mkdir()
    (downloads / "клип.mp4").write_text("x", encoding="utf-8")
    (downloads / "отчёт.pdf").write_text("x", encoding="utf-8")
    other = tmp_path / "другая"
    other.mkdir()
    (other / "клип-2.mp4").write_text("x", encoding="utf-8")
    (tmp_path / "config.json").write_text(
        json.dumps({"downloads_path": str(downloads)}), encoding="utf-8")
    (tmp_path / "rules.json").write_text(
        json.dumps(RULES, ensure_ascii=False), encoding="utf-8")

    seen = {"scans": 0, "msgs": [], "history": 0, "rules": 0,
            "startfile": [], "dir": str(other), "rules_answer": None,
            "undo_in_history": False}
    real_build = ui_qt.build_plan

    def counting_build(*a, **k):
        seen["scans"] += 1
        return real_build(*a, **k)

    monkeypatch.setattr(ui_qt, "build_plan", counting_build)
    monkeypatch.setattr(
        ui_qt.QMessageBox, "question",
        staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes))
    for kind in ("warning", "information", "critical"):
        monkeypatch.setattr(
            ui_qt.QMessageBox, kind,
            staticmethod(lambda parent, title, text, *a, _k=kind, **kw:
                         seen["msgs"].append((_k, title, text))))
    monkeypatch.setattr(
        ui_qt.QFileDialog, "getExistingDirectory",
        staticmethod(lambda *a, **k: seen["dir"]))
    monkeypatch.setattr(ui_qt.os, "startfile",
                        lambda p: seen["startfile"].append(p), raising=False)

    def history_exec(dlg):
        seen["history"] += 1
        if seen["undo_in_history"]:
            dlg.table.selectRow(0)
            dlg._undo_selected()
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(ui_qt.HistoryDialog, "exec", history_exec)

    def rules_exec(dlg):
        seen["rules"] += 1
        answer = seen["rules_answer"]
        if answer is None:
            return QDialog.DialogCode.Rejected
        dlg.edits = ur.add_word(dlg.edits, dlg.config.base, "Медиа", "кино")
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(ui_qt.RulesDialog, "exec", rules_exec)

    win = ui_qt.GlassWindow(tmp_path / "config.json")
    yield win, seen, downloads, other
    win.deleteLater()


def buttons(win, text):
    return [b for b in win.findChildren(QPushButton) if b.text() == text]


def press(win, text, index=0):
    found = buttons(win, text)
    assert found, f"в окне нет кнопки «{text}»"
    found[index].click()


def tick(win, text):
    box = [c for c in win.findChildren(QCheckBox) if c.text() == text]
    assert box, f"в окне нет галочки «{text}»"
    box[0].setChecked(not box[0].isChecked())


def files_in(folder: Path) -> set[str]:
    return {p.name for p in folder.iterdir()}


# --- полнота: у каждой кнопки и галочки окна есть закон ---

def test_every_button_has_a_law(env):
    win, *_ = env
    texts = {b.text() for b in win.findChildren(QPushButton)}
    assert texts == BUTTONS, (
        f"кнопки без закона: {texts - BUTTONS}; пропали: {BUTTONS - texts}")


def test_every_checkbox_has_a_law(env):
    win, *_ = env
    texts = {c.text() for c in win.findChildren(QCheckBox)}
    assert texts == CHECKBOXES, texts


# --- главный закон: только «Найти» ищет; всё прочее в свежем окне - нет ---

@pytest.mark.parametrize("text,index", [
    (HISTORY, 0), (RULES_BTN, 0), (OPEN, 0), (BROWSE, 0),
    (BROWSE, 1), (APPLY, 0), (MINI, 0), (CLOSE, 0)])
def test_no_button_but_find_scans_a_fresh_window(env, text, index):
    win, seen, downloads, _ = env
    before = files_in(downloads)
    press(win, text, index)
    assert seen["scans"] == 0, f"«{text}» запустила поиск того, что переносить"
    assert files_in(downloads) == before, f"«{text}» тронула файлы"


@pytest.mark.parametrize("text", sorted(CHECKBOXES))
def test_no_checkbox_scans_a_fresh_window(env, text):
    win, seen, *_ = env
    tick(win, text)
    assert seen["scans"] == 0, f"галочка «{text}» запустила поиск"


def test_enter_and_focus_loss_in_fields_do_not_scan_a_fresh_window(env):
    win, seen, *_ = env
    win.path_edit.editingFinished.emit()
    win.path_3d_edit.editingFinished.emit()
    assert seen["scans"] == 0


# --- что делает каждая кнопка ---

def test_find_builds_the_plan_once(env):
    win, seen, downloads, _ = env
    press(win, FIND)
    assert seen["scans"] == 1
    assert win.table.rowCount() == 2
    assert win.status.text().startswith("План готов: 2")
    assert files_in(downloads) == {"клип.mp4", "отчёт.pdf"}, "поиск двигал файлы"


def test_there_is_no_clear_button(env):
    """Алексей 30.10: «Очистить» убрать. Ни кнопки с таким словом, ни метода,
    к которому её можно снова подключить."""
    win, *_ = env
    texts = [b.text() for b in win.findChildren(QPushButton)]
    assert not [t for t in texts if "чист" in t.lower()], texts
    assert not hasattr(win, "clear_plan")


def test_find_again_replaces_the_shown_plan(env):
    """План сменяет следующее «Найти» - для этого «Очистить» и не нужна."""
    win, seen, downloads, other = env
    press(win, FIND)
    assert win.table.rowCount() == 2
    (downloads / "отчёт.pdf").unlink()
    press(win, FIND)
    assert seen["scans"] == 2
    assert win.table.rowCount() == 1
    assert win.status.text().startswith("План готов: 1")


def test_history_opens_the_history_and_does_not_scan(env):
    win, seen, *_ = env
    press(win, FIND)
    seen["scans"] = 0
    press(win, HISTORY)
    assert seen["history"] == 1, "окно истории не открылось"
    assert seen["scans"] == 0, "«История» запустила поиск"
    assert win.table.rowCount() == 2, "показанный план пропал"


def test_history_with_an_undo_refreshes_the_shown_plan(env):
    """Отмена вернула файлы - показанный план устарел, его пересобирают один раз."""
    win, seen, downloads, _ = env
    win.move_enabled.setChecked(True)
    press(win, FIND)
    press(win, APPLY)
    assert files_in(downloads) - {".sorter"} == {"Медиа", "Документы"}
    assert win.table.rowCount() == 0
    seen["scans"] = 0
    seen["undo_in_history"] = True
    press(win, HISTORY)
    assert {"клип.mp4", "отчёт.pdf"} <= files_in(downloads), "отмена не прошла"
    assert seen["scans"] == 1
    assert win.table.rowCount() == 2


def test_history_with_an_undo_and_no_plan_does_not_scan(env):
    """Перенос сделан в прошлом запуске; в свежем окне плана нет - отмена в
    «Истории» возвращает файлы, но поиска не запускает."""
    win, seen, downloads, _ = env
    win.move_enabled.setChecked(True)
    press(win, FIND)
    press(win, APPLY)
    fresh = ui_qt.GlassWindow(win.config_path)
    try:
        seen["scans"] = 0
        seen["undo_in_history"] = True
        press(fresh, HISTORY)
        assert {"клип.mp4", "отчёт.pdf"} <= files_in(downloads)
        assert seen["scans"] == 0
        assert fresh.table.rowCount() == 0
    finally:
        fresh.deleteLater()


def test_history_without_a_folder_says_so(env):
    win, seen, *_ = env
    win.path_edit.setText(str(Path(win.config_path).parent / "нет-такой"))
    press(win, HISTORY)
    assert seen["history"] == 0
    assert seen["msgs"][-1][1] == "Папка не найдена"
    assert seen["scans"] == 0


def test_rules_cancel_writes_nothing_and_does_not_scan(env):
    win, seen, *_ = env
    press(win, RULES_BTN)
    assert seen["rules"] == 1
    assert not (Path(win.config_path).parent / "my_rules.json").exists()
    assert seen["scans"] == 0


def test_rules_saved_without_a_plan_do_not_scan(env):
    win, seen, *_ = env
    seen["rules_answer"] = "save"
    press(win, RULES_BTN)
    assert (Path(win.config_path).parent / "my_rules.json").exists()
    assert seen["scans"] == 0


def test_rules_saved_with_a_plan_refresh_it_once(env):
    win, seen, *_ = env
    press(win, FIND)
    seen["scans"] = 0
    seen["rules_answer"] = "save"
    press(win, RULES_BTN)
    assert seen["scans"] == 1


def test_open_folder_opens_it_and_does_not_scan(env):
    win, seen, downloads, _ = env
    press(win, OPEN)
    assert seen["startfile"] == [str(downloads)]
    assert seen["scans"] == 0


def test_browse_sets_the_folder_and_scans_only_a_shown_plan(env):
    win, seen, _, other = env
    press(win, BROWSE, 0)
    assert win.path_edit.text() == str(other)
    assert seen["scans"] == 0
    press(win, FIND)
    seen["scans"] = 0
    seen["dir"] = str(Path(win.config_path).parent / "загрузки")
    press(win, BROWSE, 0)
    assert seen["scans"] == 1, "показанный план не пересобран под новую папку"
    assert win.table.rowCount() == 2


def test_browse_3d_sets_the_path_and_scans_only_a_shown_plan(env):
    win, seen, _, other = env
    press(win, BROWSE, 1)
    assert win.path_3d_edit.text() == str(other)
    assert seen["scans"] == 0
    press(win, FIND)
    seen["scans"] = 0
    seen["dir"] = str(Path(win.config_path).parent)
    press(win, BROWSE, 1)
    assert seen["scans"] == 1


def test_browse_cancelled_changes_nothing(env):
    win, seen, downloads, _ = env
    seen["dir"] = ""
    press(win, FIND)
    seen["scans"] = 0
    press(win, BROWSE, 0)
    press(win, BROWSE, 1)
    assert win.path_edit.text() == str(downloads)
    assert seen["scans"] == 0


def test_apply_without_a_plan_asks_for_find(env):
    win, seen, downloads, _ = env
    win.move_enabled.setChecked(True)
    press(win, APPLY)
    assert seen["scans"] == 0
    assert seen["msgs"][-1][1:] == ("Нет плана", "Сначала нажми «🔍 Найти».")
    assert files_in(downloads) == {"клип.mp4", "отчёт.pdf"}


def test_apply_moves_the_plan_and_refreshes_once(env):
    win, seen, downloads, _ = env
    win.move_enabled.setChecked(True)
    press(win, FIND)
    seen["scans"] = 0
    press(win, APPLY)
    assert seen["scans"] == 1, "после переноса план пересобирается ровно раз"
    assert (downloads / "Медиа" / "Videos" / "клип.mp4").exists()


def test_apply_without_move_box_moves_nothing(env):
    win, seen, downloads, _ = env
    press(win, FIND)
    seen["scans"] = 0
    press(win, APPLY)
    assert seen["msgs"][-1][1] == "Режим показа"
    assert seen["scans"] == 0
    assert files_in(downloads) == {"клип.mp4", "отчёт.pdf"}


def test_minimize_and_close_do_not_scan(env, monkeypatch):
    win, seen, *_ = env
    calls = []
    monkeypatch.setattr(win, "showMinimized", lambda: calls.append("min"))
    win.show()
    press(win, MINI)
    press(win, CLOSE)
    assert not win.isVisible(), "✕ не закрыла окно"
    assert seen["scans"] == 0
    saved = json.loads(Path(win.config_path).read_text(encoding="utf-8"))
    assert saved["downloads_path"] == win.path_edit.text()


# --- галочки и поля: пересобирают только показанный план и только по делу ---

@pytest.mark.parametrize("text", ["Переразложить старое",
                                  "3D-модели → отдельная папка"])
def test_option_box_refreshes_a_shown_plan_once(env, text):
    win, seen, *_ = env
    press(win, FIND)
    seen["scans"] = 0
    tick(win, text)
    assert seen["scans"] == 1


def test_move_box_never_scans(env):
    win, seen, *_ = env
    press(win, FIND)
    seen["scans"] = 0
    tick(win, "Перемещать файлы")
    tick(win, "Перемещать файлы")
    assert seen["scans"] == 0


def test_enter_on_an_unchanged_field_does_not_rescan(env):
    """Enter в поле пути шлёт editingFinished каждый раз, даже без правки."""
    win, seen, *_ = env
    press(win, FIND)
    seen["scans"] = 0
    win.path_edit.editingFinished.emit()
    win.path_3d_edit.editingFinished.emit()
    assert seen["scans"] == 0


def test_a_changed_field_refreshes_a_shown_plan_once(env):
    win, seen, _, other = env
    press(win, FIND)
    seen["scans"] = 0
    win.path_edit.setText(str(other))
    win.path_edit.editingFinished.emit()
    assert seen["scans"] == 1
    assert win.table.rowCount() == 1


def test_a_typed_path_without_a_plan_is_applied_only_after_find(env):
    """Пусть план не показан: набранный путь сам поиск не запускает, а «Применить»
    после «Найти» раскладывает именно набранную папку."""
    win, seen, downloads, other = env
    win.move_enabled.setChecked(True)
    win.path_edit.setText(str(other))
    win.path_edit.editingFinished.emit()
    assert seen["scans"] == 0
    press(win, FIND)
    press(win, APPLY)
    assert (other / "Медиа" / "Videos" / "клип-2.mp4").exists()
    assert files_in(downloads) == {"клип.mp4", "отчёт.pdf"}


# --- пункты меню по правому клику ---

def test_menu_items_write_the_rule_and_refresh_once(env):
    win, seen, *_ = env
    press(win, FIND)
    menu = win.rule_menu(0)
    into = [a for a in menu.actions() if a.text() == "Всегда класть в"][0].menu()
    titles = [a.text() for a in into.actions()]
    assert titles == list(win.config.categories)
    seen["scans"] = 0
    [a for a in into.actions() if a.text() == "Документы"][0].trigger()
    assert seen["scans"] == 1
    assert (Path(win.config_path).parent / "my_rules.json").exists()
    menu = win.rule_menu(0)
    remove = [a for a in menu.actions() if a.text() == "Убрать моё правило"]
    assert remove, "нет пункта «Убрать моё правило» у файла с правилом"
    seen["scans"] = 0
    remove[0].trigger()
    assert seen["scans"] == 1


def test_menu_outside_the_plan_is_none(env):
    win, *_ = env
    assert win.rule_menu(0) is None
    assert win.rule_menu(-1) is None


# --- окна «История» и «Правила»: их кнопки поиск не запускают ---

def test_history_dialog_buttons_do_not_scan(env, monkeypatch):
    win, seen, downloads, _ = env
    win.move_enabled.setChecked(True)
    press(win, FIND)
    press(win, APPLY)
    seen["scans"] = 0
    dlg = ui_qt.HistoryDialog(win.config, win)
    texts = {b.text() for b in dlg.findChildren(QPushButton)}
    assert texts == {"↩ Отменить выбранную", "Закрыть"}
    for b in dlg.findChildren(QPushButton):
        b.click()
    assert seen["scans"] == 0
    assert {"клип.mp4", "отчёт.pdf"} <= files_in(downloads), "отмена не прошла"
    dlg.deleteLater()


def test_rules_dialog_buttons_do_not_scan(env, monkeypatch):
    win, seen, *_ = env
    press(win, FIND)
    seen["scans"] = 0
    monkeypatch.setattr(ui_rules.QInputDialog, "getText",
                        staticmethod(lambda *a, **k: ("Рецепты", True)))
    dlg = ui_rules.RulesDialog(win.config, [m.src.name for m in win.moves], win)
    dlg.word_edit.setText("борщ")
    for b in dlg.findChildren(QPushButton):
        b.click()
    assert seen["scans"] == 0
    dlg.deleteLater()


# --- окно Tkinter (--tk): та же раскладка кнопок ---
#
# `tk.Tk()` требует экрана, поэтому кнопки Tkinter сверяются по исходнику: какой
# метод стоит в command= у кнопки с таким текстом, а методы проверяются на
# объекте без виджетов.

def _tk_commands() -> dict[str, str]:
    src = (Path(ui_qt.__file__).with_name("ui.py")).read_text(encoding="utf-8")
    found = {}
    for node in ast.walk(ast.parse(src)):
        if not isinstance(node, ast.Call):
            continue
        kw = {k.arg: k.value for k in node.keywords}
        if "text" in kw and "command" in kw and isinstance(kw["text"], ast.Constant):
            cmd = kw["command"]
            found[kw["text"].value] = (cmd.attr if isinstance(cmd, ast.Attribute)
                                       else ast.unparse(cmd))
    return found


def test_tk_buttons_do_what_they_say():
    cmds = _tk_commands()
    assert cmds.get("🔍 Найти") == "preview"
    assert not [t for t in cmds if "чист" in t.lower()], f"«Очистить» в Tk: {cmds}"
    assert cmds.get("📂 Открыть") == "open_downloads"
    assert cmds.get("Применить") == "do_apply"
    for box in ("3D-модели → All_3d", "Переразложить старое"):
        assert cmds.get(box) == "refresh_plan", f"галочка «{box}»: {cmds.get(box)}"
    only_find = [t for t, c in cmds.items() if c == "preview"]
    assert only_find == ["🔍 Найти"], f"поиск запускают: {only_find}"


class _Var:
    def __init__(self, v):
        self.v = v

    def get(self):
        return self.v

    def set(self, v):
        self.v = v


class _Tree:
    def __init__(self):
        self.rows = []

    def get_children(self):
        return list(range(len(self.rows)))

    def delete(self, *items):
        self.rows = []

    def insert(self, _parent, _where, values):
        self.rows.append(values)


def _tk_app(tmp_path, monkeypatch, seen):
    from sorter import ui as tk_ui
    from sorter.config import Config
    downloads = tmp_path / "загрузки"
    downloads.mkdir()
    (downloads / "клип.mp4").write_text("x", encoding="utf-8")
    (tmp_path / "config.json").write_text(
        json.dumps({"downloads_path": str(downloads)}), encoding="utf-8")
    (tmp_path / "rules.json").write_text(
        json.dumps(RULES, ensure_ascii=False), encoding="utf-8")
    real_build = tk_ui.build_plan

    def counting(*a, **k):
        seen["scans"] += 1
        return real_build(*a, **k)

    monkeypatch.setattr(tk_ui, "build_plan", counting)
    app = tk_ui.SorterApp.__new__(tk_ui.SorterApp)
    app.config_path = tmp_path / "config.json"
    app.config = Config.load(app.config_path)
    app.moves = []
    app.plan_state = util.PLAN_NOT_BUILT
    app.unread_tail = ""
    app.tree = _Tree()
    app.status = _Var("")
    app.to_3d = _Var(False)
    app.resort = _Var(False)
    app.move_enabled = _Var(False)
    app.unread_tip = type("Tip", (), {"set": lambda self, t: None})()
    return app


def test_tk_options_do_not_scan_without_a_plan(tmp_path, monkeypatch):
    seen = {"scans": 0}
    app = _tk_app(tmp_path, monkeypatch, seen)
    assert not hasattr(app, "clear_plan"), "в Tk снова есть «Очистить»"
    app.refresh_plan()
    assert seen["scans"] == 0
    app.preview()
    assert seen["scans"] == 1 and len(app.tree.rows) == 1
    app.refresh_plan()
    assert seen["scans"] == 2, "галочка не пересобрала показанный план"


def test_tk_status_line_names_find(tmp_path):
    src = (Path(ui_qt.__file__).with_name("ui.py")).read_text(encoding="utf-8")
    assert "Нажми «🔍 Найти», чтобы построить план." in src


def test_no_message_tells_to_press_clear_to_build_a_plan():
    """Совет «нажми «Очистить»» врёт: такой кнопки нет, план строит «Найти»."""
    for state in (util.PLAN_NOT_BUILT, util.PLAN_NO_FOLDER, util.PLAN_EMPTY):
        title, text = util.nothing_to_apply(state)
        assert "Очистить" not in text
    assert util.nothing_to_apply(util.PLAN_NOT_BUILT) == (
        "Нет плана", "Сначала нажми «🔍 Найти».")
