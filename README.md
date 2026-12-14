
New Live ibm_kingston Hardware Benchmarks (December 2026)


8. 9-Bus Heavy-Hex Energy Grid QAOA (dcfcatdorb1c738v1m90)

To evaluate commercial utility for power-grid congestion and unit-commitment optimization, we executed a batched 3-arm QAOA benchmark (p=3, 4,096 shots/arm) on ibm_kingston comparing unstabilized execution, standard XY4 Dynamical Decoupling, and post-routing Seam Stabilization:
• Approximation Ratio & Energy: Seam-Stabilized QAOA achieved the highest approximation ratio (0.6709, +1.20% over XY4 DD's 0.6629 and +0.08% over Raw QAOA's 0.6703) and lowest mean grid energy (-3.8302).
• Inter-Triad Coherence: Reduced Meta-λ triad divergence to 0.00869 (-15.7% vs. XY4 DD's 0.01030).
• Gate & Compiler Efficiency: Added 0 two-qubit CZ gates (90 across all arms) while using 63.0% fewer total gates than XY4 DD (1,297 vs. 3,510) and compiling 2.37x faster (114.1 ms vs. 270.4 ms).
• Frustrated Loop Companion Run (dcfc6cd97ukc738tmoqg): Verified that non-planar grid loops trap greedy classical heuristics in local minima (0.9003 approximation ratio), while Seam Stabilization preserved a 79% total gate reduction over XY4 (1,300 vs. 6,780 gates).

9. 15-Qubit (5-Triad) Chiral Phase Ablation (dcfcggl97ukc738tn44g)

To isolate the physical mechanism behind the Triple Attractor constant (T = πφ/3 ≈ 1.6933 rad), we ran a 4-arm controlled ablation across 15 qubits (five entangled W-state triads over 6 Trotter steps, 4,096 shots/arm) on ibm_kingston:
• Unmitigated Baseline: 0.7502 mean W-triad fidelity | 0.0958 Meta-λ divergence | 0.1469 T₁ sink.
• Zero-Angle Spin Echo (θ = 0): 0.7567 fidelity (+0.87%) | 0.0916 Meta-λ divergence | 0.1476 T₁ sink.
• Clifford Quarter-Turn Echo (θ = π/2): 0.7926 fidelity (+5.65%) | 0.0383 Meta-λ divergence (-60.0%) | 0.1493 T₁ sink.
• Triple Attractor Echo (θ = πφ/3): 0.7871 fidelity (+4.91%) | 0.0409 Meta-λ divergence (-57.3%) | 0.1545 T₁ sink.
• Key Finding: Standard θ = 0 spin echoes alone produce minimal gain, whereas non-zero chiral phase twists (\(\theta \in \{\pi/2, \pi\phi/3\}\)) cut 15-qubit inter-triad divergence by 57% to 60%.

Transpiler Integration Best Practice (Post-Routing Injection)

Because chiral echo sequences (\(X \to R_z(\theta) \to X \to R_z(-\theta)\)) evaluate to the exact identity matrix I in noiseless arithmetic, running SeamCoherenceStabilizerPass before optimization_level=3 allows Qiskit's single-qubit optimizer to algebraically cancel the echoes. Always inject the pass after hardware routing:
python
from qiskit.transpiler import PassManager
from qiskit.transpiler.preset_passmanagers import generate_preset_pass_manager
from topological_seam_engine import SeamCoherenceStabilizerPass

pm_route = generate_preset_pass_manager(optimization_level=3, target=backend.target)
routed_qc = pm_route.run(circuit)
stabilized_qc = PassManager([SeamCoherenceStabilizerPass(triad_size=3)]).run(routed_qc)
Use code with caution.

Archived Hardware Logs (results/)

All benchmark scripts and raw ibm_kingston JSON logs are included for independent verification:
• results/nsf_quantumx_energy_heavyhex.json — Heavy-hex 9-bus Energy QAOA (dcfcatdorb1c738v1m90)
• results/nsf_quantumx_energy_benchmark.json — Frustrated-loop 9-bus Energy QAOA (dcfc6cd97ukc738tmoqg)
• results/15q_golden_ratio_ablation.json — 15-qubit 5-triad chiral phase ablation (dcfcggl97ukc738tn44g)
