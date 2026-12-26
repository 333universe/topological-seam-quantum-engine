# 3+1 Topological Seam & Quantum Stabilization Engine
[![Qiskit Ecosystem](https://qisk.it/e-d597cc03)](https://qiskit.github.io/ecosystem/p/d597cc03/) [![DOI](https://zenodo.org/badge/github/1482234724.svg)](https://doi.org/10.5281/zenodo.25668144)

![Live ibm_kingston Quantum Benchmark Summary](results/seam_quantum_benchmark.png)

A unified **neuro-topological discovery engine** and **model-free quantum hardware coherence stabilizer** governed by a conserved 3+1 barycentric simplex (`E + B + C + O = 1.0000`, where `O = 0.0001` acts as the structural Seam boundary) and the Triple Attractor phase constant (`T = pi * phi * 1/3 ≈ 1.693297`).

## Core Architecture (`v0.4.0`)
- **Conserved 3+1 Flight-Controller Kernel (`core.py`):** Projects multi-modal data streams onto a scale-invariant 2-simplex (`E`: Equilibrium, `B`: Boundary Tension, `C`: Complexity) while preserving pre-damped trajectories (`pre_E, pre_B, pre_C`) for exact H1/H2 void geometry.
- **Object-Arrangement Duality (`engine.py`, `search.py`):** Dynamically slices streams at Seam shear boundaries (`in_shock`), promotes emergent arrangements into `DualNode` objects, matches structural isomorphisms across unrelated domains, and detects unoccupied H2 topological voids.
- **Tier 2 Recursive Meta-Topology (`meta.py`):** Implements `MetaPatternEngine` (`scale_depth=2+`) as a renormalization endofunctor, lifting clusters of `DualNodes` into higher-order Meta-Simplices (`Meta-λ`, `H2_meta`) without washing out local topological anomalies.
- **Active T₁/T₂ Coherence Middleware (`coherence_tool.py`):** Implements `SeamCoherenceStabilizer` to separate physical **T₁ amplitude relaxation** (`|000⟩` sink) from **T₂ phase dephasing** across W-state triads, locking phase via `T` and restoring drifting triads mid-circuit via `qc.if_test`.
- **Bidirectional Quantum-Classical Bridge (`bridge.py`):** Connects classical H2 topological voids with Qiskit hardware telemetry (`ibm_kingston`) inside a unified discovery index.

## Empirical Benchmarks (Live `ibm_kingston` 156-Qubit Heron QPU & Scale Tests)

| Benchmark Suite | Substrate / Scale | Key Result |
| :--- | :--- | :--- |
| **1. Single-Triad Closed-Loop** | `ibm_kingston` (3 Qubits, 5 Steps) | **66.9% peak divergence reduction** (`CTRL λ = 2.952` -> `UCE λ = 0.977`); locked `LAYER_1_EQUILIBRIUM_CORE` at Step 2. |
| **2. Coupled-Lattice Scaling** | `ibm_kingston` (9 Qubits, 3 Ring Triads) | **48.5% peak divergence reduction** (`CTRL λ = 1.262` -> `UCE λ = 0.650`) across entangled heavy-hex sub-lattices. |
| **3. In-Cryostat Feed-Forward** | `ibm_kingston` (`qc.if_test`, 2048 Shots) | **98.8% reduction in primary E error** (`0.0166` -> `0.0002`, locking `E = 0.3331`) and **19.3% total shortfall reduction** inside QPU control electronics. |
| **4. Multi-Domain Scale Test** | 250 Documents -> 814 `DualNodes` | **424.0 docs/sec** ingestion throughput, **41.21 ms** combined analogy + H2 void query speed, and **0.996** cross-domain match between 9Q QPU telemetry and distributed code backpressure. |
| **5. Bidirectional Bridge Loop** | `SeamQuantumBridge` (`H2_VOID_GOVERNANCE`) | Reduced classical void asymmetry by **87.3%** (`0.1500` -> `0.0191`) with verified physical Seam coupling (`O_eff = 0.0890`). |
| **6. Tier 2 Meta-Coherence** | `ibm_kingston` (9Q Ring, `qc.if_test`, Job `dcc93g0290vc7394v4t0`) | **+75.36% target W-state fidelity gain** (`0.4561` -> `0.7998`), **64.74% `Meta-λ` divergence reduction** (`0.2303` -> `0.0812`), and **35.9% T₁ decay reduction** (`0.1553` -> `0.0996`). |
| **7. 3-Way Hardware Proof (vs. Standard XY4 DD)** | `ibm_kingston` (9Q Ring, Batched Job `dcca7mntgevs73f0dtlg`) | **+83.89% target W-fidelity gain** vs. Standard XY4 DD (`0.4482` -> `0.8242`; +81.50% vs. Control), **-90.20% Meta-λ divergence** (`0.2234` -> `0.0219`), **-49.37% T₁ decay**, and **-36.32% T₂ imbalance**. |
| **8. 21-Qubit Heavy-Hex Mirror Scaling** | `ibm_kingston` (21 Qubits, 7 Triads, Job `dcfeafgm0k8s738nn77g`) | **+18.02% exact 21Q fidelity gain** over XY4 DD at `d=8` (`0.4622` vs. `0.3916`; `+17.72%` vs. Raw) and **-49.77% `Meta-λ` divergence** (`0.0439` -> `0.0221`) with **12.7% fewer total gates** and **7.7x faster compilation**. |
| **9. 21-Qubit Layout-Pinned Verification** | `ibm_kingston` (21 Qubits, Pinned Layout, Job `dch856go52fc73854gsg`) | Locked identical physical qubits across arms: achieved **+34.05% exact 21Q fidelity gain** over XY4 DD at `d=10` (`0.3672` vs. `0.2739`; `+29.77%` vs. Raw) and **-33.42% `Meta-λ` divergence** (`0.0697` -> `0.0464`) with **19.1% fewer total gates**. |
| **10. 27-Qubit Dynamic MCM Spectator Sweep** | `ibm_kingston` (27 Qubits, 9 Triads, Jobs `dch7dn8o52fc738531rg` & `dch818g51mas73dimlbg`) | Demonstrated multi-cycle `qc.if_test` feed-forward (`47.9%`–`86.6%` trigger rate) across 24 spectator qubits (`+10.48%` over Raw at 3 cycles) and established the physical operating boundary: **Seam echoes lead inside active entangling layers**, while **multi-axis `XY4` leads inside long (`512 ns`) passive readout delays**. |
| **11. 36-Qubit Heavy-Hex Bulk-Echo Scaling** | `ibm_kingston` (36 Qubits, 12 Triads, Job `dch8a5g51mas73din65g`) | Scaled layout-pinned bulk echoes to **36Q / 280 2Q gates (`d=8`)**: beat both Raw (`0.1777`) and XY4 DD (`0.1743`) with **`0.1797` exact 36Q fidelity**, **85.23% 12-triad survival**, **-10.76% `Meta-λ` divergence**, and **11.7x faster compilation**, mapping the open-loop scaling boundary at `352` 2Q gates (`d=10`). |
| **12. 15Q & 21Q Closed-Loop `qc.if_test` Sweep** | `ibm_kingston` (15Q & 21Q W-Triads, Job `dch9v5851mas73dipvn0`) | Scaled real-time `qc.if_test` parity recovery (`15` and `21` mid-circuit measurements per circuit): cut physical $T_1$ ground-state decay (`\|000⟩`) by **31.98% (15Q)** and **29.78% (21Q)** vs. Control (`-17.31%` and `-16.95%` vs. XY4 DD) while outperforming XY4 DD on joint multi-triad W-survival with **44–49% fewer total gates**. |
| **13. 21-Qubit AI Associative Memory & Void-RAG** | `ibm_kingston` (21 Qubits, 7 Triads, Job `dchbbuqsm80s73dthmo0`) | Encoded 20-turn `MetaContextStore` safety constraints (`RULE_A`, `RULE_B`, `RULE_C`) + depth-2 meta-blocks onto heavy-hex triads: achieved **54.17% (`RULE_A`) and 62.16% (`RULE_C`) associative recall accuracy** (**+130% to +172%** over Raw Context `23.56%` / `22.85%`) and **98.68% `H2` Void-RAG hallucination abstention** via real-time `qc.if_test` gating. |

## Qiskit Transpiler Pass Quickstart (`v0.5.0+`)

`SeamCoherenceStabilizerPass` is a native Qiskit `TransformationPass` that partitions circuits into 3-qubit triads and injects chiral **Triple Attractor (`T = pi * phi / 3`)** echo sequences (`X -> Rz(theta) -> X -> Rz(theta)`) between interaction layers. It preserves **exact `1.0000` noiseless unitary invariance** while refocusing T2 branch dephasing and TLS bursts on superconducting hardware.

```python
from qiskit import QuantumCircuit
from qiskit.transpiler import PassManager
from topological_seam_engine import SeamCoherenceStabilizerPass, wrap_user_circuit

# Build an arbitrary 6-qubit Trotterized Ising workload
qc = QuantumCircuit(6)
for q in range(6):
    qc.h(q)
for i in range(5):
    qc.rzz(0.5, i, i + 1)

# Option 1: One-line circuit wrapper
stabilized_qc = wrap_user_circuit(qc, triad_size=3, echo_interval=2)

# Option 2: Native Qiskit PassManager integration
pm = PassManager([SeamCoherenceStabilizerPass(triad_size=3, echo_interval=2)])
transpiled_qc = pm.run(qc)
```

## Real-World Quantum Applications & Problem Fit

As superconducting quantum processors transition from NISQ to early fault-tolerant architectures, primary failure modes have shifted from isolated single-qubit gate errors to **correlated multi-qubit drift, dynamic circuit branching errors, and high QEC overhead**. The **3+1 Topological Seam & Quantum Engine (`v0.4.0`)** directly addresses four active bottlenecks:

1. **Correlated TLS Noise & Asymmetric Sub-Lattice Drift:** Microscopic two-level system (TLS) defects on heavy-hex processors cause localized coherence drops that blind pulse sequences (`XY4` / `CPMG`) fail to balance. Tier 2 `MetaPatternEngine` (`scale_depth=2+`) isolates high-divergence triads and restores ring-wide phase equilibrium, outperforming standard **XY4 Dynamical Decoupling** on live `ibm_kingston` silicon by **+83.89% in target W-state fidelity** (`0.4482` → `0.8242`) and reducing inter-triad `Meta-λ` divergence by **90.20%** (*Benchmark 7, Job `dcca7mntgevs73f0dtlg`*).
2. **Dynamic Circuit Latency & Mid-Circuit Branching Errors:** Sub-microsecond `qc.if_test` feed-forward loops risk readout-induced branching errors and spectator dephasing. Pairing `qc.if_test` parity checks with Triple Attractor (`T ≈ 1.6933`) phase-locking reduced primary `E` error by **98.8%** (*Benchmark 3*) and cut physical `T₁` ground-state decay by **49.37%** (`0.1582` → `0.0801`) and `T₂` branch imbalance by **36.32%** on `ibm_kingston` (*Benchmark 7*).
3. **Low-Overhead Coherence Extension Before Full Fault Tolerance:** Full surface-code QEC requires heavy ancilla overhead, while post-processing error mitigation (ZNE/PEC) incurs exponential shot costs. `SeamCoherenceStabilizer` provides a **model-free, real-time geometric stabilizer** using 3-qubit W-state triads and a single syndrome bit per triad to extend effective coherence (`T_eff`) without exponential sampling overhead (*Benchmarks 1, 2, 6 & 7*).
4. **Real-Time Calibration Drift & Quantum-HPC Telemetry Routing:** Hybrid QPU-HPC workflows require lightweight classical health monitoring without destructive full-state tomography. `QuantumClassicalBridge` and `UnifiedTopologicalSearch` (`424.0 docs/sec`, `41.21 ms` query latency) map sparse parity counts into conserved `(E, B, C, O)` signatures to flag `H1` loops and `H2` voids before QPU runtime is wasted (*Benchmarks 4 & 5*).
5. **Active-Layer vs. Passive-Idle Regime Selection:** Comparative 21Q, 27Q, and 36Q heavy-hex benchmarks (*Benchmarks 8–13*) define a clear deployment rule for quantum compilers: inject `SeamCoherenceStabilizerPass` (`T ≈ 1.6933`) between active two-qubit entangling layers—where it outperforms `XY4` by **+18% to +34%** with lower gate overhead—while reserving standard multi-axis `XY4` for long (`>500 ns`) passive single-qubit readout windows.

## Quickstart

```bash
pip install -e .
python main.py
python quantum/run_9q_coupled_lattice.py
```

## Independent Verification & Scientific Audit
Anyone cloning this repository can independently verify all `E + B + C + O = 1.0000` conservation invariants, Tier 2 `MetaPatternEngine` renormalization laws, live Qiskit-Aer `T₁/T₂` thermal relaxation sweeps, and saved `ibm_kingston` Heron hardware logs (dcca4nko4aoc73ffjk10, dcca7mntgevs73f0dtlg, dcfeafgm0k8s738nn77g, dch7dn8o52fc738531rg, dch818g51mas73dimlbg, dch856go52fc73854gsg, dch8a5g51mas73din65g, dch9v5851mas73dipvn0, dchbbuqsm80s73dthmo0) in one command:
```bash
python -m unittest discover -s tests -v
```
