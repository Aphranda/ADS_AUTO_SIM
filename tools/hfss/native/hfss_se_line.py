# -*- coding: utf-8 -*-
"""Native AEDT (IronPython) builder for the 50 mm single-ended CPWG baseline.

Bypasses pyaedt/gRPC entirely: launched by
    ansysedt.exe -ng -runscriptandexit <this file>
and reads its parameters from the environment variables
    HFSS_NATIVE_PROJECT   full path of the .aedt to create
    HFSS_NATIVE_RESULT    full path of the JSON result to write
Optional: HFSS_NATIVE_FMAX (GHz, default 20), HFSS_NATIVE_LENGTH (mm, default 50).

Geometry (2 layers, TU-933+): L2 ground / 0.127 mm PP (Dk 3.07) / TOP copper
0.018 mm; one trace 10 mil wide; two wave ports covering the cross-section.
"""
import os
import json
import time
import traceback

import ScriptEnv

ScriptEnv.Initialize("Ansoft.ElectronicsDesktop")
oDesktop = ScriptEnv.GetDesktop()

PROJECT = os.environ.get("HFSS_NATIVE_PROJECT", r"D:\temp\native_se.aedt")
RESULT = os.environ.get("HFSS_NATIVE_RESULT", r"D:\temp\native_se.json")
FMAX = float(os.environ.get("HFSS_NATIVE_FMAX", "20"))
LENGTH = float(os.environ.get("HFSS_NATIVE_LENGTH", "50"))

MM = "mm"
T_CU = 0.018
H = 0.127
T_GND = 0.035
W = 0.254              # 10 mil
GAP = 0.254            # 10 mil
Y_HALF = 2.0

out = {"stage": "start", "ok": False, "project": PROJECT}


def box(name, x, y, z, dx, dy, dz, material, solve_inside):
    oEditor.CreateBox(
        ["NAME:BoxParameters",
         "XPosition:=", "%smm" % x, "YPosition:=", "%smm" % y, "ZPosition:=", "%smm" % z,
         "XSize:=", "%smm" % dx, "YSize:=", "%smm" % dy, "ZSize:=", "%smm" % dz],
        ["NAME:Attributes", "Name:=", name, "Flags:=", "", "Color:=", "(143 175 143)",
         "Transparency:=", 0, "PartCoordinateSystem:=", "Global", "UDMId:=", "",
         "MaterialValue:=", '"%s"' % material, "SurfaceMaterialValue:=", '""',
         "SolveInside:=", solve_inside, "IsMaterialEditable:=", True,
         "UseMaterialAppearance:=", False, "IsLightweight:=", False])


def sheet(name, y, z, dy, dz, x=0.0):
    oEditor.CreateRectangle(
        ["NAME:RectangleParameters", "IsCovered:=", True, "XStart:=", "%smm" % x,
         "YStart:=", "%smm" % y, "ZStart:=", "%smm" % z, "Width:=", "0mm",
         "Height:=", "%smm" % dy, "WhichAxis:=", "X"],
        ["NAME:Attributes", "Name:=", name, "Flags:=", "", "Color:=", "(132 132 193)",
         "Transparency:=", 0, "PartCoordinateSystem:=", "Global", "UDMId:=", "",
         "MaterialValue:=", '"vacuum"', "SurfaceMaterialValue:=", '""',
         "SolveInside:=", True, "IsMaterialEditable:=", True,
         "UseMaterialAppearance:=", False, "IsLightweight:=", False])


