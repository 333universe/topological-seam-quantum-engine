%%writefile quantum/run_golden_ratio_ablation.py
#!/usr/bin/env python3
# 15-Qubit (5-Triad) Ablation on ibm_kingston:
# Tests Golden-Ratio Triple Attractor Phase (T = pi * phi / 3) vs. Rational Echoes (0, pi/2)

from __future__ import annotations

import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

import numpy as np
from qiskit import QuantumCircuit
from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
from qiskit_ibm_runtime import QiskitRuntimeService, SamplerV2

PHI = (1.0 + math.sqrt(5.0)) / 2.0
TRIPLE_ATTRACTOR_T = math.pi * PHI / 3.0  # ~1.693297 rad
SEAM_O = 0.0001
NUM_TRIADS = 5
NUM_QUBITS = NUM_TRIADS * 3  # 15 qubits
TROTTER_STEPS = 6


def build_15q_triad_circuit(echo_theta: float | None, label: str) -> QuantumCircuit:
    """
    Prepares 5 entangled 3-qubit W-state triads (15 qubits total) and evolves them
    through 6 coupled Trotter steps with optional chiral echoes every 2 steps.
    In noiseless execution, all 4 circuits prepare the exact same ideal state.
    """
    qc = QuantumCircuit(NUM_QUBITS, name=label)

    # 1. Prepare exact 3-qubit W-state |W> = (|100> + |010> + |001>)/sqrt(3) on each triad
    theta_1 = 2.0 * math.acos(math.sqrt(1.0 / 3.0))
    theta_2 = 2.0 * math.acos(math.sqrt(1.0 / 2.0))
    for t in range(NUM_TRIADS):
        q0, q1, q2 = 3 * t, 3 * t + 1, 3 * t + 2
        qc.ry(theta_1, q0)
        qc.ch(q0, q1)
        qc.cx(q1, q2)
        qc.cx(q0, q1)
        qc.x(q0)
    qc.barrier()

    # 2. Forward + Reverse Loschmidt-style Trotter evolution (ideal unitary = Identity)
    # Allows direct measurement of W-state survival fidelity & T1/T2 drift after deep evolution
    half_steps = TROTTER_STEPS // 2
    for step in range(TROTTER_STEPS):
        sign = 1.0 if step < half_steps else -1.0
        angle = sign * 0.35

        # Intra-triad and inter-triad ZZ couplings
        for t in range(NUM_TRIADS):
            q0, q1, q2 = 3 * t, 3 * t + 1, 3 * t + 2
            qc.rzz(angle, q0, q1)
            qc.rzz(angle, q1, q2)
            if t < NUM_TRIADS - 1:
                qc.rzz(0.5 * angle, q2, 3 * (t + 1))

        qc.barrier()

        # Inject chiral echo every 2 steps if echo_theta is specified
        if echo_theta is not None and (step + 1) % 2 == 0:
            for q in range(NUM_QUBITS):
                qc.x(q)
                qc.rz(echo_theta, q)
                qc.x(q)
                qc.rz(-echo_theta, q)
            qc.barrier()

    qc.measure_all()
    return qc


