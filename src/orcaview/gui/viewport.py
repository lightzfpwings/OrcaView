"""Molecular geometry, camera state and orthographic projection for the 3D viewport."""

import math

from PySide6.QtCore import QPointF, Qt, QTimer, Signal
from PySide6.QtGui import QColor

from orcaview.appearance import AppearanceSettings
from orcaview.core.elements import ELEMENT_COLORS, VDW_RADII
from orcaview.core.geometry import DEFAULT_BOND_DISTANCE_FACTOR, display_bonds
from orcaview.core.point_group import geometric_symmetry
from orcaview.core.symmetry import DEFAULT_TOLERANCE
from orcaview.gui.bond_drawing import aromatic_ring_paths
from orcaview.gui.view_orientation import AXIS_VIEWS, CARTESIAN_AXES, in_frame, molecular_view, orbit, principal_frame
from orcaview.gui.viewport_drawing import STICK_RADIUS, ViewportDrawing
from orcaview.gui.viewport_interaction import ViewportInteraction
from orcaview.i18n import tr


# Schematic sphere sizes in Å, chosen for the ball-and-stick view.
_BALL_RADII = {"H": 0.19, "C": 0.32, "N": 0.33, "O": 0.34}


def _atom_colors(settings, overrides):
    colors = {symbol: QColor(value) for symbol, value in {**ELEMENT_COLORS, **overrides}.items()}
    if settings.model in ("stick", "wireframe"):
        # A narrow white hydrogen stroke disappears on the pale canvas. Keep its hue
        # and dim only light inks; shaded sphere models already supply a dark rim.
        for symbol, color in colors.items():
            luma = .2126 * color.red() + .7152 * color.green() + .0722 * color.blue()
            if luma > 145:
                colors[symbol] = color.darker(round(100 * luma / 145))
    return colors


