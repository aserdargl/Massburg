from pathlib import Path

import numpy as np
from PyQt6.QtWidgets import QFileDialog, QMessageBox

try:
    import pyvista as pv
except Exception:
    pv = None

from advanced_math_service import (
    AdvancedVariable,
    advanced_equation_symbol,
    evaluate_advanced_implicit,
    evaluate_advanced_plot,
    evaluate_advanced_surface,
)
from ui.advanced_constants import IMPLICIT_RESOLUTION_PRESETS


class AdvancedSTLMixin:
    def _implicit_resolution(self) -> int:
        for button in getattr(self, "implicit_resolution_buttons", {}).values():
            if button.isChecked():
                return int(button.property("implicitResolution") or IMPLICIT_RESOLUTION_PRESETS["Med"])
        return IMPLICIT_RESOLUTION_PRESETS["Med"]

    def _implicit_preview_resolution(self) -> int:
        try:
            export_resolution = int(getattr(self, "_stl_resolution", IMPLICIT_RESOLUTION_PRESETS["Med"]))
        except (TypeError, ValueError):
            export_resolution = IMPLICIT_RESOLUTION_PRESETS["Med"]
        return max(self._implicit_resolution(), max(20, min(180, export_resolution)))

    def _set_stl_resolution(self, value: int):
        self._stl_resolution = max(20, min(180, int(value)))
        self.status.setText(f"Preview/export resolution: {self._stl_resolution}")
        self._schedule_redraw(preserve_view=True)

    def _set_stl_watertight(self, enabled: bool):
        self._stl_watertight = bool(enabled)
        self.status.setText(f"STL watertight: {'on' if self._stl_watertight else 'off'}")

    def _set_stl_fill_between(self, enabled: bool):
        self._stl_fill_between = bool(enabled)
        self.status.setText(f"STL fill between: {'on' if self._stl_fill_between else 'off'}")
        self._schedule_redraw(preserve_view=True)

    def _sync_stl_controls_from_state(self):
        if hasattr(self, "stl_resolution_stepper"):
            self.stl_resolution_stepper.setValue(int(self._stl_resolution))
        if hasattr(self, "btn_stl_watertight"):
            self.btn_stl_watertight.setChecked(bool(self._stl_watertight))
        if hasattr(self, "btn_stl_fill_between"):
            self.btn_stl_fill_between.setChecked(bool(self._stl_fill_between))

    def _export_stl(self):
        if pv is None:
            self.status.setText("STL export needs PyVista.")
            QMessageBox.warning(self, "Export STL", "PyVista is required for STL export.")
            return
        selected, _filter = QFileDialog.getSaveFileName(
            self,
            "Export STL",
            str(Path(__file__).resolve().parents[1] / f"{self._equation_type().replace('/', '_').replace(' ', '_').lower()}.stl"),
            "STL mesh (*.stl);;All files (*)",
        )
        if not selected:
            return
        path = Path(selected)
        if path.suffix == "":
            path = path.with_suffix(".stl")
        try:
            mesh, warnings = self._build_stl_mesh()
            if mesh is None or getattr(mesh, "n_points", 0) <= 0:
                raise ValueError("No exportable STL mesh was generated.")
            open_edges = self._mesh_open_edge_count(mesh)
            if open_edges > 0:
                warnings.append(f"Mesh has {open_edges} open boundary edges. It may not be watertight for 3D printing.")
            if warnings:
                response = QMessageBox.warning(
                    self,
                    "Export STL",
                    "\n".join(warnings) + "\n\nExport anyway?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if response != QMessageBox.StandardButton.Yes:
                    self.status.setText("STL export canceled.")
                    return
            mesh.save(str(path))
        except Exception as exc:
            self.status.setText(f"STL export failed: {exc}")
            QMessageBox.warning(self, "Export STL", str(exc))
            return
        self.status.setText(f"STL exported: {path.name}")

    def _export_implicit_stl(self):
        self._export_stl()

    def _build_stl_mesh(self):
        variables = self._variables()
        if self._plot_mode() == "Implicit":
            return self._build_implicit_stl_mesh(variables, resolution=self._stl_resolution)
        equations = self._equation_entries()
        if self._plot_mode() == "3D":
            x_name = self._sweep_name(variables)
            y_name = self._surface_y_name(variables, x_name)
            if not y_name:
                raise ValueError("3D STL export requires at least two variables.")
            return self._build_surface_stl_mesh(equations, variables, x_name, y_name)
        return self._build_curve_stl_mesh(equations, variables)

    def _build_implicit_stl_mesh(self, variables: list[AdvancedVariable], thickness: float | None = None, resolution: int | None = None):
        visible_equations = self._visible_equation_rows()
        if not visible_equations:
            raise ValueError("No visible implicit equations.")
        iso = float(self.implicit_iso_spin.value())
        thickness = max(0.0, float(self.implicit_thickness_spin.value() if thickness is None else thickness))
        samples = int(self._implicit_resolution() if resolution is None else resolution)
        if thickness <= 0:
            warnings = ["Thickness is 0. Exporting a single iso surface may not create a closed/watertight STL."]
        else:
            warnings = []
        meshes = []
        skipped = []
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
                    samples=samples,
                    context_overrides=equation_context,
                    point_context_overrides=point_context,
                    callable_aliases=aliases,
                    angle_unit=self._angle_unit(),
                )
                values = np.where(np.isfinite(result.values), result.values, np.nan)
                values = self._apply_implicit_domain(values, result, domain)
                symbol = advanced_equation_symbol(label)
                if symbol:
                    equation_context[symbol] = values
                    point_context[symbol] = result.point_value
                finite_values = values[np.isfinite(values)]
                if finite_values.size <= 0:
                    raise ValueError("No finite implicit values in the current domain.")
                grid = self._pyvista_implicit_grid(result, values)
                row_thickness = self._equation_effective_thickness(row, fallback=thickness)
                mesh = self._mesh_from_implicit_grid(grid, finite_values, iso, row_thickness, direction=self._equation_thickness_direction(row))
                if mesh is None or getattr(mesh, "n_points", 0) <= 0:
                    raise ValueError("No mesh at the selected iso/thickness.")
                meshes.append(mesh)
            except Exception as exc:
                skipped.append(f"{label}: {exc}")
        if not meshes:
            raise ValueError("No implicit mesh could be generated. " + (" | ".join(skipped) if skipped else ""))
        if skipped:
            warnings.append("Skipped equations: " + " | ".join(skipped))
        combined = meshes[0]
        for mesh in meshes[1:]:
            combined = combined.merge(mesh)
        combined = combined.triangulate().clean()
        return combined, warnings

    def _build_surface_stl_mesh(self, equations: list[tuple[str, str]], variables: list[AdvancedVariable], x_name: str, y_name: str):
        aliases = self._equation_aliases(equations)
        equation_context = {}
        point_context = {}
        meshes = []
        surface_grids = []
        warnings = []
        skipped = []
        for index, (label, expression) in enumerate(equations):
            if not self._equation_visible(index):
                continue
            try:
                equation_variables = self._variables_for_equation_domain(variables, self._equation_domain(index))
                result = evaluate_advanced_surface(
                    expression,
                    equation_variables,
                    x_name,
                    y_name,
                    samples=self._stl_resolution,
                    context_overrides=equation_context,
                    point_context_overrides=point_context,
                    callable_aliases=aliases,
                    angle_unit=self._angle_unit(),
                )
                z_values = np.where(self._equation_range_mask(index, result.z_grid), result.z_grid, np.nan)
                symbol = advanced_equation_symbol(label)
                if symbol:
                    equation_context[symbol] = z_values
                    point_context[symbol] = result.point_z
                surface_grids.append(
                    {
                        "index": index,
                        "label": label,
                        "role": self._equation_stl_role(index),
                        "thickness": self._equation_effective_thickness(index),
                        "thickness_direction": self._equation_thickness_direction(index),
                        "x_grid": result.x_grid,
                        "y_grid": result.y_grid,
                        "z_grid": z_values,
                    }
                )
                if self._stl_fill_between:
                    continue
                mesh = self._surface_grid_to_stl_mesh(
                    result.x_grid,
                    result.y_grid,
                    z_values,
                    thickness=self._equation_effective_thickness(index),
                    direction=self._equation_thickness_direction(index),
                )
                if mesh is None or getattr(mesh, "n_points", 0) <= 0:
                    raise ValueError("No finite surface mesh.")
                meshes.append(mesh)
            except Exception as exc:
                skipped.append(f"{label}: {exc}")
        if self._stl_fill_between:
            meshes.extend(self._filled_surface_meshes(surface_grids, skipped, warnings))
        if not meshes:
            raise ValueError("No surface STL mesh could be generated. " + (" | ".join(skipped) if skipped else ""))
        if skipped:
            warnings.append("Skipped equations: " + " | ".join(skipped))
        return self._combine_stl_meshes(meshes), warnings

    def _filled_surface_meshes(self, surface_grids: list[dict], skipped: list[str], warnings: list[str]) -> list:
        meshes = []
        lower_surfaces = [surface for surface in surface_grids if surface.get("role") == "lower"]
        upper_surfaces = [surface for surface in surface_grids if surface.get("role") == "upper"]
        if lower_surfaces or upper_surfaces:
            pair_count = min(len(lower_surfaces), len(upper_surfaces))
            for pair_index in range(pair_count):
                lower_surface = lower_surfaces[pair_index]
                upper_surface = upper_surfaces[pair_index]
                mesh = self._surface_grids_to_filled_stl_mesh(
                    lower_surface["x_grid"],
                    lower_surface["y_grid"],
                    lower_surface["z_grid"],
                    upper_surface["z_grid"],
                )
                if mesh is None or getattr(mesh, "n_points", 0) <= 0:
                    skipped.append(f"{lower_surface['label']}/{upper_surface['label']}: no closed volume between these surfaces")
                    continue
                meshes.append(mesh)
            if len(lower_surfaces) != len(upper_surfaces):
                warnings.append("Fill Between has unmatched Lower/Upper STL roles.")
            return meshes

        if len(surface_grids) >= 2:
            for pair_index in range(0, len(surface_grids) - 1, 2):
                first_surface = surface_grids[pair_index]
                second_surface = surface_grids[pair_index + 1]
                mesh = self._surface_grids_to_filled_stl_mesh(
                    first_surface["x_grid"],
                    first_surface["y_grid"],
                    first_surface["z_grid"],
                    second_surface["z_grid"],
                )
                if mesh is None or getattr(mesh, "n_points", 0) <= 0:
                    skipped.append(f"{first_surface['label']}/{second_surface['label']}: no closed volume between these surfaces")
                    continue
                meshes.append(mesh)
            if len(surface_grids) % 2:
                warnings.append(f"Fill Between ignored unpaired surface: {surface_grids[-1]['label']}")
            return meshes

        thickened_surfaces = [surface for surface in surface_grids if max(0.0, float(surface.get("thickness") or 0.0)) > 0]
        if thickened_surfaces:
            for surface in surface_grids:
                thickness = max(0.0, float(surface.get("thickness") or 0.0))
                if thickness <= 0:
                    continue
                z_grid = surface["z_grid"]
                lower_z, upper_z = self._surface_thickness_bounds(z_grid, thickness, str(surface.get("thickness_direction") or "middle"))
                mesh = self._surface_grids_to_filled_stl_mesh(
                    surface["x_grid"],
                    surface["y_grid"],
                    lower_z,
                    upper_z,
                )
                if mesh is None or getattr(mesh, "n_points", 0) <= 0:
                    skipped.append(f"{surface['label']}: no closed thickness volume")
                    continue
                meshes.append(mesh)
            return meshes

        if len(surface_grids) == 1:
            warnings.append("Fill Between needs a second surface or a positive Thickness for a single surface.")
        return meshes

    def _surface_grids_to_filled_stl_mesh(
        self,
        x_grid: np.ndarray,
        y_grid: np.ndarray,
        first_z: np.ndarray,
        second_z: np.ndarray,
    ):
        x_grid = np.asarray(x_grid, dtype=float)
        y_grid = np.asarray(y_grid, dtype=float)
        first_z = np.asarray(first_z, dtype=float)
        second_z = np.asarray(second_z, dtype=float)
        if x_grid.shape != y_grid.shape or x_grid.shape != first_z.shape or first_z.shape != second_z.shape:
            raise ValueError("Fill Between needs paired surfaces with matching x/y grids.")
        valid_points = np.isfinite(x_grid) & np.isfinite(y_grid) & np.isfinite(first_z) & np.isfinite(second_z)
        if valid_points.shape[0] < 2 or valid_points.shape[1] < 2:
            return None
        lower_z = np.minimum(first_z, second_z)
        upper_z = np.maximum(first_z, second_z)
        rows, columns = x_grid.shape
        upper_points = np.column_stack((x_grid.reshape(-1), y_grid.reshape(-1), upper_z.reshape(-1)))
        lower_points = np.column_stack((x_grid.reshape(-1), y_grid.reshape(-1), lower_z.reshape(-1)))
        points = np.vstack((upper_points, lower_points))
        lower_offset = rows * columns

        def upper_id(i: int, j: int) -> int:
            return i * columns + j

        def lower_id(i: int, j: int) -> int:
            return lower_offset + i * columns + j

        cell_valid = (
            valid_points[:-1, :-1]
            & valid_points[1:, :-1]
            & valid_points[1:, 1:]
            & valid_points[:-1, 1:]
        )
        faces: list[int] = []

        def add_quad(a: int, b: int, c: int, d: int):
            faces.extend([4, a, b, c, d])

        for i in range(rows - 1):
            for j in range(columns - 1):
                if not bool(cell_valid[i, j]):
                    continue
                u00 = upper_id(i, j)
                u10 = upper_id(i + 1, j)
                u11 = upper_id(i + 1, j + 1)
                u01 = upper_id(i, j + 1)
                l00 = lower_id(i, j)
                l10 = lower_id(i + 1, j)
                l11 = lower_id(i + 1, j + 1)
                l01 = lower_id(i, j + 1)
                add_quad(u00, u10, u11, u01)
                add_quad(l01, l11, l10, l00)
                if i == 0 or not bool(cell_valid[i - 1, j]):
                    add_quad(u00, u01, l01, l00)
                if i == rows - 2 or not bool(cell_valid[i + 1, j]):
                    add_quad(u10, l10, l11, u11)
                if j == 0 or not bool(cell_valid[i, j - 1]):
                    add_quad(u00, l00, l10, u10)
                if j == columns - 2 or not bool(cell_valid[i, j + 1]):
                    add_quad(u01, u11, l11, l01)
        if not faces:
            return None
        mesh = pv.PolyData(points, np.asarray(faces, dtype=np.int64)).triangulate().clean()
        try:
            mesh.clear_data()
        except Exception:
            pass
        return self._fill_mesh_holes(mesh) if self._stl_watertight else mesh

    def _surface_grid_to_stl_mesh(self, x_grid: np.ndarray, y_grid: np.ndarray, z_grid: np.ndarray, *, thickness: float | None = None, direction: str = "middle"):
        valid = np.isfinite(x_grid) & np.isfinite(y_grid) & np.isfinite(z_grid)
        if not valid.any():
            return None
        safe_z = np.where(valid, z_grid, np.nanmedian(z_grid[valid]))
        thickness = max(0.0, float(0.0 if thickness is None else thickness))
        if thickness > 0:
            lower_z, upper_z = self._surface_thickness_bounds(safe_z, thickness, direction)
            return self._surface_grids_to_filled_stl_mesh(x_grid, y_grid, lower_z, upper_z)
        grid = pv.StructuredGrid(np.asarray(x_grid, dtype=float), np.asarray(y_grid, dtype=float), np.asarray(safe_z, dtype=float))
        mesh = self._extract_volume_surface(grid).triangulate().clean()
        try:
            mesh.clear_data()
        except Exception:
            pass
        if self._stl_watertight:
            mesh = self._fill_mesh_holes(mesh)
        return mesh

    def _build_curve_stl_mesh(self, equations: list[tuple[str, str]], variables: list[AdvancedVariable]):
        aliases = self._equation_aliases(equations)
        equation_context = {}
        meshes = []
        warnings = []
        skipped = []
        parametric_components: dict[str, np.ndarray] = {}
        parametric_sweep = None
        for index, (label, expression) in enumerate(equations):
            try:
                equation_variables = self._variables_for_equation_domain(variables, self._equation_domain(index))
                sweep_name = self._sweep_name(equation_variables)
                result = evaluate_advanced_plot(
                    expression,
                    equation_variables,
                    sweep_name,
                    samples=max(80, self._stl_resolution * 8),
                    context_overrides=equation_context,
                    callable_aliases=aliases,
                    angle_unit=self._angle_unit(),
                )
                symbol = advanced_equation_symbol(label)
                if symbol:
                    equation_context[symbol] = result.y_values
                if not self._equation_visible(index):
                    continue
                axis_name = self._parametric_axis_name(label) if self._equation_type() == "Parametric Curve" else None
                if axis_name:
                    parametric_components[axis_name] = result.y_values
                    parametric_sweep = result.x_values
                    continue
                values = np.where(self._equation_range_mask(index, result.y_values), result.y_values, np.nan)
                mesh = self._curve_points_to_stl_mesh(np.column_stack((result.x_values, values, np.zeros_like(result.x_values))), thickness=self._equation_effective_thickness(index))
                if mesh is not None and getattr(mesh, "n_points", 0) > 0:
                    meshes.append(mesh)
            except Exception as exc:
                skipped.append(f"{label}: {exc}")
        if {"x", "y"}.issubset(parametric_components):
            x_values = parametric_components["x"]
            y_values = parametric_components["y"]
            z_values = parametric_components.get("z", np.zeros_like(x_values))
            length = min(len(x_values), len(y_values), len(z_values), len(parametric_sweep) if parametric_sweep is not None else len(x_values))
            component_thickness = max((self._equation_effective_thickness(row) for row in range(len(equations))), default=0.0)
            mesh = self._curve_points_to_stl_mesh(np.column_stack((x_values[:length], y_values[:length], z_values[:length])), thickness=component_thickness)
            if mesh is not None and getattr(mesh, "n_points", 0) > 0:
                meshes.append(mesh)
        if not meshes:
            raise ValueError("No curve STL mesh could be generated. " + (" | ".join(skipped) if skipped else ""))
        if skipped:
            warnings.append("Skipped equations: " + " | ".join(skipped))
        return self._combine_stl_meshes(meshes), warnings

    @staticmethod
    def _parametric_axis_name(label: str) -> str | None:
        text = str(label or "").strip().lower()
        if text.startswith("x("):
            return "x"
        if text.startswith("y("):
            return "y"
        if text.startswith("z("):
            return "z"
        return None

    def _curve_points_to_stl_mesh(self, points: np.ndarray, *, thickness: float | None = None):
        points = np.asarray(points, dtype=float)
        finite = np.isfinite(points).all(axis=1)
        points = points[finite]
        if len(points) < 2:
            return None
        radius = max(float(0.0 if thickness is None else thickness) / 2.0, 1.0e-6)
        line = pv.Spline(points, len(points))
        return line.tube(radius=radius, n_sides=24, capping=bool(self._stl_watertight)).triangulate().clean()

    @staticmethod
    def _combine_stl_meshes(meshes: list):
        combined = meshes[0]
        for mesh in meshes[1:]:
            combined = combined.merge(mesh)
        return combined.triangulate().clean()

    @staticmethod
    def _surface_thickness_bounds(z_grid: np.ndarray, thickness: float, direction: str):
        clean_direction = str(direction or "middle").strip().lower()
        if clean_direction == "both":
            clean_direction = "middle"
        if clean_direction == "plus":
            return z_grid, z_grid + thickness
        if clean_direction == "minus":
            return z_grid - thickness, z_grid
        half = thickness / 2.0
        return z_grid - half, z_grid + half

    @staticmethod
    def _implicit_thickness_bounds(iso: float, thickness: float, direction: str):
        clean_direction = str(direction or "middle").strip().lower()
        if clean_direction == "both":
            clean_direction = "middle"
        if clean_direction == "plus":
            return iso, iso + thickness
        if clean_direction == "minus":
            return iso - thickness, iso
        half = thickness / 2.0
        return iso - half, iso + half

    def _mesh_from_implicit_grid(self, grid, finite_values: np.ndarray, iso: float, thickness: float, direction: str = "middle", *, smooth_band: bool = False):
        if thickness > 0:
            lower, upper = self._implicit_thickness_bounds(iso, thickness, direction)
            if upper < float(np.nanmin(finite_values)) or lower > float(np.nanmax(finite_values)):
                return None
            if smooth_band:
                mesh = grid.contour(isosurfaces=[float(lower), float(upper)], scalars="F").triangulate().clean()
                return self._prepare_implicit_preview_mesh(self._fill_mesh_holes(mesh))
            volume = grid.threshold([lower, upper], scalars="F")
            mesh = self._extract_volume_surface(volume).triangulate().clean()
            return self._fill_mesh_holes(mesh)
        if iso < float(np.nanmin(finite_values)) or iso > float(np.nanmax(finite_values)):
            return None
        mesh = grid.contour(isosurfaces=[float(iso)], scalars="F").triangulate().clean()
        return self._fill_mesh_holes(mesh)

    @staticmethod
    def _prepare_implicit_preview_mesh(mesh):
        try:
            mesh = mesh.compute_normals(
                point_normals=True,
                cell_normals=False,
                consistent_normals=True,
                auto_orient_normals=True,
            )
        except Exception:
            pass
        return mesh

    @staticmethod
    def _extract_volume_surface(volume):
        try:
            return volume.extract_surface(algorithm="dataset_surface")
        except TypeError:
            return volume.extract_surface()

    @staticmethod
    def _fill_mesh_holes(mesh):
        if mesh is None or getattr(mesh, "n_points", 0) <= 0:
            return mesh
        try:
            return mesh.fill_holes(1.0e9).clean()
        except Exception:
            return mesh

    @staticmethod
    def _mesh_open_edge_count(mesh) -> int:
        if mesh is None or getattr(mesh, "n_points", 0) <= 0:
            return 0
        try:
            edges = mesh.extract_feature_edges(
                boundary_edges=True,
                feature_edges=False,
                manifold_edges=False,
                non_manifold_edges=False,
            )
            return int(getattr(edges, "n_cells", 0))
        except Exception:
            return 0
