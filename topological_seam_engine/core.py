import uuid
import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
import numpy as np

@dataclass
class DualNode:
    node_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    domain: str = "GENERIC"
    label: Optional[str] = None
    scale_depth: int = 0
    sub_nodes: List["DualNode"] = field(default_factory=list)
    raw_state: Dict[str, float] = field(default_factory=dict)
    signature: Optional[np.ndarray] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def is_atomic(self) -> bool:
        return len(self.sub_nodes) == 0

    def zoom_in(self) -> List["DualNode"]:
        return self.sub_nodes if self.sub_nodes else [self]

    def zoom_out(self) -> "DualNode":
        if self.signature is None:
            self.signature = TopologyBridge.extract_signature(self)
        return self

class TopologyBridge:
    @staticmethod
    def get_geometric_trajectory(node: DualNode) -> np.ndarray:
        return np.array(
            [
                [
                    n.raw_state.get("pre_E", n.raw_state.get("E", 0.3333)),
                    n.raw_state.get("pre_B", n.raw_state.get("B", 0.3333)),
                    n.raw_state.get("pre_C", n.raw_state.get("C", 0.3333)),
                ]
                for n in node.sub_nodes
            ],
            dtype=np.float64,
        )

    @staticmethod
    def compute_void_metrics(traj: np.ndarray, mean_shear: float = 0.0) -> Dict[str, Any]:
        if len(traj) < 3:
            return {"void_ratio": 0.0, "h2_void_tension": 0.0, "center": np.array([0.3333, 0.3333, 0.3333])}

        center = np.mean(traj, axis=0)
        dists = np.linalg.norm(traj - center, axis=1)
        min_radius = float(np.min(dists))
        max_radius = float(np.max(dists)) + 1e-8
        void_ratio = float(min_radius / max_radius)
        h2_void_tension = float(void_ratio * (1.0 + mean_shear))
        return {"void_ratio": void_ratio, "h2_void_tension": h2_void_tension, "center": center}

    @staticmethod
    def extract_signature(node: DualNode) -> np.ndarray:
        if node.is_atomic():
            s = node.raw_state
            return np.array(
                [
                    s.get("E", 0.3333), s.get("B", 0.3333), s.get("C", 0.3333),
                    s.get("seam_shear", 0.0), s.get("sdi", 1.0),
                    0.0, 0.0, 0.0, 1.0,
                ],
                dtype=np.float64,
            )

        post_traj = np.array(
            [[n.raw_state.get("E", 0.3333), n.raw_state.get("B", 0.3333), n.raw_state.get("C", 0.3333)]
             for n in node.sub_nodes],
            dtype=np.float64,
        )
        geom_traj = TopologyBridge.get_geometric_trajectory(node)
        shears = np.array([n.raw_state.get("seam_shear", 0.0) for n in node.sub_nodes])
        sdis = np.array([n.raw_state.get("sdi", 1.0) for n in node.sub_nodes])

        mean_ebc = np.mean(post_traj, axis=0)
        mean_shear = float(np.mean(shears))
        mean_sdi = float(np.mean(sdis))

        diffs = np.diff(geom_traj, axis=0) if len(geom_traj) > 1 else np.zeros((1, 3))
        step_lengths = np.linalg.norm(diffs, axis=1)
        h0_dispersion = float(np.std(step_lengths)) if len(step_lengths) > 1 else 0.0

        if len(geom_traj) >= 3:
            net_displacement = np.linalg.norm(geom_traj[-1] - geom_traj[0])
            total_path = float(np.sum(step_lengths)) + 1e-8
            loop_closure = 1.0 - (net_displacement / total_path)
            ec_area = 0.5 * abs(
                np.sum(geom_traj[:-1, 0] * geom_traj[1:, 2] - geom_traj[1:, 0] * geom_traj[:-1, 2])
            )
            h1_loop_strength = float(loop_closure * math.sqrt(ec_area + 1e-8))
        else:
            h1_loop_strength = 0.0

        void_info = TopologyBridge.compute_void_metrics(geom_traj, mean_shear=mean_shear)
        h2_void_tension = void_info["h2_void_tension"]
        persistence_ratio = float(np.mean(step_lengths) / (np.std(step_lengths) + 1e-4))

        sig = np.array(
            [
                mean_ebc[0], mean_ebc[1], mean_ebc[2],
                mean_shear, mean_sdi,
                h0_dispersion, h1_loop_strength, h2_void_tension, persistence_ratio,
            ],
            dtype=np.float64,
        )
        node_norm = np.linalg.norm(sig)
        return sig / node_norm if node_norm > 1e-12 else sig

class ConservedSeamCore:
    def __init__(self, floor: float = 0.20, ceiling: float = 0.40):
        self.floor = floor
        self.ceiling = ceiling
        self.weights = {"E": 0.3333, "B": 0.3333, "C": 0.3333, "O": 0.0001}
        self.in_shock = False

    def step(self, raw_e: float, raw_b: float, raw_c: float) -> Dict[str, Any]:
        total = max(1e-8, raw_e + raw_b + raw_c)
        target = {
            "E": (raw_e / total) * 0.9999,
            "B": (raw_b / total) * 0.9999,
            "C": (raw_c / total) * 0.9999,
        }

        for p in ("E", "B", "C"):
            self.weights[p] = 0.55 * self.weights[p] + 0.45 * target[p]
            self.weights[p] = max(0.05, self.weights[p])

        pool_sum = sum(self.weights[p] for p in ("E", "B", "C"))
        for p in ("E", "B", "C"):
            self.weights[p] = (self.weights[p] / pool_sum) * 0.9999

        out_of_bounds = [p for p in ("E", "B", "C") if self.weights[p] < self.floor or self.weights[p] > self.ceiling]
        self.in_shock = len(out_of_bounds) > 0

        seam_shear = 0.0
        if self.in_shock:
            drift_center = 0.3333
            sq_sum = sum((self.weights[p] - drift_center) ** 2 for p in ("E", "B", "C"))
            seam_shear = math.sqrt(sq_sum)
            self.weights["O"] = min(0.10, self.weights["O"] + 0.015 * seam_shear)
        else:
            self.weights["O"] = max(0.0001, self.weights["O"] - 0.002)

        e, b, c = self.weights["E"], self.weights["B"], self.weights["C"]
        scale_factor = 1.0 - self.weights["O"]
        e_norm, b_norm, c_norm = e * scale_factor, b * scale_factor, c * scale_factor
        sdi = float(e_norm * b_norm * c_norm * 27.0)

        return {
            "E": e_norm,
            "B": b_norm,
            "C": c_norm,
            "O": self.weights["O"],
            "seam_shear": seam_shear,
            "sdi": sdi,
            "in_shock": self.in_shock,
        }

class FractalSeamKernel:
    @staticmethod
    def generate_fractal_layer(parent_signature: np.ndarray, depth: int, branches: int = 3) -> List[np.ndarray]:
        sub_signatures = []
        rng = np.random.default_rng(seed=42 + depth)
        for i in range(branches):
            noise = rng.normal(0, 0.05 / (depth + 1), size=parent_signature.shape)
            child = parent_signature + noise
            child[:3] = np.clip(child[:3], 0.05, 0.95)
            child[:3] /= np.sum(child[:3])
            node_norm = np.linalg.norm(child)
            if node_norm > 1e-12:
                child = child / node_norm
            sub_signatures.append(child)
        return sub_signatures
