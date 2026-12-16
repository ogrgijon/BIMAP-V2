"""
Interaction handler — translates mouse/keyboard events into map actions.
"""

from __future__ import annotations

import math
from enum import StrEnum
from typing import TYPE_CHECKING, Any
from uuid import UUID

from PyQt6.QtCore import QObject, QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPen,
    QPolygonF,
)
from PyQt6.QtWidgets import QApplication, QToolTip

from bimap.i18n import t
from bimap.models.annotation import Annotation, AnnotationType, AnnotationStyle, CanvasPosition
from bimap.models.keypoint import InfoCard, Keypoint
from bimap.models.zone import LatLon, Zone, ZoneType

if TYPE_CHECKING:
    from bimap.ui.map_canvas.tile_widget import TileWidget


class ToolMode(StrEnum):
    SELECT = "select"
    PAN = "pan"
    DRAW_POLYGON = "draw_polygon"
    DRAW_LINE = "draw_line"
    DRAW_POLYLINE = "draw_polyline"
    DRAW_RECTANGLE = "draw_rectangle"
    DRAW_CIRCLE = "draw_circle"
    DRAW_KEYPOINT = "draw_keypoint"
    DRAW_TEXT = "draw_text"
    MAGIC_WAND = "magic_wand"
    MOVE_ELEMENT = "move_element"
    MOVE_LABEL = "move_label"
    EDIT_VERTICES = "edit_vertices"
    ROTATE_ELEMENT = "rotate_element"
    MEASURE = "measure"
    DIMENSION = "dimension"
    IDENTIFY = "identify"


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in metres between two lat/lon points (Haversine)."""
    R = 6_371_000.0
    φ1, φ2 = math.radians(lat1), math.radians(lat2)
    Δφ = math.radians(lat2 - lat1)
    Δλ = math.radians(lon2 - lon1)
    a = math.sin(Δφ / 2) ** 2 + math.cos(φ1) * math.cos(φ2) * math.sin(Δλ / 2) ** 2
    return 2 * R * math.asin(math.sqrt(min(1.0, a)))


def _bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Initial compass bearing in degrees (0–360, 0=N, 90=E) from point 1 to point 2."""
    φ1, φ2 = math.radians(lat1), math.radians(lat2)
    Δλ = math.radians(lon2 - lon1)
    x = math.sin(Δλ) * math.cos(φ2)
    y = math.cos(φ1) * math.sin(φ2) - math.sin(φ1) * math.cos(φ2) * math.cos(Δλ)
    return (math.degrees(math.atan2(x, y)) + 360) % 360


def _bearing_label(deg: float) -> str:
    """Return a compact bearing string like '045° NE'."""
    dirs = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    idx = round(deg / 45) % 8
    return f"{deg:.0f}° {dirs[idx]}"


def _format_distance_m(distance: float) -> str:
    """Format local dimensions in metres and larger dimensions in kilometres."""
    if distance < 1000:
        return f"{distance:.0f} m"
    if distance < 10_000:
        return f"{distance / 1000:.2f} km"
    return f"{distance / 1000:.1f} km"


def _spherical_area_m2(latlon: list[tuple[float, float]]) -> float:
    """Approximate polygon area in m² using the spherical excess formula."""
    if len(latlon) < 3:
        return 0.0
    R = 6_371_000.0
    n = len(latlon)
    total = 0.0
    for i in range(n):
        lat1, lon1 = latlon[i]
        lat2, lon2 = latlon[(i + 1) % n]
        total += math.radians(lon2 - lon1) * (2 + math.sin(math.radians(lat1)) + math.sin(math.radians(lat2)))
    return abs(total) * R * R / 2.0


