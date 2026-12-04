import numpy as np
from topological_seam_engine.core import DualNode
from topological_seam_engine.engine import HierarchicalSeamDiscoveryEngine
from topological_seam_engine.adapters import RealTimeIngestionAdapter, TextTopologicalAdapter
from topological_seam_engine.bridge import QuantumClassicalBridge
from topological_seam_engine.search import UnifiedTopologicalSearch, generate_void_hypothesis_prompt

def main():
    print("Initializing Hierarchical Seam Discovery Engine...")
    engine = HierarchicalSeamDiscoveryEngine(floor=0.22, ceiling=0.38)
    search_index = UnifiedTopologicalSearch()
    telemetry_adapter = RealTimeIngestionAdapter(engine, domain="INDUSTRIAL_FLOW")
    print("Ingesting multi-sensor telemetry packet...")
    node_telemetry = telemetry_adapter.feed(
        {"voltage": 120.5, "temperature": 320.4, "current": 15.6},
        step_label="M_SENSOR_STEP_01"
    )
    search_index.index_node(node_telemetry)
    text_adapter = TextTopologicalAdapter(engine, domain="ANALYTIC_TRANSCRIPTS")
    print("Ingesting semantic text log...")
    node_text = text_adapter.ingest_text(
        "ANOMALY: High pressure spike on cryogenic block 4B leading to rapid out-of-cryostat heat leakage.",
        step_label="TEXT_TRANSCRIPT_01"
    )
    search_index.index_node(node_text)
    quantum_counts = {"00": 320, "01": 542, "10": 120, "11": 22}
    print("Ingesting raw quantum hardware counts through Quantum-Classical Bridge...")
    node_quantum = QuantumClassicalBridge.map_counts_to_engine(
        quantum_counts,
        engine,
        step_label="QUANTUM_CRYSTAL_COHERENCE_RUN_01",
        metadata={"backend": "ibm_kingston", "temp_mK": 15.0}
    )
    search_index.index_node(node_quantum)
    print("Executing Topological Query matching against H2-Void boundary tension limits...")
    matched_nodes = search_index.search_void_tension(min_tension=0.01)
    print(f"Found {len(matched_nodes)} nodes matching void boundary criteria.\n")
    for node in matched_nodes:
        print(generate_void_hypothesis_prompt(node))
    print("Execution complete. Core modules operating normally.")

if __name__ == '__main__':
    main()
