"""Read the XML and InChI formats absent from the Windows Open Babel wheel."""

from xml.etree import ElementTree


def read_format(ob, fmt, text):
    try:
        from indigo import Indigo, IndigoException
        from indigo.inchi import IndigoInchi
    except ImportError as exc:
        raise ValueError(f"The desktop format reader for {fmt} is missing.") from exc

    coordinates = []
    if fmt == "cml":
        root = ElementTree.fromstring(text)
        for node in root.iter():
            node.tag = node.tag.removeprefix("{http://www.xml-cml.org/schema}")
            if node.tag == "crystal" or any(key.endswith("Fract") for key in node.attrib):
                raise ValueError("Open a CIF file to import a periodic CML structure with its unit cell.")
            if node.tag in ("atom", "atomArray") and any(key in node.attrib for key in ("x3", "y3", "z3")):
                axes = [node.get(key, "").split() for key in ("x3", "y3", "z3")]
                elements = node.get("elementType", "").split()
                if not elements or any(len(axis) != len(elements) for axis in axes):
                    raise ValueError("Incomplete Cartesian coordinates in CML.")
                coordinates.extend(zip(elements, *axes))
        text = ElementTree.tostring(root, encoding="unicode")

    engine = Indigo()
    try:
        if fmt == "inchi":
            data = IndigoInchi(engine).loadMolecule(text.strip()).canonicalSmiles()
            target = "smi"
        else:
            data = engine.loadMolecule(text).molfile()
            target = "mol"
    except IndigoException as exc:
        raise ValueError(f"Could not read {fmt}: {exc}") from exc
    conversion = ob.OBConversion()
    mol = ob.OBMol()
    if not conversion.SetInFormat(target) or not conversion.ReadString(mol, data) or not mol.NumAtoms():
        raise ValueError(f"Could not transfer the {fmt} structure to Open Babel.")
    if coordinates:
        # Molfile conversion can round coordinates or mark a planar 3D input as 2D.
        if len(coordinates) != mol.NumAtoms():
            raise ValueError("CML coordinate count does not match the imported atoms.")
        for atom, (element, x, y, z) in zip(ob.OBMolAtomIter(mol), coordinates):
            if ob.GetSymbol(atom.GetAtomicNum()) != element:
                raise ValueError("CML coordinate order does not match the imported atoms.")
            atom.SetVector(float(x), float(y), float(z))
        mol.SetDimension(3)
    return mol
