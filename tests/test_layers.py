"""Layer system: moving elements, the active layer and layer visibility."""

from __future__ import annotations

from PyQt6.QtCore import QPoint, QPointF, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from bimap.models.keypoint import Keypoint
from bimap.models.layer import Layer
from bimap.models.project import Project


def _window(*names: str):
    from bimap.ui.main_window import MainWindow

    w = MainWindow()
    w._project.layers.extend(Layer(name=n) for n in names)
    w._refresh_all()
    return w


def _layer_row(w, name: str):
    tree = w._layers_panel._tree
    return next(tree.topLevelItem(i) for i in range(tree.topLevelItemCount())
                if tree.topLevelItem(i).data(0, Qt.ItemDataRole.UserRole)[1] == name)


def _click(w, item, dx: int) -> None:
    tree = w._layers_panel._tree
    rect = tree.visualItemRect(item)
    QTest.mouseClick(tree.viewport(), Qt.MouseButton.LeftButton,
                     pos=QPoint(rect.left() + dx, rect.center().y()))
    QApplication.processEvents()


def test_project_completes_missing_layers() -> None:
    project = Project(layers=[], keypoints=[Keypoint(lat=0, lon=0, layer="Imported")])
    assert [layer.name for layer in project.layers] == ["Default", "Imported"]
    project.active_layer = "Gone"
    assert project.current_layer == "Default"


def test_drop_moves_the_element_without_letting_qt_delete_the_row(qapp) -> None:
    w = _window("Extra")
    kp = Keypoint(lat=1, lon=1)
    w._project.keypoints.append(kp)
    w._refresh_all()
    tree = w._layers_panel._tree
    tree.setCurrentItem(_layer_row(w, "Default").child(0))
    target = QPointF(tree.visualItemRect(_layer_row(w, "Extra")).center())

    class Drop:
        action = Qt.DropAction.MoveAction

        def position(self):
            return target

        def setDropAction(self, action):
            self.action = action

        def accept(self):
            pass

    drop = Drop()
    tree.dropEvent(drop)
    QApplication.processEvents()

    assert drop.action == Qt.DropAction.IgnoreAction
    assert w._project.keypoints[0].layer == "Extra"
    assert _layer_row(w, "Extra").childCount() == 1
    w._undo_stack.undo()
    assert w._project.keypoints[0].layer == "Default"


def test_several_elements_move_in_one_undo_step(qapp) -> None:
    w = _window("Extra")
    w._project.keypoints += [Keypoint(lat=1, lon=1), Keypoint(lat=2, lon=2)]
    items = [("keypoint", str(k.id)) for k in w._project.keypoints]
    w._on_elements_layer_changed(items, "Extra")
    assert [k.layer for k in w._project.keypoints] == ["Extra", "Extra"]
    w._undo_stack.undo()
    assert [k.layer for k in w._project.keypoints] == ["Default", "Default"]


def test_clicking_a_layer_activates_it_but_its_checkbox_does_not(qapp) -> None:
    w = _window("Extra")
    w.show()
    QApplication.processEvents()

    _click(w, _layer_row(w, "Extra"), 8)                 # checkbox
    assert not w._project.layer_visible("Extra")
    assert w._project.current_layer == "Default"

    _click(w, _layer_row(w, "Extra"), 60)                # name
    assert w._project.current_layer == "Extra"
    assert w._project.layer_visible("Extra")             # activating shows it
    assert _layer_row(w, "Extra").text(0).startswith("✏")
    w.hide()


def test_new_elements_go_to_the_active_layer(qapp) -> None:
    w = _window("Extra")
    w._on_active_layer_requested("Extra")
    w._on_draw_finished("keypoint", Keypoint(lat=1, lon=1))
    w._on_add_annotation_at("text_box", 1.0, 1.0)
    assert w._project.keypoints[0].layer == "Extra"
    assert w._project.annotations[0].layer == "Extra"


def test_drawing_on_a_hidden_layer_shows_it_in_one_undo_step(qapp) -> None:
    w = _window("Extra")
    w._on_active_layer_requested("Extra")
    w._on_layer_visibility_changed("Extra", False)
    w._on_draw_finished("keypoint", Keypoint(lat=1, lon=1))
    assert w._project.is_shown(w._project.keypoints[0])
    w._undo_stack.undo()
    assert not w._project.keypoints and not w._project.layer_visible("Extra")


def test_hiding_a_layer_keeps_element_checkboxes(qapp) -> None:
    w = _window()
    w._project.keypoints += [Keypoint(lat=1, lon=1), Keypoint(lat=2, lon=2, visible=False)]
    w._on_layer_visibility_changed("Default", False)
    assert not any(w._project.is_shown(k) for k in w._project.keypoints)
    w._on_layer_visibility_changed("Default", True)
    assert [k.visible for k in w._project.keypoints] == [True, False]


def test_showing_a_layer_hidden_by_an_older_version_restores_it(qapp) -> None:
    w = _window()
    w._project.layers[0].visible = False
    w._project.keypoints.append(Keypoint(lat=1, lon=1, visible=False))
    w._on_layer_visibility_changed("Default", True)
    assert w._project.is_shown(w._project.keypoints[0])


def test_rename_and_remove_follow_the_active_layer(qapp, monkeypatch) -> None:
    from PyQt6.QtWidgets import QInputDialog

    w = _window("Extra")
    w._project.keypoints.append(Keypoint(lat=1, lon=1, layer="Extra"))
    w._on_active_layer_requested("Extra")
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("Water", True))
    w._on_layer_rename_requested("Extra")
    assert (w._project.current_layer, w._project.keypoints[0].layer) == ("Water", "Water")
    w._on_layer_remove_requested("Water")
    assert (w._project.current_layer, w._project.keypoints[0].layer) == ("Default", "Default")
    w._undo_stack.undo()
    assert w._project.current_layer == "Water"
