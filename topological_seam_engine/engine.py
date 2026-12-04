from typing import Any, Dict, List, Optional
import numpy as np
from .core import DualNode, TopologyBridge, ConservedSeamCore, FractalSeamKernel

class TopologicalSeamDiscoveryEngine:
    def __init__(self, domain: str = "GENERIC", floor: float = 0.20, ceiling: float = 0.40):
        self.domain = domain
        self.core = ConservedSeamCore(floor=floor, ceiling=ceiling)
        self.history: List[DualNode] = []

    def ingest_event(
        self, domain: str, raw_e: float, raw_b: float, raw_c: float, step_label: Optional[str] = None, metadata: Optional[Dict[str, Any]] = None
    ) -> DualNode:
        pre_state = {"pre_E": raw_e, "pre_B": raw_b, "pre_C": raw_c}
        out = self.core.step(raw_e, raw_b, raw_c)
        node = DualNode(
            domain=domain,
            label=step_label,
            scale_depth=0,
            raw_state={**pre_state, **out},
            metadata=metadata or {},
        )
        node.zoom_out()
        self.history.append(node)
        return node

class HierarchicalSeamDiscoveryEngine:
    def __init__(self, domain: str = "GENERIC", floor: float = 0.20, ceiling: float = 0.40):
        self.domain = domain
        self.root_engine = TopologicalSeamDiscoveryEngine(domain=domain, floor=floor, ceiling=ceiling)
        self.sub_engines: Dict[str, TopologicalSeamDiscoveryEngine] = {}

    def ingest_event(
        self, domain: str, raw_e: float, raw_b: float, raw_c: float, step_label: Optional[str] = None, metadata: Optional[Dict[str, Any]] = None
    ) -> DualNode:
        root_node = self.root_engine.ingest_event(domain, raw_e, raw_b, raw_c, step_label=step_label, metadata=metadata)
        if root_node.raw_state.get("in_shock", False):
            sub_label = f"SubSeam_{step_label or root_node.node_id}"
            sub_eng = self.sub_engines.get(sub_label)
            if not sub_eng:
                sub_eng = TopologicalSeamDiscoveryEngine(domain=domain, floor=self.root_engine.core.floor, ceiling=self.root_engine.core.ceiling)
                self.sub_engines[sub_label] = sub_eng

            base_e, base_b, base_c = root_node.raw_state["E"], root_node.raw_state["B"], root_node.raw_state["C"]
            signatures = FractalSeamKernel.generate_fractal_layer(root_node.signature, depth=1, branches=3)
            for i, sig in enumerate(signatures):
                child_e = base_e + float(sig[0] * 0.05)
                child_b = base_b + float(sig[1] * 0.05)
                child_c = base_c + float(sig[2] * 0.05)
                child_node = sub_eng.ingest_event(
                    domain=domain,
                    raw_e=child_e,
                    raw_b=child_b,
                    raw_c=child_c,
                    step_label=f"{sub_label}_layer_1_node_{i}",
                    metadata={"parent_signature": root_node.signature.tolist()},
                )
                root_node.sub_nodes.append(child_node)
            root_node.signature = TopologyBridge.extract_signature(root_node)
        return root_node
