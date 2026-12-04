#!/usr/bin/env python3
r"""Import a Cadence Allegro .brd file into an ADS workspace (headless).

This reproduces exactly what the ADS GUI "File > Import > BRD..." flow does:
it runs ``de_read_brd_file`` inside ADS, which invokes Cadence's
``partner_extracta`` utility to flatten the board, then builds the ADS
library/cells/substrate from the extracta output.

Why this exists
---------------
The GUI BRD import fails with::

    The Cadence Allegro "Partner Extracta" utility was not found.

when the ADS process does not see ``CDSROOT`` (or a PATH containing
``<CDSROOT>/tools/bin``).  Running the import through this script lets us set
those variables explicitly for the ADS process and keeps the whole flow in
automation.

Usage (run with the ADS-bundled Python)::

    E:\Hardwave\Keysight\ADS2027\tools\python\python.exe \
        tools\ads\ads_import_brd_file.py \
        --brd H:\14.OVLWork\OVLINK_REVIEW\MTS-500\MTS-500.brd \
        --workspace-root F:\AI_SIM\ADS_AUTO_SIM\projects\MTS-500\ads_ws \
        --workspace-name MTS500_wrk \
        --cdsroot E:\Hardwave\Cadence\SPB_24.1

The script prints a short summary (workspace path, library cell count,
component instance count, top layout size) so the result is verifiable
without opening the GUI.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path


def log(message: str) -> None:
    print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {message}", flush=True)


def prepare_env(ads_root: Path, cdsroot: Path) -> None:
    os.environ["HPEESOF_DIR"] = str(ads_root)
    if cdsroot:
        os.environ["CDSROOT"] = str(cdsroot)
        bin_dir = str(cdsroot / "tools" / "bin")
        path = os.environ.get("PATH", "")
        if bin_dir.lower() not in path.lower():
            os.environ["PATH"] = bin_dir + os.pathsep + path


def summarize(workspace: Path) -> None:
    libs = [p for p in workspace.iterdir() if p.is_dir() and p.name.endswith("_lib")]
    log(f"workspace      : {workspace}")
    log(f"libraries      : {[p.name for p in libs]}")
    for lib in libs:
        cells = [p for p in lib.iterdir() if p.is_dir()]
        log(f"  {lib.name}: {len(cells)} cells")
        for cell in cells:
            layout = cell / "layout"
            if layout.exists():
                oa = layout / "layout.oa"
                size = oa.stat().st_size if oa.exists() else 0
                log(f"    top cell {cell.name}: layout.oa = {size} bytes")
    csv_files = list(workspace.glob("*_component_list.csv"))
    for csv in csv_files:
        rows = max(0, len(csv.read_text(encoding="utf-8", errors="ignore").splitlines()) - 1)
        log(f"  {csv.name}: {rows} component instances")
    extracta = [p for p in workspace.iterdir() if p.name.endswith("_extracta_files")]
    for ex in extracta:
        files = sorted(p.name for p in ex.iterdir() if p.is_file())
        log(f"  extracta files : {files}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Import an Allegro .brd into an ADS workspace.")
    parser.add_argument("--brd", type=Path, required=True, help="Path to the .brd file.")
    parser.add_argument(
        "--workspace-root",
        type=Path,
        required=True,
        help="Parent folder that will contain the ADS workspace.",
    )
    parser.add_argument("--workspace-name", required=True, help="ADS workspace folder name.")
    parser.add_argument("--ads-root", type=Path, default=Path(r"E:\Hardwave\Keysight\ADS2027"))
    parser.add_argument(
        "--cdsroot",
        type=Path,
        default=Path(r"E:\Hardwave\Cadence\SPB_24.1"),
        help="Cadence Allegro installation root (must contain tools/bin/partner_extracta.bat).",
    )
    parser.add_argument(
        "--force-non-visual",
        action="store_true",
        default=True,
        help="Run ADS without a window (default).",
    )
    args = parser.parse_args()

    if not args.brd.exists():
        log(f"ERROR: brd file not found: {args.brd}")
        return 2
    extracta = args.cdsroot / "tools" / "bin" / "partner_extracta.bat"
    if not extracta.exists():
        log(f"ERROR: partner_extracta.bat not found: {extracta}")
        return 2

    prepare_env(args.ads_root, args.cdsroot)

    from keysight.edatoolbox.ads import ADS  # imported after HPEESOF_DIR is set

    ads = ADS(hpeesof_dir=str(args.ads_root))
    log(f"ADS {ads.product} {ads.version}")

    workspace = args.workspace_root / args.workspace_name
    args.workspace_root.mkdir(parents=True, exist_ok=True)
    if not workspace.exists():
        log(f"creating workspace: {workspace}")
        ads.create_workspace(str(args.workspace_root), args.workspace_name)

    # The toolbox defaults this particular call to visual mode; force non-visual
    # so the import can run in automation.
    original = ads._run_ael

    def run_ael(ael_string, force_non_visual=True):
        return original(ael_string, force_non_visual=True)

    ads._run_ael = run_ael  # type: ignore[method-assign]

    log(f"importing {args.brd} -> {workspace}")
    started = time.time()
    ads.import_brd(str(workspace), str(args.brd))
    log(f"import finished in {time.time() - started:.1f}s")

    summarize(workspace)
    return 0


if __name__ == "__main__":
    sys.exit(main())
