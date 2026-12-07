# ==================================================
# Libraries
# ==================================================
import numpy as np


# ==================================================
# Hidden traffic state dynamics
# ==================================================
def hidden_dynamics(queue_lengths, signals, probs):

    rng = np.random.default_rng()

    # Traffic progression
    for direction in range(4):
        if queue_lengths[direction] > 0 and signals[direction] == 1:
            queue_lengths[direction] -= 1

    # Incoming traffic
    new_traffic = (rng.random(len(probs)) < probs).astype(int)
    queue_lengths += new_traffic

    return queue_lengths


# ==================================================
# Traffic sensor and filter
# ==================================================
def traffic_sensor(queue_lengths):
    return np.asarray(queue_lengths) > 0

def condition_on_presence(pmf, present):
    if present:
        compatible = pmf.copy()
        compatible[0] = 0.0
    else:
        compatible = pmf[:1]

    probability = compatible.sum()
    if probability == 0:
        raise ValueError("Stop-line reading has zero probability under the model.")
    return compatible / probability

def predict(pmf, green, p):
    after_service = pmf
    if green and len(pmf) > 1:
        after_service = pmf[1:].copy()
        after_service[0] += pmf[0]  # Queues of length 0 and 1 both end at 0.

    return np.convolve(after_service, [1 - p, p])


# ==================================================
# Main
# ==================================================
if __name__ == "__main__":
    probs = [0.4, 0.2, 0.4, 0.1]
    queue_lengths = np.array([5, 5, 5, 5])
    signals = np.array([1, 0, 0, 0])

    prior = np.full(11, 1 / 11)
    beliefs = [
        condition_on_presence(prior, present)
        for present in traffic_sensor(queue_lengths)
    ]

    for k in range(20):
        if k == 9:
            signals = np.array([0, 0, 0, 0])
        queue_lengths = hidden_dynamics(queue_lengths, signals, probs)
        beliefs = [
            condition_on_presence(predict(pmf, green, p), present)
            for pmf, green, p, present in zip(
                beliefs, signals, probs, traffic_sensor(queue_lengths)
            )
        ]
        print(beliefs[0])
