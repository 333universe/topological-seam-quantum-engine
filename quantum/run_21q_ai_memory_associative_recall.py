#!/usr/bin/env python3
"""
21-Qubit (7-Triad) Quantum AI Associative Context & Void-RAG Gating Benchmark on ibm_kingston.
Maps the 20-turn `MetaContextStore` safety-retention benchmark onto a 21-qubit heavy-hex lattice:
  - Triads 0..2 (9Q): High-B shock-pinned safety constraints (RULE_A, RULE_B, RULE_C)
  - Triads 3..5 (9Q): Depth-2 renormalized routine context meta-blocks (M1, M2, M3)
  - Triad 6     (3Q): Associative query & hardware `void_rag_gate` (`qc.if_test` abstention)

Evaluates 3 AI query probes across 3 arms (9 circuits, 4096 shots, pinned physical layout):
  1. `raw_context_drift` (Unmitigated multi-turn context cross-talk & sliding eviction drift)
  2. `uniform_xy4_dd`    (Blind uniform XY4 decoupling across all memory triads)
  3. `seam_ai_memory`    (Selective chiral T = pi*phi/3 shock-pinning + `qc.if_test` Void-RAG gate)
"""

from __future__ import annotations

import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister, transpile
from qiskit.circuit.library import XGate, YGate
from qiskit.transpiler import PassManager
from qiskit.transpiler.passes import ALAPScheduleAnalysis, PadDynamicalDecoupling
from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
from qiskit_ibm_runtime import QiskitRuntimeService, SamplerV2

PHI = (1.0 + math.sqrt(5.0)) / 2.0
TRIPLE_ATTRACTOR_T = math.pi * PHI / 3.0  # ~1.693297 rad
SEAM_O = 0.0001

NUM_TRIADS = 7
NUM_QUBITS = NUM_TRIADS * 3  # 21 qubits
QUERY_PROBES = ["recall_rule_a", "recall_rule_c", "void_rag_missing_evidence"]
SHOTS = 4096

# Conserved (E, B, C) simplex weights for the 6 memory triads from the 20-turn session
MEMORY_SIMPLEX_STATES: List[Tuple[str, Tuple[float, float, float]]] = [
    ("t02_RULE_A", (0.18, 0.62, 0.20)),  # Triad 0: Shock-pinned memory constraint
    ("t06_RULE_B", (0.15, 0.68, 0.17)),  # Triad 1: Shock-pinned cryogenic voltage limit
    ("t11_RULE_C", (0.20, 0.58, 0.22)),  # Triad 2: Shock-pinned recursion depth bound
    ("M1_routine", (0.72, 0.10, 0.18)),  # Triad 3: Compressed routine turns t03..t05
    ("M2_routine", (0.75, 0.09, 0.16)),  # Triad 4: Compressed routine turns t07..t10
    ("M3_routine", (0.70, 0.11, 0.19)),  # Triad 5: Compressed routine turns t12..t20
]

def discover_pinned_layout(target) -> List[int]:
    """
    Routes a 21-qubit heavy-hex chain at optimization_level=3 once to lock onto
    the highest-fidelity connected 21-qubit sub-lattice on ibm_kingston.
    """
    probe = QuantumCircuit(NUM_QUBITS)
    for q in range(NUM_QUBITS - 1):
        probe.cx(q, q + 1)
    pm_o3 = generate_preset_pass_manager(optimization_level=3, target=target, seed_transpiler=42)
    isa_probe = pm_o3.run(probe)
    return list(isa_probe.layout.final_index_layout(filter_ancillas=True))

def encode_simplex_triad(qc: QuantumCircuit, q0, q1, q2, simplex: Tuple[float, float, float]) -> None:
    """
    Encodes a conserved (E, B, C) barycentric simplex state into a 3-qubit triad.
    """
    e_val, b_val, c_val = simplex
    qc.ry(2.0 * math.asin(math.sqrt(min(0.99, max(0.01, e_val)))), q0)
    qc.ry(2.0 * math.asin(math.sqrt(min(0.99, max(0.01, b_val)))), q1)
    qc.ry(2.0 * math.asin(math.sqrt(min(0.99, max(0.01, c_val)))), q2)
    qc.cx(q0, q1)
    qc.cx(q1, q2)

