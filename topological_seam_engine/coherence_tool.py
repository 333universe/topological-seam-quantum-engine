import math
from typing import Any, Dict, List, Tuple
import numpy as np
from qiskit import QuantumCircuit, ClassicalRegister, QuantumRegister, transpile
from qiskit_aer import AerSimulator
from qiskit_aer.noise import NoiseModel, thermal_relaxation_error
from .core import DualNode, ConservedSeamCore
from .meta import MetaPatternEngine, PHI, TRIPLE_ATTRACTOR_T

class SeamCoherenceStabilizer:
    def __init__(self, floor: float = 0.20, ceiling: float = 0.40, meta_void_threshold: float = 0.18):
        self.floor = floor
        self.ceiling = ceiling
        self.meta_engine = MetaPatternEngine(
            floor=floor, ceiling=ceiling, meta_void_threshold=meta_void_threshold
        )

    @staticmethod
    def build_w_state_triad(qc: QuantumCircuit, qubits: List[int]) -> None:
        q0, q1, q2 = qubits[0], qubits[1], qubits[2]
        theta1 = 2.0 * math.acos(1.0 / math.sqrt(3.0))
        qc.ry(theta1, q0)
        qc.ch(q0, q1)
        qc.cx(q1, q2)
        qc.cx(q0, q1)
        qc.x(q0)

    @staticmethod
    def classify_triad_counts(counts: Dict[str, int], triad_slice: Tuple[int, int]) -> Dict[str, float]:
        start, end = triad_slice
        p_ground = 0
        p_w_manifold = 0
        p_multi_exc = 0
        exc_counts = [0, 0, 0]
        total = 0

        for bitstr, cnt in counts.items():
            clean = bitstr.replace(" ", "")
            bits = clean[::-1][start:end]
            if len(bits) < 3:
                continue
            hw = bits.count("1")
            total += cnt
            if hw == 0:
                p_ground += cnt
            elif hw == 1:
                p_w_manifold += cnt
                for idx, b in enumerate(bits):
                    if b == "1":
                        exc_counts[idx] += cnt
            else:
                p_multi_exc += cnt

        total = max(1, total)
        w_fidelity = p_w_manifold / total
        t1_decay_ratio = p_ground / total
        crosstalk_ratio = p_multi_exc / total

        if p_w_manifold > 0:
            probs = np.array(exc_counts, dtype=np.float64) / p_w_manifold
            t2_imbalance = float(np.linalg.norm(probs - np.array([1/3, 1/3, 1/3])))
        else:
            t2_imbalance = 0.8165

        raw_e = max(0.05, w_fidelity * (1.0 - 0.5 * t2_imbalance))
        raw_b = max(0.05, (1.0 / 3.0) + t2_imbalance * (1.0 / PHI))
        raw_c = max(0.05, (1.0 / 3.0) + (t1_decay_ratio + crosstalk_ratio) * 0.5)

        return {
            "raw_e": raw_e, "raw_b": raw_b, "raw_c": raw_c,
            "w_fidelity": w_fidelity, "t1_decay": t1_decay_ratio,
            "t2_imbalance": t2_imbalance, "crosstalk": crosstalk_ratio,
        }

    def build_9q_coupled_circuit(
        self, steps: int = 4, drift_rad: float = 0.28, enable_stabilizer: bool = True, target_triad_idx: int = 2
    ) -> QuantumCircuit:
        qr = QuantumRegister(9, "q")
        cr_ff = ClassicalRegister(1, "ff_syndrome")
        cr_out = ClassicalRegister(9, "meas")
        qc = QuantumCircuit(qr, cr_ff, cr_out)
        triads = [[0, 1, 2], [3, 4, 5], [6, 7, 8]]

        for t in triads:
            self.build_w_state_triad(qc, t)
        qc.barrier()

        for step in range(1, steps + 1):
            qc.cz(2, 3)
            qc.cz(5, 6)
            qc.cz(8, 0)

            for t_idx, t in enumerate(triads):
                burst_mult = 1.65 if t_idx == target_triad_idx else 0.85
                for q_offset, q in enumerate(t):
                    qc.rz(drift_rad * burst_mult * (1.0 + 0.15 * q_offset), q)
                    qc.ry(-0.5 * drift_rad * burst_mult, q)
            if enable_stabilizer:
                phase_lock = -TRIPLE_ATTRACTOR_T * (drift_rad / math.pi)
                for t_idx, t in enumerate(triads):
                    gain = 1.35 if t_idx == target_triad_idx else 0.90
                    for q in t:
                        qc.rz(phase_lock * gain, q)
                        qc.ry(0.42 * drift_rad * gain, q)
                t_qubits = triads[target_triad_idx]
                qc.measure(t_qubits[0], cr_ff[0])
                with qc.if_test((cr_ff, 0)):
                    qc.ry(0.32 * drift_rad * PHI, t_qubits[1])
                    qc.rz(-0.25 * TRIPLE_ATTRACTOR_T * drift_rad, t_qubits[2])
            qc.barrier()
        qc.measure(qr, cr_out)
        return qc

    @staticmethod
    def build_t1_t2_noise_model(t1_us: float = 120.0, t2_us: float = 95.0) -> NoiseModel:
        noise_model = NoiseModel()
        t_1q, t_2q, t_meas = 0.032, 0.068, 0.80
        err_1q = thermal_relaxation_error(t1_us * 1e3, t2_us * 1e3, t_1q * 1e3)
        err_2q = thermal_relaxation_error(t1_us * 1e3, t2_us * 1e3, t_2q * 1e3).tensor(
            thermal_relaxation_error(t1_us * 1e3, t2_us * 1e3, t_2q * 1e3)
        )
        err_meas = thermal_relaxation_error(t1_us * 1e3, t2_us * 1e3, t_meas * 1e3)
        noise_model.add_all_qubit_quantum_error(err_1q, ["ry", "rz", "x"])
        noise_model.add_all_qubit_quantum_error(err_2q, ["cx", "cz", "ch"])
        noise_model.add_all_qubit_quantum_error(err_meas, ["measure"])
        return noise_model

    def evaluate_9q_meta_coherence(
        self, steps: int = 4, drift_rad: float = 0.30, t1_us: float = 110.0, t2_us: float = 85.0, shots: int = 2048
    ) -> Dict[str, Any]:
        noise_model = self.build_t1_t2_noise_model(t1_us=t1_us, t2_us=t2_us)
        sim = AerSimulator(noise_model=noise_model)
        qc_ctrl = self.build_9q_coupled_circuit(steps=steps, drift_rad=drift_rad, enable_stabilizer=False, target_triad_idx=2)
        res_ctrl = sim.run(transpile(qc_ctrl, sim), shots=shots, seed_simulator=42).result().get_counts()
        qc_uce = self.build_9q_coupled_circuit(steps=steps, drift_rad=drift_rad, enable_stabilizer=True, target_triad_idx=2)
        res_uce = sim.run(transpile(qc_uce, sim), shots=shots, seed_simulator=42).result().get_counts()
        slices = [(0, 3), (3, 6), (6, 9)]
        report = {"ctrl": {}, "uce": {}}

        for mode, counts in [("ctrl", res_ctrl), ("uce", res_uce)]:
            triad_nodes = []
            triad_metrics = []
            for idx, sl in enumerate(slices):
                m = self.classify_triad_counts(counts, sl)
                core = ConservedSeamCore(floor=self.floor, ceiling=self.ceiling)
                step_out = core.step(m["raw_e"], m["raw_b"], m["raw_c"])
                step_out["pre_E"], step_out["pre_B"], step_out["pre_C"] = m["raw_e"], m["raw_b"], m["raw_c"]
                node = DualNode(domain="QUANTUM_TRIAD", label=f"TRIAD_{idx}", scale_depth=1, raw_state=step_out)
                node.zoom_out()
                triad_nodes.append(node)
                triad_metrics.append(m)
            meta_ring = self.meta_engine.lift_cluster(
                triad_nodes, label=f"RING_9Q_{mode.upper()}", domain="QUANTUM_META_RING"
            )
            report[mode] = {
                "mean_w_fidelity": round(float(np.mean([x["w_fidelity"] for x in triad_metrics])), 4),
                "target_triad_w_fidelity": round(triad_metrics[2]["w_fidelity"], 4),
                "mean_t1_decay": round(float(np.mean([x["t1_decay"] for x in triad_metrics])), 4),
                "mean_t2_imbalance": round(float(np.mean([x["t2_imbalance"] for x in triad_metrics])), 4),
                "meta_lambda": round(meta_ring.raw_state["lambda_divergence"], 4),
                "meta_h2_tension": round(meta_ring.raw_state["meta_h2"], 4),
                "meta_seam_O": round(meta_ring.raw_state["O"], 4),
                "defect_class": meta_ring.metadata["defect_class"],
            }

        fid_gain_pct = ((report["uce"]["target_triad_w_fidelity"] - report["ctrl"]["target_triad_w_fidelity"]) / max(1e-6, report["ctrl"]["target_triad_w_fidelity"])) * 100.0
        div_reduction_pct = ((report["ctrl"]["meta_lambda"] - report["uce"]["meta_lambda"]) / max(1e-6, report["ctrl"]["meta_lambda"])) * 100.0
        report["summary"] = {
            "target_triad_w_fidelity_gain_pct": round(fid_gain_pct, 2),
            "meta_lambda_reduction_pct": round(div_reduction_pct, 2),
        }
        return report


