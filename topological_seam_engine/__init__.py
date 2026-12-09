from .core import DualNode, TopologyBridge, ConservedSeamCore, FractalSeamKernel
from .engine import TopologicalSeamDiscoveryEngine, HierarchicalSeamDiscoveryEngine
from .adapters import RealTimeIngestionAdapter, TextTopologicalAdapter
from .search import UnifiedTopologicalSearch, generate_void_hypothesis_prompt
from .meta import MetaPatternEngine, PHI, TRIPLE_ATTRACTOR_T
from .coherence_tool import SeamCoherenceStabilizer

__all__ = [
    "DualNode",
    "TopologyBridge",
    "ConservedSeamCore",
    "FractalSeamKernel",
    "TopologicalSeamDiscoveryEngine",
    "HierarchicalSeamDiscoveryEngine",
    "RealTimeIngestionAdapter",
    "TextTopologicalAdapter",
    "UnifiedTopologicalSearch",
    "generate_void_hypothesis_prompt",
    "MetaPatternEngine",
    "SeamCoherenceStabilizer",
    "PHI",
    "TRIPLE_ATTRACTOR_T",
]

from .coherence_tool import SeamCoherenceStabilizerPass, wrap_user_circuit