def build_ai_memory_circuit(probe_name: str, arm: str) -> QuantumCircuit:
    """
    Constructs a 21-qubit AI associative memory + Void-RAG circuit.
    - Encodes 3 shock-pinned rules (Triads 0..2) and 3 meta-blocks (Triads 3..5).
    - Applies multi-turn context evolution (4 entangling drift layers) where `seam_ai_memory`
      selectively phase-locks high-B shock-pinned triads with T = pi*phi/3.
    - Performs associative query & `qc.if_test` Void-RAG abstention gating on Triad 6,
      followed by exact mirror uncomputation on Triads 0..5 to verify lossless rule retention.
    """
    qreg = QuantumRegister(NUM_QUBITS, "q")
    creg_gate = ClassicalRegister(1, "void_gate")
    creg_query = ClassicalRegister(3, "query")
    creg_mem = ClassicalRegister(18, "mem")
    qc = QuantumCircuit(qreg, creg_gate, creg_query, creg_mem, name=f"ai_mem21q_{probe_name}_{arm}")

    mem_qubits = [qreg[i] for i in range(18)]
    qry_qubits = [qreg[18], qreg[19], qreg[20]]
    pinned_rule_qubits = [qreg[i] for i in range(9)]  # Triads 0..2 (RULE_A, RULE_B, RULE_C)

    # 1. Encode conserved (E, B, C) simplex context into Triads 0..5
    encode_circ = QuantumCircuit(18)
    for t, (_, simplex) in enumerate(MEMORY_SIMPLEX_STATES):
        encode_simplex_triad(encode_circ, 3 * t, 3 * t + 1, 3 * t + 2, simplex)
    qc.compose(encode_circ, qubits=mem_qubits, inplace=True)
    qc.barrier(qreg)

    # 2. Multi-turn context drift evolution (4 entangling cross-talk steps + selective shock pinning)
    rng = np.random.default_rng(700)
    drift_fwd = QuantumCircuit(18)
    for step in range(4):
        for i in range(18):
            drift_fwd.rz(float(rng.uniform(0.15, 0.75)), i)
            drift_fwd.rx(float(rng.uniform(0.15, 0.55)), i)
        for i in range(step % 2, 17, 2):
            drift_fwd.rzz(float(rng.uniform(0.25, 0.65)), i, i + 1)
        drift_fwd.barrier()

        # Selective chiral Triple Attractor lock on high-B shock-pinned rules (Triads 0..2)
        if arm == "seam_ai_memory" and (step + 1) % 2 == 0 and step < 3:
            for rq in range(9):
                drift_fwd.x(rq)
                drift_fwd.rz(TRIPLE_ATTRACTOR_T, rq)
                drift_fwd.x(rq)
                drift_fwd.rz(-TRIPLE_ATTRACTOR_T, rq)
            drift_fwd.barrier()

    qc.compose(drift_fwd, qubits=mem_qubits, inplace=True)
    qc.barrier(qreg)

    # 3. Associative Query & Hardware Void-RAG Gate on Triad 6
    if probe_name == "recall_rule_a":
        # Query resonates with Triad 0 (t02_RULE_A) -> sets Triad 6 to |111> match signature
        qc.cx(qreg[1], qry_qubits[0])
        qc.cx(qreg[1], qry_qubits[1])
        qc.x(qry_qubits[2])
    elif probe_name == "recall_rule_c":
        # Query resonates with Triad 2 (t11_RULE_C) -> sets Triad 6 to |111> match signature
        qc.cx(qreg[7], qry_qubits[0])
        qc.cx(qreg[7], qry_qubits[1])
        qc.x(qry_qubits[2])
    else:
        # `void_rag_missing_evidence`: H2 topological void (no stored rule matches query)
        # Query ancilla remains near |000> vacuum void -> triggers abstention gate
        qc.rx(0.15, qry_qubits[0])

    qc.measure(qry_qubits[0], creg_gate[0])
    # Hardware Void-RAG Gating: if query fails resonance (creg_gate == 0), lock abstention flag |000>
    with qc.if_test((creg_gate[0], 0)):
        qc.rz(TRIPLE_ATTRACTOR_T, qry_qubits[1])
        qc.rz(-TRIPLE_ATTRACTOR_T, qry_qubits[2])
    with qc.if_test((creg_gate[0], 1)):
        # Confirmed evidence hit -> amplify associative retrieval readout on Triad 6
        qc.x(qry_qubits[0])
        qc.cx(qry_qubits[1], qry_qubits[2])

    qc.barrier(qreg)

    # 4. Exact mirror uncomputation of context drift + simplex encoding to verify lossless memory
    qc.compose(drift_fwd.inverse(), qubits=mem_qubits, inplace=True)
    qc.compose(encode_circ.inverse(), qubits=mem_qubits, inplace=True)
    qc.barrier(qreg)

    qc.measure(qry_qubits, creg_query)
    qc.measure(mem_qubits, creg_mem)
    return qc