t0 = time.time()
try:
    oProject = oDesktop.NewProject()
    oProject.InsertDesign("HFSS", "SE_LINE", "DrivenModal", "")
    oDesign = oProject.SetActiveDesign("SE_LINE")
    oEditor = oDesign.SetActiveEditor("3D Modeler")
    oEditor.SetModelUnits(["NAME:Units Parameter", "Units:=", MM, "Rescale:=", False])

    out["stage"] = "materials"
    oDefinitionManager = oProject.GetDefinitionManager()
    oDefinitionManager.AddMaterial(
        ["NAME:TU933P_PP", "CoordinateSystemType:=", "Cartesian",
         "BulkOrSurfaceType:=", 1,
         ["NAME:PhysicsTypes", "set:=", ["Electromagnetic"]],
         "permittivity:=", "3.07", "dielectric_loss_tangent:=", "0.003"])

    out["stage"] = "geometry"
    box("L2_GND", 0, -Y_HALF, -T_GND, LENGTH, 2 * Y_HALF, T_GND, "copper", True)
    box("SUB", 0, -Y_HALF, 0, LENGTH, 2 * Y_HALF, H, "TU933P_PP", True)
    box("TRACE", 0, -W / 2, H, LENGTH, W, T_CU, "copper", True)

    out["stage"] = "airbox"
    box("AIR", -5, -Y_HALF - 3, -T_GND - 3, LENGTH + 10, 2 * Y_HALF + 6, H + T_CU + 8, "vacuum", True)
    oModule = oDesign.GetModule("BoundarySetup")
    oModule.AssignRadiation(["NAME:Rad1", "Objects:=", ["AIR"], "IsFssReference:=", False,
                             "IsForPML:=", False])

    out["stage"] = "ports"
    sheet("P1", -Y_HALF, -T_GND, 2 * Y_HALF, H + T_CU + T_GND, x=0.0)
    sheet("P2", -Y_HALF, -T_GND, 2 * Y_HALF, H + T_CU + T_GND, x=LENGTH)
    oModule.AssignWavePort(
        ["NAME:Port1", "Objects:=", ["P1"], "NumModes:=", 1, "UseLinePort:=", False,
         "UseIntLine:=", True,
         ["NAME:IntLine", "Start:=", ["0mm", "0mm", "%smm" % (H + T_CU)], "End:=", ["0mm", "0mm", "0mm"]],
         "CharacteristicImpedanceCalculator:=", "None", "RenormAllTerminals:=", False,
         "DoDeembed:=", False, "DeembedDistance:=", "0mm", "RenormalizeAllTerminals:=", True,
         "DisplayImpedance:=", False])
    oModule.AssignWavePort(
        ["NAME:Port2", "Objects:=", ["P2"], "NumModes:=", 1, "UseLinePort:=", False,
         "UseIntLine:=", True,
         ["NAME:IntLine", "Start:=", ["%smm" % LENGTH, "0mm", "%smm" % (H + T_CU)],
          "End:=", ["%smm" % LENGTH, "0mm", "0mm"]],
         "CharacteristicImpedanceCalculator:=", "None", "RenormAllTerminals:=", False,
         "DoDeembed:=", False, "DeembedDistance:=", "0mm", "RenormalizeAllTerminals:=", True,
         "DisplayImpedance:=", False])

    out["stage"] = "setup"
    oAnalysis = oDesign.GetModule("AnalysisSetup")
    oAnalysis.InsertSetup("HfssDriven", ["NAME:Setup1", "Frequency:=", "%sGHz" % FMAX,
                                         "MaxDeltaS:=", 0.02, "MaximumPasses:=", 8,
                                         "MinimumPasses:=", 2, "MinimumConvergedPasses:=", 1,
                                         "BasisOrder:=", 1, "DoLambdaRefine:=", True,
                                         "DoMaterialLambda:=", False, "EnableLambdaRefinement:=", False,
                                         "UseMaxLambda:=", False, "SetLambdaTarget:=", False,
                                         "TargetLambda:=", 0.1, "UseMLFreq:=", False,
                                         "PercentRefinement:=", 30, "UseIterativeSolver:=", False])
    oAnalysis.InsertFrequencySweep("Setup1", ["NAME:Sweep1", "IsEnabled:=", True,
                                              "RangeType:=", "LinearCount", "RangeStart:=", "0.05GHz",
                                              "RangeEnd:=", "%sGHz" % FMAX, "RangeCount:=", 11,
                                              "Type:=", "Interpolating", "SaveFields:=", False,
                                              "SaveRadFields:=", False, "InterpTolerance:=", 0.5,
                                              "InterpMaxSolns:=", 250, "InterpMinSolns:=", 0,
                                              "InterpMinSubranges:=", 1, "ExtrapToDC:=", False])

    oProject.SaveAs(PROJECT, True)
    out["stage"] = "solve"
    oDesign.Analyze("Setup1")
    out["solve_s"] = round(time.time() - t0, 1)

    out["stage"] = "export"
    s2p = PROJECT.replace(".aedt", ".s2p")
    oDesign.ExportNetworkData("", ["Sweep1"], 3, s2p, ["All"], True, 50, "S", 0, 0, False, 0,
                              "0", 0, 0, 0, 0, 0)
    out["s2p"] = s2p
    out["ok"] = True
    out["stage"] = "done"
except Exception as exc:
    out["error"] = "%s: %s" % (type(exc).__name__, exc)
    out["traceback"] = traceback.format_exc()

out["wall_s"] = round(time.time() - t0, 1)
try:
    f = open(RESULT, "w")
    f.write(json.dumps(out, indent=2))
    f.close()
except Exception:
    pass
