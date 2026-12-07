# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Print a notebook's cells as text, without their outputs or embedded images.

    python docs/notebooks/notebook_5/_cells.py NOTEBOOK.ipynb [--code]
    python docs/notebooks/notebook_5/_cells.py NOTEBOOK.ipynb --id CELL_ID

A saved notebook is mostly outputs and base64 images: Session 1's is 325 KB,
its code 9 KB. An assistant that copies a notebook's cells reads them with this
script, never the raw .ipynb. With --code, only the code cells. With --id, only
the cell of that id, exactly as it is, to copy whole: `--id horizonstudy` gives
the levers.hor cell of Sessions 1 and 2.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

# an image written into a cell as a data URI, which can run to hundreds of kilobytes
DATA_URI = re.compile(r"data:image/[\w+.-]+;base64,[A-Za-z0-9+/=]+")


def main() -> int:
    """Print the cells; return 2 on a wrong call."""
    arguments = [argument for argument in sys.argv[1:] if argument != "--code"]
    cell_id = None
    if "--id" in arguments:
        at = arguments.index("--id")
        if at + 1 >= len(arguments):
            sys.stderr.write(__doc__ or "")
            return 2
        cell_id = arguments[at + 1]
        del arguments[at : at + 2]
    if len(arguments) != 1:
        sys.stderr.write(__doc__ or "")
        return 2
    code_only = "--code" in sys.argv
    cells = json.loads(Path(arguments[0]).read_text(encoding="utf-8"))["cells"]
    if cell_id is not None:
        matches = [cell for cell in cells if cell.get("id") == cell_id]
        if not matches:
            sys.stderr.write(f"no cell with id {cell_id} in {arguments[0]}\n")
            return 2
        print("".join(matches[0]["source"]))
        return 0
    for number, cell in enumerate(cells):
        if code_only and cell["cell_type"] != "code":
            continue
        source = DATA_URI.sub("<embedded image>", "".join(cell["source"]))
        print(f"# ---- cell {number} ({cell['cell_type']}, id {cell.get('id', '?')})")
        print(source)
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
