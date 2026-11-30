"""Мутанты на законы кнопок (tests/test_buttons.py), 4.2.1.

Каждый мутант - заплатка в одном файле, которая возвращает старый недочёт или
ломает новое поведение. Закон обязан покраснеть на каждом. Файл перед мутантом
копируется во временную папку и возвращается КОПИЕЙ (не git checkout: тот снёс
бы несохранённую правку рядом).

Запуск из корня репозитория:  python tools/mutate_buttons.py
Итог: «мутанты N/N» и код 0, если все пойманы.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEST = "tests/test_buttons.py"

MUTANTS = [
    ("«Очистить» вернулась и ищет", "sorter/ui_qt.py",
     "        row.addWidget(history_btn)\n",
     "        clean_btn = QPushButton(\"🧹 Очистить\")\n"
     "        clean_btn.clicked.connect(lambda _=False: self.preview())\n"
     "        row.addWidget(clean_btn)\n"
     "        row.addWidget(history_btn)\n"),
    ("«Очистить» вернулась и ничего не делает", "sorter/ui_qt.py",
     "        row.addWidget(history_btn)\n",
     "        row.addWidget(QPushButton(\"Очистить\"))\n"
     "        row.addWidget(history_btn)\n"),
    ("вернулся метод «Очистить»", "sorter/ui_qt.py",
     "    def refresh_plan(self, force: bool = False) -> None:",
     "    def clear_plan(self) -> None:\n        self.table.setRowCount(0)\n\n"
     "    def refresh_plan(self, force: bool = False) -> None:"),
    ("«История» ищет после каждого закрытия", "sorter/ui_qt.py",
     "        if dlg.undone:\n            self.refresh_plan(force=True)",
     "        self.preview()"),
    ("обновление плана без плана", "sorter/ui_qt.py",
     "        if not self.plan_shown():\n            return\n",
     "        if False:\n            return\n"),
    ("обновление при тех же входах", "sorter/ui_qt.py",
     "if force or self._planned_for != self._plan_key():",
     "if True:"),
    ("отмена в истории не отмечается", "sorter/ui_qt.py",
     "        self.undone = True\n        if notes:",
     "        if notes:"),
    ("сохранённые правила не обновляют план", "sorter/ui_qt.py",
     "        self.refresh_plan(force=True)\n        return True",
     "        self.refresh_plan()\n        return True"),
    ("повторное «Найти» не строит план заново", "sorter/ui_qt.py",
     "find_btn.clicked.connect(lambda _=False: self.preview())",
     "find_btn.clicked.connect(lambda _=False: self.refresh_plan())"),
    ("«Обзор…» ищет в свежем окне", "sorter/ui_qt.py",
     "            self.path_edit.setText(d)\n            self.refresh_plan()",
     "            self.path_edit.setText(d)\n            self.preview()"),
    ("Enter в поле ищет", "sorter/ui_qt.py",
     "self.path_edit.editingFinished.connect(self.refresh_plan)",
     "self.path_edit.editingFinished.connect(self.preview)"),
    ("галочка ищет", "sorter/ui_qt.py",
     "self.resort.stateChanged.connect(lambda _: self.refresh_plan())",
     "self.resort.stateChanged.connect(lambda _: self.preview())"),
    ("Tk: «Очистить» вернулась", "sorter/ui.py",
     'ttk.Button(top, text="🔍 Найти", command=self.preview)',
     'ttk.Button(top, text="🧹 Очистить", command=self.refresh_plan).pack(side="right")\n'
     '        ttk.Button(top, text="🔍 Найти", command=self.preview)'),
    ("Tk: галочка ищет", "sorter/ui.py",
     "variable=self.to_3d, command=self.refresh_plan,",
     "variable=self.to_3d, command=self.preview,"),
    ("Tk: обновление без плана", "sorter/ui.py",
     "        if self.plan_state != PLAN_NOT_BUILT:\n            self.preview()",
     "        if True:\n            self.preview()"),
    ("Tk: вернулся метод «Очистить»", "sorter/ui.py",
     "    def refresh_plan(self):",
     "    def clear_plan(self):\n        self.moves = []\n\n    def refresh_plan(self):"),
    ("совет снова «Очистить»", "sorter/util.py",
     'f"Сначала нажми «{FIND_BUTTON}»."',
     '"Сначала нажми «Очистить»."'),
]


def run_tests() -> int:
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", TEST],
        cwd=ROOT, env=env, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL).returncode


def main() -> int:
    backup_dir = Path(tempfile.mkdtemp(prefix="mutate-buttons-"))
    killed = 0
    for name, rel, old, new in MUTANTS:
        path = ROOT / rel
        raw = path.read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        text = raw.replace("\r\n", "\n")
        if text.count(old) != 1:
            print(f"  ?? {name}: место не найдено ({text.count(old)})")
            continue
        backup = backup_dir / (rel.replace("/", "_") + ".orig")
        shutil.copy2(path, backup)
        try:
            mutated = text.replace(old, new)
            if crlf:
                mutated = mutated.replace("\n", "\r\n")
            path.write_bytes(mutated.encode("utf-8"))
            code = run_tests()
        finally:
            shutil.copy2(backup, path)
        caught = code != 0
        killed += caught
        print(f"  {'пойман ' if caught else 'ВЫЖИЛ  '} {name}")
    total = len(MUTANTS)
    print(f"мутанты {killed}/{total}")
    return 0 if killed == total else 1


if __name__ == "__main__":
    sys.exit(main())
