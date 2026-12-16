#!/usr/bin/env python3
"""
21-Qubit (7-Triad) Layout-Pinned Heavy-Hex Mirror Verification Sweep on ibm_kingston.
Locks Raw, XY4 Dynamical Decoupling, and Chiral Triple Attractor Seam-Stabilized arms onto
the exact same physical 21-qubit sub-lattice across intermediate depths d = 6, 8, 10.
"""

from __future__ import annotations

import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

import numpy as np
from qiskit import QuantumCircuit, transpile
from qiskit.circuit.library import XGate, YGate
from qiskit.transpiler import PassManager
from qiskit.transpiler.passes import ALAPScheduleAnalysis, PadDynamicalDecoupling
from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
from qiskit_ibm_runtime import QiskitRuntimeService, SamplerV2

PHI = (1.0 + math.sqrt(5.0)) / 2.0
TRIPLE_ATTRACTOR_T = math.pi * PHI / 3.0  # ~1.693297 rad
SEAM_O = 0.0001

NUM_TRIADS = 7
NUM_QUBITS = NUM_TRIADS * 3  # 21 qubits across heavy-hex chain
MIRROR_DEPTHS = [6, 8, 10]   # Forward + Reverse entangling layers (120, 160, 200 2Q gates)
SHOTS = 4096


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


def build_mirror_circuit(num_layers: int, seed: int, inject_seam: bool = False) -> QuantumCircuit:
    """
    Constructs a 21-qubit heavy-hex chain mirror circuit U * U_dagger.
    When `inject_seam=True`, inserts chiral Triple Attractor echoes every 2 entangling layers
    inside `forward` before composing `forward.inverse()`, preserving exact U * U_dagger == I.
    """
    rng = np.random.default_rng(seed)
    half = num_layers // 2
    forward = QuantumCircuit(NUM_QUBITS)

    for layer in range(half):
        # Random local SU(2) dressing
        for q in range(NUM_QUBITS):
            theta = float(rng.uniform(0.2, 1.3))
            phi = float(rng.uniform(0.0, 2.0 * math.pi))
            forward.rz(phi, q)
            forward.rx(theta, q)

        # Even/odd alternating chain RZZ entangling bonds (heavy-hex native)
        start = layer % 2
        for q in range(start, NUM_QUBITS - 1, 2):
            angle = float(rng.uniform(0.3, 0.9))
            forward.rzz(angle, q, q + 1)
        forward.barrier()

        if inject_seam and (layer + 1) % 2 == 0:
            for q in range(NUM_QUBITS):
                forward.x(q)
                forward.rz(TRIPLE_ATTRACTOR_T, q)
                forward.x(q)
                forward.rz(-TRIPLE_ATTRACTOR_T, q)
            forward.barrier()

    tag = "seam" if inject_seam else "base"
    full = QuantumCircuit(NUM_QUBITS, name=f"mirror_21q_d{num_layers}_{tag}")
    full.compose(forward, inplace=True)
    full.compose(forward.inverse(), inplace=True)
    full.measure_all()
    return full


