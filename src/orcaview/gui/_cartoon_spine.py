"""Find residue-scale guide points on ordered, connected polymer strands."""

from statistics import median

from PySide6.QtGui import QVector3D


def _peptide_sites(nodes, elements, xyz, closed):
    """Orient a run of backbone N–Cα–C units and return its Cα rows."""
    def units(order):
        extended = order + order[:2] if closed else order
        return [(n, a) for n, a, c in zip(extended, extended[1:], extended[2:])
                if (elements[n], elements[a], elements[c]) == ("N", "C", "C")]

    # Complete terminal residues usually resolve the sequence direction. At
    # truncated ends, N–Cα is longer than the peptide C–N bond across residues.
    def score(pairs):
        distances = [xyz[n].distanceToPoint(xyz[a]) for n, a in pairs]
        return len(pairs), median(distances) if distances else 0.

    forward, backward = units(nodes), units(nodes[::-1])
    if score(backward) > score(forward):
        nodes, forward = nodes[::-1], backward
    return nodes, [a for n, a in forward]


def _protein_shapes(sites, xyz):
    """Describe compact turns and extended runs from four consecutive Cα atoms."""
    shapes = {}
    for a, b, c, d in zip(sites, sites[1:], sites[2:], sites[3:]):
        if not all(2.8 < xyz[i].distanceToPoint(xyz[j]) < 4.5 for i, j in ((a, b), (b, c), (c, d))):
            continue
        left, right = xyz[a].distanceToPoint(xyz[c]), xyz[b].distanceToPoint(xyz[d])
        span = xyz[a].distanceToPoint(xyz[d])
        if 4.6 < min(left, right) and max(left, right) < 6.1 and 4.3 < span < 6.1:
            shapes[b] = shapes[c] = "compact"
        elif min(left, right) > 6.0 and span > 8.8:
            shapes[b] = shapes[c] = "extended"
    return shapes


def strand_spine(strand, elements, xyz):
    """Return ordered guide rows, local shape hints and phosphate rows."""
    closed = strand[0] == strand[-1]
    nodes = list(strand[:-1] if closed else strand)
    phosphates = [i for i in nodes if elements[i] == "P"]
    shapes = {}
    sites = phosphates
    if not sites and all(elements[i] in ("C", "N") for i in nodes):
        # Coarse coordinate records can contain only Cα atoms.
        sites = nodes
        if any(elements[i] == "N" for i in nodes):
            nodes, sites = _peptide_sites(nodes, elements, xyz, closed)
        shapes = _protein_shapes(sites, xyz)
    if not closed:
        sites = list(dict.fromkeys([nodes[0], *sites, nodes[-1]]))
    if len(sites) < 3:
        sites = nodes
    return sites, shapes, set(phosphates), closed


def unit(vector):
    return vector.normalized() if vector.lengthSquared() > 1.e-12 else QVector3D()


def transverse(vector, tangent):
    return unit(vector - tangent * QVector3D.dotProduct(vector, tangent))


def frames(points, shapes, dna, closed):
    """Build tangents and consistently oriented transverse axes in three dimensions."""
    tangents, sides = [], []
    for i, point in enumerate(points):
        before = points[(i-1) % len(points)] if closed or i else point
        after = points[(i+1) % len(points)] if closed or i+1 < len(points) else point
        incoming, outgoing = unit(point - before), unit(after - point)
        tangent = unit(incoming + outgoing)
        if tangent.isNull():
            tangent = outgoing if not outgoing.isNull() else incoming
        bend = outgoing - incoming
        if dna or shapes[i] == "compact":
            bend = QVector3D.crossProduct(tangent, bend)
        tangents.append(tangent)
        sides.append(bend)

    # Use the first non-collinear turn to orient an open end. For a completely
    # straight strand the molecular geometry defines no transverse direction.
    previous = next((side for side, tangent in zip(sides, tangents)
                     if QVector3D.crossProduct(side, tangent).lengthSquared() > 1.e-8),
                    QVector3D())
    for i, tangent in enumerate(tangents):
        side = transverse(sides[i], tangent)
        prior = transverse(previous, tangent)
        if side.isNull():
            side = prior
        if side.isNull():
            side = unit(QVector3D(-tangent.y(), tangent.x(), 0.))
            if side.isNull():
                side = QVector3D(1., 0., 0.)
        if QVector3D.dotProduct(side, prior) < 0.:
            side = -side
        sides[i] = previous = side
    return tangents, sides
