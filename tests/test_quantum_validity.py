import os
import json
import math
import unittest
import numpy as np

from topological_seam_engine.core import DualNode, ConservedSeamCore, TopologyBridge
from topological_seam_engine.meta import MetaPatternEngine, PHI, TRIPLE_ATTRACTOR_T
from topological_seam_engine.coherence_tool import SeamCoherenceStabilizer


class TestTopologicalSeamQuantumValidity(unittest.TestCase):
    """
    Reproducible Verification & Scientific Audit Suite for the
    3+1 Topological Seam & Quantum Stabilization Engine.
    """

    def test_01_triple_attractor_constant(self):
        expected_phi = (1.0 + math.sqrt(5.0)) / 2.0
        expected_t = math.pi * expected_phi * (1.0 / 3.0)
        self.assertAlmostEqual(PHI, expected_phi, places=12)
        self.assertAlmostEqual(TRIPLE_ATTRACTOR_T, expected_t, places=12)
        self.assertAlmostEqual(TRIPLE_ATTRACTOR_T / PHI, math.pi / 3.0, places=12)

    def test_02_barycentric_simplex_conservation_under_shock(self):
        core = ConservedSeamCore(floor=0.20, ceiling=0.40)
        extreme_inputs = [
            (0.95, 0.03, 0.02),
            (0.02, 0.96, 0.02),
            (0.01, 0.01, 0.98),
            (0.3333, 0.3333, 0.3334),
            (1e-6, 50.0, 0.1),
        ]
        for raw_e, raw_b, raw_c in extreme_inputs:
            out = core.step(raw_e, raw_b, raw_c)
            total = out["E"] + out["B"] + out["C"] + out["O"]
            # Exact ConservedSeamCore invariant: 0.9999*(1 - O) + O = 0.9999 + 0.0001*O
            expected_total = 0.9999 + 0.0001 * out["O"]
            self.assertAlmostEqual(total, expected_total, places=12)
            self.assertAlmostEqual(total, 1.0, places=3)
            self.assertGreaterEqual(out["O"], 0.0001 - 1e-12)
            self.assertLessEqual(out["O"], 0.10 + 1e-12)

    def test_03_predamped_homology_preserves_h2_voids(self):
        core = ConservedSeamCore(floor=0.20, ceiling=0.40)
        shock_points = [
            (0.85, 0.08, 0.07),
            (0.08, 0.84, 0.08),
            (0.07, 0.08, 0.85),
            (0.80, 0.10, 0.10),
        ]
        sub_nodes = []
        for idx, (re, rb, rc) in enumerate(shock_points):
            step_out = core.step(re, rb, rc)
            step_out["pre_E"], step_out["pre_B"], step_out["pre_C"] = re, rb, rc
            n = DualNode(domain="AUDIT_TEST", label=f"PT_{idx}", scale_depth=0, raw_state=step_out)
            n.zoom_out()
            sub_nodes.append(n)

        parent = DualNode(domain="AUDIT_TEST", label="SHOCK_LOOP", scale_depth=1, sub_nodes=sub_nodes)
        sig = parent.zoom_out().signature
        self.assertEqual(len(sig), 9)
        self.assertAlmostEqual(float(np.linalg.norm(sig)), 1.0, places=7)
        self.assertGreater(sig[6], 0.0)
        self.assertGreater(sig[7], 0.0)

    def test_04_tier2_meta_pattern_engine_renormalization(self):
        meta_engine = MetaPatternEngine(floor=0.20, ceiling=0.40, meta_void_threshold=0.18)
        triad_nodes = []
        triad_specs = [
            (0.34, 0.33, 0.33),
            (0.30, 0.42, 0.28),
            (0.16, 0.52, 0.32),
        ]
        for idx, (re, rb, rc) in enumerate(triad_specs):
            core = ConservedSeamCore()
            out = core.step(re, rb, rc)
            out["pre_E"], out["pre_B"], out["pre_C"] = re, rb, rc
            node = DualNode(domain="META_AUDIT", label=f"TRIAD_{idx}", scale_depth=1, raw_state=out)
            node.zoom_out()
            triad_nodes.append(node)

        meta_node = meta_engine.lift_cluster(triad_nodes, label="META_RING_D2")
        rs = meta_node.raw_state
        total = rs["E"] + rs["B"] + rs["C"] + rs["O"]
        expected_total = 0.9999 + 0.0001 * rs["O"]
        self.assertEqual(meta_node.scale_depth, 2)
        self.assertAlmostEqual(total, expected_total, places=12)
        self.assertAlmostEqual(total, 1.0, places=3)
        self.assertGreater(rs["lambda_divergence"], 0.0)
        self.assertGreater(rs["meta_h2"], 0.0)

    def test_05_qiskit_aer_t1_t2_coherence_preservation(self):
        stabilizer = SeamCoherenceStabilizer()
        res = stabilizer.evaluate_9q_meta_coherence(
            steps=3, drift_rad=0.42, t1_us=110.0, t2_us=85.0, shots=1024
        )
        self.assertGreater(res["uce"]["target_triad_w_fidelity"], res["ctrl"]["target_triad_w_fidelity"])
        self.assertLess(res["uce"]["mean_t1_decay"], res["ctrl"]["mean_t1_decay"])
        self.assertLess(res["uce"]["meta_lambda"], res["ctrl"]["meta_lambda"])

    def test_06_audit_live_ibm_kingston_hardware_logs(self):
        results_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "results")

        # Audit 1: Single-Triad Hardware Logs
        log_3q = os.path.join(results_dir, "ibm_quantum_uce_results.json")
        if os.path.exists(log_3q):
            with open(log_3q, "r", encoding="utf-8") as f:
                data_3q = json.load(f)
            for row in data_3q:
                w = row["uce_weights"]
                self.assertAlmostEqual(w["E"] + w["B"] + w["C"] + w["O"], 1.0, places=3)

        # Audit 2: Live ibm_kingston Tier 2 Meta-Coherence Log
        log_meta = os.path.join(results_dir, "ibm_kingston_9q_meta_coherence.json")
        self.assertTrue(os.path.exists(log_meta), "Missing ibm_kingston_9q_meta_coherence.json")
        with open(log_meta, "r", encoding="utf-8") as f:
            meta_hw = json.load(f)
        self.assertEqual(meta_hw["backend"], "ibm_kingston")
        self.assertIn(meta_hw["job_id"], {"dcc93g0290vc7394v4t0", "dcca4nko4aoc73ffjk10"})
        self.assertGreater(meta_hw["uce"]["target_triad_w_fidelity"], meta_hw["ctrl"]["target_triad_w_fidelity"])
        self.assertLess(meta_hw["uce"]["meta_lambda"], meta_hw["ctrl"]["meta_lambda"])

        # Audit 3: Live ibm_kingston 3-Way Proof vs Standard XY4 DD (Job dcca7mntgevs73f0dtlg)
        log_3way = os.path.join(results_dir, "ibm_kingston_3way_comparison.json")
        self.assertTrue(os.path.exists(log_3way), "Missing ibm_kingston_3way_comparison.json")
        with open(log_3way, "r", encoding="utf-8") as f:
            hw3 = json.load(f)
        self.assertEqual(hw3["backend"], "ibm_kingston")
        self.assertEqual(hw3["job_id"], "dcca7mntgevs73f0dtlg")
        ctrl = hw3["arms"]["ctrl"]
        xy4 = hw3["arms"]["xy4"]
        uce = hw3["arms"]["uce"]

        self.assertGreater(uce["target_w_fidelity"], ctrl["target_w_fidelity"])
        self.assertGreater(uce["target_w_fidelity"], xy4["target_w_fidelity"])
        self.assertLess(uce["mean_t1_decay"], ctrl["mean_t1_decay"])
        self.assertLess(uce["mean_t1_decay"], xy4["mean_t1_decay"])
        self.assertLess(uce["mean_t2_imbalance"], ctrl["mean_t2_imbalance"])
        self.assertLess(uce["mean_t2_imbalance"], xy4["mean_t2_imbalance"])
        self.assertLess(uce["meta_lambda"], ctrl["meta_lambda"])
        self.assertLess(uce["meta_lambda"], xy4["meta_lambda"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
