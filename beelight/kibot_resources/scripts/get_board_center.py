"""Print the center of the board outline as 'X,Y' in mm.

KiBot passes this value as user origin to the STEP export (option `origin` of the `step` output), so the
STEP file has its origin in the center of the board, like the option "Board center" of the STEP export in
KiCad. KiBot itself only offers the grid origin, the drill origin or fixed coordinates.
Prints 'grid' if the board can not be read, KiBot then uses the grid origin of the layout.
"""
import argparse
import sys


def main():
    parser = argparse.ArgumentParser(description="Print the center of the board outline as X,Y in mm")
    parser.add_argument("board", help="Path to the .kicad_pcb file")
    args = parser.parse_args()

    try:
        import pcbnew

        box = pcbnew.LoadBoard(args.board).GetBoardEdgesBoundingBox()
        if box.GetWidth() <= 0 or box.GetHeight() <= 0:
            raise ValueError("the board has no outline on Edge.Cuts")
        center = box.GetCenter()
        print(f"{pcbnew.ToMM(center.x):.4f},{pcbnew.ToMM(center.y):.4f}")
    except Exception as error:  # pylint: disable=broad-except
        print(f"Warning: Unable to determine the board center ({error}), using the grid origin", file=sys.stderr)
        print("grid")


if __name__ == "__main__":
    main()
