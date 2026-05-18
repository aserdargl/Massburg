from __future__ import annotations

import json
import os
from functools import partial
from pathlib import Path

import numpy as np
import pyqtgraph as pg
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from mpl_toolkits.mplot3d import proj3d

try:
    import pyvista as pv
    from pyvistaqt import QtInteractor
except Exception:
    pv = None
    QtInteractor = None
from PyQt6.QtCore import QPoint, QSettings, QSize, Qt, QTimer
from PyQt6.QtGui import QBrush, QColor, QFont, QKeyEvent, QValidator
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QCheckBox,
    QColorDialog,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QSplitter,
    QStyle,
    QStyleOptionViewItem,
    QStyledItemDelegate,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from advanced_math_service import (
    AdvancedVariable,
    advanced_equation_symbol,
    clean_advanced_variable,
    evaluate_advanced_implicit,
    evaluate_advanced_plot,
    evaluate_advanced_surface,
    expression_variable_names,
)
from app_utils import attach_scientific_text_normalizer
from widgets import CompactButtonStepper, CompactDoubleButtonStepper, NoWheelDoubleSpinBox, NoWheelSpinBox, plotter_stepper_style_sheet
from ui.advanced_constants import *
from ui.advanced_dialog_widgets import (
    AdvancedEquationDelegate,
    ButtonSettingsDialog,
    EquationColorDialog,
    EquationDomainDialog,
    EquationExamplesDialog,
)
from ui.advanced_equation_mixin import AdvancedEquationMixin