def analyze_mirror_counts(counts: Dict[str, int]) -> Dict[str, object]:
    """
    Computes exact 21-qubit Mirror Fidelity P(0^21), per-triad survival fidelity,
    effective polarization, and conserved 3+1 simplex coordinates.
    """
    total = sum(counts.values())
    ideal_bs = "0" * NUM_QUBITS
    exact_zero_prob = 0.0
    hamming_sum = 0.0
    triad_survival = [0.0] * NUM_TRIADS

    for raw_bs, c in counts.items():
        bs = raw_bs.replace(" ", "")
        prob = c / total
        if bs == ideal_bs:
            exact_zero_prob += prob

        bits = [int(bs[NUM_QUBITS - 1 - i]) for i in range(NUM_QUBITS)]
        hamming_sum += prob * sum(bits)
        for t in range(NUM_TRIADS):
            if sum(bits[3 * t : 3 * (t + 1)]) == 0:
                triad_survival[t] += prob

    mean_triad_fid = float(np.mean(triad_survival))
    meta_lambda = float(np.std(triad_survival))
    floor = 2.0 ** (-NUM_QUBITS)
    polarization = max(0.0, (exact_zero_prob - floor) / (1.0 - floor))

    avail = 1.0 - SEAM_O
    raw_e = float(np.clip(mean_triad_fid, 0.05, 0.95))
    raw_b = float(np.clip(meta_lambda, 0.02, 0.80))
    raw_c = max(0.05, 1.0 - raw_e - raw_b)
    norm = raw_e + raw_b + raw_c

    return {
        "exact_21q_mirror_fidelity": round(exact_zero_prob, 6),
        "mirror_polarization": round(polarization, 6),
        "mean_7triad_survival": round(mean_triad_fid, 6),
        "mean_hamming_error": round(hamming_sum, 4),
        "meta_lambda_divergence": round(meta_lambda, 6),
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
    print(f"=== 21-Qubit Layout-Pinned Mirror Verification Sweep on {backend.name} ===")
    print(f"Pinned Physical Layout (21Q): {pinned_layout}")

    # Build basis-native XY4 sequence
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

    for idx, depth in enumerate(MIRROR_DEPTHS):
        seed = 400 + idx
        logical_base = build_mirror_circuit(num_layers=depth, seed=seed, inject_seam=False)
        logical_seam = build_mirror_circuit(num_layers=depth, seed=seed, inject_seam=True)

        t0 = time.perf_counter()
        isa_raw = pm_pinned.run(logical_base)
        raw_ms = (time.perf_counter() - t0) * 1000.0

        t1 = time.perf_counter()
        isa_xy4 = dd_pm.run(isa_raw)
        xy4_ms = raw_ms + (time.perf_counter() - t1) * 1000.0

        t2 = time.perf_counter()
        isa_seam = pm_pinned.run(logical_seam)
        seam_ms = (time.perf_counter() - t2) * 1000.0

        for arm_name, circ, c_ms in [
            ("raw", isa_raw, raw_ms),
            ("xy4_dd", isa_xy4, xy4_ms),
            ("seam_stabilized", isa_seam, seam_ms),
        ]:
            isa_batch.append((circ,))
            manifest.append(
                {
                    "depth": depth,
                    "arm": arm_name,
                    "two_qubit_gates": int(circ.num_nonlocal_gates()),
                    "total_gates": int(sum(circ.count_ops().values())),
                    "circuit_depth": int(circ.depth()),
                    "compile_ms": round(c_ms, 2),
                }
            )

    print(f"Submitting {len(isa_batch)}-circuit layout-pinned mirror batch ({SHOTS} shots) to {backend.name}...")
    sampler = SamplerV2(mode=backend)
    job = sampler.run(isa_batch, shots=SHOTS)
    job_id = job.job_id()
    print(f"Submitted Runtime Job ID: {job_id}")

    result = job.result()
    scaling_table: Dict[str, Dict[str, dict]] = {f"d_{d}": {} for d in MIRROR_DEPTHS}

    for i, meta in enumerate(manifest):
        counts = result[i].data.meas.get_counts()
        metrics = analyze_mirror_counts(counts)
        metrics["compiler"] = {
            "two_qubit_gates": meta["two_qubit_gates"],
            "total_gates": meta["total_gates"],
            "circuit_depth": meta["circuit_depth"],
            "compile_ms": meta["compile_ms"],
        }
        scaling_table[f"d_{meta['depth']}"][meta["arm"]] = metrics

    payload = {
        "benchmark": "21Q_7Triad_LayoutPinned_Mirror_Verification",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "backend": backend.name,
        "runtime_job_id": job_id,
        "num_qubits": NUM_QUBITS,
        "num_triads": NUM_TRIADS,
        "pinned_physical_layout": pinned_layout,
        "mirror_depths": MIRROR_DEPTHS,
        "shots_per_circuit": SHOTS,
        "scaling_results": scaling_table,
    }

    out_path = Path("results/21q_pinned_mirror_verify.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2))

    print("\n=== 21-QUBIT LAYOUT-PINNED MIRROR VERIFICATION COMPLETE ===")
    for d in MIRROR_DEPTHS:
        row = scaling_table[f"d_{d}"]
        print(
            f"Depth {d:2d} | Raw: {row['raw']['exact_21q_mirror_fidelity']:.4f} | "
            f"XY4: {row['xy4_dd']['exact_21q_mirror_fidelity']:.4f} | "
            f"Seam: {row['seam_stabilized']['exact_21q_mirror_fidelity']:.4f} "
            f"(Meta-λ Seam: {row['seam_stabilized']['meta_lambda_divergence']:.4f})"
        )
    print(f"Saved results to: {out_path}")


if __name__ == "__main__":
    main()
  
