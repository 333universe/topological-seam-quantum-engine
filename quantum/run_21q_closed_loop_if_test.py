#!/usr/bin/env python3
"""
15-Qubit (5-Triad) & 21-Qubit (7-Triad) Layout-Pinned Closed-Loop `qc.if_test` Reset Sweep
on ibm_kingston.
Scales active W-state triad coherence stabilization (Triple Attractor T = pi*phi/3 +
real-time `qc.if_test` parity reset) from 9Q up to 15Q and 21Q against Unmitigated Control
and Standard XY4 Dynamical Decoupling on identical physical qubits.
"""

from __future__ import annotations

import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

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

TRIAD_COUNTS = [5, 7]  # 15 qubits (5 triads) and 21 qubits (7 triads)
ACTIVE_ROUNDS = 3      # 3 coupled interaction + stabilization rounds
SHOTS = 4096

def discover_pinned_layout(target, num_qubits: int) -> List[int]:
    """
    Routes a `num_qubits` chain at optimization_level=3 once to lock onto
    the highest-fidelity connected physical sub-lattice on ibm_kingston.
    """
    probe = QuantumCircuit(num_qubits)
    for q in range(num_qubits - 1):
        probe.cx(q, q + 1)
    pm_o3 = generate_preset_pass_manager(optimization_level=3, target=target, seed_transpiler=42)
    isa_probe = pm_o3.run(probe)
    return list(isa_probe.layout.final_index_layout(filter_ancillas=True))

def prepare_w_triad(qc: QuantumCircuit, q0, q1, q2) -> None:
    """
    Prepares a symmetric 3-qubit W-state (|100> + |010> + |001>) / sqrt(3) on (q0, q1, q2).
    """
    theta1 = 2.0 * math.acos(1.0 / math.sqrt(3.0))
    qc.ry(theta1, q0)
    qc.ch(q0, q1)
    qc.cx(q1, q2)
    qc.cx(q0, q1)
    qc.x(q0)

def build_closed_loop_w_circuit(num_triads: int, arm: str) -> QuantumCircuit:
    """
    Builds a `3 * num_triads` coupled W-state ring/chain benchmark across `ACTIVE_ROUNDS`.
    - `control`: Unmitigated evolution under cross-triad RZZ coupling + thermal decay.
    - `xy4_dd`: Padded with basis-native XY4 dynamical decoupling during idle windows.
    - `seam_closed_loop`: Applies chiral Triple Attractor phase lock (T = pi*phi/3) +
      non-destructive parity check on q2 with real-time `qc.if_test` recovery.
    """
    num_qubits = num_triads * 3
    qreg = QuantumRegister(num_qubits, "q")
    creg_syn = ClassicalRegister(num_triads * ACTIVE_ROUNDS, "syn")
    creg_meas = ClassicalRegister(num_qubits, "meas")
    qc = QuantumCircuit(qreg, creg_syn, creg_meas, name=f"w_closed_{num_qubits}q_{arm}")

    # Initialize every triad into an entangled W-state
    for t in range(num_triads):
        prepare_w_triad(qc, qreg[3 * t], qreg[3 * t + 1], qreg[3 * t + 2])
    qc.barrier(qreg)

    syn_idx = 0
    for r in range(ACTIVE_ROUNDS):
        # Cross-triad heavy-hex ZZ crosstalk & local phase drift
        for t in range(num_triads - 1):
            qc.rzz(0.18, qreg[3 * t + 2], qreg[3 * (t + 1)])
        for q in range(num_qubits):
            qc.rz(0.12 * ((-1) ** q), qreg[q])
        qc.barrier(qreg)

        if arm == "seam_closed_loop":
            for t in range(num_triads):
                q0, q1, q2 = qreg[3 * t], qreg[3 * t + 1], qreg[3 * t + 2]
                # Chiral Triple Attractor phase lock
                qc.rz(TRIPLE_ATTRACTOR_T, q0)
                qc.rz(-TRIPLE_ATTRACTOR_T, q1)
                qc.rz(TRIPLE_ATTRACTOR_T, q2)

                # Non-destructive syndrome fold onto q2 + real-time qc.if_test correction
                qc.cx(q0, q2)
                qc.cx(q1, q2)
                qc.measure(q2, creg_syn[syn_idx])
                # In an ideal odd-parity W-state (|100>, |010>, |001>), q0^q1^q2 == 1.
                # If q2 measures 0, amplitude decayed to |000> or double-excited; re-seed W-state.
                with qc.if_test((creg_syn[syn_idx], 0)):
                    qc.reset(q0)
                    qc.reset(q1)
                    qc.reset(q2)
                    prepare_w_triad(qc, q0, q1, q2)
                with qc.if_test((creg_syn[syn_idx], 1)):
                    # Restore entanglement after parity fold
                    qc.cx(q1, q2)
                    qc.cx(q0, q2)
                syn_idx += 1
            qc.barrier(qreg)
        else:
            # Idle barrier window for control / XY4 DD comparison
            for q in range(num_qubits):
                qc.delay(160, qreg[q], unit="dt")
            qc.barrier(qreg)

    qc.measure(qreg, creg_meas)
    return qc