class AdvancedRenderMixin:
    def _schedule_redraw(self, *, preserve_view: bool = False):
        if hasattr(self, "_redraw_timer"):
            self._preserve_plot_view_on_redraw = bool(self._preserve_plot_view_on_redraw or preserve_view)
            self._redraw_timer.start()

    def _clear_2d_plot_items(self):
        for item in [*self.plot_curve_items, *self.point_items, *self.point_labels]:
            self.plot_widget.removeItem(item)
        self.plot_curve_items.clear()
        self.point_items.clear()
        self.point_labels.clear()

    def _redraw_plot(self):
        try:
            preserve_view = bool(self._preserve_plot_view_on_redraw)
            variables = self._variables()
            angle_unit = self._angle_unit()
            self._sync_graph_toolbar_state()
            if self._plot_mode() == "Implicit":
                self._redraw_pyvista_implicit(variables, preserve_view=preserve_view)
                self._preserve_plot_view_on_redraw = False
                return
            equations = self._equation_entries()
            if self._plot_mode() == "3D":
                x_name = self._sweep_name(variables)
                y_name = self._surface_y_name(variables, x_name)
                if not y_name:
                    raise ValueError("3D requires at least two variables.")
                if self.btn_pyvista_engine.isChecked():
                    self._redraw_pyvista_surface(equations, variables, x_name, y_name, preserve_view=preserve_view)
                    self._preserve_plot_view_on_redraw = False
                    return
                self._redraw_matplot_surface(equations, variables, x_name, y_name, preserve_view=preserve_view)
                self._preserve_plot_view_on_redraw = False
                return
            self.plot_stack.setCurrentWidget(self.plot_widget)
            previous_view_range = self.plot_widget.viewRange() if preserve_view else None
            if preserve_view:
                self.plot_widget.disableAutoRange()
            self.plot_widget.setUpdatesEnabled(False)
            self._clear_2d_plot_items()
            status_parts = []
            aliases = self._equation_aliases(equations)
            equation_context = {}
            first_visible_result = None
            show_point = self._show_graph_point()
            try:
                for index, (label, expression) in enumerate(equations):
                    equation_variables = self._variables_for_equation_domain(variables, self._equation_domain(index))
                    result = evaluate_advanced_plot(
                        expression,
                        equation_variables,
                        self._sweep_name(equation_variables),
                        context_overrides=equation_context,
                        callable_aliases=aliases,
                        angle_unit=angle_unit,
                    )
                    symbol = advanced_equation_symbol(label)
                    if symbol:
                        equation_context[symbol] = result.y_values
                    if not self._equation_visible(index):
                        continue
                    range_mask = self._equation_range_mask(index, result.y_values)
                    if not range_mask.any():
                        continue
                    if first_visible_result is None:
                        first_visible_result = result
                    color = self._equation_plot_qcolor(index)
                    y_values = np.where(range_mask, result.y_values, np.nan)
                    curve = self.plot_widget.plot(result.x_values, y_values, pen=pg.mkPen(color, width=2.4))
                    self.plot_curve_items.append(curve)
                    point_visible = show_point and bool(self._equation_range_mask(index, np.array([result.point_y]))[0])
                    if point_visible:
                        point = pg.ScatterPlotItem(size=10, brush=pg.mkBrush(color), pen=pg.mkPen("#FFFFFF", width=1))
                        point.setData([result.point_x], [result.point_y])
                        self.plot_widget.addItem(point)
                        point_label = pg.TextItem(f"{label}: {result.point_y:.4g}", color="#111827", anchor=(0, 1))
                        point_label.setZValue(10 + index)
                        point_label.setPos(result.point_x, result.point_y)
                        self.plot_widget.addItem(point_label)
                        self.point_items.append(point)
                        self.point_labels.append(point_label)
                    status_parts.append(f"{label}: {result.sweep_name}={result.point_x:.4g}, y={result.point_y:.4g}, {self._equation_range_text(index)}")
                bottom_label = first_visible_result.sweep_name if first_visible_result is not None else self._sweep_name(variables)
                self.plot_widget.setTitle(f"{self._equation_type()} example", color="#0F172A", size="10pt")
                self.plot_widget.setLabel("bottom", f"<i>{bottom_label}</i>", **{"font-size": "10pt", "color": "#0F172A"})
                self.plot_widget.setLabel("left", "<i>F</i>", **{"font-size": "10pt", "color": "#0F172A"})
                self.status.setText(" | ".join(status_parts) if status_parts else "No visible equations.")
                if preserve_view and previous_view_range is not None:
                    self.plot_widget.setRange(xRange=previous_view_range[0], yRange=previous_view_range[1], padding=0)
                else:
                    self.plot_widget.enableAutoRange()
            finally:
                self.plot_widget.setUpdatesEnabled(True)
                self._preserve_plot_view_on_redraw = False
        except Exception as exc:
            self._preserve_plot_view_on_redraw = False
            self.plot_widget.setUpdatesEnabled(True)
            self.matplot_canvas.setUpdatesEnabled(True)
            self._clear_2d_plot_items()
            self.matplot_figure.clear()
            self.matplot_canvas.draw_idle()
            self.status.setText(str(exc))

    def _redraw_pyvista_surface(self, equations: list[tuple[str, str]], variables: list[AdvancedVariable], x_name: str, y_name: str, *, preserve_view: bool = False):
        self.plot_stack.setCurrentWidget(self.pyvista_widget)
        if pv is None or self.pyvista_plotter is None:
            self.status.setText("PyVistaQt needs a desktop graphics context. Use the normal app window to test this 3D engine.")
            return
        plotter = self.pyvista_plotter
        previous_camera = plotter.camera_position if preserve_view else None
        plotter.clear()
        plotter.set_background("white")
        status_parts = []
        first_result = None
        aliases = self._equation_aliases(equations)
        equation_context = {}
        point_context = {}
        show_point = self._show_graph_point()
        skipped_parts = []
        surface_grids = []
        for index, (label, expression) in enumerate(equations):
            try:
                equation_variables = self._variables_for_equation_domain(variables, self._equation_domain(index))
                result = evaluate_advanced_surface(
                    expression,
                    equation_variables,
                    x_name,
                    y_name,
                    samples=SURFACE_SAMPLE_COUNT,
                    context_overrides=equation_context,
                    point_context_overrides=point_context,
                    callable_aliases=aliases,
                    angle_unit=self._angle_unit(),
                )
            except Exception as exc:
                skipped_parts.append(f"{label}: {exc}")
                continue
            z_values = np.where(np.isfinite(result.z_grid), result.z_grid, np.nan)
            symbol = advanced_equation_symbol(label)
            if symbol:
                equation_context[symbol] = z_values
                point_context[symbol] = result.point_z
            if not self._equation_visible(index):
                continue
            range_mask = self._equation_range_mask(index, z_values)
            filtered_z_values = np.where(range_mask, z_values, np.nan)
            if not np.isfinite(filtered_z_values).any():
                continue
            if first_result is None:
                first_result = result
            color = self._equation_rgb_color(index)
            surface_grids.append(
                {
                    "index": index,
                    "label": label,
                    "role": self._equation_stl_role(index),
                    "color": color,
                    "x_grid": result.x_grid,
                    "y_grid": result.y_grid,
                    "z_grid": filtered_z_values,
                }
            )
            grid = pv.StructuredGrid(result.x_grid, result.y_grid, filtered_z_values)
            plotter.add_mesh(
                grid,
                color=color,
                opacity=0.72 if self._surface_fill_preview_enabled(surface_grids) else 1.0,
                smooth_shading=True,
                show_edges=True,
                edge_color="#CBD5E1",
                line_width=0.35,
            )
            point_visible = show_point and bool(self._equation_range_mask(index, np.array([result.point_z]))[0])
            if point_visible:
                point = pv.PolyData(np.array([[result.point_x, result.point_y, result.point_z]], dtype=float))
                plotter.add_mesh(point, color=color, opacity=1.0, point_size=16, render_points_as_spheres=True)
                plotter.add_point_labels(
                    point,
                    [label],
                    font_size=11,
                    text_color="#111827",
                    shape_color="white",
                    shape_opacity=0.75,
                    point_color=color,
                    point_size=0,
                    always_visible=True,
                )
            status_parts.append(f"{label}: {result.x_name}={result.point_x:.4g}, {result.y_name}={result.point_y:.4g}, z={result.point_z:.4g}, {self._equation_range_text(index)}")
        preview_count = self._add_pyvista_surface_fill_preview(plotter, surface_grids, skipped_parts)
        if first_result is None:
            plotter.render()
            self.status.setText("No visible equations." + (f" Skipped: {' | '.join(skipped_parts)}" if skipped_parts else ""))
            return
        plotter.show_grid(
            xtitle=first_result.x_name,
            ytitle=first_result.y_name,
            ztitle="F(x)",
            color="#64748B",
            grid="back",
            location="outer",
            font_size=9,
        )
        plotter.add_axes(
            xlabel=first_result.x_name,
            ylabel=first_result.y_name,
            zlabel="F(x)",
            color="#475569",
            line_width=1,
        )
        self._add_pyvista_scene_axes(plotter)
        self._apply_pyvista_camera(previous_camera=previous_camera)
        plotter.render()
        fill_status = [f"Fill preview: {preview_count} volume(s)"] if preview_count else []
        self.status.setText(" | ".join([*status_parts, *fill_status, *( [f"Skipped: {' | '.join(skipped_parts)}"] if skipped_parts else [] )]))

    def _redraw_pyvista_implicit(self, variables: list[AdvancedVariable], *, preserve_view: bool = False):
        self.plot_stack.setCurrentWidget(self.pyvista_widget)
        if pv is None or self.pyvista_plotter is None:
            self.status.setText("Implicit surfaces need PyVistaQt and a desktop graphics context.")
            return
        plotter = self.pyvista_plotter
        previous_camera = plotter.camera_position if preserve_view else None
        plotter.clear()
        plotter.set_background("white")
        visible_equations = self._visible_equation_rows()
        if not visible_equations:
            self.status.setText("No visible implicit equations.")
            plotter.render()
            return
        iso = float(self.implicit_iso_spin.value())
        thickness = max(0.0, float(self.implicit_thickness_spin.value()))
        iso_values = [iso] if thickness <= 0 else [iso - thickness / 2.0, iso + thickness / 2.0]
        meshes_added = 0
        first_result = None
        status_parts = []
        skipped_parts = []
        aliases = self._equation_aliases([(label, expression) for _row, label, expression in visible_equations])
        equation_context = {}
        point_context = {}
        for row, label, expression in visible_equations:
            try:
                domain = self._equation_domain(row)
                implicit_variables = self._implicit_variables_for_domain(variables, domain)
                result = evaluate_advanced_implicit(
                    expression,
                    implicit_variables,
                    samples=self._implicit_resolution(),
                    context_overrides=equation_context,
                    point_context_overrides=point_context,
                    callable_aliases=aliases,
                    angle_unit=self._angle_unit(),
                )
                if first_result is None:
                    first_result = result
                values = np.where(np.isfinite(result.values), result.values, np.nan)
                values = self._apply_implicit_domain(values, result, domain)
                symbol = advanced_equation_symbol(label)
                if symbol:
                    equation_context[symbol] = values
                    point_context[symbol] = result.point_value
                finite_values = values[np.isfinite(values)]
                if finite_values.size <= 0:
                    continue
                grid = self._pyvista_implicit_grid(result, values)
                for iso_value in iso_values:
                    if iso_value < float(np.nanmin(finite_values)) or iso_value > float(np.nanmax(finite_values)):
                        continue
                    mesh = grid.contour(isosurfaces=[float(iso_value)], scalars="F")
                    if getattr(mesh, "n_points", 0) <= 0:
                        continue
                    plotter.add_mesh(
                        mesh,
                        color=self._equation_rgb_color(row),
                        opacity=1.0,
                        smooth_shading=True,
                        show_edges=True,
                        edge_color="#1E293B",
                        line_width=0.7,
                        ambient=0.28,
                        diffuse=0.78,
                        specular=0.18,
                    )
                    meshes_added += 1
                status_parts.append(f"{label}: F={result.point_value:.4g}")
            except Exception as exc:
                skipped_parts.append(f"{label}: {exc}")
        if meshes_added <= 0:
            suffix = f" Skipped: {' | '.join(skipped_parts)}" if skipped_parts else ""
            self.status.setText(f"No implicit iso surface in the current x/y/z ranges.{suffix}")
            plotter.render()
            return
        result = first_result
        plotter.show_grid(
            xtitle=result.x_name,
            ytitle=result.y_name,
            ztitle=result.z_name,
            color="#64748B",
            grid="back",
            location="outer",
            font_size=9,
        )
        plotter.add_axes(
            xlabel=result.x_name,
            ylabel=result.y_name,
            zlabel=result.z_name,
            color="#475569",
            line_width=1,
        )
        self._add_pyvista_scene_axes(plotter)
        self._apply_pyvista_camera(previous_camera=previous_camera)
        plotter.render()
        self.status.setText(
            f"Implicit: iso={iso:.4g}, thickness={thickness:.4g}, grid={self._implicit_resolution()} | "
            + " | ".join([*status_parts, *( [f"Skipped: {' | '.join(skipped_parts)}"] if skipped_parts else [] )])
        )

    @staticmethod
    def _implicit_variables_for_domain(variables: list[AdvancedVariable], domain: dict) -> list[AdvancedVariable]:
        clean_domain = AdvancedEquationMixin._clean_equation_domain(domain)
        by_name = {variable.name: variable for variable in variables}
        resolved: dict[str, AdvancedVariable] = dict(by_name)
        for axis in ("x", "y", "z"):
            base = by_name.get(axis) or AdvancedVariable(name=axis, minimum=-10.0, maximum=10.0, current=0.0)
            axis_domain = clean_domain.get(axis) or {}
            minimum = float(axis_domain.get("min", base.minimum))
            maximum = float(axis_domain.get("max", base.maximum))
            if minimum > maximum:
                minimum, maximum = maximum, minimum
            if maximum <= minimum:
                maximum = minimum + 1.0
            current = min(max(float(axis_domain.get("current", base.current)), minimum), maximum)
            resolved[axis] = AdvancedVariable(
                name=axis,
                minimum=minimum,
                maximum=maximum,
                current=current,
                minimum_inclusive=bool(axis_domain.get("min_inclusive", base.minimum_inclusive)),
                maximum_inclusive=bool(axis_domain.get("max_inclusive", base.maximum_inclusive)),
            )
        return list(resolved.values())

    @staticmethod
    def _apply_implicit_domain(values: np.ndarray, result, domain: dict) -> np.ndarray:
        clean_domain = AdvancedEquationMixin._clean_equation_domain(domain)
        if not clean_domain:
            return values
        mask = np.ones(values.shape, dtype=bool)
        axes = {
            "x": np.asarray(result.x_values, dtype=float)[:, None, None],
            "y": np.asarray(result.y_values, dtype=float)[None, :, None],
            "z": np.asarray(result.z_values, dtype=float)[None, None, :],
        }
        for axis, axis_values in axes.items():
            axis_domain = clean_domain.get(axis) or {}
            if "min" in axis_domain:
                if bool(axis_domain.get("min_inclusive", True)):
                    mask &= axis_values >= float(axis_domain["min"])
                else:
                    mask &= axis_values > float(axis_domain["min"])
            if "max" in axis_domain:
                if bool(axis_domain.get("max_inclusive", True)):
                    mask &= axis_values <= float(axis_domain["max"])
                else:
                    mask &= axis_values < float(axis_domain["max"])
        return np.where(mask, values, np.nan)

    @staticmethod
    def _add_pyvista_scene_axes(plotter):
        try:
            plotter.add_bounding_box(color="#94A3B8", line_width=0.8)
        except Exception:
            return

    @staticmethod
    def _pyvista_implicit_grid(result, values: np.ndarray):
        dimensions = values.shape
        spacing = (
            float(result.x_values[1] - result.x_values[0]) if len(result.x_values) > 1 else 1.0,
            float(result.y_values[1] - result.y_values[0]) if len(result.y_values) > 1 else 1.0,
            float(result.z_values[1] - result.z_values[0]) if len(result.z_values) > 1 else 1.0,
        )
        origin = (float(result.x_values[0]), float(result.y_values[0]), float(result.z_values[0]))
        grid_class = getattr(pv, "ImageData", None) or getattr(pv, "UniformGrid")
        grid = grid_class(dimensions=dimensions, spacing=spacing, origin=origin)
        grid.point_data["F"] = np.asarray(values, dtype=float).ravel(order="F")
        return grid

    def _apply_pyvista_camera(self, *, previous_camera=None):
        if self.pyvista_plotter is None:
            return
        plotter = self.pyvista_plotter
        if previous_camera is not None:
            plotter.camera_position = previous_camera
            self._apply_pyvista_projection(plotter)
            try:
                plotter.reset_camera_clipping_range()
            except AttributeError:
                pass
            return
        plotter.reset_camera()
        bounds = plotter.bounds
        spans = np.array(
            [
                float(bounds[1] - bounds[0]),
                float(bounds[3] - bounds[2]),
                float(bounds[5] - bounds[4]),
            ],
            dtype=float,
        )
        center = np.array(
            [
                float((bounds[0] + bounds[1]) / 2.0),
                float((bounds[2] + bounds[3]) / 2.0),
                float((bounds[4] + bounds[5]) / 2.0),
            ],
            dtype=float,
        )
        distance = max(float(np.nanmax(np.where(np.isfinite(spans), spans, 0.0))), 1.0) * 2.5
        elevation = np.deg2rad(float(self._matplot_view_elev))
        azimuth = np.deg2rad(float(self._matplot_view_azim))
        direction = np.array(
            [
                np.cos(elevation) * np.cos(azimuth),
                np.cos(elevation) * np.sin(azimuth),
                np.sin(elevation),
            ],
            dtype=float,
        )
        norm = float(np.linalg.norm(direction))
        if norm <= 0:
            direction = np.array([1.0, -1.0, 0.5], dtype=float)
            norm = float(np.linalg.norm(direction))
        direction = direction / norm
        view_up = (0.0, 1.0, 0.0) if abs(float(direction[2])) > 0.92 else (0.0, 0.0, 1.0)
        position = center + direction * distance
        plotter.camera_position = (tuple(position), tuple(center), view_up)
        self._apply_pyvista_projection(plotter)
        try:
            plotter.reset_camera_clipping_range()
        except AttributeError:
            pass

    def _apply_pyvista_projection(self, plotter):
        camera = getattr(plotter, "camera", None)
        if camera is None:
            return
        try:
            if self._graph_perspective_enabled:
                camera.parallel_projection_off()
            else:
                camera.parallel_projection_on()
        except Exception:
            try:
                camera.parallel_projection = not bool(self._graph_perspective_enabled)
            except Exception:
                pass

    def _redraw_matplot_surface(self, equations: list[tuple[str, str]], variables: list[AdvancedVariable], x_name: str, y_name: str, *, preserve_view: bool = False):
        self.plot_stack.setCurrentWidget(self.matplot_canvas)
        previous_limits = None
        if preserve_view and self.matplot_figure.axes:
            previous_axes = self.matplot_figure.axes[0]
            if hasattr(previous_axes, "get_xlim3d"):
                previous_limits = (previous_axes.get_xlim3d(), previous_axes.get_ylim3d(), previous_axes.get_zlim3d())
        if preserve_view:
            self.matplot_canvas.setUpdatesEnabled(False)
        self.matplot_figure.clear()
        self.matplot_figure.patch.set_facecolor("#FFFFFF")
        axes = self.matplot_figure.add_subplot(111, projection="3d")
        sample_count = SURFACE_SAMPLE_COUNT
        edge_color = "#64748B" if sample_count <= 45 else "#FFFFFF"
        line_width = 0.22 if sample_count <= 45 else 0.12
        status_parts = []
        first_result = None
        aliases = self._equation_aliases(equations)
        equation_context = {}
        point_context = {}
        show_point = self._show_graph_point()
        skipped_parts = []
        surface_grids = []
        for index, (label, expression) in enumerate(equations):
            try:
                equation_variables = self._variables_for_equation_domain(variables, self._equation_domain(index))
                result = evaluate_advanced_surface(
                    expression,
                    equation_variables,
                    x_name,
                    y_name,
                    samples=sample_count,
                    context_overrides=equation_context,
                    point_context_overrides=point_context,
                    callable_aliases=aliases,
                    angle_unit=self._angle_unit(),
                )
            except Exception as exc:
                skipped_parts.append(f"{label}: {exc}")
                continue
            z_values = np.where(np.isfinite(result.z_grid), result.z_grid, np.nan)
            symbol = advanced_equation_symbol(label)
            if symbol:
                equation_context[symbol] = z_values
                point_context[symbol] = result.point_z
            if not self._equation_visible(index):
                continue
            range_mask = self._equation_range_mask(index, z_values)
            filtered_z_values = np.where(range_mask, z_values, np.nan)
            if not np.isfinite(filtered_z_values).any():
                continue
            if first_result is None:
                first_result = result
            color = self._equation_matplotlib_rgba(index)
            surface_grids.append(
                {
                    "index": index,
                    "label": label,
                    "role": self._equation_stl_role(index),
                    "color": color,
                    "x_grid": result.x_grid,
                    "y_grid": result.y_grid,
                    "z_grid": filtered_z_values,
                }
            )
            surface_kwargs = {"color": color} if len(equations) > 1 else {"cmap": "viridis"}
            axes.plot_surface(
                result.x_grid,
                result.y_grid,
                filtered_z_values,
                edgecolor=edge_color,
                linewidth=line_width,
                antialiased=True,
                alpha=1.0,
                rstride=1,
                cstride=1,
                **surface_kwargs,
            )
            point_label = f"{label}: {result.x_name}={result.point_x:.4g}, {result.y_name}={result.point_y:.4g}, z={result.point_z:.4g}"
            if show_point and bool(self._equation_range_mask(index, np.array([result.point_z]))[0]):
                self._draw_visible_surface_point(axes, result, filtered_z_values, point_label, color=color, offset_index=index)
            status_parts.append(f"{point_label}, {self._equation_range_text(index)}")
        preview_count = self._add_matplot_surface_fill_preview(axes, surface_grids)
        if self._surface_fill_preview_enabled(surface_grids) and not self._surface_fill_preview_pairs(surface_grids):
            skipped_parts.append("Fill preview needs two surfaces, paired Lower/Upper roles, or one surface with positive Thickness.")
        if first_result is None:
            self.matplot_canvas.draw_idle()
            if preserve_view:
                self.matplot_canvas.setUpdatesEnabled(True)
            self.status.setText("No visible equations." + (f" Skipped: {' | '.join(skipped_parts)}" if skipped_parts else ""))
            return
        title = f"{self._equation_type()} example: {first_result.x_name}, {first_result.y_name} -> F"
        axes.set_title(title, fontsize=10, fontweight="semibold", color="#0F172A", pad=10)
        axes.set_xlabel(f"${first_result.x_name}$", labelpad=8, fontsize=9, color="#0F172A")
        axes.set_ylabel(f"${first_result.y_name}$", labelpad=8, fontsize=9, color="#0F172A")
        axes.set_zlabel("$F(x,y)$", labelpad=8, fontsize=9, color="#0F172A")
        axes.set_box_aspect((1.35, 1.0, 0.62))
        axes.view_init(elev=self._matplot_view_elev, azim=self._matplot_view_azim)
        self._apply_matplot_projection(axes)
        if previous_limits is not None:
            axes.set_xlim3d(previous_limits[0])
            axes.set_ylim3d(previous_limits[1])
            axes.set_zlim3d(previous_limits[2])
        axes.grid(True)
        for axis in (axes.xaxis, axes.yaxis, axes.zaxis):
            axis.pane.set_facecolor((0.98, 0.99, 1.0, 1.0))
            axis.pane.set_edgecolor((0.79, 0.86, 0.93, 1.0))
            axis._axinfo["grid"]["color"] = (0.68, 0.74, 0.82, 0.72)
            axis._axinfo["grid"]["linewidth"] = 0.65
        axes.tick_params(axis="both", labelsize=8, colors="#334155", pad=2)
        axes.tick_params(axis="z", labelsize=8, colors="#334155", pad=2)
        self.matplot_figure.subplots_adjust(left=0.02, right=0.96, bottom=0.04, top=0.91)
        self.matplot_canvas.draw_idle()
        if preserve_view:
            self.matplot_canvas.setUpdatesEnabled(True)
        fill_status = [f"Fill preview: {preview_count} volume(s)"] if preview_count else []
        self.status.setText(" | ".join([*status_parts, *fill_status, *( [f"Skipped: {' | '.join(skipped_parts)}"] if skipped_parts else [] )]))

    def _surface_fill_preview_enabled(self, surface_grids: list[dict]) -> bool:
        if bool(getattr(self, "_stl_fill_between", False)) or bool(getattr(self, "_show_infill_preview", False)):
            return True
        roles = {str(surface.get("role") or "auto").lower() for surface in surface_grids}
        return "lower" in roles and "upper" in roles

    def _surface_fill_preview_pairs(self, surface_grids: list[dict]) -> list[dict]:
        if not surface_grids or not self._surface_fill_preview_enabled(surface_grids):
            return []
        pairs: list[dict] = []
        lower_surfaces = [surface for surface in surface_grids if surface.get("role") == "lower"]
        upper_surfaces = [surface for surface in surface_grids if surface.get("role") == "upper"]
        if lower_surfaces or upper_surfaces:
            for pair_index in range(min(len(lower_surfaces), len(upper_surfaces))):
                lower_surface = lower_surfaces[pair_index]
                upper_surface = upper_surfaces[pair_index]
                if np.asarray(lower_surface["z_grid"]).shape != np.asarray(upper_surface["z_grid"]).shape:
                    continue
                pairs.append(
                    {
                        "label": f"{lower_surface['label']} - {upper_surface['label']}",
                        "color": upper_surface.get("color") or lower_surface.get("color") or "#64748B",
                        "x_grid": lower_surface["x_grid"],
                        "y_grid": lower_surface["y_grid"],
                        "lower_z": np.minimum(lower_surface["z_grid"], upper_surface["z_grid"]),
                        "upper_z": np.maximum(lower_surface["z_grid"], upper_surface["z_grid"]),
                    }
                )
            return pairs

        if len(surface_grids) >= 2:
            for pair_index in range(0, len(surface_grids) - 1, 2):
                first_surface = surface_grids[pair_index]
                second_surface = surface_grids[pair_index + 1]
                if np.asarray(first_surface["z_grid"]).shape != np.asarray(second_surface["z_grid"]).shape:
                    continue
                pairs.append(
                    {
                        "label": f"{first_surface['label']} - {second_surface['label']}",
                        "color": second_surface.get("color") or first_surface.get("color") or "#64748B",
                        "x_grid": first_surface["x_grid"],
                        "y_grid": first_surface["y_grid"],
                        "lower_z": np.minimum(first_surface["z_grid"], second_surface["z_grid"]),
                        "upper_z": np.maximum(first_surface["z_grid"], second_surface["z_grid"]),
                    }
                )
            return pairs

        thickness = max(0.0, float(getattr(self, "_stl_thickness", 0.0)))
        if len(surface_grids) == 1 and thickness > 0:
            half = thickness / 2.0
            surface = surface_grids[0]
            z_grid = surface["z_grid"]
            pairs.append(
                {
                    "label": surface["label"],
                    "color": surface.get("color") or "#64748B",
                    "x_grid": surface["x_grid"],
                    "y_grid": surface["y_grid"],
                    "lower_z": z_grid - half,
                    "upper_z": z_grid + half,
                }
            )
        return pairs

    def _add_pyvista_surface_fill_preview(self, plotter, surface_grids: list[dict], skipped_parts: list[str]) -> int:
        if pv is None:
            return 0
        added = 0
        pairs = self._surface_fill_preview_pairs(surface_grids)
        if self._surface_fill_preview_enabled(surface_grids) and not pairs:
            skipped_parts.append("Fill preview needs two surfaces, paired Lower/Upper roles, or one surface with positive Thickness.")
            return 0
        for pair in pairs:
            try:
                mesh = self._surface_grids_to_filled_stl_mesh(
                    pair["x_grid"],
                    pair["y_grid"],
                    pair["lower_z"],
                    pair["upper_z"],
                )
                if mesh is None or getattr(mesh, "n_points", 0) <= 0:
                    continue
                plotter.add_mesh(
                    mesh,
                    color=pair.get("color") or "#64748B",
                    opacity=0.22,
                    smooth_shading=True,
                    show_edges=True,
                    edge_color="#334155",
                    line_width=0.45,
                    ambient=0.34,
                    diffuse=0.72,
                )
                if bool(getattr(self, "_show_infill_preview", False)):
                    infill = self._pyvista_surface_infill_lines(pair["x_grid"], pair["y_grid"], pair["lower_z"], pair["upper_z"])
                    if infill is not None and getattr(infill, "n_points", 0) > 0:
                        plotter.add_mesh(infill, color="#0F172A", opacity=0.45, line_width=1.2)
                added += 1
            except Exception as exc:
                skipped_parts.append(f"{pair.get('label', 'Fill preview')}: {exc}")
        return added

    @staticmethod
    def _pyvista_surface_infill_lines(x_grid: np.ndarray, y_grid: np.ndarray, lower_z: np.ndarray, upper_z: np.ndarray):
        valid = np.isfinite(x_grid) & np.isfinite(y_grid) & np.isfinite(lower_z) & np.isfinite(upper_z)
        if valid.shape[0] < 2 or valid.shape[1] < 2:
            return None
        rows, columns = valid.shape
        step_i = max(2, rows // 8)
        step_j = max(2, columns // 8)
        points = []
        lines = []
        for i in range(0, rows, step_i):
            for j in range(0, columns, step_j):
                if not bool(valid[i, j]):
                    continue
                start = len(points)
                points.append((float(x_grid[i, j]), float(y_grid[i, j]), float(lower_z[i, j])))
                points.append((float(x_grid[i, j]), float(y_grid[i, j]), float(upper_z[i, j])))
                lines.extend([2, start, start + 1])
        if not points:
            return None
        return pv.PolyData(np.asarray(points, dtype=float), np.asarray(lines, dtype=np.int64))

    def _add_matplot_surface_fill_preview(self, axes, surface_grids: list[dict]) -> int:
        added = 0
        for pair in self._surface_fill_preview_pairs(surface_grids):
            color = pair.get("color") or "#64748B"
            x_grid = np.asarray(pair["x_grid"], dtype=float)
            y_grid = np.asarray(pair["y_grid"], dtype=float)
            lower_z = np.asarray(pair["lower_z"], dtype=float)
            upper_z = np.asarray(pair["upper_z"], dtype=float)
            valid = np.isfinite(x_grid) & np.isfinite(y_grid) & np.isfinite(lower_z) & np.isfinite(upper_z)
            if valid.shape[0] < 2 or valid.shape[1] < 2 or not valid.any():
                continue
            lower_plot = np.where(valid, lower_z, np.nan)
            upper_plot = np.where(valid, upper_z, np.nan)
            axes.plot_surface(x_grid, y_grid, lower_plot, color=color, alpha=0.18, edgecolor="#334155", linewidth=0.12)
            axes.plot_surface(x_grid, y_grid, upper_plot, color=color, alpha=0.18, edgecolor="#334155", linewidth=0.12)
            self._plot_matplot_fill_walls(axes, x_grid, y_grid, lower_plot, upper_plot, color)
            if bool(getattr(self, "_show_infill_preview", False)):
                self._plot_matplot_infill_lines(axes, x_grid, y_grid, lower_plot, upper_plot)
            added += 1
        return added

    def _set_infill_preview_enabled(self, enabled: bool):
        self._show_infill_preview = bool(enabled)
        self._schedule_redraw(preserve_view=True)

    @staticmethod
    def _plot_matplot_fill_walls(axes, x_grid: np.ndarray, y_grid: np.ndarray, lower_z: np.ndarray, upper_z: np.ndarray, color):
        wall_indices = (
            (0, slice(None)),
            (-1, slice(None)),
            (slice(None), 0),
            (slice(None), -1),
        )
        for row_index, column_index in wall_indices:
            x_edge = np.asarray(x_grid[row_index, column_index], dtype=float)
            y_edge = np.asarray(y_grid[row_index, column_index], dtype=float)
            lower_edge = np.asarray(lower_z[row_index, column_index], dtype=float)
            upper_edge = np.asarray(upper_z[row_index, column_index], dtype=float)
            x_wall = np.vstack((x_edge, x_edge))
            y_wall = np.vstack((y_edge, y_edge))
            z_wall = np.vstack((lower_edge, upper_edge))
            axes.plot_surface(x_wall, y_wall, z_wall, color=color, alpha=0.20, edgecolor="#334155", linewidth=0.12)

    @staticmethod
    def _plot_matplot_infill_lines(axes, x_grid: np.ndarray, y_grid: np.ndarray, lower_z: np.ndarray, upper_z: np.ndarray):
        valid = np.isfinite(x_grid) & np.isfinite(y_grid) & np.isfinite(lower_z) & np.isfinite(upper_z)
        rows, columns = valid.shape
        step_i = max(2, rows // 8)
        step_j = max(2, columns // 8)
        for i in range(0, rows, step_i):
            for j in range(0, columns, step_j):
                if bool(valid[i, j]):
                    axes.plot(
                        [x_grid[i, j], x_grid[i, j]],
                        [y_grid[i, j], y_grid[i, j]],
                        [lower_z[i, j], upper_z[i, j]],
                        color="#0F172A",
                        linewidth=0.45,
                        alpha=0.45,
                    )

    def _draw_visible_surface_point(self, axes, result, z_values, point_label: str, *, color: str = "#DC2626", offset_index: int = 0):
        finite_z = z_values[np.isfinite(z_values)]
        if finite_z.size:
            z_min = min(float(np.nanmin(finite_z)), float(result.point_z))
            z_max = max(float(np.nanmax(finite_z)), float(result.point_z))
        else:
            z_min = float(result.point_z) - 0.5
            z_max = float(result.point_z) + 0.5
        z_span = max(abs(z_max - z_min), 1.0)
        guide_min = z_min - z_span * 0.015
        guide_max = z_max + z_span * 0.015
        axes.plot(
            [result.point_x, result.point_x],
            [result.point_y, result.point_y],
            [guide_min, guide_max],
            color="#7F1D1D",
            linewidth=1.2,
            alpha=0.75,
            zorder=80,
        )
        axes.scatter(
            [result.point_x],
            [result.point_y],
            [result.point_z],
            color=color,
            edgecolors="#FFFFFF",
            linewidths=1.4,
            s=58,
            depthshade=False,
            zorder=90,
        )

        projected_x, projected_y, _projected_z = proj3d.proj_transform(
            result.point_x,
            result.point_y,
            result.point_z,
            axes.get_proj(),
        )
        display_x, display_y = axes.transData.transform((projected_x, projected_y))
        axes_x, axes_y = axes.transAxes.inverted().transform((display_x, display_y))
        axes.plot(
            [axes_x],
            [axes_y],
            marker="o",
            markersize=11,
            markerfacecolor="#111827",
            markeredgewidth=0,
            linestyle="None",
            transform=axes.transAxes,
            zorder=1000,
            clip_on=False,
        )
        axes.plot(
            [axes_x],
            [axes_y],
            marker="o",
            markersize=8,
            markerfacecolor=color,
            markeredgecolor="#FFFFFF",
            markeredgewidth=1.4,
            linestyle="None",
            transform=axes.transAxes,
            zorder=1001,
            clip_on=False,
        )
        axes.annotate(
            point_label,
            xy=(axes_x, axes_y),
            xycoords="axes fraction",
            xytext=(8, 8 + 14 * int(offset_index)),
            textcoords="offset points",
            color="#111827",
            fontsize=8,
            zorder=1002,
            bbox={"boxstyle": "round,pad=0.18", "fc": "#FFFFFF", "ec": "#CBD5E1", "lw": 0.8, "alpha": 0.92},
        )
