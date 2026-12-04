import math
from typing import Any, Dict, List, Optional
import numpy as np
from .core import DualNode

class UnifiedTopologicalSearch:
    def __init__(self, index_nodes: Optional[List[DualNode]] = None):
        self.nodes = index_nodes or []

    def index_node(self, node: DualNode):
        self.nodes.append(node)

    def search_by_signature(self, query_signature: np.ndarray, top_k: int = 3) -> List[tuple[DualNode, float]]:
        results = []
        for node in self.nodes:
            if node.signature is None:
                continue
            dot = float(np.dot(node.signature, query_signature))
            norm_q = np.linalg.norm(query_signature)
            norm_n = np.linalg.norm(node.signature)
            denom = norm_q * norm_n
            cos_sim = dot / denom if denom > 1e-12 else 0.0
            results.append((node, cos_sim))
        results.sort(key=lambda x: x[1], reverse=True)
        return results[:top_k]

    def search_void_tension(self, min_tension: float) -> List[DualNode]:
        matched = []
        for node in self.nodes:
            if node.signature is not None and len(node.signature) >= 8:
                h2_tension = node.signature[7]
                if h2_tension >= min_tension:
                    matched.append(node)
        return matched

def generate_void_hypothesis_prompt(node: DualNode) -> str:
    if node.signature is None or len(node.signature) < 9:
        return "[Topology Analysis] Insufficient topological signature to synthesize hypothesis."
    sig = node.signature
    e, b, c = sig[0], sig[1], sig[2]
    shear, sdi = sig[3], sig[4]
    h0, h1, h2, persistence = sig[5], sig[6], sig[7], sig[8]
    prompt = "=== AUTOSYNTHESIZED TOPOLOGICAL HYPOTHESIS ===\n"
    prompt += f"[Target Node Domain]: {node.domain}\n"
    prompt += f"[Active Seam Vector]: E={e:.4f}, B={b:.4f}, C={c:.4f} (SDI={sdi:.4f})\n"
    prompt += f"[Topology Metrics]: H0={h0:.4f}, H1={h1:.4f}, H2_Tension={h2:.4f}, Persistence={persistence:.4f}\n\n"
    prompt += "[Analysis/Hypothesis]:\n"
    if h2 > 0.45:
        prompt += "WARNING: Strong topological void structure detected (high H2 tension). Suggesting potential quantum decoherence or non-local phase boundary loop.\n"
    elif h1 > 0.35:
        prompt += "STABLE DYNAMICS: High H1 loop strength indicating steady topological conservation. Trajectory exhibits stable cyclic behaviour.\n"
    else:
        prompt += "DESYNCHRONIZATION SUSPECTED: Low persistence with moderate shear. The dual boundary dynamics may require adaptive feedback injection.\n"
    return prompt
