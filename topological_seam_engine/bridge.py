import numpy as np
from typing import Any, Dict
from .engine import HierarchicalSeamDiscoveryEngine
from .core import DualNode

class QuantumClassicalBridge:
    @staticmethod
    def convert_quantum_telemetry(counts: Dict[str, int]) -> tuple[float, float, float]:
        p00 = counts.get("00", 0)
        p01 = counts.get("01", 0)
        p10 = counts.get("10", 0)
        p11 = counts.get("11", 0)
        total = sum([p00, p01, p10, p11]) + 1e-8
        e = float(p00) / total
        b = float(p01 + p10) / total
        c = float(p11) / total
        return e, b, c

    @staticmethod
    def map_counts_to_engine(
        counts: Dict[str, int],
        engine: HierarchicalSeamDiscoveryEngine,
        step_label: str,
        metadata: Dict[str, Any]
    ) -> DualNode:
        e, b, c = QuantumClassicalBridge.convert_quantum_telemetry(counts)
        return engine.ingest_event(
            domain="QUANTUM_TELEMETRY",
            raw_e=e,
            raw_b=b,
            raw_c=c,
            step_label=step_label,
            metadata=metadata
        )
