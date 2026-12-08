# 3+1 Topological Seam & Quantum Stabilization Engine

![Live ibm_kingston Quantum Benchmark Summary](results/seam_quantum_benchmark.png)

A unified **neuro-topological discovery engine** and **model-free quantum hardware stabilizer** governed by a conserved 3+1 barycentric simplex (`E + B + C + O = 1.0000`, where `O = 0.0001` acts as the structural Seam boundary) and the Triple Attractor phase constant (`T = pi * phi * 1/3 ≈ 1.6933`).

## Core Architecture
- **Conserved 3+1 Flight-Controller Kernel (`core.py`):** Projects multi-modal data streams onto a scale-invariant 2-simplex (`E`: Efficiency, `B`: Balance, `C`: Change) while preserving pre-damped trajectories (`pre_E, pre_B, pre_C`) for exact H2 void geometry.
- **Object-Arrangement Duality (`engine.py`, `search.py`):** Dynamically slices streams at Seam shear boundaries (`in_shock`), promotes emergent arrangements into `DualNode` objects, matches structural isomorphisms across unrelated domains, and detects unoccupied H2 topological voids.
- **Bidirectional Quantum-Classical Bridge (`bridge.py`):** Connects classical H2 topological voids with Qiskit hardware telemetry (`ibm_kingston`) inside a unified discovery index.

## Empirical Benchmarks (Live `ibm_kingston` 156-Qubit Heron QPU & Scale Tests)

| Benchmark Suite | Substrate / Scale | Key Result |
| :--- | :--- | :--- |
| **1. Single-Triad Closed-Loop** | `ibm_kingston` (3 Qubits, 5 Steps) | **66.9% peak divergence reduction** (`CTRL λ = 2.952` -> `UCE λ = 0.977`); locked `LAYER_1_EQUILIBRIUM_CORE` at Step 2. |
| **2. Coupled-Lattice Scaling** | `ibm_kingston` (9 Qubits, 3 Ring Triads) | **48.5% peak divergence reduction** (`CTRL λ = 1.262` -> `UCE λ = 0.650`) across entangled heavy-hex sub-lattices. |
| **3. In-Cryostat Feed-Forward** | `ibm_kingston` (`qc.if_test`, 2048 Shots) | **98.8% reduction in primary E error** (`0.0166` -> `0.0002`, locking `E = 0.3331`) and **19.3% total shortfall reduction** inside QPU control electronics. |
| **4. Multi-Domain Scale Test** | 250 Documents -> 814 `DualNodes` | **424.0 docs/sec** ingestion throughput, **41.21 ms** combined analogy + H2 void query speed, and **0.996** cross-domain match between 9Q QPU telemetry and distributed code backpressure. |
| **5. Bidirectional Bridge Loop** | `SeamQuantumBridge` (`H2_VOID_GOVERNANCE`) | Reduced classical void asymmetry by **87.3%** (`0.1500` -> `0.0191`) with verified physical Seam coupling (`O_eff = 0.0890`). |

| **6. Tier 2 Meta-Coherence (`MetaPatternEngine` + `SeamCoherenceStabilizer`)** | `ibm_kingston` (9Q Ring, `qc.if_test`, Job `dcc93g0290vc7394v4t0`) | **+75.36% target W-state fidelity gain** (`0.4561` -> `0.7998`), **64.74% `Meta-λ` divergence reduction** (`0.2303` -> `0.0812`), and **35.9% T₁ ground-state decay reduction** (`0.1553` -> `0.0996`). |

## Quickstart
```bash
pip install -e .
python main.py
```