class MoleculeViewport(ViewportDrawing, ViewportInteraction):
    selection_changed = Signal(list)
    orientation_changed = Signal(object)
    atom_targeted = Signal(int)
    bond_targeted = Signal(int, int)
    space_targeted = Signal(float, float, float)
    fragment_moved = Signal(int, float, float, float)
    fragment_rotated = Signal(int, object, float)
    delete_requested = Signal()

    def __init__(self, parent=None, *, result_view=False, design_selection=False):
        super().__init__(parent, mouse_tracking=design_selection)
        self._result_view = result_view
        self.design_selection = design_selection
        self.polymer_zoom = False
        self._design_tool = "select"
        if design_selection:
            self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._box_select = False
        self.molecule = None
        self.bonds = ()
        self.visual_bonds = ()
        self._editable_bonds = ()
        self.appearance = AppearanceSettings()
        self._colors = _atom_colors(self.appearance, {})
        self.population_map = None
        self._center_distances = ()
        self._center = (0., 0., 0.)
        self._fit_radius = 1.2
        self._frame = CARTESIAN_AXES
        self._point_group_label = ""
        self.symmetry_label = ""
        self.principal_axis = None
        self.selected = []
        self.labels = False
        self._projected = []
        self._zoom_preview = QTimer(self, singleShot=True, interval=120)
        self._zoom_preview.timeout.connect(self.update)
        self.setMinimumSize(360, 300)
        self.fit(notify_orientation=False)

    def set_design_tool(self, mode):
        self._design_tool = mode
        self._end_gesture()
        self._track_hover(None)
        self.update()

    def set_appearance(self, settings, colors):
        old = self.appearance
        self.appearance = settings
        self._colors = _atom_colors(settings, colors)
        if self.has_exportable_structure():
            if old.bond_distance_factor != settings.bond_distance_factor:
                self._update_visual_bonds()
            self._update_atom_radii()
            if settings.model != old.model:
                self._update_fit_radius()
            if self._projected:
                _, self._projected = self._project_atoms()
        self.update()

    def _update_visual_bonds(self):
        factor = self.appearance.bond_distance_factor
        # The design editor still uses self.bonds for measurements and edits.
        self.visual_bonds = (self.bonds if factor == DEFAULT_BOND_DISTANCE_FACTOR
                             else display_bonds(self.molecule, factor))
        if self.design_selection:
            # A custom distance cutoff can show extra guides outside the editor's topology.
            topology = set(self.bonds)
            self._editable_bonds = tuple(b for b in self.visual_bonds if b in topology)

    def _update_atom_radii(self):
        style = self.appearance
        elements = (atom.element for atom in self.molecule.atoms)
        self._min_atom_pixels = 1.5
        if style.model == "space-filling":
            self._atom_radii = tuple(VDW_RADII[symbol] * style.atom_scale for symbol in elements)
        elif style.model == "ball-and-stick":
            self._atom_radii = tuple(_BALL_RADII.get(symbol, .32) * style.atom_scale for symbol in elements)
        elif style.model == "stick":
            self._atom_radii = (STICK_RADIUS * style.bond_scale,) * len(self.molecule.atoms)
        else:
            # Tiny element-colored junctions keep even isolated atoms visible in wireframe.
            self._atom_radii = (0.,) * len(self.molecule.atoms)
            self._min_atom_pixels = max(1., 1.6 * style.bond_scale)

    def _update_fit_radius(self):
        # Preserve the legacy framing while allowing large spheres to fit at any orientation.
        extent = max(d + r for d, r in zip(self._center_distances, self._atom_radii))
        self._fit_radius = max(1.2, max(self._center_distances), .75 * extent)

    def set_molecule(self, molecule, *, keep_view=False, keep_projection=False, polymer_zoom=False):
        self._zoom_preview.stop()
        if self.polymer_zoom and not polymer_zoom:
            keep_view = False
        self.polymer_zoom = self.design_selection and polymer_zoom
        keep_view = keep_view and self.molecule is not None and bool(self.molecule.atoms)
        old_center = self._center
        self.molecule = molecule
        self.population_map = None
        self._track_hover(None)
        self.selected = []
        # Previously projected atoms must not be pickable after changing geometry.
        self._projected = []
        if molecule is None or not molecule.atoms:
            self.bonds = self.visual_bonds = self._editable_bonds = ()
            self._aromatic_paths = {}
            self._local_positions = ()
            self._center_distances = ()
            self._center = (0., 0., 0.)
            self._fit_radius = 1.2
            self.principal_axis = None
            self._frame = CARTESIAN_AXES
            self._point_group_label = self.symmetry_label = ""
            self.setAccessibleDescription("")
            self.setToolTip("")
            self.fit(notify_orientation=False)
            self.selection_changed.emit([])
            return
        self.bonds = display_bonds(molecule)
        self._update_visual_bonds()
        self._aromatic_paths = aromatic_ring_paths(self.bonds)
        group, self.principal_axis = geometric_symmetry(molecule)
        frame = principal_frame(self.principal_axis.direction)
        if keep_view:
            # Express the old screen orientation in the new principal-axis basis.
            self._camera = tuple(zip(*(self.transform(*axis) for axis in frame)))
            self.yaw = self.pitch = 0.
        self._frame = frame
        # Rotation, zoom and export all use the same centered molecular geometry.
        atoms = molecule.atoms
        cx, cy, cz = (sum(getattr(atom, axis) for atom in atoms) / len(atoms) for axis in "xyz")
        self._center = (cx, cy, cz)
        centered = [(atom.x - cx, atom.y - cy, atom.z - cz) for atom in atoms]
        self._center_distances = tuple(math.sqrt(sum(v ** 2 for v in point)) for point in centered)
        self._update_atom_radii()
        self._local_positions = tuple(in_frame(frame, *point) for point in centered)
        if self.principal_axis.direction is None:
            alignment = tr("Automatic view from molecular shape") if any(self._center_distances) else tr("Use input coordinate axes")
        else:
            order = "∞" if math.isinf(self.principal_axis.order) else str(self.principal_axis.order)
            alignment = tr("C{order} principal axis ∥ z", order=order)
        self._point_group_label = tr("Point group {group}", group=group)
        self.symmetry_label = f"{self._point_group_label}  ·  {alignment}"
        self.setAccessibleDescription(self.symmetry_label)
        self.setToolTip(self.symmetry_label + "\n" + tr("Geometry matching tolerance: {tolerance:g} Å. The atom table and ORCA input use the original coordinates.", tolerance=DEFAULT_TOLERANCE))
        if keep_view:
            if keep_projection:
                # The new centroid is the pivot for subsequent rotations. Offset
                # its shift on screen so only the translated fragment moves.
                x, y, _ = self.transform(*(new - old for new, old in zip(self._center, old_center)))
                self._pan += QPointF(x, -y) * self._projection_scale()
            else:
                self._update_fit_radius()
            self._end_gesture()
            self.update()
        else:
            self.fit(notify_orientation=False)
        self.selection_changed.emit([])

    def fit(self, *, notify_orientation=True):
        self._zoom_preview.stop()
        self._camera = (molecular_view(self.molecule.atoms, self.bonds, frame=self._frame)
                        if self.molecule is not None else CARTESIAN_AXES)
        self.yaw = self.pitch = 0.0
        self.zoom = 1.0
        self._pan = QPointF()
        if self._center_distances:
            self._update_fit_radius()
        self._end_gesture()
        if notify_orientation:
            self.orientation_changed.emit(self.orientation_matrix())
        self.update()

    def orientation_matrix(self):
        """World-to-view rotation, with screen right, screen up and depth as rows."""
        return tuple(zip(*(self.transform(*axis) for axis in CARTESIAN_AXES)))

    def transform(self, x, y, z):
        return self.camera_transform(*in_frame(self._frame, x, y, z))

    def camera_transform(self, x, y, z):
        # The axis triad is already in the local frame. Apply only the camera to it.
        return orbit(*in_frame(self._camera, x, y, z), self.yaw, self.pitch)

    def copy_orientation_from(self, other):
        """Carry a molecular viewing direction across viewports with different local frames."""
        self._camera = tuple(zip(*(other.transform(*axis) for axis in self._frame)))
        self.yaw = self.pitch = 0.
        self.orientation_changed.emit(self.orientation_matrix())
        self.update()

    def _commit_orbit(self):
        # The next gesture starts in screen coordinates from the displayed orientation.
        if self.yaw or self.pitch:
            self._camera = tuple(zip(*(self.camera_transform(*axis) for axis in CARTESIAN_AXES)))
            self.yaw = self.pitch = 0.0

    def view_along(self, axis):
        """Look from a positive axis of the displayed triad toward the molecule."""
        self._camera = AXIS_VIEWS[axis]
        self.yaw = self.pitch = 0.
        self._end_gesture()
        self.orientation_changed.emit(self.orientation_matrix())
        self.update()

    def rotate_view(self, axis, degrees):
        """Rotate the displayed molecule about a screen axis, using right-handed degrees."""
        if self._box_select or self._fragment_rows is not None:
            self._end_gesture()
        first, second = {"x": (1, 2), "y": (2, 0), "z": (0, 1)}[axis]
        angle = math.radians(degrees)
        cosine, sine = math.cos(angle), math.sin(angle)
        self._commit_orbit()
        # Left-multiply by the screen-axis rotation: just two matrix rows change.
        rows = list(self._camera)
        a, b = rows[first], rows[second]
        rows[first] = tuple(cosine * u - sine * v for u, v in zip(a, b))
        rows[second] = tuple(sine * u + cosine * v for u, v in zip(a, b))
        self._camera = tuple(rows)
        if degrees % 360:
            self.orientation_changed.emit(self.orientation_matrix())
        self.update()

    def _projection_scale(self):
        return min(self.width(), self.height()) * 0.32 / self._fit_radius * self.zoom

    def _project_atoms(self, fixed_target=None, *, positions=None):
        if positions is None:
            positions = self._local_positions
        scale = self._projection_scale()
        if fixed_target is not None:
            # Adding a peripheral H changes the centre and extent. Keep the
            # clicked nucleus under the cursor for the next click.
            index, screen_x, screen_y = fixed_target
            x, y, _ = self.camera_transform(*positions[index])
            self._pan = QPointF(screen_x - self.width() / 2 - x * scale, screen_y - self.height() / 2 + y * scale)
        origin_x = self.width() / 2 + self._pan.x()
        origin_y = self.height() / 2 + self._pan.y()
        # Compose the local camera and drag rotation once for all atoms.
        (xx, xy, xz), (yx, yy, yz), (zx, zy, zz) = zip(*(self.camera_transform(*axis) for axis in CARTESIAN_AXES))
        projected = []
        for radius, (x, y, z) in zip(self._atom_radii, positions):
            size = max(self._min_atom_pixels, radius * scale)
            projected.append((origin_x + (xx*x + xy*y + xz*z) * scale,
                              origin_y - (yx*x + yy*y + yz*z) * scale,
                              zx*x + zy*y + zz*z, size))
        return scale, projected

    def _world_at(self, point):
        # An empty-space click lies in the screen plane of the last selected atom,
        # or through the molecular centre when there is no selection.
        scale = self._projection_scale()
        x = (point.x() - self.width() / 2 - self._pan.x()) / scale
        y = (self.height() / 2 + self._pan.y() - point.y()) / scale
        z = self._projected[self.selected[-1]][2] if self.selected else 0.
        return tuple(center + sum(a * b for a, b in zip(self.transform(*axis), (x, y, z)))
                     for center, axis in zip(self._center, CARTESIAN_AXES))

    def has_exportable_structure(self):
        return self.molecule is not None and bool(self.molecule.atoms)


