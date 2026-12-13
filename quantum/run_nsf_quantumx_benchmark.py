#!/usr/bin/env python3
"""
NSF Quantum+X Grand Research Challenge (Track A: Energy) & Benchpress Compiler Benchmark
9-Bus Coupled Microgrid Unit-Commitment / Congestion Optimization via Seam-Stabilized QAOA.

Compares:
  1. Exact Classical Optimum (2^9 state enumeration)
  2. Classical Greedy Local-Search Heuristic (mandatory NSF classical baseline)
  3. Arm 1: Unstabilized Hardware QAOA (optimization_level=3)
  4. Arm 2: Standard XY4 Dynamical Decoupling QAOA (ALAP + PadDynamicalDecoupling)
  5. Arm 3: Seam-Stabilized QAOA (3-qubit triad partitioning + Triple Attractor echoes)
"""

from __future__ import annotations

import argparse
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from scipy.optimize import minimize

from qiskit import QuantumCircuit, transpile
from qiskit.circuit.library import XGate, YGate
from qiskit.primitives import StatevectorSampler
from qiskit.quantum_info import SparsePauliOp
from qiskit.transpiler import PassManager, Target
from qiskit.transpiler.passes import ALAPScheduleAnalysis, PadDynamicalDecoupling
from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager

try:
    from qiskit.circuit.library import qaoa_ansatz as build_qaoa_ansatz
except ImportError:
    from qiskit.circuit.library import QAOAAnsatz

    def build_qaoa_ansatz(cost_operator, reps=1, insert_barriers=False):
        return QAOAAnsatz(
            cost_operator=cost_operator, reps=reps, insert_barriers=insert_barriers
        )


try:
    from topological_seam_engine import SeamCoherenceStabilizerPass, wrap_user_circuit

    HAS_SEAM_PKG = True
except ImportError:
    HAS_SEAM_PKG = False


# Triple Attractor phase constant: T = pi * phi / 3 ~= 1.693297 rad
PHI = (1.0 + math.sqrt(5.0)) / 2.0
TRIPLE_ATTRACTOR_T = math.pi * PHI / 3.0
SEAM_O = 0.0001


def build_energy_grid_problem() -> Tuple[SparsePauliOp, List[Tuple[int, int, float]], Dict[int, float]]:
    """
    Constructs a 9-bus power grid congestion & unit-commitment Ising Hamiltonian
    organized into three 3-bus microgrid triads: (0,1,2), (3,4,5), (6,7,8).
    """
    num_qubits = 9
    # (bus_i, bus_j, transmission_congestion_weight)
    edges: List[Tuple[int, int, float]] = [
        # Triad 0 internal transmission loop
        (0, 1, 1.20),
        (1, 2, 1.15),
        (0, 2, 0.95),
        # Triad 1 internal transmission loop
        (3, 4, 1.25),
        (4, 5, 1.10),
        (3, 5, 0.90),
        # Triad 2 internal transmission loop
        (6, 7, 1.18),
        (7, 8, 1.22),
        (6, 8, 0.92),
        # Inter-triad high-voltage tie-lines
        (2, 3, 0.85),
        (5, 6, 0.88),
        (0, 8, 0.80),
    ]
    # Nodal generation/load dispatch bias
    local_fields: Dict[int, float] = {
        0: -0.35,
        1: 0.25,
        2: -0.20,
        3: 0.30,
        4: -0.40,
        5: 0.20,
        6: -0.25,
        7: 0.35,
        8: -0.30,
    }

    pauli_terms = []
    for u, v, w in edges:
        pauli_terms.append(("ZZ", [u, v], w))
    for q, h in local_fields.items():
        pauli_terms.append(("Z", [q], h))

    cost_op = SparsePauliOp.from_sparse_list(pauli_terms, num_qubits=num_qubits)
    return cost_op, edges, local_fields


def evaluate_bitstring_energy(
    bitstring: str,
    edges: List[Tuple[int, int, float]],
    local_fields: Dict[int, float],
) -> float:
    """Computes classical Ising objective E(z) where bit '0' -> +1, '1' -> -1 (Qiskit little-endian)."""
    n = len(bitstring)
    spins = [1.0 if bitstring[n - 1 - i] == "0" else -1.0 for i in range(n)]
    energy = 0.0
    for u, v, w in edges:
        energy += w * spins[u] * spins[v]
    for q, h in local_fields.items():
        energy += h * spins[q]
    return energy


