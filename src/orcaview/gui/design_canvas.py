"""Interactive molecular drawing in the active sketch's XY coordinates."""

import math

from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen

from orcaview.core.geometry import display_bonds
from orcaview.core.models import COORDINATE_STYLES
from orcaview.core.polymer_backbone import topology_roles, validate_backbone_links, validate_polymer_roles
from orcaview.gui.backbone_ink import prepare_ink
from orcaview.gui.backbone_trace import chain_paths, project_trace
from orcaview.gui.bond_drawing import aromatic_ring_paths, bond_half_width
from orcaview.gui.design_picking import distance_to_segment, polymer_wheel_zoom
from orcaview.gui.sketch_gestures import SketchGestures
from orcaview.gui.sketch_paint import SKETCH_PAPER, draw_sketch
from orcaview.i18n import tr


_LABEL_COLORS = {"O": "#B84138", "N": "#3265A7", "S": "#856224", "Cl": "#237B54",
                 "F": "#237B54", "Br": "#8F5141", "I": "#79559B", "P": "#AA5729"}
_CHAIN_COLORS = ("#17767D", "#A04A69", "#456AB0", "#A26628")


def _components(neighbors):
    remaining = set(neighbors)
    for start in sorted(remaining):
        if start not in remaining:
            continue
        remaining.remove(start)
        component = [start]
        for index in component:
            for other in neighbors[index]:
                if other in remaining:
                    remaining.remove(other)
                    component.append(other)
        yield component


def _chain_colors(roles, edges):
    neighbors = {i: [] for i, role in enumerate(roles) if role == "B"}
    for a, b in edges:
        neighbors[a].append(b)
        neighbors[b].append(a)
    colors = {}
    for strand, component in enumerate(_components(neighbors)):
        color = QColor(_CHAIN_COLORS[strand % len(_CHAIN_COLORS)])
        colors.update((i, color) for i in component)
    return colors


