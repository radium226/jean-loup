"""Check the case, and export what has to be printed. Executed by freecadcmd: see mise/tasks/build."""

import os
import sys
import traceback
from pathlib import Path

import FreeCAD
import MeshPart

# The parts are drawn as they are used: this lays them on the bed of the printer, without supports
PARTS = {
    "Box": FreeCAD.Rotation(FreeCAD.Vector(1, 0, 0), -90),  # On its front
    "Lid": FreeCAD.Rotation(FreeCAD.Vector(1, 0, 0), 90),  # On its back
}

# The parts only touch, so a tiny volume is a rounding error. In mm3
SMALLEST_COLLISION = 0.01


def main() -> None:
    build_folder_path = Path("build")
    build_folder_path.mkdir(exist_ok=True)
    document = FreeCAD.openDocument("case.FCStd")
    for item in document.Objects:
        item.touch()
    document.recompute()

    shapes = {name: document.getObject(name).Shape for name in PARTS}
    errors = [f"{name} is not a single valid solid" for name, shape in shapes.items() if not is_printable(shape)]
    obstacles = {item.Name: item.Shape for item in document.getObject("Hardware").Group}
    pairs = [(name, shape, other, obstacle) for name, shape in shapes.items() for other, obstacle in obstacles.items()]
    pairs.append(("Box", shapes["Box"], "Lid", shapes["Lid"]))
    for name, shape, other, obstacle in pairs:
        volume = shape.common(obstacle).Volume
        if volume > SMALLEST_COLLISION:
            errors.append(f"{name} collides with {other} ({volume:.2f} mm3)")
    if errors:
        raise ValueError("; ".join(errors))

    for name, rotation in PARTS.items():
        shape = shapes[name].copy()
        shape.Placement = FreeCAD.Placement(FreeCAD.Vector(), rotation).multiply(shape.Placement)
        box = shape.BoundBox
        shape.translate(FreeCAD.Vector(-box.Center.x, -box.Center.y, -box.ZMin))
        shape.exportStep(str(build_folder_path / f"{name.lower()}.step"))
        mesh = MeshPart.meshFromShape(Shape=shape, LinearDeflection=0.05, AngularDeflection=0.2)
        if not mesh.isSolid():
            raise ValueError(f"The mesh of {name} has holes")
        mesh.write(str(build_folder_path / f"{name.lower()}.stl"))
        print(f"{name}: {box.XLength:.1f} x {box.YLength:.1f} x {box.ZLength:.1f} mm, {shape.Volume / 1000:.1f} cm3")


def is_printable(shape) -> bool:
    return shape.isValid() and len(shape.Solids) == 1


# freecadcmd hides the errors otherwise, and succeeds
try:
    main()
except Exception:
    traceback.print_exc()
    sys.stdout.flush()
    os._exit(1)
