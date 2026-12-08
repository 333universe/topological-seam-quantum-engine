import json
import os
from topological_seam_engine.coherence_tool import SeamCoherenceStabilizer

def run_9q_coupled_lattice_benchmark():
    print("Running 9-Qubit Ring-Coupled Meta-Topology & T1/T2 Coherence Benchmark...")
    stabilizer = SeamCoherenceStabilizer()
    results = []
    for step in range(1, 6):
        drift = round(0.14 * step, 2)
        eval_out = stabilizer.evaluate_9q_meta_coherence(
            steps=step, drift_rad=drift, t1_us=110.0, t2_us=85.0, shots=2048
        )
        results.append({"step": step, "drift_rad": drift, **eval_out})
        print(
            f"Step {step} (drift={drift:.2f} rad) | "
            f"Target W-Fidelity: {eval_out['ctrl']['target_triad_w_fidelity']:.4f} -> "
            f"{eval_out['uce']['target_triad_w_fidelity']:.4f} "
            f"({eval_out['summary']['target_triad_w_fidelity_gain_pct']:+.1f}%) | "
            f"Meta-\u03bb: {eval_out['ctrl']['meta_lambda']:.4f} -> {eval_out['uce']['meta_lambda']:.4f} "
            f"({eval_out['summary']['meta_lambda_reduction_pct']:+.1f}%) | "
            f"H2_meta: {eval_out['ctrl']['meta_h2_tension']:.4f} -> {eval_out['uce']['meta_h2_tension']:.4f}"
        )
    out_path = "results/9q_meta_coherence_sweep.json"
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"Saved live 9Q Meta-Coherence sweep results to {out_path}")
    return results

if __name__ == '__main__':
    run_9q_coupled_lattice_benchmark()