class NormalModeViewport(MoleculeViewport):
    """Draw a displacement around a fixed geometry using the equilibrium camera frame."""

    def __init__(self, parent=None):
        super().__init__(parent, result_view=True)
        self._equilibrium_positions = ()
        self._mode_directions = ()

    def set_equilibrium(self, molecule):
        self.set_molecule(molecule)
        self._equilibrium_positions = self._local_positions
        self._mode_directions = ()
        self._point_group_label = tr("Equilibrium geometry · {symmetry}", symmetry=self._point_group_label)

    def set_mode(self, displacements):
        if len(displacements) != len(self._equilibrium_positions):
            raise ValueError("Normal-mode vectors must match the equilibrium atoms.")
        largest = max((math.hypot(*v) for v in displacements), default=0.)
        # The printed Cartesian vectors already include atomic-mass factors.
        # Scale the entire vector by one constant to preserve relative atomic motion.
        self._mode_directions = tuple(in_frame(self._frame, *(v / largest for v in row))
                                      for row in displacements) if largest else ()
        self.set_displacement(0.)

    def set_displacement(self, distance):
        """Set the signed displacement of the most mobile atom in angstroms."""
        self._local_positions = self._positions_at(distance)
        self.update()

    def paint_displacement(self, painter, distance):
        """Paint one animation frame in the current camera without changing the live pose."""
        self.paint_structure(painter, positions=self._positions_at(distance))

    def _positions_at(self, distance):
        if not distance or not self._mode_directions:
            return self._equilibrium_positions
        return tuple((x + distance * dx, y + distance * dy, z + distance * dz)
                     for (x, y, z), (dx, dy, dz) in zip(self._equilibrium_positions, self._mode_directions))