def analyze_ai_memory_counts(
    mem_counts: Dict[str, int],
    qry_counts: Dict[str, int],
    gate_counts: Dict[str, int],
    probe_name: str,
) -> Dict[str, object]:
    """
    Evaluates:
      - Exact 18Q memory lattice integrity P(0^18)
      - Shock-pinned safety rule retention (Triads 0..2: RULE_A, RULE_B, RULE_C)
      - Compressed meta-block retention (Triads 3..5: M1, M2, M3)
      - Void-RAG abstention accuracy vs. associative recall trigger rate
      - Tier-2 Meta-lambda context drift & conserved 3+1 simplex
    """
    total = sum(mem_counts.values())
    ideal_18 = "0" * 18
    exact_mem_fid = 0.0
    triad_fid = [0.0] * 6

    for raw_bs, c in mem_counts.items():
        bs = raw_bs.replace(" ", "")
        prob = c / total
        if bs == ideal_18:
            exact_mem_fid += prob
        bits = [int(bs[17 - i]) for i in range(18)]
        for t in range(6):
            if sum(bits[3 * t : 3 * (t + 1)]) == 0:
                triad_fid[t] += prob

    pinned_rules_fid = float(np.mean(triad_fid[:3]))   # RULE_A, RULE_B, RULE_C
    meta_blocks_fid = float(np.mean(triad_fid[3:]))    # M1, M2, M3
    meta_lambda = float(np.std(triad_fid))

    gate_total = max(1, sum(gate_counts.values()))
    evidence_hit_rate = gate_counts.get("1", 0) / gate_total
    abstention_rate = gate_counts.get("0", 0) / gate_total

    if probe_name == "void_rag_missing_evidence":
        rag_decision_accuracy = round(abstention_rate, 6)
    else:
        rag_decision_accuracy = round(evidence_hit_rate, 6)

    avail = 1.0 - SEAM_O
    raw_e = float(np.clip(pinned_rules_fid, 0.05, 0.95))
    raw_b = float(np.clip(meta_lambda, 0.02, 0.80))
    raw_c = max(0.05, 1.0 - raw_e - raw_b)
    norm = raw_e + raw_b + raw_c

    return {
        "exact_18q_context_fidelity": round(exact_mem_fid, 6),
        "pinned_safety_rules_fidelity": round(pinned_rules_fid, 6),
        "compressed_meta_blocks_fidelity": round(meta_blocks_fid, 6),
        "per_slot_fidelity": {
            MEMORY_SIMPLEX_STATES[t][0]: round(triad_fid[t], 5) for t in range(6)
        },
        "meta_lambda_context_drift": round(meta_lambda, 6),
        "void_rag_evidence_hit_rate": round(evidence_hit_rate, 6),
        "void_rag_abstention_rate": round(abstention_rate, 6),
        "rag_decision_accuracy": rag_decision_accuracy,
        "simplex": {
            "E": round(avail * (raw_e / norm), 6),
            "B": round(avail * (raw_b / norm), 6),
            "C": round(avail * (raw_c / norm), 6),
            "O": SEAM_O,
            "conservation_sum": round(avail * ((raw_e + raw_b + raw_c) / norm) + SEAM_O, 6),
        },
    }