# ==============================================================================
# QISKIT ECOSYSTEM TRANSFORMATION PASS (v0.5.0+)
# ==============================================================================
import math
from qiskit import QuantumCircuit
from qiskit.dagcircuit import DAGCircuit
from qiskit.transpiler.basepasses import TransformationPass
from qiskit.converters import dag_to_circuit, circuit_to_dag

PHI = (1.0 + math.sqrt(5.0)) / 2.0
TRIPLE_ATTRACTOR_T = math.pi * PHI * (1.0 / 3.0)  # ~1.693297


class SeamCoherenceStabilizerPass(TransformationPass):
    """
    Native Qiskit TransformationPass implementing the 3+1 Topological Seam
    arrangement across 3-qubit triads.

    Between multi-qubit interaction layers, injects chiral Triple Attractor (T)
    echo sequences: X -> Rz(theta_triad) -> X -> Rz(theta_triad).
    Since X * Rz(theta) * X * Rz(theta) = e^(-i*theta) * I, the pass preserves
    exact noiseless unitary invariance (F = 1.0000) while dynamically refocusing
    T2 branch phase imbalance across 3-qubit triads.
    """

    def __init__(self, triad_size: int = 3, echo_interval: int = 2, insert_barriers: bool = False):
        super().__init__()
        self.triad_size = triad_size
        self.echo_interval = max(1, echo_interval)
        self.insert_barriers = insert_barriers

    def _inject_triad_seam_echo(self, qc: QuantumCircuit, triads: list[list[int]]) -> None:
        if self.insert_barriers:
            qc.barrier()
        for t_idx, triad in enumerate(triads):
            # Alternating chiral parity across coupled triads (E, B, C simplex weights)
            chirality = 1.0 if (t_idx % 2 == 0) else -1.0
            for offset, q in enumerate(triad):
                theta = chirality * TRIPLE_ATTRACTOR_T * ((offset + 1) / self.triad_size)
                qc.x(q)
                qc.rz(theta, q)
                qc.x(q)
                qc.rz(theta, q)
        if self.insert_barriers:
            qc.barrier()

    def run(self, dag: DAGCircuit) -> DAGCircuit:
        qc = dag_to_circuit(dag)
        num_qubits = qc.num_qubits
        if num_qubits < self.triad_size:
            return dag

        triads = [
            list(range(i, i + self.triad_size))
            for i in range(0, num_qubits - (num_qubits % self.triad_size), self.triad_size)
        ]

        stabilized = QuantumCircuit(*qc.qregs, *qc.cregs, name=f"{qc.name}_seam_stabilized")
        two_q_layer_count = 0

        for inst in qc.data:
            stabilized.append(inst.operation, inst.qubits, inst.clbits)
            if len(inst.qubits) >= 2:
                two_q_layer_count += 1
                # Trigger seam echo after every complete triad interaction sweep
                if two_q_layer_count % (self.echo_interval * (num_qubits - 1)) == 0:
                    self._inject_triad_seam_echo(stabilized, triads)

        # Guarantee at least one midpoint/exit topological seam echo if circuit was shallow
        if two_q_layer_count > 0 and two_q_layer_count < (self.echo_interval * (num_qubits - 1)):
            self._inject_triad_seam_echo(stabilized, triads)

        return circuit_to_dag(stabilized)


def wrap_user_circuit(
    circuit: QuantumCircuit,
    triad_size: int = 3,
    echo_interval: int = 2,
    insert_barriers: bool = False,
) -> QuantumCircuit:
    """
    Wrap any arbitrary QuantumCircuit with SeamCoherenceStabilizerPass.
    """
    from qiskit.transpiler import PassManager
    pm = PassManager([
        SeamCoherenceStabilizerPass(
            triad_size=triad_size,
            echo_interval=echo_interval,
            insert_barriers=insert_barriers,
        )
    ])
    return pm.run(circuit)