class DesignCanvas(SketchGestures):
    atom_clicked = Signal(int)
    atom_shift_clicked = Signal(int)
    box_selected = Signal(list, bool)
    space_clicked = Signal(float, float, float)
    atom_moved = Signal(int, float, float, float)
    fragment_moved = Signal(int, float, float)
    fragment_rotated = Signal(int, float)
    bond_clicked = Signal(int, int)
    bond_to_space = Signal(int, float, float, float)
    delete_requested = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("designCanvas")
        self.setAccessibleName(tr("Molecular sketch"))
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(210, 220)
        self.molecule = None
        self.polymer_roles = ""
        self.polymer_zoom = False
        self.zoom = 1.
        self.backbone_links = None
        self.selected = []
        self._label_colors = _LABEL_COLORS
        self.tool = "select"
        self.bond_order = 1
        self.bond_style = "plain"
        self._center = (0., 0.)
        self._extent = (1., 1.)
        self._projection_key = None
        self.cancel_gesture()

    def set_element_colors(self, overrides):
        self._label_colors = {**_LABEL_COLORS, **overrides}
        self.update()

    def configure_polymer_view(self, view, molecule, orientation, *, fit):
        """Use this sketch's classified topology with the original Cartesian coordinates."""
        view.set_structure(molecule, self.polymer_roles, self._strands, self._chain_colors,
                           self._ordinary_bonds, orientation, fit=fit)

    def set_molecule(self, molecule, *, fit=False, independent_sketch=False, polymer_roles="", backbone_links=None):
        self.molecule = molecule
        self._projection_key = None
        roles = polymer_roles or topology_roles(molecule)
        self._full_bonds = display_bonds(molecule)
        count = len(molecule.atoms)
        links = None if backbone_links is None else tuple(sorted({tuple(sorted(pair)) for pair in backbone_links}))
        validate_polymer_roles(roles, count)
        validate_backbone_links(links, roles)
        self.polymer_roles = roles
        self.backbone_links = links
        polymer = "B" in roles or "S" in roles
        if self.polymer_zoom and not polymer:
            fit = True
        self.polymer_zoom = polymer
        if not polymer:
            self._visible_indices = range(count)
            self._ordinary_bonds = self._full_bonds
            self._trace_bonds = {}
        else:
            self._visible_indices = [i for i, role in enumerate(roles) if role != "S"]
            self._ordinary_bonds = tuple(b for b in self._full_bonds if roles[b.a] == roles[b.b] == ".")
            self._trace_bonds = {tuple(sorted((b.a, b.b))): (b.a, b.b) for b in self._full_bonds
                                 if roles[b.a] == roles[b.b] == "B" and b.is_covalent and b.style not in COORDINATE_STYLES}
        if links is not None:
            # A source's schematic link can be drawn even when it is not an editable bond.
            traced = set(links)
            self._trace_bonds = {edge: pair for edge, pair in self._trace_bonds.items() if edge in traced}
        edges = self._trace_bonds if links is None else links
        self._chain_colors = _chain_colors(roles, edges) if "B" in roles else {}
        self._strands = chain_paths(edges)
        self._trace_nodes = {i for strand in self._strands for i in strand}
        self._independent_sketch = independent_sketch
        self._phosphates = {i for i in self._chain_colors if molecule.atoms[i].element == "P"}
        self._depths = tuple(0. if independent_sketch else atom.z for atom in molecule.atoms) if self._strands else ()
        # A detached drawing has no depth. Keep its paint and hit-test order
        # stable when a 3D optimization moves atoms through the page plane.
        self._paint_order = list(self._visible_indices)
        if not independent_sketch:
            self._paint_order.sort(key=lambda i: molecule.atoms[i].z)
        self._aromatic_paths = aromatic_ring_paths(self._ordinary_bonds)
        self.cancel_gesture()
        if fit:
            self.fit()

    def fit(self):
        self.zoom = 1.
        if self.molecule is not None and self._visible_indices:
            atoms = self.molecule.atoms
            axes = zip(*((atoms[i].x, atoms[i].y) for i in self._visible_indices))
            bounds = tuple((min(axis), max(axis)) for axis in axes)
            self._center = tuple((low + high) / 2 for low, high in bounds)
            self._extent = tuple(max(1., high - low) for low, high in bounds)
        else:
            self._center = (0., 0.)
            self._extent = (1., 1.)
        self.update()

    def _scale(self):
        # Thumbnail exports can be smaller than the sketch editor's margins.
        w, h = self.width(), self.height()
        return self.zoom * min(72., (w - min(68., .4 * w)) / self._extent[0],
                               (h - min(80., .4 * h)) / self._extent[1])

    def wheelEvent(self, event):
        if not self.polymer_zoom:
            super().wheelEvent(event)
            return
        event.accept()
        if self._start is not None:
            return
        zoom = polymer_wheel_zoom(self.zoom, event)
        if zoom != self.zoom:
            previous = self._scale()
            self.zoom = zoom
            delta = 1. / previous - 1. / self._scale()
            point = event.position()
            self._center = (self._center[0] + (point.x() - self.width() / 2) * delta,
                            self._center[1] - (point.y() - self.height() / 2) * delta)
            self.update()

    def _atom_positions(self):
        scale = self._scale()
        width, height = self.width(), self.height()
        key = (width, height, self._center, scale)
        if key != self._projection_key:
            cx, cy = self._center
            w, h = width / 2, height / 2
            self._raw_positions = tuple(QPointF(w + (atom.x - cx) * scale, h - (atom.y - cy) * scale)
                                        for atom in self.molecule.atoms)
            self._positions, self._ink = self._trace_projection(self._raw_positions)
            # At a crossover an occluded node on the rear strand is not a pick target.
            self._node_paint_rank = {}
            for rank, line in enumerate(self._ink):
                for i in (line.a, line.b):
                    if line.hit_distance(self._positions[i]) <= 1:
                        self._node_paint_rank[i] = rank
            # Switch only when many atoms compete for the same label-sized cells.
            # Backbone lines have no permanent labels. Only ordinary atoms
            # contribute to the decision to compact the remaining labels.
            self._compact = False
            if len(self._visible_indices) >= 64 and scale < 32:
                ordinary = [self._positions[i] for i in self._visible_indices if i not in self._chain_colors]
                self._compact = (len(ordinary) >= 64 and
                                 len({(int(p.x() // 24), int(p.y() // 24)) for p in ordinary})
                                 < .75 * len(ordinary))
            self._projection_key = key
        return self._positions

    def _trace_projection(self, raw):
        if not self._strands:
            return raw, ()
        points, segments = project_trace(self._strands, raw, self._depths, independent_sketch=self._independent_sketch,
                                         phosphate_sites=self._phosphates)
        return points, prepare_ink(segments, self._chain_colors, self._strands)

    def atom_position(self, index):
        return QPointF(self._atom_positions()[index])

    def _xyz(self, point, anchor):
        atoms = self.molecule.atoms
        z = atoms[anchor].z if anchor is not None else sum(a.z for a in atoms) / max(1, len(atoms))
        scale = self._scale()
        return (self._center[0] + (point.x() - self.width() / 2) / scale,
                self._center[1] - (point.y() - self.height() / 2) / scale, z)

    def _offset_xyz(self, anchor, delta):
        atom = self.molecule.atoms[anchor]
        scale = self._scale()
        return atom.x + delta.x() / scale, atom.y - delta.y() / scale, atom.z

    def _hit_atom(self, point, positions):
        closest, best = None, math.inf
        for i in reversed(self._paint_order):
            hit_radius = 4 if self._compact or i in self._chain_colors else 15
            offset = positions[i] - point
            distance2 = QPointF.dotProduct(offset, offset)
            if distance2 <= hit_radius ** 2 and distance2 < best:
                if i in self._trace_nodes:
                    rank = self._node_paint_rank.get(i)
                    # Collinear overlaps have no crossing gap. Check visible ink
                    # above this node too, so the foreground remains selectable.
                    if rank is None or any(self._ink[k].hit_distance(positions[i]) < self._ink[k].width / 2
                                           for k in range(rank + 1, len(self._ink))):
                        continue
                closest, best = i, distance2
        return closest

    def _target_at(self, point, *, fragment=False):
        if self.molecule is None:
            return ()
        positions = self._atom_positions()
        atom = self._hit_atom(point, positions)
        if self._start is not None and self._pressed is not None and self.tool == "bond":
            return (atom,) if atom is not None and atom != self._pressed else ()
        if atom is not None:
            return (atom,)
        if not fragment and self.tool not in ("select", "bond"):
            return ()
        best = None
        stroke, spacing = (1., 2.) if self._compact else (1.8, 4.2)
        # Front-to-back picking matches the visible ink at an overlap.
        for line in reversed(self._ink):
            pair = self._trace_bonds.get(tuple(sorted((line.a, line.b))))
            if pair is not None:
                distance = line.hit_distance(point)
                if distance <= .5 * line.width + 2.5 and (best is None or distance < best[0] - .25):
                    best = (distance, *pair)
        for bond in self._ordinary_bonds:
            if fragment and not bond.is_covalent:
                continue
            distance, fraction, length = distance_to_segment(point, positions[bond.a], positions[bond.b])
            half_width = bond_half_width(bond.order, bond.style, stroke, spacing, length, fraction)
            hit_radius = half_width + 2.5 if self._compact else max(7., half_width + 4.)
            if distance <= hit_radius and (best is None or distance < best[0]):
                best = (distance, bond.a, bond.b)
        return best[1:] if best else ()

    def has_exportable_structure(self):
        return self.molecule is not None and bool(self._visible_indices)

    def paint_structure(self, painter):
        """Paint the committed sketch in widget coordinates on any background."""
        if not self.has_exportable_structure():
            return
        painter.save()
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setBackgroundMode(Qt.BGMode.TransparentMode)
            draw_sketch(self, painter, interactive=False)
        finally:
            painter.restore()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), SKETCH_PAPER)
        if self.molecule is None:
            return
        draw_sketch(self, painter, interactive=True)
        if self._box is not None:
            painter.setPen(QPen(QColor("#904359"), 1, Qt.PenStyle.DashLine))
            painter.setBrush(QColor(144, 67, 89, 30))
            painter.drawRect(self._box)
