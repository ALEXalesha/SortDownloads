"""Remember и work_areas на поддельном окне: без Tk, без экрана, без настоящих файлов.

Настоящее окно Tk в CI не поднимается (нет экрана), и ветки окна постоянного размера,
развёрнутого окна и записи без ключа оставались непроверенными (покрытие модуля 79 %
на 4.2.1). Законы:

- окну постоянного размера (opts=None) задаётся только место, размер - никогда;
- сохранённое «развёрнуто» разворачивает окно, а отказ системы развернуть - не падение;
- чужое событие <Configure>, развёрнутое окно и непонятная геометрия не портят
  запомненное обычное место;
- нечего записать - файла нет; без ключа файл - само место; запись не удалась - False;
- без системного списка мониторов - размер экрана от Tk, без окна - пустой список.
"""
import ctypes
import json

import pytest

from sorter import tk_window_state as ws

OPTS = {"width": 760, "height": 520, "minWidth": 620, "minHeight": 420}
AREA = {"x": 0, "y": 0, "width": 1920, "height": 1040}


class FakeRoot:
    def __init__(self, req=(300, 200), state="normal", geom="300x200+10+20",
                 zoom_fails=False):
        self.req = req
        self._state = state
        self.geom = geom
        self.zoom_fails = zoom_fails
        self.geometry_calls = []
        self.binds = []

    def update_idletasks(self):
        pass

    def winfo_reqwidth(self):
        return self.req[0]

    def winfo_reqheight(self):
        return self.req[1]

    def winfo_screenwidth(self):
        return 1280

    def winfo_screenheight(self):
        return 720

    def geometry(self, text):
        self.geometry_calls.append(text)

    def state(self, value=None):
        if value is None:
            return self._state
        if self.zoom_fails:
            raise RuntimeError("не Windows")
        self._state = value

    def bind(self, *a, **k):
        self.binds.append(a)

    def wm_geometry(self):
        return self.geom


class Event:
    def __init__(self, widget):
        self.widget = widget


@pytest.fixture
def one_screen(monkeypatch):
    monkeypatch.setattr(ws, "work_areas", lambda root=None: [AREA])


def test_fixed_window_gets_only_a_place_never_a_size(tmp_path, one_screen):
    f = tmp_path / "window.json"
    f.write_text(json.dumps({"x": 100, "y": 50, "width": 9999, "height": 9999,
                             "maximized": True}), encoding="utf-8")
    root = FakeRoot(req=(300, 200))
    ws.Remember(root, f)
    assert root.geometry_calls == ["+100+50"]
    assert root.state() == "normal", "постоянное окно развернулось"


def test_fixed_window_without_a_file_is_centred_without_a_size(tmp_path, one_screen):
    root = FakeRoot(req=(300, 200))
    ws.Remember(root, tmp_path / "нет.json")
    assert root.geometry_calls == ["+810+420"]


def test_fixed_window_without_screens_is_left_alone(tmp_path, monkeypatch):
    monkeypatch.setattr(ws, "work_areas", lambda root=None: [])
    root = FakeRoot(req=(300, 200))
    ws.Remember(root, tmp_path / "нет.json")
    assert root.geometry_calls == []


def test_resizable_window_gets_size_and_place(tmp_path, one_screen):
    f = tmp_path / "window.json"
    f.write_text(json.dumps({"x": 100, "y": 50, "width": 800, "height": 600}), encoding="utf-8")
    root = FakeRoot()
    ws.Remember(root, f, OPTS)
    assert root.geometry_calls == ["800x600+100+50"]


def test_saved_maximized_window_opens_maximized(tmp_path, one_screen):
    f = tmp_path / "window.json"
    f.write_text(json.dumps({"x": 100, "y": 50, "width": 800, "height": 600,
                             "maximized": True}), encoding="utf-8")
    root = FakeRoot()
    ws.Remember(root, f, OPTS)
    assert root.state() == "zoomed"


def test_system_refusing_to_maximize_is_not_a_crash(tmp_path, one_screen):
    f = tmp_path / "window.json"
    f.write_text(json.dumps({"width": 800, "height": 600, "maximized": True}), encoding="utf-8")
    root = FakeRoot(zoom_fails=True)
    ws.Remember(root, f, OPTS)
    assert root.state() == "normal"


def test_other_widgets_and_maximized_state_do_not_overwrite_the_normal_place(tmp_path, one_screen):
    root = FakeRoot(geom="700x480+40+60")
    r = ws.Remember(root, tmp_path / "window.json", OPTS)
    r._track(Event(root))
    assert r.normal == {"x": 40, "y": 60, "width": 700, "height": 480}
    root.geom = "100x100+1+1"
    r._track(Event(object()))
    assert r.normal["x"] == 40, "событие чужого виджета переписало место"
    root._state = "zoomed"
    r._track(Event(root))
    assert r.normal["x"] == 40, "развёрнутая геометрия записалась как обычная"
    root._state = "normal"
    root.geom = "мусор"
    r._track(Event(root))
    assert r.normal["x"] == 40, "непонятная геометрия стёрла место"


def test_nothing_known_nothing_written(tmp_path, one_screen):
    f = tmp_path / "window.json"
    root = FakeRoot(geom="мусор")
    r = ws.Remember(root, f, OPTS)
    assert r.save() is False
    assert not f.exists()


def test_without_a_key_the_file_is_the_place_itself(tmp_path, one_screen):
    f = tmp_path / "window.json"
    root = FakeRoot(geom="700x480+40+60")
    r = ws.Remember(root, f, OPTS)
    assert r.save() is True
    assert json.loads(f.read_text(encoding="utf-8")) == {
        "x": 40, "y": 60, "width": 700, "height": 480, "maximized": False}


def test_maximized_on_close_is_written_with_the_normal_place(tmp_path, one_screen):
    f = tmp_path / "window.json"
    root = FakeRoot(geom="700x480+40+60")
    r = ws.Remember(root, f, OPTS, key="tk")
    r._track()
    root._state = "zoomed"
    root.geom = "1920x1040+0+0"
    assert r.save() is True
    assert json.loads(f.read_text(encoding="utf-8"))["tk"] == {
        "x": 40, "y": 60, "width": 700, "height": 480, "maximized": True}


def test_failed_write_says_false(tmp_path):
    blocker = tmp_path / "файл"
    blocker.write_text("x", encoding="utf-8")
    assert ws.save(blocker / "window.json", {"x": 1}) is False


def test_geometry_without_place_and_screens_is_just_the_size():
    assert ws.geometry_text({"width": 300, "height": 200}, []) == "300x200"


def test_without_the_monitor_list_tk_screen_size_is_used(monkeypatch):
    monkeypatch.setattr(ctypes, "windll", object(), raising=False)
    assert ws.work_areas(FakeRoot()) == [{"x": 0, "y": 0, "width": 1280, "height": 720}]
    assert ws.work_areas() == []


def test_off_windows_tk_screen_size_is_used(monkeypatch):
    monkeypatch.setattr(ws.sys, "platform", "linux")
    assert ws.work_areas(FakeRoot()) == [{"x": 0, "y": 0, "width": 1280, "height": 720}]