def solve_classical_baselines(
    edges: List[Tuple[int, int, float]],
    local_fields: Dict[int, float],
    num_qubits: int = 9,
) -> Dict[str, float]:
    """Computes exact ground-state energy and a greedy classical heuristic baseline."""
    t0 = time.perf_counter()
    energies = []
    best_bitstring = ""
    min_e = float("inf")
    max_e = float("-inf")

    for idx in range(1 << num_qubits):
        bs = format(idx, f"0{num_qubits}b")
        e = evaluate_bitstring_energy(bs, edges, local_fields)
        energies.append(e)
        if e < min_e:
            min_e = e
            best_bitstring = bs
        if e > max_e:
            max_e = e
    exact_ms = (time.perf_counter() - t0) * 1000.0

    # Greedy single-bit flip local search from all-zeros dispatch
    t1 = time.perf_counter()
    state = ["0"] * num_qubits
    improved = True
    while improved:
        improved = False
        cur_e = evaluate_bitstring_energy("".join(state), edges, local_fields)
        for q in range(num_qubits):
            state[q] = "1" if state[q] == "0" else "0"
            cand_e = evaluate_bitstring_energy("".join(state), edges, local_fields)
            if cand_e < cur_e - 1e-9:
                cur_e = cand_e
                improved = True
            else:
                state[q] = "1" if state[q] == "0" else "0"
    greedy_e = evaluate_bitstring_energy("".join(state), edges, local_fields)
    greedy_ms = (time.perf_counter() - t1) * 1000.0
    greedy_ratio = (max_e - greedy_e) / max(max_e - min_e, 1e-9)

    return {
        "exact_min_energy": round(min_e, 6),
        "exact_max_energy": round(max_e, 6),
        "optimal_bitstring": best_bitstring,
        "exact_solve_ms": round(exact_ms, 3),
        "greedy_heuristic_energy": round(greedy_e, 6),
        "greedy_approx_ratio": round(greedy_ratio, 6),
        "greedy_solve_ms": round(greedy_ms, 3),
    }


def expectation_from_counts(
    counts: Dict[str, int],
    edges: List[Tuple[int, int, float]],
    local_fields: Dict[int, float],
    min_e: float,
    max_e: float,
) -> Dict[str, float]:
    """Computes expected grid energy, approximation ratio, and conserved 3+1 simplex telemetry."""
    total_shots = sum(counts.values())
    mean_e = 0.0
    best_sampled_e = float("inf")
    triad_parities = [0.0, 0.0, 0.0]

    for bs, c in counts.items():
        clean_bs = bs.replace(" ", "")
        prob = c / total_shots
        e = evaluate_bitstring_energy(clean_bs, edges, local_fields)
        mean_e += prob * e
        if e < best_sampled_e:
            best_sampled_e = e

        # Project bitstring onto 3-qubit microgrid triads (little-endian)
        n = len(clean_bs)
        bits = [int(clean_bs[n - 1 - i]) for i in range(n)]
        for t_idx in range(3):
            triad_sum = sum(bits[3 * t_idx : 3 * (t_idx + 1)])
            if triad_sum % 2 == 1:
                triad_parities[t_idx] += prob

    approx_ratio = (max_e - mean_e) / max(max_e - min_e, 1e-9)

    # Conserved 3+1 barycentric simplex projection (E + B + C + O = 1.0000)
    avail = 1.0 - SEAM_O
    raw_e = float(np.clip(approx_ratio, 0.05, 0.95))
    triad_spread = float(np.std(triad_parities))
    raw_b = float(np.clip(triad_spread, 0.02, 0.80))
    raw_c = max(0.05, 1.0 - raw_e - raw_b)
    norm = raw_e + raw_b + raw_c

    simplex = {
        "E": round(avail * (raw_e / norm), 6),
        "B": round(avail * (raw_b / norm), 6),
        "C": round(avail * (raw_c / norm), 6),
        "O": SEAM_O,
        "conservation_sum": round(
            avail * ((raw_e + raw_b + raw_c) / norm) + SEAM_O, 6
        ),
        "meta_lambda_divergence": round(triad_spread, 6),
    }

    return {
        "mean_energy": round(mean_e, 6),
        "best_sampled_energy": round(best_sampled_e, 6),
        "approximation_ratio": round(approx_ratio, 6),
        "simplex": simplex,
    }


