
#!/usr/bin/env python3
"""
27-Qubit (9-Triad) Layout-Pinned Chiral XY4-T Dynamic MCM Spectator Benchmark on ibm_kingston.
Isolates the geometric advantage of Triple Attractor (T = pi*phi/3) phase locking embedded inside
a 4-pulse dual-axis XY4 schedule across 1, 2, and 3 mid-circuit measurement + qc.if_test cycles.
Compares:
  1. raw_mcm         (Unmitigated 512 ns spectator delay during MCM + qc.if_test)
  2. xy4_dd_mcm      (Standard 4-pulse X-Y-X-Y decoupling across forward & reverse windows)
  3. chiral_xy4t_mcm (4-pulse X-Rz(T)-Y-Rz(-T)-X-Rz(T)-Y-Rz(-T) chiral phase-locked decoupling)
"""

from __future__ import annotations

import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

import numpy as np
from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister
from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
from qiskit_ibm_runtime import QiskitRuntimeService, SamplerV2

PHI = (1.0 + math.sqrt(5.0)) / 2.0
TRIPLE_ATTRACTOR_T = math.pi * PHI / 3.0  # ~1.693297 rad
SEAM_O = 0.0001

NUM_QUBITS = 27
NUM_SYNDROME_QUBITS = 3   # Triad 0: active dynamic circuit ancilla/syndrome triad
NUM_DATA_QUBITS = 24      # Triads 1..8: 8 spectator data triads
NUM_DATA_TRIADS = 8
MCM_CYCLES_LIST = [1, 2, 3]
SHOTS = 4096


def discover_pinned_layout(target) -> List[int]:
    """
    Routes a 27-qubit heavy-hex chain at optimization_level=3 once to lock onto
    the highest-fidelity connected 27-qubit sub-lattice on ibm_kingston.
    """
    probe = QuantumCircuit(NUM_QUBITS)
    for q in range(NUM_QUBITS - 1):
        probe.cx(q, q + 1)
    pm_o3 = generate_preset_pass_manager(optimization_level=3, target=target, seed_transpiler=42)
    isa_probe = pm_o3.run(probe)
    return list(isa_probe.layout.final_index_layout(filter_ancillas=True))


def build_data_forward_block(num_data_qubits: int, seed: int) -> QuantumCircuit:
    """
    Builds one forward entangling + local SU(2) dressing block on the 24 spectator data qubits.
    """
    rng = np.random.default_rng(seed)
    block = QuantumCircuit(num_data_qubits)
    for step in range(2):
        for q in range(num_data_qubits):
            block.rz(float(rng.uniform(0.0, 2.0 * math.pi)), q)
            block.rx(float(rng.uniform(0.25, 1.25)), q)
        for q in range(step % 2, num_data_qubits - 1, 2):
            block.rzz(float(rng.uniform(0.3, 0.85)), q, q + 1)
    return block


