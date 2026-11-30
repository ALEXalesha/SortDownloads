"""Мутанты на законы места окна Tkinter (tests/test_tk_window_state_fake.py), 4.2.1.

Тот же механизм, что у tools/mutate_buttons.py: заплатка в одном месте, прогон
законов, возврат файла копией. Каждый мутант обязан покраснеть.

Запуск из корня репозитория:  python tools/mutate_window_state.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mutate_buttons as mb  # noqa: E402

F = "sorter/tk_window_state.py"
MUTANTS = [
    ("постоянному окну задаётся размер", F,
     "        if not fixed:\n            root.geometry(text)",
     "        if True:\n            root.geometry(text)"),
    ("постоянное окно берёт размер из файла", F,
     '                saved = {**saved, "width": w, "height": h, "maximized": False}',
     '                saved = {**saved, "maximized": False}'),
    ("сохранённое «развёрнуто» не разворачивает", F,
     '                root.state("zoomed")',
     '                pass'),
    ("отказ развернуть роняет окно", F,
     "            except Exception:  # noqa: BLE001 - не Windows: остаётся обычным\n                pass",
     "            except ZeroDivisionError:\n                pass"),
    ("чужое событие переписывает место", F,
     "        if event is not None and event.widget is not self.root:\n            return",
     "        if False:\n            return"),
    ("развёрнутая геометрия пишется как обычная", F,
     '        if self.root.state() == "normal":',
     '        if True:'),
    ("нечего записать - а файл пишется", F,
     "        if self.normal is None:\n            return False",
     "        if self.normal is None:\n            self.normal = {}"),
    ("без ключа место кладётся под пустой ключ", F,
     "        if self.key:\n            data = load(self.path)",
     "        if True:\n            data = load(self.path)"),
    ("сбой записи - исключение", F,
     "    except OSError:\n        return False\n",
     "    except ZeroDivisionError:\n        return False\n"),
    ("без экранов окно ставится в 0,0", F,
     '    else:\n        return f"{w}x{h}"',
     '    else:\n        x, y = 0, 0'),
    ("без списка мониторов - падение", F,
     "        except (OSError, AttributeError, ValueError):\n            pass",
     "        except (OSError, ValueError):\n            pass"),
    ("без списка мониторов - пустой экран", F,
     '        return [{"x": 0, "y": 0, "width": root.winfo_screenwidth(), "height": root.winfo_screenheight()}]',
     '        return []'),
]

if __name__ == "__main__":
    mb.MUTANTS = MUTANTS
    mb.TEST = "tests/test_tk_window_state_fake.py"
    sys.exit(mb.main())
