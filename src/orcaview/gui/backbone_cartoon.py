"""Paint three-dimensional ribbon strips and cartoon backbones with an orthographic camera."""

import math

from PySide6.QtCore import QPointF
from PySide6.QtGui import QColor, QPen, QPolygonF, QTransform, QVector3D

from orcaview.gui._cartoon_spine import frames, strand_spine, transverse, unit


_RING = tuple((math.cos(i * math.tau / 8), math.sin(i * math.tau / 8)) for i in range(8))
_LIGHT = QVector3D(-.35, .55, .76).normalized()
_CARTOON_RADII = {"compact": (1.05, .22), "extended": (1.15, .20), None: (.35, .35)}


def _spans(points, shapes, dna, mode, closed, scale, simplified):
    tangents, sides = frames(points, shapes, dna, closed)
    count = len(points)
    if mode == "cartoon" and not dna:
        radii = [_CARTOON_RADII[shape] for shape in shapes]
    else:
        radii = [(.65, .10) if mode == "ribbon" else (.49, .49)] * count
    first_sample = 0
    for i in range(count if closed else count-1):
        j = (i+1) % count
        a, b = points[i], points[j]
        length = a.distanceToPoint(b)
        if length < 1.e-6:
            continue
        # Shared tangent directions keep neighboring cubic segments smooth.
        # Bounding the handles by local bond length protects small tight turns.
        p = a + tangents[i] * (length / 3.)
        q = b - tangents[j] * (length / 3.)
        start, middle, end = p-a, q-p, b-q
        steps = 1 if simplified else max(2, min(10, math.ceil(length * scale / 7.)))
        arrow = mode == "cartoon" and shapes[i] == "extended" and shapes[j] != "extended"
        for k in range(first_sample, steps + 1):
            t = k / steps
            u = 1. - t
            if k == 0:
                center, tangent, side = a, start, sides[i]
            elif k == steps:
                center, tangent, side = b, end, sides[j]
            else:
                center = a*(u**3) + p*(3.*u*u*t) + q*(3.*u*t*t) + b*(t**3)
                tangent = start*(u*u) + middle*(2.*u*t) + end*(t*t)
                side = sides[i]*u + sides[j]*t
            direction = unit(tangent)
            side = transverse(side, direction)
            normal = unit(QVector3D.crossProduct(direction, side))
            width = radii[i][0]*u + radii[j][0]*t
            if arrow:
                # Flare the shoulder before tapering into the round connector.
                width += .9 * min(t/.35, u/.65)
            thickness = max(1. / scale, radii[i][1]*u + radii[j][1]*t)
            yield center, side * width, normal * thickness
        first_sample = 1  # Neighboring segments share their endpoint ring.


def _tube(faces, spans, closed, base, project, section):
    rgb = base.getRgbF()[:3]

    def add_face(vertices):
        first, second, last = vertices[0][0], vertices[1][0], vertices[-1][0]
        normal = QVector3D.normal(second - first, last - first)
        if normal.z() <= 0.:
            return
        light = max(0., QVector3D.dotProduct(normal, _LIGHT))
        shade, glint = .70 + .38 * light, .17 * light**8
        color = QColor.fromRgbF(*(min(1., c * shade + (1. - c) * glint) for c in rgb))
        polygon = project.map(QPolygonF([point for _, point, _ in vertices]))
        depth = sum(z for _, _, z in vertices) / len(vertices)
        faces.append((depth, color, polygon))

    previous = None
    for center, side, normal in spans:
        # Neighboring facets share ring vertices and their screen-plane projection.
        points = (center + side*c + normal*s for c, s in section)
        ring = [(point, point.toPointF(), point.z()) for point in points]
        if previous is None:
            if not closed:
                add_face(ring[::-1])
        else:
            for k in range(len(ring)):
                add_face((previous[k-1], previous[k], ring[k], ring[k-1]))
        previous = ring
    if previous is not None and not closed:
        add_face(previous)
    return previous is not None


def draw_backbone(painter, mode, strands, view_xyz, elements, chain_colors, scale, origin, *, simplified=False):
    """Paint connected strands from atom-indexed camera coordinates in Å.

    Greater Z is nearer the observer. Guide points come only from the supplied
    strand, so residues across missing coordinates or separate chains stay apart.
    Cartoon widths reflect local geometry. Phosphate markers identify DNA sites.
    """
    if mode not in ("ribbon", "cartoon"):
        raise ValueError("Unknown backbone display mode: " + mode)
    if scale <= 0. or not strands:
        return
    project = QTransform(scale, 0., 0., -scale, origin.x(), origin.y())
    section = _RING[::2] if simplified else _RING
    xyz = {i: QVector3D(*view_xyz[i]) for strand in strands for i in strand}
    faces = []
    for strand in strands:
        if len(strand) < 2:
            continue
        sites, shapes, phosphates, closed = strand_spine(strand, elements, xyz)
        if len(sites) < 2:
            continue
        base = chain_colors[strand[0]]
        points = [xyz[i] for i in sites]
        spans = _spans(points, [shapes.get(i) for i in sites], bool(phosphates), mode, closed, scale, simplified)
        if not _tube(faces, spans, closed, base, project, section):
            p = points[0]
            faces.append((p.z(), base, project.map(p.toPointF())))
        if mode == "cartoon":
            for i in phosphates:
                p = xyz[i]
                faces.append((p.z() + .52, base.lighter(135), project.map(p.toPointF())))

    painter.save()
    try:
        for depth, color, shape in sorted(faces, key=lambda face: face[0]):
            # Slightly overlap adjoining antialiased facets to avoid visible seams.
            painter.setPen(QPen(color, .65))
            painter.setBrush(color)
            if isinstance(shape, QPointF):
                radius = max(1.25, .58 * scale)
                painter.drawEllipse(shape, radius, radius)
            else:
                painter.drawPolygon(shape)
    finally:
        painter.restore()