class InteractionHandler(QObject):
    """Manages drawing state and emits signals when elements are created."""

    request_repaint = pyqtSignal()
    identify_requested = pyqtSignal(float, float)     # lat, lon of the click
    identify_feature_requested = pyqtSignal(str, int)  # source_id, row index of a data-layer point
    draw_finished = pyqtSignal(str, object)           # element_type, model_object
    element_selected = pyqtSignal(str, str)           # element_type, id string
    multi_select_finished = pyqtSignal(list)          # list[(etype, eid)]
    selection_box_finished = pyqtSignal(list)
    element_move_dropped = pyqtSignal(str, str, float, float)  # etype, eid, lat, lon
    zone_vertices_changed = pyqtSignal(str, object)  # zone_id, replacement coordinates
    open_extension_requested = pyqtSignal(str, str)   # element_type, element_id
    open_form_requested = pyqtSignal(str, str)        # element_type, element_id
    element_rotated = pyqtSignal(str, str, float)     # etype, eid, new_degrees
    label_dragged = pyqtSignal(float, float)          # live offset_x, offset_y
    label_moved = pyqtSignal(str, float, float)       # zone_id, offset_x, offset_y

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._tool: ToolMode = ToolMode.PAN
        # In-progress polygon vertices (canvas-pixel QPointF list)
        self._polygon_pts: list[QPointF] = []
        # Rectangle drag state
        self._rect_start: QPointF | None = None
        self._rect_end: QPointF | None = None
        self._line_start: QPointF | None = None
        self._line_end: QPointF | None = None
        # Circle drag state
        self._circle_center: QPointF | None = None
        self._circle_edge: QPointF | None = None
        # Current mouse position
        self._mouse_pos: QPointF = QPointF(0, 0)
        # Currently selected element
        self._selected_type: str | None = None
        self._selected_id: str | None = None
        # Magic-wand lasso state
        self._lasso_pts: list[QPointF] = []
        self._lasso_active: bool = False
        self._multi_selected: list[tuple[str, str]] = []
        self._lasso_zone: "Zone | None" = None  # polygon built from last lasso
        self._select_rect_start: QPointF | None = None
        self._select_rect_end: QPointF | None = None
        # Move-element state
        self._move_element_type: str | None = None
        self._move_element_id: str | None = None
        self._move_dragging = False
        # Precision-move preview pixel (set by arrow-key nudge, cleared on mouse move)
        self._move_preview_px: QPointF | None = None
        self._vertex_edit_zone_id: str | None = None
        self._vertex_drag_index: int | None = None
        self._vertex_drag_start_px: QPointF | None = None
        self._vertex_drag_px: QPointF | None = None
        self._vertex_selected_index: int | None = None
        # Move-label state
        self._label_zone: "Zone | None" = None
        self._label_drag_start: QPointF | None = None
        self._label_origin: tuple[float, float] = (0.0, 0.0)
        # Rotate-element state
        self._rotate_element_type: str | None = None
        self._rotate_element_id: str | None = None
        self._rotate_center_latlon: tuple[float, float] | None = None
        self._rotate_current_deg: float = 0.0
        # Drag-to-rotate tracking
        self._rotate_dragging: bool = False
        self._rotate_drag_start_angle: float = 0.0  # angle of mouse at drag start (degrees)
        self._rotate_drag_start_deg: float = 0.0    # element angle at drag start
        # Measurement tool state
        self._measure_pts: list[QPointF] = []
        self._measure_latlon: list[tuple[float, float]] = []
        # Hover tooltip state
        self._hover_timer = QTimer(self)
        self._hover_timer.setSingleShot(True)
        self._hover_timer.timeout.connect(self._on_hover_timeout)
        self._hover_pos: QPointF | None = None
        self._hover_canvas: "TileWidget | None" = None
        # Identify tool: delayed single click (so a double click can win)
        self._pending_viewer_id: str | None = None
        self._click_timer = QTimer(self)
        self._click_timer.setSingleShot(True)
        self._click_timer.timeout.connect(self._fire_pending_viewer)

    def _fire_pending_viewer(self) -> None:
        eid, self._pending_viewer_id = self._pending_viewer_id, None
        if eid:
            QToolTip.hideText()
            self.open_extension_requested.emit("keypoint", eid)

    @property
    def tool(self) -> ToolMode:
        return self._tool

    @property
    def selected_type(self) -> str | None:
        return self._selected_type

    @property
    def selected_id(self) -> str | None:
        return self._selected_id

    def set_selected(self, element_type: str, element_id: str) -> None:
        """Programmatically select an element and request a repaint."""
        self._multi_selected.clear()
        self._selected_type = element_type
        self._selected_id = element_id
        self.request_repaint.emit()

    def set_multi_selected(self, items: list[tuple[str, str]]) -> None:
        """Set the elements highlighted as a multi-selection."""
        self._multi_selected = list(items)
        self._selected_type = None
        self._selected_id = None
        self.request_repaint.emit()

    def _finish_polyline(self, canvas: "TileWidget") -> None:
        if len(self._polygon_pts) < 2:
            return
        coords = [LatLon(lat=canvas.px_to_lat_lon(p.x(), p.y())[0],
                         lon=canvas.px_to_lat_lon(p.x(), p.y())[1]) for p in self._polygon_pts]
        self._polygon_pts.clear()
        zone = Zone(zone_type=ZoneType.LINE, coordinates=coords, name=t("New Polyline"))
        zone.label.text = zone.name
        self.draw_finished.emit("zone", zone)
        self.request_repaint.emit()

    def set_tool(self, mode: ToolMode) -> None:
        self._tool = mode
        self._reset_draw_state()

    def pan_by(self, delta: QPointF, mouse_pos: QPointF) -> None:
        """Shift the in-progress screen-pixel geometry after the map moved."""
        for pts in (self._polygon_pts, self._lasso_pts, self._measure_pts):
            pts[:] = [p + delta for p in pts]
        for name in (
            "_rect_start", "_rect_end", "_line_start", "_line_end",
            "_circle_center", "_circle_edge",
            "_select_rect_start", "_select_rect_end",
            "_vertex_drag_start_px", "_vertex_drag_px",
            "_move_preview_px", "_label_drag_start",
        ):
            point = getattr(self, name)
            if point is not None:
                setattr(self, name, point + delta)
        self._mouse_pos = mouse_pos

    def set_vertex_edit_zone(self, zone_id: str) -> None:
        self._vertex_edit_zone_id = zone_id
        self._vertex_drag_index = None
        self._vertex_drag_start_px = None
        self._vertex_drag_px = None
        self._vertex_selected_index = None
        self.request_repaint.emit()

    @property
    def multi_selected(self) -> list[tuple[str, str]]:
        return self._multi_selected

    def start_move_label(self, zone: "Zone") -> None:
        """Enter label mode: drag with the left button to move *zone*'s label."""
        self.set_tool(ToolMode.MOVE_LABEL)
        self._label_zone = zone

    def _drag_label(self, pos: QPointF) -> None:
        """Preview the offset while dragging (restored unless the drag is committed)."""
        label = self._label_zone.label
        delta = pos - self._label_drag_start
        label.offset_x = round(self._label_origin[0] + delta.x(), 1)
        label.offset_y = round(self._label_origin[1] + delta.y(), 1)
        self.label_dragged.emit(label.offset_x, label.offset_y)
        self.request_repaint.emit()

    def _finish_label_drag(self, pos: QPointF) -> None:
        self._drag_label(pos)
        label = self._label_zone.label
        moved = (label.offset_x, label.offset_y)
        self._cancel_label_drag()   # the undo command applies the change
        if moved != self._label_origin:
            self.label_moved.emit(str(self._label_zone.id), *moved)

    def _cancel_label_drag(self) -> None:
        if self._label_drag_start is not None and self._label_zone is not None:
            self._label_zone.label.offset_x, self._label_zone.label.offset_y = self._label_origin
            self._label_drag_start = None

    def _reset_draw_state(self) -> None:
        self._cancel_label_drag()
        self._label_zone = None
        self._polygon_pts.clear()
        self._rect_start = None
        self._rect_end = None
        self._line_start = None
        self._line_end = None
        self._circle_center = None
        self._circle_edge = None
        self._lasso_pts.clear()
        self._lasso_active = False
        self._lasso_zone = None
        self._select_rect_start = None
        self._select_rect_end = None
        self._move_element_type = None
        self._move_element_id = None
        self._move_dragging = False
        self._move_preview_px = None
        self._vertex_edit_zone_id = None
        self._vertex_drag_index = None
        self._vertex_drag_start_px = None
        self._vertex_drag_px = None
        self._vertex_selected_index = None
        self._rotate_element_type = None
        self._rotate_element_id = None
        self._rotate_center_latlon = None
        self._rotate_current_deg = 0.0
        self._rotate_dragging = False
        self._measure_pts.clear()
        self._measure_latlon.clear()
        self.request_repaint.emit()

    # ── Mouse events ───────────────────────────────────────────────────────────

    def mouse_press(self, event: QMouseEvent, canvas: "TileWidget") -> None:
        pos = event.position()
        btn = event.button()
        if btn != Qt.MouseButton.LeftButton:
            return

        match self._tool:
            case ToolMode.DRAW_POLYGON:
                self._polygon_pts.append(QPointF(pos))
                self.request_repaint.emit()

            case ToolMode.DRAW_RECTANGLE:
                self._rect_start = QPointF(pos)
                self._rect_end = QPointF(pos)

            case ToolMode.DRAW_LINE:
                if self._line_start is None:
                    self._line_start = QPointF(pos)
                    self._line_end = QPointF(pos)
                    self.request_repaint.emit()
                else:
                    self._line_end = QPointF(pos)
                    self._finish_line(canvas)

            case ToolMode.DRAW_POLYLINE:
                self._polygon_pts.append(QPointF(pos))
                self.request_repaint.emit()

            case ToolMode.DRAW_CIRCLE:
                self._circle_center = QPointF(pos)
                self._circle_edge = QPointF(pos)

            case ToolMode.DRAW_KEYPOINT:
                lat, lon = canvas.px_to_lat_lon(pos.x(), pos.y())
                kp = Keypoint(lat=lat, lon=lon)
                kp.info_card.title = "New Point"
                self.draw_finished.emit("keypoint", kp)

            case ToolMode.DRAW_TEXT:
                lat, lon = canvas.px_to_lat_lon(pos.x(), pos.y())
                ann = Annotation(
                    ann_type=AnnotationType.TEXT_BOX,
                    anchor_lat=lat,
                    anchor_lon=lon,
                    content="Text",
                )
                ann.position = CanvasPosition(x=pos.x(), y=pos.y(), width=120, height=40)
                self.draw_finished.emit("annotation", ann)

            case ToolMode.SELECT:
                if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                    self._toggle_select_at(pos, canvas)
                else:
                    self._select_rect_start = QPointF(pos)
                    self._select_rect_end = QPointF(pos)

            case ToolMode.EDIT_VERTICES:
                hit_type, hit_id = canvas._hit_test(pos.x(), pos.y())
                if hit_type == "zone" and hit_id != self._vertex_edit_zone_id:
                    self._vertex_edit_zone_id = hit_id
                    self._vertex_selected_index = None
                    self.element_selected.emit("zone", hit_id)
                zone = self._vertex_edit_zone(canvas)
                if zone is not None:
                    nearest_index, distance = self._nearest_vertex_index(pos, zone, canvas)
                    if nearest_index is not None and distance <= 12:
                        self._vertex_selected_index = nearest_index
                        self._vertex_drag_index = nearest_index
                        self._vertex_drag_start_px = QPointF(pos)
                        self._vertex_drag_px = QPointF(pos)
                    else:
                        self._vertex_selected_index = None
                self.request_repaint.emit()

            case ToolMode.MAGIC_WAND:
                self._lasso_pts = [QPointF(pos)]
                self._lasso_active = True
                self._multi_selected.clear()

            case ToolMode.IDENTIFY:
                kp = self._keypoint_at(pos, canvas)
                feature = canvas.hit_test_data_layers(pos.x(), pos.y()) if kp is None else None
                if feature is not None:
                    self.identify_feature_requested.emit(*feature)
                elif kp is None:
                    lat, lon = canvas.px_to_lat_lon(pos.x(), pos.y())
                    self.identify_requested.emit(lat, lon)
                elif kp.extension_html:
                    # Single click opens the viewer; wait out a possible
                    # double click (which opens the form instead).
                    self._pending_viewer_id = str(kp.id)
                    self._click_timer.start(QApplication.doubleClickInterval())

            case ToolMode.MEASURE:
                lat, lon = canvas.px_to_lat_lon(pos.x(), pos.y())
                self._measure_pts.append(QPointF(pos))
                self._measure_latlon.append((lat, lon))
                self.request_repaint.emit()

            case ToolMode.DIMENSION:
                lat, lon = canvas.px_to_lat_lon(pos.x(), pos.y())
                self._measure_pts.append(QPointF(pos))
                self._measure_latlon.append((lat, lon))
                if len(self._measure_latlon) == 2:
                    (start_lat, start_lon), (end_lat, end_lon) = self._measure_latlon
                    distance = _haversine_m(start_lat, start_lon, end_lat, end_lon)
                    distance_text = _format_distance_m(distance)
                    ann = Annotation(
                        ann_type=AnnotationType.DIMENSION,
                        content=distance_text,
                        dimension_start_lat=start_lat,
                        dimension_start_lon=start_lon,
                        dimension_end_lat=end_lat,
                        dimension_end_lon=end_lon,
                    )
                    ann.style.background_alpha = 0
                    self.draw_finished.emit("annotation", ann)
                    self._measure_pts.clear()
                    self._measure_latlon.clear()
                self.request_repaint.emit()

            case ToolMode.MOVE_ELEMENT:
                if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                    # Ctrl-click picks an element and starts a drag in one gesture.
                    if not self._move_element_type:
                        self._pick_element_for_move(pos, canvas)
                    if self._move_element_type:
                        self._move_dragging = True
                        self._mouse_pos = QPointF(pos)
                        self.request_repaint.emit()
                elif self._move_element_type:
                    self._drop_moved_element(pos, canvas)
                else:
                    # No element tracked yet — hit-test to pick one to move
                    self._pick_element_for_move(pos, canvas)

            case ToolMode.MOVE_LABEL if self._label_zone is not None:
                # Re-read the zone: undo/redo replaces the objects in the project.
                zone_id = self._label_zone.id
                self._label_zone = next(
                    (z for z in canvas._project.zones if z.id == zone_id), None)
                if self._label_zone is not None:
                    label = self._label_zone.label
                    self._label_origin = (label.offset_x, label.offset_y)
                    self._label_drag_start = QPointF(pos)

            case ToolMode.ROTATE_ELEMENT:
                self._pick_element_for_rotate(pos, canvas)
                # Begin drag immediately if element is now active and cursor is
                # not on the centre point (avoids accidental drag on first click).
                if self._rotate_element_type and self._rotate_center_latlon:
                    clat, clon = self._rotate_center_latlon
                    cx_pt = canvas.lat_lon_to_px(clat, clon)
                    if cx_pt:
                        dx = pos.x() - cx_pt.x()
                        dy = pos.y() - cx_pt.y()
                        if abs(dx) + abs(dy) > 6:
                            self._rotate_dragging = True
                            self._rotate_drag_start_deg = self._rotate_current_deg
                            self._rotate_drag_start_angle = math.degrees(math.atan2(dy, dx))

    def mouse_move(self, event: QMouseEvent, canvas: "TileWidget") -> None:
        self._mouse_pos = event.position()
        # Mouse movement cancels the arrow-key nudge offset
        self._move_preview_px = None
        match self._tool:
            case ToolMode.DRAW_RECTANGLE if self._rect_start:
                self._rect_end = QPointF(event.position())
                self.request_repaint.emit()
            case ToolMode.DRAW_LINE if self._line_start:
                self._line_end = QPointF(event.position())
                self.request_repaint.emit()
            case ToolMode.DRAW_CIRCLE if self._circle_center:
                self._circle_edge = QPointF(event.position())
                self.request_repaint.emit()
            case ToolMode.DRAW_POLYGON if self._polygon_pts:
                self.request_repaint.emit()
            case ToolMode.MAGIC_WAND if self._lasso_active:
                if event.buttons() & Qt.MouseButton.LeftButton:
                    self._lasso_pts.append(QPointF(event.position()))
                self.request_repaint.emit()
            case ToolMode.MOVE_ELEMENT:
                self.request_repaint.emit()
            case ToolMode.IDENTIFY:
                self._hover_marker(event.position(), canvas)
                self.request_repaint.emit()
            case ToolMode.MOVE_LABEL if self._label_drag_start is not None:
                self._drag_label(event.position())
            case ToolMode.ROTATE_ELEMENT if self._rotate_dragging and self._rotate_center_latlon:
                # Compute angle from zone centre to current cursor position and
                # use the delta from drag-start to update rotation continuously.
                clat, clon = self._rotate_center_latlon
                cx_pt = canvas.lat_lon_to_px(clat, clon)
                if cx_pt:
                    dx = event.position().x() - cx_pt.x()
                    dy = event.position().y() - cx_pt.y()
                    if abs(dx) + abs(dy) > 2:
                        current_angle = math.degrees(math.atan2(dy, dx))
                        delta = current_angle - self._rotate_drag_start_angle
                        self._rotate_current_deg = (self._rotate_drag_start_deg + delta) % 360.0
                        self.request_repaint.emit()
            case ToolMode.SELECT:
                if self._select_rect_start:
                    self._select_rect_end = QPointF(event.position())
                    self.request_repaint.emit()
                # Trigger hover tooltip after a short delay
                self._hover_pos = QPointF(event.position())
                self._hover_canvas = canvas
                self._hover_timer.start(200)  # 200ms debounce
            case ToolMode.EDIT_VERTICES if self._vertex_drag_index is not None:
                if event.buttons() & Qt.MouseButton.LeftButton:
                    self._vertex_drag_px = QPointF(event.position())
                    self.request_repaint.emit()

    def mouse_release(self, event: QMouseEvent, canvas: "TileWidget") -> None:
        pos = event.position()
        match self._tool:
            case ToolMode.SELECT if self._select_rect_start and self._select_rect_end:
                start, end = self._select_rect_start, self._select_rect_end
                self._select_rect_start = None
                self._select_rect_end = None
                if abs(end.x() - start.x()) >= 5 or abs(end.y() - start.y()) >= 5:
                    self._finish_select_rectangle(start, end, canvas)
                else:
                    self._try_select(pos, canvas)
            case ToolMode.DRAW_RECTANGLE if self._rect_start and self._rect_end:
                self._finish_rectangle(canvas)
            case ToolMode.DRAW_CIRCLE if self._circle_center and self._circle_edge:
                self._finish_circle(canvas)
            case ToolMode.MAGIC_WAND if self._lasso_active:
                self._lasso_active = False
                self._finish_lasso(canvas)
            case ToolMode.MOVE_LABEL if self._label_drag_start is not None:
                self._finish_label_drag(pos)
            case ToolMode.MOVE_ELEMENT if self._move_dragging:
                self._move_dragging = False
                self._drop_moved_element(pos, canvas)
            case ToolMode.ROTATE_ELEMENT if self._rotate_dragging:
                # Commit the final drag angle as a single undo command.
                self._rotate_dragging = False
                if self._rotate_element_type:
                    self.element_rotated.emit(
                        self._rotate_element_type,
                        self._rotate_element_id or "",
                        self._rotate_current_deg,
                    )
            case ToolMode.EDIT_VERTICES if self._vertex_drag_index is not None:
                self._commit_vertex_edit(pos, canvas)

    def mouse_double_click(self, event: QMouseEvent, canvas: "TileWidget") -> None:
        if self._tool == ToolMode.EDIT_VERTICES:
            self._insert_vertex_at(event.position(), canvas)
            return
        if self._tool == ToolMode.DRAW_POLYLINE and len(self._polygon_pts) >= 2:
            self._finish_polyline(canvas)
            return
        if self._tool == ToolMode.DRAW_POLYGON and len(self._polygon_pts) >= 3:
            self._finish_polygon(canvas)
            return
        if self._tool == ToolMode.IDENTIFY:
            self._click_timer.stop()
            self._pending_viewer_id = None
            kp = self._keypoint_at(event.position(), canvas)
            if kp is not None:
                QToolTip.hideText()
                self.open_form_requested.emit("keypoint", str(kp.id))
            return
        if self._tool == ToolMode.SELECT:
            pos = event.position()
            project = getattr(canvas, "_project", None)
            if project is None:
                return
            # Hit-test keypoints first, then zones
            lat, lon = canvas.px_to_lat_lon(pos.x(), pos.y())
            kp = self._keypoint_at(pos, canvas)
            if kp is not None:
                if getattr(kp, "extension_html", ""):
                    self.open_extension_requested.emit("keypoint", str(kp.id))
                return
            for zone in project.zones:
                if project.is_shown(zone) and self._point_in_zone(lat, lon, zone, canvas):
                    if getattr(zone, "extension_html", ""):
                        self.open_extension_requested.emit("zone", str(zone.id))
                    return

    def key_press(self, event: QKeyEvent, canvas: "TileWidget") -> None:
        _NUDGE_PX = 8.0
        if event.key() == Qt.Key.Key_Escape:
            self._reset_draw_state()
            self.request_repaint.emit()
        elif (
            self._tool == ToolMode.EDIT_VERTICES
            and event.key() == Qt.Key.Key_Delete
            and self._vertex_selected_index is not None
        ):
            self._delete_selected_vertex(canvas)
        elif event.key() == Qt.Key.Key_Return and self._tool == ToolMode.DRAW_POLYGON:
            if len(self._polygon_pts) >= 3:
                self._finish_polygon(canvas)
        elif event.key() == Qt.Key.Key_Return and self._tool == ToolMode.DRAW_POLYLINE:
            if len(self._polygon_pts) >= 2:
                self._finish_polyline(canvas)
        elif self._tool == ToolMode.ROTATE_ELEMENT and self._rotate_element_type:
            if event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Right):
                self._rotate_current_deg = (self._rotate_current_deg + 1.0) % 360.0
                self.element_rotated.emit(
                    self._rotate_element_type,
                    self._rotate_element_id or "",
                    self._rotate_current_deg,
                )
                self.request_repaint.emit()
            elif event.key() in (Qt.Key.Key_Down, Qt.Key.Key_Left):
                self._rotate_current_deg = (self._rotate_current_deg - 1.0) % 360.0
                self.element_rotated.emit(
                    self._rotate_element_type,
                    self._rotate_element_id or "",
                    self._rotate_current_deg,
                )
                self.request_repaint.emit()
        elif self._tool == ToolMode.MOVE_ELEMENT and self._move_element_type:
            # Arrow-key nudge: shift the planned drop position by N pixels
            base = self._move_preview_px or self._mouse_pos
            if event.key() == Qt.Key.Key_Left:
                self._move_preview_px = QPointF(base.x() - _NUDGE_PX, base.y())
            elif event.key() == Qt.Key.Key_Right:
                self._move_preview_px = QPointF(base.x() + _NUDGE_PX, base.y())
            elif event.key() == Qt.Key.Key_Up:
                self._move_preview_px = QPointF(base.x(), base.y() - _NUDGE_PX)
            elif event.key() == Qt.Key.Key_Down:
                self._move_preview_px = QPointF(base.x(), base.y() + _NUDGE_PX)
            self.request_repaint.emit()

    def _vertex_edit_zone(self, canvas: "TileWidget") -> Zone | None:
        if not canvas._project or not self._vertex_edit_zone_id:
            return None
        return next(
            (zone for zone in canvas._project.zones
             if str(zone.id) == self._vertex_edit_zone_id and not zone.locked),
            None,
        )

    @staticmethod
    def _nearest_vertex_index(
        pos: QPointF, zone: Zone, canvas: "TileWidget"
    ) -> tuple[int | None, float]:
        if not zone.coordinates:
            return None, float("inf")
        points = [canvas.lat_lon_to_px(coord.lat, coord.lon) for coord in zone.coordinates]
        distances = [math.hypot((point - pos).x(), (point - pos).y()) for point in points]
        index = min(range(len(distances)), key=distances.__getitem__)
        return index, distances[index]

    def _commit_vertex_edit(self, pos: QPointF, canvas: "TileWidget") -> None:
        zone = self._vertex_edit_zone(canvas)
        index = self._vertex_drag_index
        start = self._vertex_drag_start_px
        self._vertex_drag_index = None
        self._vertex_drag_start_px = None
        self._vertex_drag_px = None
        if (
            zone is None
            or index is None
            or index >= len(zone.coordinates)
            or (start is not None and math.hypot(pos.x() - start.x(), pos.y() - start.y()) <= 1)
        ):
            self.request_repaint.emit()
            return
        lat, lon = canvas.px_to_lat_lon(pos.x(), pos.y())
        coordinates = list(zone.coordinates)
        coordinates[index] = LatLon(lat=lat, lon=lon)
        self.zone_vertices_changed.emit(self._vertex_edit_zone_id or "", coordinates)
        self.request_repaint.emit()

    def _insert_vertex_at(self, pos: QPointF, canvas: "TileWidget") -> None:
        zone = self._vertex_edit_zone(canvas)
        if zone is None or zone.zone_type == ZoneType.CIRCLE or len(zone.coordinates) < 2:
            return
        points = [canvas.lat_lon_to_px(coord.lat, coord.lon) for coord in zone.coordinates]
        nearest_vertex, vertex_distance = self._nearest_vertex_index(pos, zone, canvas)
        if nearest_vertex is not None and vertex_distance <= 10:
            return
        segment_count = len(points) if zone.zone_type != ZoneType.LINE else len(points) - 1
        best: tuple[float, int] | None = None
        for index in range(segment_count):
            start, end = points[index], points[(index + 1) % len(points)]
            dx, dy = end.x() - start.x(), end.y() - start.y()
            length_sq = dx * dx + dy * dy
            ratio = 0.0 if length_sq == 0 else max(
                0.0,
                min(1.0, ((pos.x() - start.x()) * dx + (pos.y() - start.y()) * dy) / length_sq),
            )
            nearest = QPointF(start.x() + ratio * dx, start.y() + ratio * dy)
            distance = math.hypot(pos.x() - nearest.x(), pos.y() - nearest.y())
            if best is None or distance < best[0]:
                best = (distance, index + 1)
        if best is None or best[0] > 12:
            return
        lat, lon = canvas.px_to_lat_lon(pos.x(), pos.y())
        coordinates = list(zone.coordinates)
        coordinates.insert(best[1], LatLon(lat=lat, lon=lon))
        self.zone_vertices_changed.emit(self._vertex_edit_zone_id or "", coordinates)
        self._vertex_selected_index = best[1]
        self.request_repaint.emit()

    def _delete_selected_vertex(self, canvas: "TileWidget") -> None:
        zone = self._vertex_edit_zone(canvas)
        index = self._vertex_selected_index
        min_vertices = 2 if zone and zone.zone_type == ZoneType.LINE else 3
        if zone is None or index is None or len(zone.coordinates) <= min_vertices:
            return
        coordinates = list(zone.coordinates)
        coordinates.pop(index)
        self.zone_vertices_changed.emit(self._vertex_edit_zone_id or "", coordinates)
        self._vertex_selected_index = None
        self.request_repaint.emit()

    def _keypoint_at(self, pos: QPointF, canvas: "TileWidget") -> "Keypoint | None":
        """Return the shown marker under *pos* (the topmost one), if any."""
        project = canvas._project
        if project is None:
            return None
        for kp in reversed(project.keypoints):
            if not project.is_shown(kp):
                continue
            # The icon stands on the anchor: its body is centred ``icon_size``
            # px above it, so that is where the click target is centred.
            px = canvas.lat_lon_to_px(kp.lat, kp.lon)
            if math.hypot(px.x() - pos.x(), px.y() - kp.icon_size - pos.y()) <= kp.icon_size + 4:
                return kp
        return None

    def _hover_marker(self, pos: QPointF, canvas: "TileWidget") -> None:
        """Identify tool: hand cursor and name tooltip over a marker."""
        kp = self._keypoint_at(pos, canvas)
        if kp is None:
            hit = canvas.hit_test_data_layers(pos.x(), pos.y())
            rows = canvas._data_layer_rows.get(hit[0], []) if hit else []
            if hit and 0 <= hit[1] < len(rows):
                canvas.setCursor(Qt.CursorShape.PointingHandCursor)
                row = rows[hit[1]]
                layer = canvas.data_layer_for(hit[0])
                name = layer.tooltip_for(row) if layer else ""
                if not name:
                    name = str(row.get("_label") or row.get("título") or row.get("nombre") or "")
                QToolTip.showText(canvas.mapToGlobal(pos.toPoint()),
                                  (name + "\n" if name else "") + t("Click: view data"), canvas)
                return
            if canvas.cursor().shape() == Qt.CursorShape.PointingHandCursor:
                canvas.setCursor(Qt.CursorShape.WhatsThisCursor)
                QToolTip.hideText()
            return
        canvas.setCursor(Qt.CursorShape.PointingHandCursor)
        lines = [kp.name] if kp.name else []
        if kp.extension_html:
            lines.append(t("Click: open viewer"))
        lines.append(t("Double-click: open form"))
        if lines:
            QToolTip.showText(canvas.mapToGlobal(pos.toPoint()), "\n".join(lines), canvas)

    def _on_hover_timeout(self) -> None:
        """Called after hover delay — hit-test data features and show tooltip."""
        if self._hover_pos is None or self._hover_canvas is None:
            return
        canvas = self._hover_canvas
        px, py = self._hover_pos.x(), self._hover_pos.y()

        # Hit-test data layers
        result = canvas.hit_test_data_layers(px, py)
        if result is None:
            return

        source_id, row_index = result

        # Fetch row data
        rows = canvas._data_layer_rows.get(source_id, [])
        if row_index < 0 or row_index >= len(rows):
            return
        row_data = dict(rows[row_index])

        # Build tooltip text: show first few non-internal attributes
        tooltip_parts = []
        for key, value in row_data.items():
            if key.startswith("_"):
                continue
            if len(tooltip_parts) >= 3:  # Limit to 3 attributes
                break
            tooltip_parts.append(f"{key}: {value}")

        layer = canvas.data_layer_for(source_id)
        custom = layer.tooltip_for(row_data) if layer else ""
        if custom or tooltip_parts:
            tooltip_text = custom or "\n".join(tooltip_parts)
            # Show tooltip at global mouse position
            global_pos = canvas.mapToGlobal(self._hover_pos.toPoint())
            QToolTip.showText(global_pos, tooltip_text, canvas)

    # ── Finish drawing helpers ─────────────────────────────────────────────────

    def _finish_polygon(self, canvas: "TileWidget") -> None:
        coords = []
        for p in self._polygon_pts:
            lat, lon = canvas.px_to_lat_lon(p.x(), p.y())
            coords.append(LatLon(lat=lat, lon=lon))
        self._polygon_pts.clear()
        zone = Zone(zone_type=ZoneType.POLYGON, coordinates=coords, name=t("New Zone"))
        zone.label.text = zone.name
        self.draw_finished.emit("zone", zone)
        self.request_repaint.emit()

    def _finish_rectangle(self, canvas: "TileWidget") -> None:
        s, e = self._rect_start, self._rect_end
        corners = []
        for cx, cy in [(s.x(), s.y()), (e.x(), s.y()), (e.x(), e.y()), (s.x(), e.y())]:
            lat, lon = canvas.px_to_lat_lon(cx, cy)
            corners.append(LatLon(lat=lat, lon=lon))
        zone = Zone(zone_type=ZoneType.RECTANGLE, coordinates=corners, name=t("New Zone"))
        zone.label.text = zone.name
        self._rect_start = self._rect_end = None
        self.draw_finished.emit("zone", zone)
        self.request_repaint.emit()

    def _finish_line(self, canvas: "TileWidget") -> None:
        s, e = self._line_start, self._line_end
        start = canvas.px_to_lat_lon(s.x(), s.y())
        end = canvas.px_to_lat_lon(e.x(), e.y())
        zone = Zone(
            zone_type=ZoneType.LINE,
            coordinates=[LatLon(lat=start[0], lon=start[1]), LatLon(lat=end[0], lon=end[1])],
            name=t("New Line"),
        )
        zone.label.text = zone.name
        self._line_start = self._line_end = None
        self.draw_finished.emit("zone", zone)
        self.request_repaint.emit()

    def _finish_circle(self, canvas: "TileWidget") -> None:
        c = self._circle_center
        e = self._circle_edge
        lat, lon = canvas.px_to_lat_lon(c.x(), c.y())
        dx = e.x() - c.x()
        dy = e.y() - c.y()
        radius_px = math.sqrt(dx * dx + dy * dy)
        from bimap.engine.tile_math import meters_per_pixel
        mpp = meters_per_pixel(lat, canvas.zoom)
        radius_m = radius_px * mpp
        zone = Zone(
            zone_type=ZoneType.CIRCLE,
            coordinates=[LatLon(lat=lat, lon=lon)],
            radius_m=max(1.0, radius_m),
            name=t("New Circle"),
        )
        zone.label.text = zone.name
        self._circle_center = self._circle_edge = None
        self.draw_finished.emit("zone", zone)
        self.request_repaint.emit()

    def _finish_lasso(self, canvas: "TileWidget") -> None:
        """Close the magic-wand lasso, multi-select enclosed elements, and build a polygon zone."""
        if len(self._lasso_pts) < 3 or not canvas._project:
            self._lasso_pts.clear()
            self._lasso_zone = None
            self.request_repaint.emit()
            return

        found: list[tuple[str, str]] = []
        project = canvas._project

        for zone in project.zones:
            if not zone.coordinates or not project.is_shown(zone):
                continue
            if zone.zone_type == ZoneType.CIRCLE:
                c = zone.coordinates[0]
            else:
                c_lat = sum(p.lat for p in zone.coordinates) / len(zone.coordinates)
                c_lon = sum(p.lon for p in zone.coordinates) / len(zone.coordinates)

                class _P:
                    lat = c_lat
                    lon = c_lon
                c = _P()
            px = canvas.lat_lon_to_px(c.lat, c.lon)
            if self._point_in_lasso(px.x(), px.y()):
                found.append(("zone", str(zone.id)))

        for kp in project.keypoints:
            px = canvas.lat_lon_to_px(kp.lat, kp.lon)
            if project.is_shown(kp) and self._point_in_lasso(px.x(), px.y() - kp.icon_size):
                found.append(("keypoint", str(kp.id)))

        # Build a polygon Zone from the lasso outline
        zone_coords = []
        for p in self._lasso_pts:
            lat, lon = canvas.px_to_lat_lon(p.x(), p.y())
            zone_coords.append(LatLon(lat=lat, lon=lon))
        lasso_zone = Zone(
            zone_type=ZoneType.POLYGON,
            coordinates=zone_coords,
            name="Zona Dinámica",
        )
        lasso_zone.label.text = lasso_zone.name

        # Auto-populate geo-space metadata attributes
        if zone_coords:
            c_lat = sum(c.lat for c in zone_coords) / len(zone_coords)
            c_lon = sum(c.lon for c in zone_coords) / len(zone_coords)
            # Approximate area via planar shoelace (degrees²) → convert to m²
            import math as _math
            n = len(zone_coords)
            area_deg2 = 0.0
            for i in range(n):
                j = (i + 1) % n
                area_deg2 += zone_coords[i].lat * zone_coords[j].lon
                area_deg2 -= zone_coords[j].lat * zone_coords[i].lon
            area_deg2 = abs(area_deg2) / 2.0
            # 1° lat ≈ 111_320 m; 1° lon ≈ 111_320 * cos(lat) m
            m_per_lat = 111_320.0
            m_per_lon = 111_320.0 * _math.cos(_math.radians(c_lat))
            area_m2 = area_deg2 * m_per_lat * m_per_lon
            # Approximate perimeter
            perim_m = 0.0
            for i in range(n):
                j = (i + 1) % n
                dlat = (zone_coords[j].lat - zone_coords[i].lat) * m_per_lat
                dlon = (zone_coords[j].lon - zone_coords[i].lon) * m_per_lon
                perim_m += _math.sqrt(dlat * dlat + dlon * dlon)
            import json as _json
            lasso_zone.metadata["lat"] = f"{c_lat:.6f}"
            lasso_zone.metadata["lon"] = f"{c_lon:.6f}"
            lasso_zone.metadata["area_m2"] = str(round(area_m2, 1))
            lasso_zone.metadata["perimeter_m"] = str(round(perim_m, 1))
            geo_coords = [
                {"lat": round(c.lat, 7), "lon": round(c.lon, 7)}
                for c in zone_coords
            ]
            lasso_zone.metadata["geo-space"] = _json.dumps(
                geo_coords, separators=(",", ":")
            )
            if "geo-space" not in lasso_zone.metadata_hidden:
                lasso_zone.metadata_hidden.append("geo-space")

        self._lasso_zone = lasso_zone

        self._multi_selected = found
        self._lasso_pts.clear()
        # Always emit so the handler can offer both delete and create-polygon
        self.multi_select_finished.emit(found)
        self.request_repaint.emit()

    def _point_in_lasso(self, x: float, y: float) -> bool:
        """Ray-casting point-in-polygon test against the lasso path."""
        pts = self._lasso_pts
        inside = False
        j = len(pts) - 1
        for i in range(len(pts)):
            xi, yi = pts[i].x(), pts[i].y()
            xj, yj = pts[j].x(), pts[j].y()
            if ((yi > y) != (yj > y)) and (
                x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi
            ):
                inside = not inside
            j = i
        return inside

    def start_move_element(self, element_type: str, element_id: str) -> None:
        """Enter move mode: next left-click will drop the element at that position."""
        self._move_element_type = element_type
        self._move_element_id = element_id
        self._tool = ToolMode.MOVE_ELEMENT
        self.request_repaint.emit()

    def move_preview_position(self, canvas: "TileWidget") -> tuple[float, float] | None:
        """Return the current snapped position for the element being moved."""
        if (
            not self._move_dragging
            or not self._move_element_type
            or not self._move_element_id
        ):
            return None
        raw = self._move_preview_px or self._mouse_pos
        magnet = self._snap_to_nearest_element_px(raw, canvas)
        pos = magnet if magnet is not None else self._snap_to_grid_px(raw, canvas)
        return canvas.px_to_lat_lon(pos.x(), pos.y())

    def _drop_moved_element(self, pos: QPointF, canvas: "TileWidget") -> None:
        """Commit the planned move using element and grid snapping."""
        if not self._move_element_type or not self._move_element_id:
            return
        drop_raw = self._move_preview_px or pos
        magnet = self._snap_to_nearest_element_px(drop_raw, canvas)
        drop_px = magnet if magnet is not None else self._snap_to_grid_px(drop_raw, canvas)
        lat, lon = canvas.px_to_lat_lon(drop_px.x(), drop_px.y())
        self.element_move_dropped.emit(self._move_element_type, self._move_element_id, lat, lon)
        self._move_element_type = None
        self._move_element_id = None
        self._move_preview_px = None
        # Keep MOVE_ELEMENT active so the user can move more elements
        self.request_repaint.emit()

    def _pick_element_for_move(self, pos: QPointF, canvas: "TileWidget") -> None:
        """Hit-test to pick an element so it can be moved on the next click."""
        if not canvas._project:
            return
        lat, lon = canvas.px_to_lat_lon(pos.x(), pos.y())
        kp = self._keypoint_at(pos, canvas)
        if kp is not None:
            self._move_element_type = "keypoint"
            self._move_element_id = str(kp.id)
            self.request_repaint.emit()
            return
        for zone in canvas._project.zones:
            if getattr(zone, "locked", False) or not canvas._project.is_shown(zone):
                continue
            if self._point_in_zone(lat, lon, zone, canvas):
                self._move_element_type = "zone"
                self._move_element_id = str(zone.id)
                self.request_repaint.emit()
                return
        for ann in canvas._project.annotations:
            if canvas._project.is_shown(ann) and self._point_in_annotation(pos, ann, canvas):
                self._move_element_type = "annotation"
                self._move_element_id = str(ann.id)
                self.request_repaint.emit()
                return

    # ── Selection ──────────────────────────────────────────────────────────────

    def _try_select(self, pos: QPointF, canvas: "TileWidget") -> None:
        if not canvas._project:
            return
        self._multi_selected.clear()
        lat, lon = canvas.px_to_lat_lon(pos.x(), pos.y())

        # Check data layer features first (WFS/CSV/etc.)
        hit = canvas.hit_test_data_layers(pos.x(), pos.y())
        if hit:
            source_id, row_index = hit
            canvas.select_data_feature(source_id, row_index)
            return

        # Clear data feature selection if clicking elsewhere
        canvas.clear_data_feature_selection()

        # Annotations are painted above the other map elements.
        for ann in reversed(canvas._project.annotations):
            if canvas._project.is_shown(ann) and self._point_in_annotation(pos, ann, canvas):
                self._selected_type = "annotation"
                self._selected_id = str(ann.id)
                self.element_selected.emit("annotation", str(ann.id))
                return

        # Check keypoints (small target)
        kp = self._keypoint_at(pos, canvas)
        if kp is not None:
            self._selected_type = "keypoint"
            self._selected_id = str(kp.id)
            self.element_selected.emit("keypoint", str(kp.id))
            return

        # Check zones (skip locked zones)
        for zone in canvas._project.zones:
            if getattr(zone, "locked", False) or not canvas._project.is_shown(zone):
                continue
            if self._point_in_zone(lat, lon, zone, canvas):
                self._selected_type = "zone"
                self._selected_id = str(zone.id)
                self.element_selected.emit("zone", str(zone.id))
                return

        self._selected_type = None
        self._selected_id = None
        self.element_selected.emit("", "")

    def _toggle_select_at(self, pos: QPointF, canvas: "TileWidget") -> None:
        """Toggle the map element under the cursor in the multi-selection."""
        hit_type, hit_id = canvas._hit_test(pos.x(), pos.y())
        if not hit_type:
            return
        item = (hit_type, hit_id)
        if item in self._multi_selected:
            self._multi_selected.remove(item)
        else:
            self._multi_selected.append(item)
        self._selected_type, self._selected_id = item
        self.selection_box_finished.emit(list(self._multi_selected))
        self.request_repaint.emit()

    def _finish_select_rectangle(
        self, start: QPointF, end: QPointF, canvas: "TileWidget"
    ) -> None:
        """Select elements whose representative point lies inside a drag box."""
        if not canvas._project:
            return
        rect = QRectF(start, end).normalized()
        found: list[tuple[str, str]] = []
        for zone in canvas._project.zones:
            if canvas._project.is_shown(zone) and zone.coordinates:
                points = [canvas.lat_lon_to_px(c.lat, c.lon) for c in zone.coordinates]
                center = QPointF(
                    sum(point.x() for point in points) / len(points),
                    sum(point.y() for point in points) / len(points),
                )
                if any(rect.contains(point) for point in points) or rect.contains(center):
                    found.append(("zone", str(zone.id)))
        for kp in canvas._project.keypoints:
            if canvas._project.is_shown(kp) and rect.contains(
                    canvas.lat_lon_to_px(kp.lat, kp.lon) - QPointF(0, kp.icon_size)):
                found.append(("keypoint", str(kp.id)))
        for ann in canvas._project.annotations:
            if canvas._project.is_shown(ann) and ann.anchor_lat is not None and ann.anchor_lon is not None:
                if rect.contains(canvas.lat_lon_to_px(ann.anchor_lat, ann.anchor_lon)):
                    found.append(("annotation", str(ann.id)))
        self._multi_selected = found
        self.selection_box_finished.emit(found)
        self.request_repaint.emit()

    def _point_in_annotation(
        self, pos: QPointF, ann: Annotation, canvas: "TileWidget"
    ) -> bool:
        """Return whether a canvas point is close enough to an annotation."""
        if ann.ann_type == AnnotationType.DIMENSION:
            coords = (
                ann.dimension_start_lat, ann.dimension_start_lon,
                ann.dimension_end_lat, ann.dimension_end_lon,
            )
            if any(value is None for value in coords):
                return False
            start = canvas.lat_lon_to_px(ann.dimension_start_lat, ann.dimension_start_lon)
            end = canvas.lat_lon_to_px(ann.dimension_end_lat, ann.dimension_end_lon)
            dx, dy = end.x() - start.x(), end.y() - start.y()
            length_sq = dx * dx + dy * dy
            if length_sq == 0:
                return math.hypot(pos.x() - start.x(), pos.y() - start.y()) <= 8
            length = math.sqrt(length_sq)
            normal_x, normal_y = -dy / length, dx / length
            dimension_start = QPointF(start.x() + normal_x * 10, start.y() + normal_y * 10)
            dimension_end = QPointF(end.x() + normal_x * 10, end.y() + normal_y * 10)
            dim_dx = dimension_end.x() - dimension_start.x()
            dim_dy = dimension_end.y() - dimension_start.y()
            t = max(0.0, min(1.0, ((pos.x() - dimension_start.x()) * dim_dx + (pos.y() - dimension_start.y()) * dim_dy) / length_sq))
            nearest_x = dimension_start.x() + t * dim_dx
            nearest_y = dimension_start.y() + t * dim_dy
            if math.hypot(pos.x() - nearest_x, pos.y() - nearest_y) <= 10:
                return True
            font = QFont(ann.style.font_family, ann.style.font_size)
            metrics = QFontMetricsF(font)
            label_width = metrics.horizontalAdvance(ann.content)
            label_rect = QRectF(
                (dimension_start.x() + dimension_end.x()) / 2 - label_width / 2 - 3,
                (dimension_start.y() + dimension_end.y()) / 2 - metrics.ascent() - 4,
                label_width + 6,
                metrics.height(),
            )
            return label_rect.contains(pos)

        if ann.anchor_lat is not None and ann.anchor_lon is not None:
            origin = canvas.lat_lon_to_px(ann.anchor_lat, ann.anchor_lon)
            x, y = origin.x(), origin.y()
        else:
            x, y = ann.position.x, ann.position.y
        font = QFont(ann.style.font_family, ann.style.font_size)
        metrics = QFontMetricsF(font)
        lines = ann.content.split("\n")
        width = max((metrics.horizontalAdvance(line) for line in lines), default=40)
        height = metrics.height() * len(lines)
        padding = ann.style.padding
        rect = QRectF(x, y, width + padding * 2, height + padding * 2)
        if rect.contains(pos):
            return True
        if ann.ann_type == AnnotationType.CALLOUT and ann.target_lat is not None and ann.target_lon is not None:
            target = canvas.lat_lon_to_px(ann.target_lat, ann.target_lon)
            start = QPointF(x, y + height + padding)
            line_dx, line_dy = target.x() - start.x(), target.y() - start.y()
            line_sq = line_dx * line_dx + line_dy * line_dy
            if line_sq:
                ratio = max(0.0, min(1.0, ((pos.x() - start.x()) * line_dx + (pos.y() - start.y()) * line_dy) / line_sq))
                nearest = QPointF(start.x() + ratio * line_dx, start.y() + ratio * line_dy)
                return math.hypot(pos.x() - nearest.x(), pos.y() - nearest.y()) <= 8
        return False

    def _point_in_zone(self, lat: float, lon: float, zone: "Zone", canvas: "TileWidget") -> bool:
        """Simple polygon point-in-polygon test using canvas pixels."""
        if not zone.coordinates:
            return False
        if zone.zone_type == ZoneType.CIRCLE and zone.coordinates:
            c = zone.coordinates[0]
            from bimap.engine.tile_math import meters_per_pixel, lat_lon_to_tile_float
            import math as _math
            dlat = (lat - c.lat) * 111_320
            dlon = (lon - c.lon) * 111_320 * _math.cos(_math.radians(c.lat))
            dist = _math.sqrt(dlat * dlat + dlon * dlon)
            return dist <= zone.radius_m
        if zone.zone_type == ZoneType.LINE and len(zone.coordinates) >= 2:
            point = canvas.lat_lon_to_px(lat, lon)
            points = [canvas.lat_lon_to_px(c.lat, c.lon) for c in zone.coordinates]
            for start, end in zip(points, points[1:]):
                dx, dy = end.x() - start.x(), end.y() - start.y()
                length_sq = dx * dx + dy * dy
                if length_sq == 0:
                    if (point - start).manhattanLength() <= 12:
                        return True
                    continue
                ratio = max(0.0, min(1.0, ((point.x() - start.x()) * dx + (point.y() - start.y()) * dy) / length_sq))
                nearest = QPointF(start.x() + ratio * dx, start.y() + ratio * dy)
                if math.hypot(point.x() - nearest.x(), point.y() - nearest.y()) <= 8:
                    return True
            return False

        # Ray-casting for polygons
        pts = zone.coordinates
        inside = False
        j = len(pts) - 1
        for i in range(len(pts)):
            xi, yi = pts[i].lat, pts[i].lon
            xj, yj = pts[j].lat, pts[j].lon
            if ((yi > lon) != (yj > lon)) and (lat < (xj - xi) * (lon - yi) / (yj - yi + 1e-12) + xi):
                inside = not inside
            j = i
        return inside

    # ── Preview painting ───────────────────────────────────────────────────────

    def paint_preview(self, painter: QPainter, canvas: "TileWidget") -> None:
        """Draw in-progress shape preview on the canvas painter."""
        match self._tool:
            case ToolMode.DRAW_POLYGON if self._polygon_pts:
                self._preview_polygon(painter)
            case ToolMode.DRAW_POLYLINE if self._polygon_pts:
                self._preview_polygon(painter)
            case ToolMode.DRAW_LINE if self._line_start and self._line_end:
                painter.setPen(QPen(QColor("#00aaff"), 2, Qt.PenStyle.DashLine))
                painter.drawLine(self._line_start, self._line_end)
            case ToolMode.DRAW_RECTANGLE if self._rect_start and self._rect_end:
                self._preview_rectangle(painter)
            case ToolMode.DRAW_CIRCLE if self._circle_center and self._circle_edge:
                self._preview_circle(painter)
            case ToolMode.SELECT if self._select_rect_start and self._select_rect_end:
                self._preview_select_rectangle(painter)
            case ToolMode.EDIT_VERTICES:
                self._preview_vertex_handles(painter, canvas)
            case ToolMode.MAGIC_WAND if len(self._lasso_pts) >= 2:
                self._preview_lasso(painter)
            case ToolMode.MOVE_ELEMENT if self._move_element_type:
                self._preview_move_crosshair(painter, canvas)
            case ToolMode.ROTATE_ELEMENT if self._rotate_element_type and self._rotate_center_latlon:
                self._preview_rotate_visor(painter, canvas)
            case ToolMode.MEASURE:
                self._preview_measurement(painter, canvas)
            case ToolMode.DIMENSION:
                self._preview_dimension(painter, canvas)
            case ToolMode.IDENTIFY if canvas.underMouse():
                self._preview_cursor_coords(painter, canvas)

    def _preview_vertex_handles(self, painter: QPainter, canvas: "TileWidget") -> None:
        zone = self._vertex_edit_zone(canvas)
        if zone is None:
            return
        painter.setPen(QPen(QColor("#0b4f9c"), 1.5))
        for index, coordinate in enumerate(zone.coordinates):
            point = (
                self._vertex_drag_px
                if index == self._vertex_drag_index and self._vertex_drag_px is not None
                else canvas.lat_lon_to_px(coordinate.lat, coordinate.lon)
            )
            painter.setBrush(
                QColor("#ffb000") if index == self._vertex_selected_index else QColor("#ffffff")
            )
            painter.drawEllipse(point, 5.0, 5.0)

    def _preview_dimension(self, painter: QPainter, canvas: "TileWidget") -> None:
        """Show the dimension line before the second point is placed."""
        if not self._measure_latlon:
            return
        start = canvas.lat_lon_to_px(*self._measure_latlon[0])
        end = self._mouse_pos
        painter.setPen(QPen(QColor(255, 140, 0), 2, Qt.PenStyle.DashLine))
        painter.drawLine(start, end)
        painter.setBrush(QColor(255, 140, 0))
        painter.drawEllipse(start, 4.0, 4.0)
        painter.drawEllipse(end, 4.0, 4.0)

    def _preview_polygon(self, painter: QPainter) -> None:
        pts = self._polygon_pts + [self._mouse_pos]
        pen = QPen(QColor(51, 136, 255), 2, Qt.PenStyle.DashLine)
        painter.setPen(pen)
        for i in range(1, len(pts)):
            painter.drawLine(pts[i - 1], pts[i])
        # Vertex dots
        painter.setBrush(QColor(255, 255, 255))
        painter.setPen(QPen(QColor(51, 136, 255), 1))
        for pt in self._polygon_pts:
            painter.drawEllipse(pt, 4.0, 4.0)

    def _preview_rectangle(self, painter: QPainter) -> None:
        s, e = self._rect_start, self._rect_end
        rect = QRectF(
            min(s.x(), e.x()), min(s.y(), e.y()),
            abs(e.x() - s.x()), abs(e.y() - s.y())
        )
        pen = QPen(QColor(51, 136, 255), 2, Qt.PenStyle.DashLine)
        painter.setPen(pen)
        fill = QColor(51, 136, 255, 40)
        painter.setBrush(fill)
        painter.drawRect(rect)

    def _preview_select_rectangle(self, painter: QPainter) -> None:
        rect = QRectF(self._select_rect_start, self._select_rect_end).normalized()
        painter.setPen(QPen(QColor("#3b82f6"), 1, Qt.PenStyle.DashLine))
        painter.setBrush(QColor(59, 130, 246, 35))
        painter.drawRect(rect)

    def _preview_circle(self, painter: QPainter) -> None:
        c, e = self._circle_center, self._circle_edge
        dx = e.x() - c.x()
        dy = e.y() - c.y()
        r = math.sqrt(dx * dx + dy * dy)
        pen = QPen(QColor(51, 136, 255), 2, Qt.PenStyle.DashLine)
        painter.setPen(pen)
        fill = QColor(51, 136, 255, 40)
        painter.setBrush(fill)
        painter.drawEllipse(QRectF(c.x() - r, c.y() - r, r * 2, r * 2))

    def _preview_lasso(self, painter: QPainter) -> None:
        pen = QPen(QColor(255, 140, 0), 1.5, Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.setBrush(QColor(255, 140, 0, 30))
        painter.drawPolygon(QPolygonF(self._lasso_pts))

    def _preview_move_crosshair(self, painter: QPainter, canvas: "TileWidget") -> None:
        raw = self._move_preview_px or self._mouse_pos
        magnet = self._snap_to_nearest_element_px(raw, canvas)
        if magnet is not None:
            pos = magnet
            is_magnet = True
        else:
            pos = self._snap_to_grid_px(raw, canvas)
            is_magnet = False
        x, y = pos.x(), pos.y()
        if is_magnet:
            color = QColor(255, 120, 0)   # orange for magnet
        else:
            color = QColor(0, 200, 100)   # green for normal/grid
        pen = QPen(color, 2)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawLine(QPointF(x - 12, y), QPointF(x + 12, y))
        painter.drawLine(QPointF(x, y - 12), QPointF(x, y + 12))
        painter.drawEllipse(QRectF(x - 7, y - 7, 14, 14))
        if is_magnet:
            # Draw extra magnet ring
            painter.setPen(QPen(color, 1, Qt.PenStyle.DashLine))
            painter.drawEllipse(QRectF(x - 14, y - 14, 28, 28))
        # Show nudge/grid/magnet hint
        snapped_grid = getattr(canvas, "_show_grid", False) and not is_magnet
        painter.setPen(color)
        font = QFont("Consolas", 9)
        painter.setFont(font)
        if is_magnet:
            hint = "🧲 magnet  ·  click to drop"
        elif snapped_grid and self._move_preview_px is not None:
            hint = "snap+nudge  ·  click to drop"
        elif snapped_grid:
            hint = "⬡ grid snap  ·  click to drop"
        else:
            hint = "↑↓←→ nudge  ·  click to drop"
        painter.drawText(QPointF(x + 14, y - 4), hint)

    def _pick_element_for_rotate(self, pos: QPointF, canvas: "TileWidget") -> None:
        """Select a zone under the cursor for rotation."""
        if not canvas._project:
            return
        lat, lon = canvas.px_to_lat_lon(pos.x(), pos.y())
        for zone in canvas._project.zones:
            if getattr(zone, "locked", False) or not canvas._project.is_shown(zone):
                continue
            if self._point_in_zone(lat, lon, zone, canvas):
                self._rotate_element_type = "zone"
                self._rotate_element_id = str(zone.id)
                coords = zone.coordinates
                if coords:
                    c_lat = sum(c.lat for c in coords) / len(coords)
                    c_lon = sum(c.lon for c in coords) / len(coords)
                else:
                    c_lat, c_lon = lat, lon
                self._rotate_center_latlon = (c_lat, c_lon)
                self._rotate_current_deg = getattr(zone, "rotation_deg", 0.0)
                self.element_selected.emit("zone", str(zone.id))
                self.request_repaint.emit()
                return

    def _preview_rotate_visor(self, painter: QPainter, canvas: "TileWidget") -> None:
        """Draw a angle-visor arc overlay centred on the zone being rotated."""
        if not self._rotate_center_latlon:
            return
        clat, clon = self._rotate_center_latlon
        cx_pt = canvas.lat_lon_to_px(clat, clon)
        if cx_pt is None:
            return
        cx, cy = cx_pt.x(), cx_pt.y()
        R = 52.0
        deg = self._rotate_current_deg

        # Outer reference ring (dark gray)
        pen_ring = QPen(QColor(90, 90, 90, 200), 1)
        painter.setPen(pen_ring)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QRectF(cx - R, cy - R, R * 2, R * 2))

        # 0° reference tick (east)
        painter.setPen(QPen(QColor(120, 120, 120, 140), 1))
        painter.drawLine(QPointF(cx, cy), QPointF(cx + R, cy))

        # Current angle arm (medium gray)
        rad = math.radians(deg)
        tx = cx + R * math.cos(rad)
        ty = cy + R * math.sin(rad)
        painter.setPen(QPen(QColor(160, 160, 160), 2))
        painter.drawLine(QPointF(cx, cy), QPointF(tx, ty))

        # Filled arc from 0 to current angle (dark gray transparent)
        from PyQt6.QtCore import QRectF as _QRF
        arc_rect = _QRF(cx - R * 0.55, cy - R * 0.55, R * 1.1, R * 1.1)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(100, 100, 100, 50))
        painter.drawPie(arc_rect, 0, int(-deg * 16))  # Qt angles: 1/16th degree units

        # Degree label beside the arm
        font = QFont("Consolas", 10)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(200, 200, 200))
        painter.drawText(QPointF(tx + 6, ty + 4), f"{deg:.1f}°")

        # Hint text
        painter.setPen(QColor(160, 160, 160, 180))
        font2 = QFont("Consolas", 8)
        painter.setFont(font2)
        hint = "🖥 drag to rotate  ·  ↑/→ +1°  ·  ↓/← −1°  ·  Esc to exit"
        if self._rotate_dragging:
            hint = f"🖥 dragging…  {self._rotate_current_deg:.1f}°  ·  release to commit"
        painter.drawText(QPointF(cx - R, cy + R + 14), hint)

    # ── Element magnet snap ────────────────────────────────────────────────────

    def _snap_to_nearest_element_px(
        self, pos: QPointF, canvas: "TileWidget", thresh_px: float = 20.0
    ) -> QPointF | None:
        """Return the pixel position of the nearest snap target within *thresh_px*.

        Snap targets are keypoints and zone centroids, excluding the element
        currently being moved (to avoid self-snap).
        """
        if not canvas._project:
            return None
        best_dist = thresh_px
        best_px: QPointF | None = None

        for kp in canvas._project.keypoints:
            # Skip self and hidden points
            if self._move_element_type == "keypoint" and str(kp.id) == self._move_element_id:
                continue
            if not canvas._project.is_shown(kp):
                continue
            kp_px = canvas.lat_lon_to_px(kp.lat, kp.lon)
            if kp_px is None:
                continue
            d = math.sqrt((kp_px.x() - pos.x()) ** 2 + (kp_px.y() - pos.y()) ** 2)
            if d < best_dist:
                best_dist = d
                best_px = kp_px

        for zone in canvas._project.zones:
            if not zone.coordinates or not canvas._project.is_shown(zone):
                continue
            if self._move_element_type == "zone" and str(zone.id) == self._move_element_id:
                continue
            pxs = [canvas.lat_lon_to_px(c.lat, c.lon) for c in zone.coordinates]
            pxs = [p for p in pxs if p is not None]
            if not pxs:
                continue
            cx = sum(p.x() for p in pxs) / len(pxs)
            cy = sum(p.y() for p in pxs) / len(pxs)
            centroid = QPointF(cx, cy)
            d = math.sqrt((cx - pos.x()) ** 2 + (cy - pos.y()) ** 2)
            if d < best_dist:
                best_dist = d
                best_px = centroid
            # Also snap to zone vertices
            for vp in pxs:
                d = math.sqrt((vp.x() - pos.x()) ** 2 + (vp.y() - pos.y()) ** 2)
                if d < best_dist:
                    best_dist = d
                    best_px = vp

        return best_px

    # ── Grid snap ──────────────────────────────────────────────────────────────

    def _snap_to_grid_px(self, pos: QPointF, canvas: "TileWidget") -> QPointF:
        """Snap a canvas-pixel position to the nearest grid intersection when grid is on."""
        if not getattr(canvas, "_show_grid", False):
            return pos
        from bimap.engine.tile_math import meters_per_pixel
        w = canvas.width()
        mpp = meters_per_pixel(canvas._center_lat, canvas._zoom)
        spacing_m = 500_000
        for s in (10, 25, 50, 100, 250, 500, 1000, 2500, 5000,
                  10000, 25000, 50000, 100000, 250000, 500000):
            if w / (s / mpp) < 25:
                spacing_m = s
                break
        spacing_lat = spacing_m / 111_320.0
        spacing_lon = spacing_m / (111_320.0 * math.cos(math.radians(canvas._center_lat)) + 1e-9)
        lat, lon = canvas.px_to_lat_lon(pos.x(), pos.y())
        snapped_lat = round(lat / spacing_lat) * spacing_lat
        snapped_lon = round(lon / spacing_lon) * spacing_lon
        snapped_px = canvas.lat_lon_to_px(snapped_lat, snapped_lon)
        return snapped_px if snapped_px else pos

    def _preview_cursor_coords(self, painter: QPainter, canvas: "TileWidget") -> None:
        """Show the lat/lon under the cursor, flipping sides near the canvas edges."""
        x, y = self._mouse_pos.x(), self._mouse_pos.y()
        lat, lon = canvas.px_to_lat_lon(x, y)
        text = f"Lat: {lat:.5f}  Lon: {lon:.5f}"
        font = QFont("Consolas", 9)
        metrics = QFontMetricsF(font)
        width, height = metrics.horizontalAdvance(text) + 10, metrics.height() + 6
        left = x + 16 if x + 16 + width <= canvas.width() else x - 8 - width
        top = y + 18 if y + 18 + height <= canvas.height() else y - 8 - height
        rect = QRectF(left, top, width, height)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(20, 20, 20, 200))
        painter.drawRoundedRect(rect, 4.0, 4.0)
        painter.setPen(QColor("#ffffff"))
        painter.setFont(font)
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)

    # ── Measurement preview ────────────────────────────────────────────────────

    def _preview_measurement(self, painter: QPainter, canvas: "TileWidget") -> None:
        """Draw the in-progress measurement path with segment distances."""
        # Show a simple crosshair when no points have been placed yet
        x, y = self._mouse_pos.x(), self._mouse_pos.y()
        if not self._measure_latlon:
            pen = QPen(QColor(255, 140, 0), 2)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawLine(QPointF(x - 10, y), QPointF(x + 10, y))
            painter.drawLine(QPointF(x, y - 10), QPointF(x, y + 10))
            painter.setPen(QColor(255, 200, 100, 180))
            painter.setFont(QFont("Consolas", 8))
            painter.drawText(QPointF(x + 12, y - 4), "click to start measuring")
            return

        # Re-project stored lat/lon -> current pixel coords each frame so that
        # the polyline stays correct after pan or zoom.
        screen_pts = [
            canvas.lat_lon_to_px(lat, lon) for lat, lon in self._measure_latlon
        ]

        # Draw lines from placed points to current cursor
        pen_line = QPen(QColor(255, 140, 0), 2, Qt.PenStyle.SolidLine)
        pen_cursor = QPen(QColor(255, 200, 50), 2, Qt.PenStyle.DashLine)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for i in range(1, len(screen_pts)):
            painter.setPen(pen_line)
            painter.drawLine(screen_pts[i - 1], screen_pts[i])
        painter.setPen(pen_cursor)
        painter.drawLine(screen_pts[-1], self._mouse_pos)

        # Vertex dots
        painter.setBrush(QColor(255, 140, 0))
        painter.setPen(QPen(QColor(255, 255, 255), 1))
        for pt in screen_pts:
            painter.drawEllipse(pt, 4.0, 4.0)

        # Segment distance + bearing labels (use re-projected screen_pts for positions)
        cumulative = 0.0
        seg_font = QFont("Consolas", 9)
        seg_font.setBold(True)
        painter.setFont(seg_font)
        for i in range(1, len(self._measure_latlon)):
            lat1, lon1 = self._measure_latlon[i - 1]
            lat2, lon2 = self._measure_latlon[i]
            dist = _haversine_m(lat1, lon1, lat2, lon2)
            cumulative += dist
            mid_x = (screen_pts[i - 1].x() + screen_pts[i].x()) / 2
            mid_y = (screen_pts[i - 1].y() + screen_pts[i].y()) / 2
            dist_str = _format_distance_m(dist)
            bear_str = _bearing_label(_bearing_deg(lat1, lon1, lat2, lon2))
            label = f"{dist_str}  {bear_str}"
            painter.setPen(QColor(0, 0, 0, 160))
            painter.drawText(QPointF(mid_x + 1, mid_y + 1), label)
            painter.setPen(QColor(255, 220, 50))
            painter.drawText(QPointF(mid_x, mid_y), label)

        # Total distance (and area if ≥ 3 points) at last placed point
        if len(self._measure_latlon) > 1:
            last = screen_pts[-1]
            total = f"\u03a3 {_format_distance_m(cumulative)}"
            painter.setPen(QColor(0, 0, 0, 180))
            painter.drawText(QPointF(last.x() + 9, last.y() - 9), total)
            painter.setPen(QColor(255, 240, 0))
            painter.drawText(QPointF(last.x() + 8, last.y() - 10), total)

        # Area overlay — shown when ≥ 3 points (treats the path as a closed polygon)
        if len(self._measure_latlon) >= 3:
            # Dashed closing line back to first vertex
            pen_close = QPen(QColor(255, 140, 0, 160), 1, Qt.PenStyle.DashLine)
            painter.setPen(pen_close)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawLine(screen_pts[-1], screen_pts[0])

            # Fill the polygon with a faint tint so the enclosed area is visible
            poly = QPolygonF(screen_pts)
            painter.setBrush(QColor(255, 140, 0, 30))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawPolygon(poly)

            # Compute and render the area label
            area_m2 = _spherical_area_m2(self._measure_latlon)
            if area_m2 >= 1_000_000:
                area_str = f"▣ {area_m2 / 1_000_000:.3f} km²"
            elif area_m2 >= 10_000:
                area_str = f"▣ {area_m2 / 10_000:.2f} ha"
            else:
                area_str = f"▣ {area_m2:.0f} m²"
            cx = sum(p.x() for p in screen_pts) / len(screen_pts)
            cy = sum(p.y() for p in screen_pts) / len(screen_pts)
            painter.setPen(QColor(0, 0, 0, 180))
            painter.drawText(QPointF(cx + 1, cy + 1), area_str)
            painter.setPen(QColor(255, 240, 0))
            painter.drawText(QPointF(cx, cy), area_str)

        # Bottom hint
        painter.setPen(QColor(255, 200, 100, 200))
        painter.setFont(QFont("Consolas", 8))
        painter.drawText(
            QPointF(8, canvas.height() - 8),
            "📏  click to add point  ·  Esc to clear"
        )