def analyze_w_triad_counts(
    meas_counts: Dict[str, int],
    syn_counts: Dict[str, int],
    num_triads: int,
) -> Dict[str, object]:
    """
    Evaluates W-state subspace fidelity (Hamming weight == 1 per triad), T1 |000> ground-state
    decay sink, multi-excitation leak, Tier-2 Meta-lambda divergence, and conserved 3+1 simplex.
    """
    num_qubits = num_triads * 3
    total = sum(meas_counts.values())
    triad_w_fid = [0.0] * num_triads
    triad_t1_decay = [0.0] * num_triads
    all_triads_valid = 0.0

    for raw_bs, c in meas_counts.items():
        bs = raw_bs.replace(" ", "")
        prob = c / total
        bits = [int(bs[num_qubits - 1 - i]) for i in range(num_qubits)]
        valid_all = True
        for t in range(num_triads):
            w = sum(bits[3 * t : 3 * (t + 1)])
            if w == 1:
                triad_w_fid[t] += prob
            else:
                valid_all = False
                if w == 0:
                    triad_t1_decay[t] += prob
        if valid_all:
            all_triads_valid += prob

    mean_w_fid = float(np.mean(triad_w_fid))
    mean_t1_sink = float(np.mean(triad_t1_decay))
    meta_lambda = float(np.std(triad_w_fid))

    syn_total = max(1, sum(syn_counts.values()))
    zero_syn = "0" * len(next(iter(syn_counts)))
    recovery_trigger_rate = round(1.0 - (syn_counts.get(zero_syn, 0) / syn_total), 6)

    avail = 1.0 - SEAM_O
    raw_e = float(np.clip(mean_w_fid, 0.05, 0.95))
    raw_b = float(np.clip(meta_lambda, 0.02, 0.80))
    raw_c = max(0.05, 1.0 - raw_e - raw_b)
    norm = raw_e + raw_b + raw_c

    return {
        "mean_triad_w_fidelity": round(mean_w_fid, 6),
        "joint_all_triads_w_fidelity": round(all_triads_valid, 6),
        "mean_t1_ground_decay_sink": round(mean_t1_sink, 6),
        "meta_lambda_divergence": round(meta_lambda, 6),
        "per_triad_w_fidelity": [round(v, 5) for v in triad_w_fid],
        "active_feedforward_activity_rate": recovery_trigger_rate,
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

    seq_qc = QuantumCircuit(1)
    for g in (XGate(), YGate(), XGate(), YGate()):
        seq_qc.append(g, [0])
    xy4_ops = [inst.operation for inst in transpile(seq_qc, target=target, optimization_level=0).data]

    dd_pm = PassManager(
        [
            ALAPScheduleAnalysis(target=target),
            PadDynamicalDecoupling(target=target, dd_sequence=xy4_ops),
        ]
    )

    isa_batch = []
    manifest = []
    layouts_used: Dict[str, List[int]] = {}

    print(f"=== 15Q & 21Q Closed-Loop `qc.if_test` W-Triad Reset Sweep on {backend.name} ===")

    for num_triads in TRIAD_COUNTS:
        num_qubits = num_triads * 3
        pinned_layout = discover_pinned_layout(target, num_qubits)
        layouts_used[f"{num_qubits}q"] = pinned_layout
        print(f"Pinned {num_qubits}Q ({num_triads}-Triad) Layout: {pinned_layout}")

        pm_pinned = generate_preset_pass_manager(
            optimization_level=1,
            target=target,
            initial_layout=pinned_layout,
            seed_transpiler=42,
        )

        t0 = time.perf_counter()
        isa_ctrl = pm_pinned.run(build_closed_loop_w_circuit(num_triads, "control"))
        ctrl_ms = (time.perf_counter() - t0) * 1000.0

        t1 = time.perf_counter()
        isa_xy4 = dd_pm.run(isa_ctrl)
        xy4_ms = ctrl_ms + (time.perf_counter() - t1) * 1000.0

        t2 = time.perf_counter()
        isa_seam = pm_pinned.run(build_closed_loop_w_circuit(num_triads, "seam_closed_loop"))
        seam_ms = (time.perf_counter() - t2) * 1000.0

        for arm_name, circ, c_ms in [
            ("control", isa_ctrl, ctrl_ms),
            ("xy4_dd", isa_xy4, xy4_ms),
            ("seam_closed_loop", isa_seam, seam_ms),
        ]:
            isa_batch.append((circ,))
            manifest.append(
                {
                    "num_triads": num_triads,
                    "num_qubits": num_qubits,
                    "arm": arm_name,
                    "two_qubit_gates": int(circ.num_nonlocal_gates()),
                    "total_gates": int(sum(circ.count_ops().values())),
                    "circuit_depth": int(circ.depth()),
                    "compile_ms": round(c_ms, 2),
                }
            )

    print(f"Submitting {len(isa_batch)}-circuit closed-loop dynamic batch ({SHOTS} shots) to {backend.name}...")
    sampler = SamplerV2(mode=backend)
    job = sampler.run(isa_batch, shots=SHOTS)
    job_id = job.job_id()
    print(f"Submitted Runtime Job ID: {job_id}")

    result = job.result()
    scale_results: Dict[str, Dict[str, dict]] = {f"{t*3}q_{t}triads": {} for t in TRIAD_COUNTS}

    for i, meta in enumerate(manifest):
        pub_data = result[i].data
        meas_counts = pub_data.meas.get_counts()
        syn_counts = pub_data.syn.get_counts()
        metrics = analyze_w_triad_counts(meas_counts, syn_counts, meta["num_triads"])
        metrics["compiler"] = {
            "two_qubit_gates": meta["two_qubit_gates"],
            "total_gates": meta["total_gates"],
            "circuit_depth": meta["circuit_depth"],
            "compile_ms": meta["compile_ms"],
        }
        scale_results[f"{meta['num_qubits']}q_{meta['num_triads']}triads"][meta["arm"]] = metrics

    payload = {
        "benchmark": "15Q_21Q_LayoutPinned_ClosedLoop_if_test_Reset_Sweep",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "backend": backend.name,
        "runtime_job_id": job_id,
        "triad_counts": TRIAD_COUNTS,
        "active_rounds": ACTIVE_ROUNDS,
        "pinned_physical_layouts": layouts_used,
        "shots_per_circuit": SHOTS,
        "results": scale_results,
    }

    out_path = Path("results/21q_closed_loop_if_test_sweep.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2))

    print("\n=== 15Q & 21Q CLOSED-LOOP `qc.if_test` SWEEP COMPLETE ===")
    for t in TRIAD_COUNTS:
        key = f"{t*3}q_{t}triads"
        row = scale_results[key]
        print(
            f"{key} | Control W: {row['control']['mean_triad_w_fidelity']:.4f} | "
            f"XY4 W: {row['xy4_dd']['mean_triad_w_fidelity']:.4f} | "
            f"Seam Closed-Loop W: {row['seam_closed_loop']['mean_triad_w_fidelity']:.4f} "
            f"(T1 Sink: {row['seam_closed_loop']['mean_t1_ground_decay_sink']:.4f}, "
            f"Meta-λ: {row['seam_closed_loop']['meta_lambda_divergence']:.4f})"
        )
    print(f"Saved results to: {out_path}")

if __name__ == "__main__":
    main()
