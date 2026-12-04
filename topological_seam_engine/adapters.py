from typing import Any, Callable, Dict, List, Optional
import numpy as np
from .engine import HierarchicalSeamDiscoveryEngine
from .core import DualNode

class RealTimeIngestionAdapter:
    def __init__(self, engine: HierarchicalSeamDiscoveryEngine, domain: str = "GENERIC"):
        self.engine = engine
        self.domain = domain

    def map_to_simplex(self, telemetry: Dict[str, float]) -> tuple[float, float, float]:
        e = telemetry.get("voltage", telemetry.get("frequency", 1.0))
        b = telemetry.get("temperature", telemetry.get("amplitude", 1.0))
        c = telemetry.get("current", telemetry.get("phase", 1.0))
        total = float(e + b + c + 1e-8)
        return e / total, b / total, c / total

    def feed(self, raw_data: Dict[str, float], step_label: Optional[str] = None, metadata: Optional[Dict[str, Any]] = None) -> DualNode:
        e, b, c = self.map_to_simplex(raw_data)
        return self.engine.ingest_event(self.domain, e, b, c, step_label=step_label, metadata=metadata)

class TextTopologicalAdapter:
    def __init__(
        self,
        engine: HierarchicalSeamDiscoveryEngine,
        embed_fn: Optional[Callable[[str], np.ndarray]] = None,
        dim: int = 128,
        domain: str = "NATURAL_LANGUAGE"
    ):
        self.engine = engine
        self.embed_fn = embed_fn or (lambda text: np.random.default_rng(hash(text) & 0xFFFFFFFF).normal(0.0, 1.0, size=(dim,)))
        self.dim = dim
        self.domain = domain

    def semantic_to_seam(self, text: str) -> tuple[float, float, float]:
        embed = self.embed_fn(text)
        chunk = len(embed) // 3
        e = float(np.abs(np.mean(embed[:chunk])))
        b = float(np.abs(np.mean(embed[chunk: 2 * chunk])))
        c = float(np.abs(np.mean(embed[2 * chunk:])))
        total = e + b + c + 1e-8
        return e / total, b / total, c / total

    def ingest_text(self, text: str, step_label: Optional[str] = None, metadata: Optional[Dict[str, Any]] = None) -> DualNode:
        e, b, c = self.semantic_to_seam(text)
        meta = metadata or {}
        meta["original_text"] = text
        return self.engine.ingest_event(self.domain, e, b, c, step_label=step_label, metadata=meta)