def apply_spectator_window(
    qc: QuantumCircuit,
    data_qubits: List,
    arm: str,
    window_dt: int,
    inverse: bool = False,
) -> None:
    """
    Applies duration-matched spectator stabilization across `window_dt` (~512 ns).
    For `chiral_xy4t_mcm`, embeds Triple Attractor T = pi*phi/3 rotations inside the 4-pulse
    X-Y-X-Y schedule, and applies its exact unitary adjoint when `inverse=True`.
    """
    step_dt = max(16, window_dt // 8)
    if arm == "raw_mcm":
        for q in data_qubits:
            qc.delay(window_dt, q, unit="dt")
    elif arm == "xy4_dd_mcm":
        for q in data_qubits:
            qc.delay(step_dt, q, unit="dt")
            qc.x(q)
            qc.delay(2 * step_dt, q, unit="dt")
            qc.y(q)
            qc.delay(2 * step_dt, q, unit="dt")
            qc.x(q)
            qc.delay(2 * step_dt, q, unit="dt")
            qc.y(q)
            qc.delay(step_dt, q, unit="dt")
    elif arm == "chiral_xy4t_mcm":
        if not inverse:
            for q in data_qubits:
                qc.delay(step_dt, q, unit="dt")
                qc.x(q)
                qc.rz(TRIPLE_ATTRACTOR_T, q)
                qc.delay(2 * step_dt, q, unit="dt")
                qc.y(q)
                qc.rz(-TRIPLE_ATTRACTOR_T, q)
                qc.delay(2 * step_dt, q, unit="dt")
                qc.x(q)
                qc.rz(TRIPLE_ATTRACTOR_T, q)
                qc.delay(2 * step_dt, q, unit="dt")
                qc.y(q)
                qc.rz(-TRIPLE_ATTRACTOR_T, q)
                qc.delay(step_dt, q, unit="dt")
        else:
            # Exact adjoint of X - Rz(T) - Y - Rz(-T) - X - Rz(T) - Y - Rz(-T)
            for q in data_qubits:
                qc.delay(step_dt, q, unit="dt")
                qc.rz(TRIPLE_ATTRACTOR_T, q)
                qc.y(q)
                qc.delay(2 * step_dt, q, unit="dt")
                qc.rz(-TRIPLE_ATTRACTOR_T, q)
                qc.x(q)
                qc.delay(2 * step_dt, q, unit="dt")
                qc.rz(TRIPLE_ATTRACTOR_T, q)
                qc.y(q)
                qc.delay(2 * step_dt, q, unit="dt")
                qc.rz(-TRIPLE_ATTRACTOR_T, q)
                qc.x(q)
                qc.delay(step_dt, q, unit="dt")


def build_chiral_mcm_circuit(
    num_cycles: int,
    arm: str,
    window_dt: int,
    base_seed: int = 300,
) -> QuantumCircuit:
    """
    Constructs a 27-qubit dynamic mirror circuit with `num_cycles` mid-circuit measurements
    and real-time `qc.if_test` feed-forward on Triad 0 while protecting Triads 1..8.
    """
    qreg = QuantumRegister(NUM_QUBITS, "q")
    creg_mcm = ClassicalRegister(num_cycles, "mcm")
    creg_syn = ClassicalRegister(NUM_SYNDROME_QUBITS, "syn")
    creg_meas = ClassicalRegister(NUM_DATA_QUBITS, "meas")
    qc = QuantumCircuit(qreg, creg_mcm, creg_syn, creg_meas, name=f"chiral_mcm27q_c{num_cycles}_{arm}")

    syn_qubits = [qreg[i] for i in range(NUM_SYNDROME_QUBITS)]
    data_qubits = [qreg[i] for i in range(NUM_SYNDROME_QUBITS, NUM_QUBITS)]

    forward_blocks = [
        build_data_forward_block(NUM_DATA_QUBITS, seed=base_seed + c)
        for c in range(num_cycles)
    ]

    # 1. Forward evolution + active dynamic MCM cycles
    for c in range(num_cycles):
        qc.compose(forward_blocks[c], qubits=data_qubits, inplace=True)
        qc.barrier(qreg)

        # Active dynamic circuit cycle on Triad 0 (entangle -> MCM -> qc.if_test feed-forward)
        qc.h(syn_qubits[0])
        qc.cx(syn_qubits[0], syn_qubits[1])
        qc.cx(syn_qubits[1], syn_qubits[2])
        qc.measure(syn_qubits[0], creg_mcm[c])
        with qc.if_test((creg_mcm[c], 1)):
            qc.x(syn_qubits[0])
            qc.x(syn_qubits[1])
            qc.x(syn_qubits[2])

        apply_spectator_window(qc, data_qubits, arm=arm, window_dt=window_dt, inverse=False)
        qc.barrier(qreg)

    # 2. Exact reverse mirror inversion (U_dagger) with matched adjoint decoupling windows
    for c in reversed(range(num_cycles)):
        apply_spectator_window(qc, data_qubits, arm=arm, window_dt=window_dt, inverse=True)
        qc.barrier(qreg)
        qc.compose(forward_blocks[c].inverse(), qubits=data_qubits, inplace=True)
        qc.barrier(qreg)

    qc.measure(syn_qubits, creg_syn)
    qc.measure(data_qubits, creg_meas)
    return qc


def analyze_spectator_counts(
    meas_counts: Dict[str, int],
    syn_counts: Dict[str, int],
    mcm_counts: Dict[str, int],
) -> Dict[str, object]:
    """
    Computes 24-qubit spectator mirror fidelity P(0^24), 8-triad survival,
    mean Hamming error, Tier-2 Meta-lambda spatial divergence, and conserved 3+1 simplex.
    """
    total = sum(meas_counts.values())
    ideal_bs = "0" * NUM_DATA_QUBITS
    exact_zero_prob = 0.0
    hamming_sum = 0.0
    triad_survival = [0.0] * NUM_DATA_TRIADS

    for raw_bs, c in meas_counts.items():
        bs = raw_bs.replace(" ", "")
        prob = c / total
        if bs == ideal_bs:
            exact_zero_prob += prob

        bits = [int(bs[NUM_DATA_QUBITS - 1 - i]) for i in range(NUM_DATA_QUBITS)]
        hamming_sum += prob * sum(bits)
        for t in range(NUM_DATA_TRIADS):
            if sum(bits[3 * t : 3 * (t + 1)]) == 0:
                triad_survival[t] += prob

    mean_triad_fid = float(np.mean(triad_survival))
    meta_lambda = float(np.std(triad_survival))
    floor = 2.0 ** (-NUM_DATA_QUBITS)
    polarization = max(0.0, (exact_zero_prob - floor) / (1.0 - floor))

    syn_total = max(1, sum(syn_counts.values()))
    syndrome_reset_fidelity = round(syn_counts.get("000", 0) / syn_total, 6)
    mcm_total = max(1, sum(mcm_counts.values()))
    active_feedforward_rate = round(
        1.0 - (mcm_counts.get("0" * len(next(iter(mcm_counts))), 0) / mcm_total), 6
    )

    avail = 1.0 - SEAM_O
    raw_e = float(np.clip(mean_triad_fid, 0.05, 0.95))
    raw_b = float(np.clip(meta_lambda, 0.02, 0.80))
    raw_c = max(0.05, 1.0 - raw_e - raw_b)
    norm = raw_e + raw_b + raw_c

    return {
        "exact_24q_spectator_fidelity": round(exact_zero_prob, 6),
        "spectator_polarization": round(polarization, 6),
        "mean_8triad_survival": round(mean_triad_fid, 6),
        "mean_hamming_error": round(hamming_sum, 4),
        "meta_lambda_divergence": round(meta_lambda, 6),
        "syndrome_reset_fidelity": syndrome_reset_fidelity,
        "active_feedforward_trigger_rate": active_feedforward_rate,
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

    dt_seconds = getattr(target, "dt", 4e-9) or 4e-9
    window_dt = max(64, int(round(512e-9 / dt_seconds)))
    pinned_layout = discover_pinned_layout(target)

    print(f"=== 27-Qubit Chiral XY4-T MCM Spectator Benchmark on {backend.name} ===")
    print(f"Pinned Physical Layout (27Q): {pinned_layout}")
    print(f"Spectator MCM Window: {window_dt} dt (~{window_dt * dt_seconds * 1e9:.1f} ns)")

    isa_batch = []
    manifest = []

    for cycles in MCM_CYCLES_LIST:
        for arm in ("raw_mcm", "xy4_dd_mcm", "chiral_xy4t_mcm"):
            t0 = time.perf_counter()
            logical = build_chiral_mcm_circuit(
                num_cycles=cycles,
                arm=arm,
                window_dt=window_dt,
                base_seed=300,
            )
            pm_pinned = generate_preset_pass_manager(
                optimization_level=1,
                target=target,
                initial_layout=pinned_layout,
                seed_transpiler=42,
            )
            isa_circ = pm_pinned.run(logical)
            compile_ms = (time.perf_counter() - t0) * 1000.0

            isa_batch.append((isa_circ,))
            manifest.append(
                {
                    "mcm_cycles": cycles,
                    "arm": arm,
                    "two_qubit_gates": int(isa_circ.num_nonlocal_gates()),
                    "total_gates": int(sum(isa_circ.count_ops().values())),
                    "circuit_depth": int(isa_circ.depth()),
                    "compile_ms": round(compile_ms, 2),
                }
            )

    print(f"Submitting {len(isa_batch)}-circuit Chiral XY4-T batch ({SHOTS} shots) to {backend.name}...")
    sampler = SamplerV2(mode=backend)
    job = sampler.run(isa_batch, shots=SHOTS)
    job_id = job.job_id()
    print(f"Submitted Runtime Job ID: {job_id}")

    result = job.result()
    sweep_results: Dict[str, Dict[str, dict]] = {f"cycles_{c}": {} for c in MCM_CYCLES_LIST}

    for i, meta in enumerate(manifest):
        pub_data = result[i].data
        meas_counts = pub_data.meas.get_counts()
        syn_counts = pub_data.syn.get_counts()
        mcm_counts = pub_data.mcm.get_counts()

        metrics = analyze_spectator_counts(meas_counts, syn_counts, mcm_counts)
        metrics["compiler"] = {
            "two_qubit_gates": meta["two_qubit_gates"],
            "total_gates": meta["total_gates"],
            "circuit_depth": meta["circuit_depth"],
            "compile_ms": meta["compile_ms"],
        }
        sweep_results[f"cycles_{meta['mcm_cycles']}"][meta["arm"]] = metrics

    payload = {
        "benchmark": "27Q_9Triad_Chiral_XY4T_MCM_Spectator_Sweep",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "backend": backend.name,
        "runtime_job_id": job_id,
        "num_qubits": NUM_QUBITS,
        "num_syndrome_qubits": NUM_SYNDROME_QUBITS,
        "num_data_qubits": NUM_DATA_QUBITS,
        "num_data_triads": NUM_DATA_TRIADS,
        "pinned_physical_layout": pinned_layout,
        "mcm_window_dt": window_dt,
        "mcm_cycles_list": MCM_CYCLES_LIST,
        "shots_per_circuit": SHOTS,
        "results": sweep_results,
    }

    out_path = Path("results/27q_chiral_xy4t_mcm_benchmark.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2))

    print("\n=== 27-QUBIT CHIRAL XY4-T MCM BENCHMARK COMPLETE ===")
    for c in MCM_CYCLES_LIST:
        row = sweep_results[f"cycles_{c}"]
        print(
            f"MCM Cycles {c} | Raw: {row['raw_mcm']['exact_24q_spectator_fidelity']:.4f} | "
            f"XY4: {row['xy4_dd_mcm']['exact_24q_spectator_fidelity']:.4f} | "
            f"Chiral XY4-T: {row['chiral_xy4t_mcm']['exact_24q_spectator_fidelity']:.4f} "
            f"(Meta-λ Chiral: {row['chiral_xy4t_mcm']['meta_lambda_divergence']:.4f}, "
            f"FF Rate: {row['chiral_xy4t_mcm']['active_feedforward_trigger_rate']:.2%})"
        )
    print(f"Saved results to: {out_path}")


if __name__ == "__main__":
    main()
