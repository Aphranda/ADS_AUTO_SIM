"""Synthetic fixtures in temporary directories only. Never write to HFSS projects."""
from pathlib import Path
import unittest
from tempfile import TemporaryDirectory
from tools.workflows.audit_hfss_board import result


class TestRX1(unittest.TestCase):
    def test_missing_output(self):
        with TemporaryDirectory() as temp, self.assertRaisesRegex(ValueError, "Need RX1"):
            result(Path(temp), {})

    def test_rx1(self):
        for delta, gain, error in [
            (.01, .8, None), (.04, .8, "Unconverged"), (.01, 0, "transmission"), (.01, 1.2, "passivity")
        ]:
            with self.subTest(delta=delta, gain=gain), TemporaryDirectory() as temp:
                self.check_fixture(Path(temp), delta, gain, error)

    def check_fixture(self, tmp_path, delta, gain, error):
        conv = tmp_path / "RX1_1GHz.aedtresults" / "test.EMConvData"
        conv.parent.mkdir()
        conv.write_text(f"IsConverged=true\nPassNo=2\nIntrinsics='Freq=\\'1000000000\\''\nMaxMagDeltaS({delta}, 0)\n")
        labels = ["DSPPORT_D2", "MCB_TX1N", "DSPPORT_D1", "MCB_TX1P"]
        header = "".join(f"! Port[{i+1}] = {label}:1\n" for i,label in enumerate(labels))
        data = " ".join(f"{gain if i ^ 1 == j else 0} 0" for i in range(4) for j in range(4))
        (tmp_path / "RX1_1GHz.s4p").write_text(header + "# GHz S RI R 50\n1 " + data + "\n")
        if error:
            with self.assertRaisesRegex(ValueError, error):
                result(tmp_path, {})
        else:
            report = {}
            result(tmp_path, report)
            self.assertAlmostEqual(report["sdd_db"][1][0], -1.9382, places=3)