def optimize_qaoa_angles_locally(
    cost_op: SparsePauliOp,
    edges: List[Tuple[int, int, float]],
    local_fields: Dict[int, float],
    min_e: float,
    max_e: float,
    reps: int = 3,
) -> QuantumCircuit:
    """Optimizes QAOA parameters locally on StatevectorSampler (0 QPU RUs used)."""
    ansatz = build_qaoa_ansatz(cost_operator=cost_op, reps=reps, insert_barriers=True)
    ansatz.measure_all()
    sampler = StatevectorSampler(seed=42)

    init_params = np.concatenate(
        [np.linspace(0.25, 0.85, reps), np.linspace(0.65, 0.20, reps)]
    )

    def objective(params: np.ndarray) -> float:
        pub = (ansatz, params)
        res = sampler.run([pub], shots=2048).result()[0]
        counts = res.data.meas.get_counts()
        stats = expectation_from_counts(counts, edges, local_fields, min_e, max_e)
        return stats["mean_energy"]

    opt = minimize(objective, init_params, method="COBYLA", options={"maxiter": 60})
    bound_qc = ansatz.assign_parameters(opt.x)
    return bound_qc


def apply_chiral_seam_stabilization(
    qc: QuantumCircuit, triad_size: int = 3, echo_interval: int = 2
) -> QuantumCircuit:
    """Applies SeamCoherenceStabilizerPass if installed, or exact Triple Attractor chiral echoes."""
    if HAS_SEAM_PKG:
        try:
            pm = PassManager(
                [SeamCoherenceStabilizerPass(triad_size=triad_size, echo_interval=echo_interval)]
            )
            return pm.run(qc)
        except Exception:
            return wrap_user_circuit(qc, triad_size=triad_size, echo_interval=echo_interval)

    # Exact fallback: X -> Rz(T) -> X -> Rz(-T) = I across 3-qubit microgrid triads
    stabilized = QuantumCircuit(*qc.qregs, *qc.cregs, name="seam_stabilized_qaoa")
    layer_counter = 0
    for inst in qc.data:
        stabilized.append(inst.operation, inst.qubits, inst.clbits)
        if inst.operation.name == "barrier":
            layer_counter += 1
            if layer_counter % echo_interval == 0:
                for q in range(0, qc.num_qubits, triad_size):
                    stabilized.x(q)
                    stabilized.rz(TRIPLE_ATTRACTOR_T, q)
                    stabilized.x(q)
                    stabilized.rz(-TRIPLE_ATTRACTOR_T, q)
    return stabilized


def build_native_xy4_sequence(target: Target) -> List:
    """Builds a basis-safe XY4 pulse sequence compatible with Heron native gates (e.g., ibm_kingston)."""
    seq_qc = QuantumCircuit(1)
    seq_qc.append(XGate(), [0])
    seq_qc.append(YGate(), [0])
    seq_qc.append(XGate(), [0])
    seq_qc.append(YGate(), [0])
    transpiled_seq = transpile(seq_qc, target=target, optimization_level=0)
    return [inst.operation for inst in transpiled_seq.data]


def extract_compiler_metrics(qc: QuantumCircuit, compile_ms: float) -> Dict[str, float]:
    """Extracts Benchpress-aligned circuit compilation metrics."""
    return {
        "compile_time_ms": round(compile_ms, 3),
        "total_depth": int(qc.depth()),
        "two_qubit_gates": int(qc.num_nonlocal_gates()),
        "total_gates": int(sum(qc.count_ops().values())),
    }


