# KiCad Settings

This file describes the settings of the KiCad project that differ from the defaults of KiCad 10, and the symbol fields that
the KiBot outputs read. All settings are stored in the project file (`*.kicad_pro`), except the custom design rules.

## Table of Contents

- [KiCad Settings](#kicad-settings)
  - [Table of Contents](#table-of-contents)
  - [Electrical Rules Check (ERC)](#electrical-rules-check-erc)
  - [Design Rules Check (DRC)](#design-rules-check-drc)
    - [Violation Severity](#violation-severity)
    - [Constraints](#constraints)
    - [Custom Rules](#custom-rules)
  - [ERC and DRC in the Pipeline](#erc-and-drc-in-the-pipeline)
  - [Symbol Fields](#symbol-fields)
    - [Enclosed Components](#enclosed-components)
    - [Second Source](#second-source)
  - [Assembly Variants](#assembly-variants)
  - [Hardware Check](#hardware-check)

## Electrical Rules Check (ERC)

Schematic Editor: **File > Schematic Setup > Electrical Rules > Violation Severity**

| Check                                   | Key                     | KiCad default | Template |
| --------------------------------------- | ----------------------- | ------------- | -------- |
| Unresolved text variable                | `unresolved_variable`   | Error         | Ignore   |
| Global label not connected to any other | `global_label_dangling` | Error         | Warning  |

- **Unresolved text variable**: The revision history sheet and the table of contents use text variables that KiBot sets
  during the pipeline run (preflight `set_text_variables`), e.g. `RELEASE_TITLE_<version>`, `RELEASE_BODY_<version>` and
  `SHEET_NAME_<page>`. Some of them are not defined in KiCad, so the ERC would report them as errors on every local run.
  Drawback: A misspelled variable in the schematic is not reported by the ERC either. Check the schematic PDF of the
  pipeline for unresolved variables. The DRC still reports unresolved variables in the layout as error
- **Global label not connected to any other**: A global label without a counterpart is reported as warning, so it
  doesn't stop the pipeline (see [ERC and DRC in the Pipeline](#erc-and-drc-in-the-pipeline))

All other checks use the KiCad defaults.

## Design Rules Check (DRC)

### Violation Severity

PCB Editor: **File > Board Setup > Design Rules > Violation Severity**

| Check                             | Key                         | KiCad default | Template |
| --------------------------------- | --------------------------- | ------------- | -------- |
| Drilled holes too close together  | `hole_to_hole`              | Warning       | Error    |
| Through hole inside a courtyard   | `pth_inside_courtyard`      | Error         | Ignore   |
| NPTH inside a courtyard           | `npth_inside_courtyard`     | Error         | Ignore   |
| Footprint component type mismatch | `footprint_type_mismatch`   | Ignore        | Warning  |
| Track not centered on via         | `track_not_centered_on_via` | Ignore        | Error    |

- **Drilled holes too close together**: Holes that are too close together can break the material between them during
  drilling, so the template reports them as error
- **Through hole / NPTH inside a courtyard**: Holes inside the courtyard of another footprint, e.g. a mounting hole
  below a module, are not reported
- **Footprint component type mismatch**: The component type (`smd` or `through_hole`) decides in which assembly data a
  part ends up (position file, ODB++). The DRC reports a mismatch as warning, the `Hardware / Check` pipeline checks it
  too (see [Hardware Check](#hardware-check))
- **Track not centered on via**: A track that ends beside the center of a via is reported as error

All other checks use the KiCad defaults.

### Constraints

PCB Editor: **File > Board Setup > Design Rules > Constraints** and **Net Classes**

| Constraint               | KiCad default                  | Template                         |
| ------------------------ | ------------------------------ | -------------------------------- |
| Minimum clearance        | 0 mm                           | 0.125 mm                         |
| Minimum track width      | 0.2 mm                         | 0.125 mm                         |
| Copper to edge clearance | 0.5 mm                         | 0.125 mm                         |
| Copper to hole clearance | 0.25 mm                        | 0.125 mm                         |
| Minimum through hole     | 0.3 mm                         | 0.25 mm                          |
| Minimum via diameter     | 0.5 mm                         | 0.45 mm                          |
| Net class `Default`      | Clearance 0.2 mm, track 0.2 mm | Clearance 0.125 mm, track 0.2 mm |

Set these values to the capabilities of the manufacturer before the layout starts. The text variable `FABRICATION_NOTES`
of the project lists the minimum feature sizes for the fabrication drawing, keep both in sync.

### Custom Rules

The template has no custom design rules. Rules that the constraints can't express (e.g. a larger clearance for one net
class, a keepout around a connector) are added in **File > Board Setup > Design Rules > Custom Rules**. KiCad stores them
in `<board>.kicad_dru` next to the project file. Add this file to Git, the DRC of KiCad and of the pipeline both use it.

## ERC and DRC in the Pipeline

The pipeline runs ERC and DRC only for the variants `CHECKED` and `RELEASED`. The reports are stored in `Reports` of
the outputs.

- **ERC**: An error stops the KiBot run. Warnings are only reported
- **DRC**: Errors and warnings are only reported (`dont_stop: true` in `kibot_yaml/kibot_pre_drc_report.yaml`). Check
  the DRC report before a release

## Symbol Fields

The KiBot outputs read these fields of the symbols. The field names are set in the `definitions` of
`kibot_yaml/kibot_main.yaml`.

| Field       | Content                                      | Used by                                              | Definition       |
| ----------- | -------------------------------------------- | ---------------------------------------------------- | ---------------- |
| `manf`      | Manufacturer                                 | BoM                                                  | `MAN_FIELD`      |
| `manf#`     | Manufacturer part number                     | BoM (grouping), KiCost price estimation, Mouser cart | `MPN_FIELD`      |
| `mouser#`   | Mouser part number                           | Mouser cart (`<board>-mouser_cart.csv`)              | `MOUSER_FIELD`   |
| `alt_manf`  | Manufacturer of the second source            | BoM                                                  | `ALT_MAN_FIELD`  |
| `alt_manf#` | Part number of the second source             | BoM (grouping)                                       | `ALT_MPN_FIELD`  |
| `assembly`  | `Enclosed` or empty                          | BoM, position file, assembly notes                   | `ASSEMBLY_FIELD` |
| `Config`    | Variant information in KiBoM style           | Assembly variants                                    | -                |

The project offers the fields `assembly`, `alt_manf` and `alt_manf#` for every symbol (**File > Schematic Setup >
General > Field Name Templates**). Enter the values without leading or trailing spaces, otherwise the part number is not
found by KiCost and the Mouser cart.

### Enclosed Components

Components that are not assembled, but supplied loose with the board (e.g. jumpers, screws, spacers, cables, plug-in
modules), get the value `Enclosed` in the field `assembly`. Leave the field empty for all other components.

- **BoM**: Enclosed components stay in the BoM (CSV, HTML and XLSX) and are marked in the column `Assembly`. They get
  their own row, even when an assembled component has the same value and part number
- **Position file**: Enclosed components with a footprint are removed from the position file
- **Assembly notes**: A note tells the assembler that the components marked as `Enclosed` are not populated

Don't set `DNP` or `Exclude from bill of materials` for these components, otherwise they are removed from the BoM. A
component without a footprint also needs `Exclude from board`. The field name and the value are set by `ASSEMBLY_FIELD`
and `ASSEMBLY_ENCLOSED` in `kibot_yaml/kibot_main.yaml`.

### Second Source

`alt_manf` and `alt_manf#` name an approved second source of a component. Leave both empty if only the primary part is
allowed. The BoM lists them in the columns `Alternative Manufacturer` and `Alternative Manufacturer Part Number`.
Components with a different second source get their own BoM row. The Mouser cart and KiCost only use the primary part.

## Assembly Variants

An assembly variant builds the BoM of the same board with other parts, e.g. a connector with another height. It is
defined in the `variants` section of `kibot_yaml/kibot_main.yaml` (see the commented examples there):

```yaml
- name: 'VARIANT_NAME'
  comment: 'Description of the variant'
  type: kibom
  file_id: _(VARIANT_NAME)
  variant: VARIANT_NAME
  exclude_filter: '_null'
  pre_transform: '_var_rename'
```

Two ways to change a component in a variant:

- **Other part**: Add fields named `<variant>:<field>` to the symbol, e.g. `VARIANT_NAME:manf#` and
  `VARIANT_NAME:mouser#`. The filter `_var_rename` (`pre_transform`) replaces `manf#` and `mouser#` with these values when
  the variant is built. The fields are hidden and don't change the default BoM. The footprint stays the same, so the
  parts of both variants must fit the same footprint
- **Fitted or not**: Write `-VARIANT_NAME` into the field `Config` to remove the component from the variant, or
  `+VARIANT_NAME` to fit it only in this variant

Build a variant locally with `./kibot_launch.sh -v VARIANT_NAME`, the outputs are stored in `Variants`. The pipeline
only builds the variant set in `kibot_variant`, not the assembly variants.

## Hardware Check

The `Hardware / Check` pipeline (`scripts/python/check-hardware.py`) compares schematic and layout, checks the
component type of every footprint and looks for committed temporary files of KiCad. Footprints that are reported by the
component type check, but are correct (e.g. plated retention pegs of an SMD connector, or a dummy footprint without pads
that places a part on the pads of another footprint), are excluded with their reference or footprint name in
`ignore_type` (GitLab: `HW_CHECK_IGNORE_TYPE`) of the pipeline, separated by spaces. Check each hit against the datasheet
of the part before you add it.
