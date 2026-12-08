import math
from typing import Any, Dict, List, Optional
import numpy as np
from .core import DualNode, TopologyBridge, ConservedSeamCore

PHI = (1.0 + math.sqrt(5.0)) / 2.0
TRIPLE_ATTRACTOR_T = math.pi * PHI * (1.0 / 3.0)

class MetaPatternEngine:
    def __init__(self, floor: float = 0.20, ceiling: float = 0.40, meta_void_threshold: float = 0.18):
        self.floor = floor
        self.ceiling = ceiling
        self.meta_void_threshold = meta_void_threshold

    @staticmethod
    def _ensure_hydrated(node: DualNode) -> DualNode:
        if node.signature is None:
            node.zoom_out()
        if not node.raw_state and node.signature is not None:
            sig = node.signature
            node.raw_state = {
                "E": float(sig[0]), "B": float(sig[1]), "C": float(sig[2]),
                "seam_shear": float(sig[3]), "sdi": float(sig[4]),
                "pre_E": float(sig[0]), "pre_B": float(sig[1]), "pre_C": float(sig[2]),
            }
        return node

    def lift_cluster(
        self, sub_nodes: List[DualNode], label: Optional[str] = None, domain: str = "META_TOPOLOGY"
    ) -> DualNode:
        if not sub_nodes:
            raise ValueError("Cannot lift an empty list of DualNodes.")

        hydrated = [self._ensure_hydrated(n) for n in sub_nodes]
        next_depth = max(n.scale_depth for n in hydrated) + 1
        sigs = np.array([n.signature for n in hydrated], dtype=np.float64)

        pre_traj = np.array(
            [[n.raw_state.get("pre_E", sigs[i, 0]),
              n.raw_state.get("pre_B", sigs[i, 1]),
              n.raw_state.get("pre_C", sigs[i, 2])]
             for i, n in enumerate(hydrated)],
            dtype=np.float64,
        )

        centroid = np.mean(pre_traj, axis=0)
        cluster_lambda = float(np.mean(np.linalg.norm(pre_traj - centroid, axis=1)) * TRIPLE_ATTRACTOR_T)

        child_h1_mean = float(np.mean(sigs[:, 6]))
        child_h2_max = float(np.max(sigs[:, 7]))
        child_shear_mean = float(np.mean(sigs[:, 3]))

        seam_core = ConservedSeamCore(floor=self.floor, ceiling=self.ceiling)
        raw_meta_e = float(np.mean(pre_traj[:, 0])) * math.exp(-0.35 * cluster_lambda)
        raw_meta_b = float(np.mean(pre_traj[:, 1])) + (cluster_lambda / PHI)
        raw_meta_c = float(np.mean(pre_traj[:, 2])) + (child_h2_max + 0.5 * child_h1_mean)
        step_out = seam_core.step(raw_meta_e, raw_meta_b, raw_meta_c)

        meta_void_info = TopologyBridge.compute_void_metrics(
            pre_traj, mean_shear=child_shear_mean + step_out["seam_shear"]
        )
        meta_h2_tension = float(meta_void_info["h2_void_tension"] + 0.5 * child_h2_max)

        if len(pre_traj) >= 3:
            diffs = np.diff(pre_traj, axis=0)
            step_lengths = np.linalg.norm(diffs, axis=1)
            net_disp = np.linalg.norm(pre_traj[-1] - pre_traj[0])
            loop_closure = 1.0 - (net_disp / (float(np.sum(step_lengths)) + 1e-8))
            ec_area = 0.5 * abs(
                np.sum(pre_traj[:-1, 0] * pre_traj[1:, 2] - pre_traj[1:, 0] * pre_traj[:-1, 2])
            )
            meta_h1_strength = float(loop_closure * math.sqrt(ec_area + 1e-8) + 0.5 * child_h1_mean)
            meta_h0_disp = float(np.std(step_lengths))
            persistence = float(np.mean(step_lengths) / (np.std(step_lengths) + 1e-4))
        else:
            meta_h1_strength = child_h1_mean
            meta_h0_disp = float(np.std(pre_traj))
            persistence = 1.0

        raw_sig = np.array([
            step_out["E"], step_out["B"], step_out["C"],
            step_out["seam_shear"], step_out["sdi"],
            meta_h0_disp, meta_h1_strength, meta_h2_tension, persistence,
        ], dtype=np.float64)
        norm = np.linalg.norm(raw_sig)
        meta_sig = raw_sig / norm if norm > 1e-12 else raw_sig

        defect_class = "COHERENT_META_ATTRACTOR"
        if meta_h2_tension >= self.meta_void_threshold:
            defect_class = f"H2_META_VOID_D{next_depth}"
        elif meta_h1_strength >= (self.meta_void_threshold * 0.75) or cluster_lambda > 0.35:
            defect_class = f"H1_META_LOOP_D{next_depth}"

        return DualNode(
            domain=domain,
            label=label or f"META_D{next_depth}",
            scale_depth=next_depth,
            sub_nodes=hydrated,
            raw_state={
                **step_out,
                "pre_E": float(np.mean(pre_traj[:, 0])),
                "pre_B": float(np.mean(pre_traj[:, 1])),
                "pre_C": float(np.mean(pre_traj[:, 2])),
                "lambda_divergence": cluster_lambda,
                "meta_h1": meta_h1_strength,
                "meta_h2": meta_h2_tension,
            },
            signature=meta_sig,
            metadata={
                "defect_class": defect_class,
                "in_shock": step_out["in_shock"],
                "child_count": len(hydrated),
            },
        )