def analyze_15q_counts(counts: Dict[str, int]) -> Dict[str, float]:
    """Computes W-triad fidelity, T1 ground-state sink, T2 imbalance, and Meta-lambda."""
    total = sum(counts.values())
    triad_w_fidelity = [0.0] * NUM_TRIADS
    triad_t1_sink = [0.0] * NUM_TRIADS
    triad_t2_branch_imbalance = [0.0] * NUM_TRIADS

    # Track individual W-basis branches |001>, |010>, |100> per triad
    branch_probs = [[0.0, 0.0, 0.0] for _ in range(NUM_TRIADS)]

    for raw_bs, c in counts.items():
        bs = raw_bs.replace(" ", "")
        prob = c / total
        bits = [int(bs[NUM_QUBITS - 1 - i]) for i in range(NUM_QUBITS)]

        for t in range(NUM_TRIADS):
            b0, b1, b2 = bits[3 * t], bits[3 * t + 1], bits[3 * t + 2]
            weight = b0 + b1 + b2
            if weight == 1:
                triad_w_fidelity[t] += prob
                if b0 == 1:
                    branch_probs[t][0] += prob
                elif b1 == 1:
                    branch_probs[t][1] += prob
                else:
                    branch_probs[t][2] += prob
            elif weight == 0:
                triad_t1_sink[t] += prob

    for t in range(NUM_TRIADS):
        w_tot = max(triad_w_fidelity[t], 1e-9)
        norm_branches = [p / w_tot for p in branch_probs[t]]
        triad_t2_branch_imbalance[t] = float(np.std(norm_branches))

    mean_w_fid = float(np.mean(triad_w_fidelity))
    mean_t1 = float(np.mean(triad_t1_sink))
    mean_t2_imb = float(np.mean(triad_t2_branch_imbalance))
    meta_lambda = float(np.std(triad_w_fidelity))

    # Conserved 3+1 simplex projection
    avail = 1.0 - SEAM_O
    raw_e = float(np.clip(mean_w_fid, 0.05, 0.95))
    raw_b = float(np.clip(meta_lambda + mean_t2_imb, 0.02, 0.80))
    raw_c = max(0.05, 1.0 - raw_e - raw_b)
    norm = raw_e + raw_b + raw_c

    return {
        "mean_w_triad_fidelity": round(mean_w_fid, 6),
        "per_triad_w_fidelity": [round(x, 4) for x in triad_w_fidelity],
        "mean_t1_ground_sink": round(mean_t1, 6),
        "mean_t2_branch_imbalance": round(mean_t2_imb, 6),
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
    pm = generate_preset_pass_manager(optimization_level=1, target=backend.target, seed_transpiler=42)

    arms = [
        ("arm1_unmitigated", None),
        ("arm2_rational_zero_echo", 0.0),
        ("arm3_rational_clifford_pi_2", math.pi / 2.0),
        ("arm4_golden_attractor_T", TRIPLE_ATTRACTOR_T),
    ]

    isa_circuits = []
    compiler_stats = {}
    for name, theta in arms:
        t0 = time.perf_counter()
        qc = build_15q_triad_circuit(theta, name)
        isa_qc = pm.run(qc)
        ms = (time.perf_counter() - t0) * 1000.0
        isa_circuits.append(isa_qc)
        compiler_stats[name] = {
            "echo_theta_rad": None if theta is None else round(theta, 6),
            "two_qubit_gates": int(isa_qc.num_nonlocal_gates()),
            "depth": int(isa_qc.depth()),
            "compile_ms": round(ms, 2),
        }

    print("Submitting 15-qubit (5-triad) 4-arm ablation batch to ibm_kingston...")
    sampler = SamplerV2(mode=backend)
    job = sampler.run([(c,) for c in isa_circuits], shots=4096)
    job_id = job.job_id()
    print(f"Submitted Runtime Job ID: {job_id}")

    result = job.result()
    arm_results = {}
    for idx, (name, _) in enumerate(arms):
        counts = result[idx].data.meas.get_counts()
        arm_results[name] = analyze_15q_counts(counts)
        arm_results[name]["compiler"] = compiler_stats[name]

    f_raw = arm_results["arm1_unmitigated"]["mean_w_triad_fidelity"]
    f_zero = arm_results["arm2_rational_zero_echo"]["mean_w_triad_fidelity"]
    f_cliff = arm_results["arm3_rational_clifford_pi_2"]["mean_w_triad_fidelity"]
    f_gold = arm_results["arm4_golden_attractor_T"]["mean_w_triad_fidelity"]

    payload = {
        "benchmark": "15Q_5Triad_GoldenRatio_KAM_Ablation",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "backend": backend.name,
        "runtime_job_id": job_id,
        "num_qubits": NUM_QUBITS,
        "num_triads": NUM_TRIADS,
        "trotter_steps": TROTTER_STEPS,
        "shots_per_arm": 4096,
        "arms": arm_results,
        "comparison_summary": {
            "golden_gain_vs_unmitigated_pct": round(((f_gold - f_raw) / max(f_raw, 1e-9)) * 100.0, 2),
            "golden_gain_vs_zero_echo_pct": round(((f_gold - f_zero) / max(f_zero, 1e-9)) * 100.0, 2),
            "golden_gain_vs_clifford_pi2_pct": round(((f_gold - f_cliff) / max(f_cliff, 1e-9)) * 100.0, 2),
        },
    }

    out_path = Path("results/15q_golden_ratio_ablation.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2))

    print("\n=== 15-QUBIT ABLATION COMPLETE ===")
    for name, _ in arms:
        r = arm_results[name]
        print(
            f"{name:30s} | W-Fid: {r['mean_w_triad_fidelity']:.4f} | "
            f"Meta-λ: {r['meta_lambda_divergence']:.4f} | "
            f"T1-Sink: {r['mean_t1_ground_sink']:.4f}"
        )
    print("\nSummary:", json.dumps(payload["comparison_summary"], indent=2))


if __name__ == "__main__":
    main()