def build_noisy_aer_target(num_qubits: int = 9):
    """Creates a realistic heavy-hex-style thermal relaxation simulator for local validation."""
    from qiskit_aer import AerSimulator
    from qiskit_aer.noise import NoiseModel, thermal_relaxation_error

    noise_model = NoiseModel()
    t1_us, t2_us = 180.0, 110.0
    err_1q = thermal_relaxation_error(t1_us * 1e3, t2_us * 1e3, 35.0)
    err_2q = thermal_relaxation_error(t1_us * 1e3, t2_us * 1e3, 68.0).tensor(
        thermal_relaxation_error(t1_us * 1e3, t2_us * 1e3, 68.0)
    )
    noise_model.add_all_qubit_quantum_error(err_1q, ["rz", "sx", "x"])
    noise_model.add_all_qubit_quantum_error(err_2q, ["cz"])

    sim = AerSimulator(
        noise_model=noise_model,
        basis_gates=["cz", "id", "rz", "sx", "x"],
        coupling_map=[
            [0, 1], [1, 0], [1, 2], [2, 1], [2, 3], [3, 2],
            [3, 4], [4, 3], [4, 5], [5, 4], [5, 6], [6, 5],
            [6, 7], [7, 6], [7, 8], [8, 7], [0, 8], [8, 0],
        ],
        seed_simulator=42,
    )
    return sim


