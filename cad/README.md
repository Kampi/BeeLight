# Housing

3D-printed housing of the BeeLight for the PCB version 3.0.0, designed in Autodesk Fusion. It measures 38 x 40.6 x 19.8 mm and consists of a bottom part and a lid.

**[Open the housing in the Fusion web viewer](https://a360.co/4BgaUHl)**

![Board of the BeeLight, version 3.0.0](../docs/images/Device.png)

| File | Content |
| ---- | ------- |
| `Case.f3z` | Fusion archive of the housing |
| `Bottom.step` | Bottom part |
| `Top.step` | Lid |
| `Top.f3d` | Fusion design of the lid |
| `PCB.stp` | Board with all components |
| [`PCB.stl`](PCB.stl) | Board as mesh, GitHub shows it as 3D view |
| `BIVAR__INC_PLP1-188-F.stp` | Light pipe Bivar PLP1-188-F |
| `LFB012CTP.stp` | Light pipe LFB012CTP |

## Printing

The print project for Bambu Studio is in [3d-print](../3d-print). The plate `Case` contains the housing, the plate `PCB` a model of the board to test the fit. Both parts of the housing are printed without supports with a 0.4 mm nozzle:

- `Bottom`: Base on the print bed
- `Top`: Outer side on the print bed. The letters of the lettering are separate bodies that fill it flush, print them in a second color to make it visible

## Assembly

1. Place the board on the four posts of the bottom part. The two pins go through the mounting holes of the board
2. Press the lid onto the bottom part. Three posts in the lid hold the board down

The lid needs no screws. Eight small ribs on the inner side of its rim clamp it to the bottom part. If the lid is too loose or too tight on your printer, change the distance of the ribs in the Fusion project and print only the lid again.