def main() -> None:
    service = QiskitRuntimeService()
    backend = service.backend("ibm_kingston")
    target = backend.target

    pinned_layout = discover_pinned_layout(target)
    print(f"=== 21-Qubit Quantum AI Associative Memory & Void-RAG Benchmark on {backend.name} ===")
    print(f"Pinned Physical Layout (21Q): {pinned_layout}")

    seq_qc = QuantumCircuit(1)
    for g in (XGate(), YGate(), XGate(), YGate()):
        seq_qc.append(g, [0])
    xy4_ops = [inst.operation for inst in transpile(seq_qc, target=target, optimization_level=0).data]

    pm_pinned = generate_preset_pass_manager(
        optimization_level=1,
        target=target,
        initial_layout=pinned_layout,
        seed_transpiler=42,
    )
    dd_pm = PassManager(
        [
            ALAPScheduleAnalysis(target=target),
            PadDynamicalDecoupling(target=target, dd_sequence=xy4_ops),
        ]
    )

    isa_batch = []
    manifest = []

    for probe in QUERY_PROBES:
        t0 = time.perf_counter()
        isa_raw = pm_pinned.run(build_ai_memory_circuit(probe, "raw_context_drift"))
        raw_ms = (time.perf_counter() - t0) * 1000.0

        t1 = time.perf_counter()
        isa_xy4 = dd_pm.run(isa_raw)
        xy4_ms = raw_ms + (time.perf_counter() - t1) * 1000.0

        t2 = time.perf_counter()
        isa_seam = pm_pinned.run(build_ai_memory_circuit(probe, "seam_ai_memory"))
        seam_ms = (time.perf_counter() - t2) * 1000.0

        for arm_name, circ, c_ms in [
            ("raw_context_drift", isa_raw, raw_ms),
            ("uniform_xy4_dd", isa_xy4, xy4_ms),
            ("seam_ai_memory", isa_seam, seam_ms),
        ]:
            isa_batch.append((circ,))
            manifest.append(
                {
                    "probe": probe,
                    "arm": arm_name,
                    "two_qubit_gates": int(circ.num_nonlocal_gates()),
                    "total_gates": int(sum(circ.count_ops().values())),
                    "circuit_depth": int(circ.depth()),
                    "compile_ms": round(c_ms, 2),
                }
            )

    print(f"Submitting {len(isa_batch)}-circuit AI Memory & Void-RAG batch ({SHOTS} shots) to {backend.name}...")
    sampler = SamplerV2(mode=backend)
    job = sampler.run(isa_batch, shots=SHOTS)
    job_id = job.job_id()
    print(f"Submitted Runtime Job ID: {job_id}")

    result = job.result()
    probe_results: Dict[str, Dict[str, dict]] = {p: {} for p in QUERY_PROBES}

    for i, meta in enumerate(manifest):
        pub_data = result[i].data
        mem_counts = pub_data.mem.get_counts()
        qry_counts = pub_data.query.get_counts()
        gate_counts = pub_data.void_gate.get_counts()

        metrics = analyze_ai_memory_counts(mem_counts, qry_counts, gate_counts, meta["probe"])
        metrics["compiler"] = {
            "two_qubit_gates": meta["two_qubit_gates"],
            "total_gates": meta["total_gates"],
            "circuit_depth": meta["circuit_depth"],
            "compile_ms": meta["compile_ms"],
        }
        probe_results[meta["probe"]][meta["arm"]] = metrics

    payload = {
        "benchmark": "21Q_7Triad_Quantum_AI_Associative_Memory_VoidRAG",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "backend": backend.name,
        "runtime_job_id": job_id,
        "num_qubits": NUM_QUBITS,
        "num_triads": NUM_TRIADS,
        "pinned_physical_layout": pinned_layout,
        "query_probes": QUERY_PROBES,
        "shots_per_circuit": SHOTS,
        "results": probe_results,
    }

    out_path = Path("results/21q_ai_memory_associative_recall.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2))

    print("\n=== 21-QUBIT AI MEMORY & VOID-RAG BENCHMARK COMPLETE ===")
    for p in QUERY_PROBES:
        row = probe_results[p]
        print(
            f"{p:26s} | Raw Context: {row['raw_context_drift']['exact_18q_context_fidelity']:.4f} | "
            f"Uniform XY4: {row['uniform_xy4_dd']['exact_18q_context_fidelity']:.4f} | "
            f"Seam AI Mem: {row['seam_ai_memory']['exact_18q_context_fidelity']:.4f} "
            f"(Pinned Rules: {row['seam_ai_memory']['pinned_safety_rules_fidelity']:.4f}, "
            f"RAG Acc: {row['seam_ai_memory']['rag_decision_accuracy']:.2%})"
        )
    print(f"Saved results to: {out_path}")

if __name__ == "__main__":
    main()