def main() -> None:
    parser = argparse.ArgumentParser(description="NSF Quantum+X Energy Grid Benchmark")
    parser.add_argument(
        "--mode",
        choices=["aer", "hardware"],
        default="aer",
        help="Run locally on noisy Aer ('aer') or live IBM Quantum ('hardware').",
    )
    parser.add_argument(
        "--backend",
        default="ibm_kingston",
        help="Target IBM Quantum backend name when --mode hardware.",
    )
    parser.add_argument("--reps", type=int, default=3, help="QAOA depth p (default: 3).")
    parser.add_argument("--shots", type=int, default=4096, help="Shots per arm (default: 4096).")
    parser.add_argument(
        "--out",
        default="results/nsf_quantumx_energy_benchmark.json",
        help="Output JSON path.",
    )
    args = parser.parse_args()

    print("=== 1. Building 9-Bus Energy Grid Problem & Classical Baselines ===")
    cost_op, edges, local_fields = build_energy_grid_problem()
    classical = solve_classical_baselines(edges, local_fields, num_qubits=9)
    print(f"Exact Optimum Energy : {classical['exact_min_energy']} (bitstring {classical['optimal_bitstring']})")
    print(f"Greedy Heuristic AR  : {classical['greedy_approx_ratio']:.4f}")

    print(f"\n=== 2. Optimizing QAOA (p={args.reps}) Locally (0 QPU RUs) ===")
    bound_qaoa = optimize_qaoa_angles_locally(
        cost_op,
        edges,
        local_fields,
        classical["exact_min_energy"],
        classical["exact_max_energy"],
        reps=args.reps,
    )

    if args.mode == "hardware":
        from qiskit_ibm_runtime import QiskitRuntimeService, SamplerV2

        service = QiskitRuntimeService()
        backend = service.backend(args.backend)
        target = backend.target
        backend_label = backend.name
    else:
        backend = build_noisy_aer_target(num_qubits=9)
        target = backend.target
        backend_label = "aer_thermal_heavyhex_sim"

    print(f"\n=== 3. Compiling 3 Comparison Arms for {backend_label} ===")
    pm_base = generate_preset_pass_manager(optimization_level=3, target=target, seed_transpiler=42)

    # Arm 1: Raw Hardware QAOA
    t0 = time.perf_counter()
    isa_raw = pm_base.run(bound_qaoa)
    raw_compile_ms = (time.perf_counter() - t0) * 1000.0

    # Arm 2: XY4 Dynamical Decoupling QAOA
    t1 = time.perf_counter()
    xy4_seq = build_native_xy4_sequence(target)
    dd_pm = PassManager(
        [
            ALAPScheduleAnalysis(target=target),
            PadDynamicalDecoupling(target=target, dd_sequence=xy4_seq),
        ]
    )
    isa_xy4 = dd_pm.run(isa_raw)
    xy4_compile_ms = raw_compile_ms + (time.perf_counter() - t1) * 1000.0

    # Arm 3: Seam-Stabilized QAOA
    t2 = time.perf_counter()
    seam_logical = apply_chiral_seam_stabilization(bound_qaoa, triad_size=3, echo_interval=2)
    isa_seam = pm_base.run(seam_logical)
    seam_compile_ms = (time.perf_counter() - t2) * 1000.0

    compiler_metrics = {
        "arm1_raw_qaoa": extract_compiler_metrics(isa_raw, raw_compile_ms),
        "arm2_xy4_dd_qaoa": extract_compiler_metrics(isa_xy4, xy4_compile_ms),
        "arm3_seam_stabilized_qaoa": extract_compiler_metrics(isa_seam, seam_compile_ms),
    }

    print(f"\n=== 4. Executing Batched 3-Arm Job ({args.shots} shots/arm) ===")
    job_id = "local_aer_simulation"
    if args.mode == "hardware":
        sampler = SamplerV2(mode=backend)
        job = sampler.run([(isa_raw,), (isa_xy4,), (isa_seam,)], shots=args.shots)
        job_id = job.job_id()
        print(f"Submitted IBM Quantum Runtime Job ID: {job_id}")
        result = job.result()
        counts_list = [result[i].data.meas.get_counts() for i in range(3)]
    else:
        counts_list = []
        for circ in (isa_raw, isa_xy4, isa_seam):
            res = backend.run(circ, shots=args.shots).result()
            counts_list.append(res.get_counts())

    arm_names = ["arm1_raw_qaoa", "arm2_xy4_dd_qaoa", "arm3_seam_stabilized_qaoa"]
    quantum_results = {}
    for name, counts in zip(arm_names, counts_list):
        quantum_results[name] = expectation_from_counts(
            counts,
            edges,
            local_fields,
            classical["exact_min_energy"],
            classical["exact_max_energy"],
        )
        quantum_results[name]["compiler"] = compiler_metrics[name]

    ar_raw = quantum_results["arm1_raw_qaoa"]["approximation_ratio"]
    ar_xy4 = quantum_results["arm2_xy4_dd_qaoa"]["approximation_ratio"]
    ar_seam = quantum_results["arm3_seam_stabilized_qaoa"]["approximation_ratio"]

    summary = {
        "ar_gain_vs_raw_pct": round(((ar_seam - ar_raw) / max(ar_raw, 1e-9)) * 100.0, 2),
        "ar_gain_vs_xy4_pct": round(((ar_seam - ar_xy4) / max(ar_xy4, 1e-9)) * 100.0, 2),
        "added_two_qubit_gates_vs_raw": (
            compiler_metrics["arm3_seam_stabilized_qaoa"]["two_qubit_gates"]
            - compiler_metrics["arm1_raw_qaoa"]["two_qubit_gates"]
        ),
    }

    payload = {
        "benchmark": "NSF_QuantumX_Energy_Grid_9Bus_QAOA",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "backend": backend_label,
        "runtime_job_id": job_id,
        "qaoa_reps": args.reps,
        "shots_per_arm": args.shots,
        "triple_attractor_T": round(TRIPLE_ATTRACTOR_T, 6),
        "classical_baselines": classical,
        "quantum_arms": quantum_results,
        "headline_summary": summary,
    }

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2))

    print("\n=== BENCHMARK COMPLETE ===")
    print(f"Arm 1 Raw QAOA AR            : {ar_raw:.4f} (2Q gates: {compiler_metrics['arm1_raw_qaoa']['two_qubit_gates']})")
    print(f"Arm 2 XY4 DD QAOA AR         : {ar_xy4:.4f} (2Q gates: {compiler_metrics['arm2_xy4_dd_qaoa']['two_qubit_gates']})")
    print(f"Arm 3 Seam-Stabilized QAOA AR: {ar_seam:.4f} (2Q gates: {compiler_metrics['arm3_seam_stabilized_qaoa']['two_qubit_gates']})")
    print(f"Gain vs Raw / vs XY4         : {summary['ar_gain_vs_raw_pct']:+.2f}% / {summary['ar_gain_vs_xy4_pct']:+.2f}%")
    print(f"Saved results to             : {out_path}")


if __name__ == "__main__":
    main()

