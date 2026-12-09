# ======================================================================
# Libraries
# ======================================================================
from pathlib import Path

import numpy as np
import matplotlib.pyplot as plt

N, S, E, W = 0, 1, 2, 3
DIRECTIONS = ("N", "S", "E", "W")


# ======================================================================
# Simulator
# ======================================================================

class TrafficNetwork:

    def __init__(
        self,
        n: int,
        m: int,
        X0: np.ndarray,
        residual_probs: np.ndarray,
        seed: int | None = None,
    ):
        
        residual_probs = np.asarray(residual_probs, dtype=float)
        shape = (n, m, 4, 2)
        if residual_probs.shape != shape:
            raise ValueError(f"residual_probs must have shape {shape}, got {residual_probs.shape}")
        if not np.all((0 <= residual_probs) & (residual_probs <= 1)):
            raise ValueError("residual_probs must contain probabilities in [0, 1]")

        alpha = residual_probs[..., 0]
        cdf_zero = alpha + residual_probs[..., 1]
        if np.any(cdf_zero > 1):
            raise ValueError("alpha and beta must sum to at most 1 for each direction")

        self.n, self.m = n, m
        self.X = X0.astype(int).copy()
        self._cdf_neg = alpha.copy()
        self._cdf_zero = cdf_zero
        self.rng = np.random.default_rng(seed)

    def _sample_Z(self) -> np.ndarray:
        """
        Draw independent Z^{ijd} in {-1, 0, 1}, shape (n, m, 4).
        """
        r = self.rng.random(self.X.shape)
        return np.where(r < self._cdf_neg, -1, np.where(r < self._cdf_zero, 0, 1))

    def _binary_array(self, values: np.ndarray, name: str) -> np.ndarray:
        values = np.asarray(values)
        if values.shape != self.X.shape:
            raise ValueError(f"{name} must have shape {self.X.shape}, got {values.shape}")
        if not np.all((values == 0) | (values == 1)):
            raise ValueError(f"{name} must contain only 0s and 1s")
        return values

    @staticmethod
    def _arrivals(s: np.ndarray) -> np.ndarray:
        a = np.zeros_like(s)
        a[1:, :, S] = s[:-1, :, S]   # south-bound: fed by the intersection to the north
        a[:-1, :, N] = s[1:, :, N]   # north-bound: fed by the intersection to the south
        a[:, 1:, E] = s[:, :-1, E]   # east-bound:  fed by the intersection to the west
        a[:, :-1, W] = s[:, 1:, W]   # west-bound:  fed by the intersection to the east
        return a

    def forward(self, u: np.ndarray) -> np.ndarray:
        """
        Advance the network one step under control u and return the new state.
        """
        u = self._binary_array(u, "u")
        X = self.X
        s = np.minimum(X, u)
        a = self._arrivals(s)

        # Simultaneous update with residual traffic, floored at zero.
        self.X = np.maximum(0, X - s + a + self._sample_Z())
        return self.X.copy()

    def sense(self) -> np.ndarray:
        """
        Return a binary observation of whether each lane contains cars.
        """
        return (self.X > 0).astype(int)

    def belief_update(
        self,
        b: np.ndarray,
        y_t: np.ndarray,
        u: np.ndarray,
        y_next: np.ndarray,
    ) -> np.ndarray:
        """
        Return the lane beliefs at t + 1 after applying u and observing y_next.
        """
        y_t = self._binary_array(y_t, "y_t")
        u = self._binary_array(u, "u")
        y_next = self._binary_array(y_next, "y_next")
        if b.shape != u.shape:
            raise ValueError(f"b must have shape {u.shape}, got {b.shape}")
        
        s = (u * y_t).astype(int)
        a = self._arrivals(s)
        b_next = np.empty(b.shape, dtype=object)

        for lane in np.ndindex(b.shape):

            # Belief propagation
            r = b[lane][s[lane]:]
            q = [0.0] * (len(r) + a[lane] + 1)
            alpha = self._cdf_neg[lane]
            cdf_zero = self._cdf_zero[lane]
            for k, mass in enumerate(r):
                k_with_arrival = k + a[lane]
                q[max(0, k_with_arrival - 1)] += alpha * mass
                q[k_with_arrival] += (cdf_zero - alpha) * mass
                q[k_with_arrival + 1] += (1 - cdf_zero) * mass

            # Measurement update
            if y_next[lane] == 0:
                if q[0] == 0:
                    raise ValueError(
                        f"The model predicted zero probability of an empty queue at {lane}."
                    )
                b_next[lane] = [1.0]
            else:
                positive_masses = q[1:]
                prob_nonempty = sum(positive_masses)
                if prob_nonempty == 0:
                    raise ValueError(
                        f"The model predicted zero probability of a nonempty queue at {lane}."
                    )
                b_next[lane] = [0.0] + [mass / prob_nonempty for mass in positive_masses]
        return b_next


def total_expected_cars(beliefs: np.ndarray) -> float:
    """
    Sum the expected car counts across all lanes in the belief array.
    """
    total = 0.0
    for lane_belief in beliefs.flat:
        total += sum(cars * probability for cars, probability in enumerate(lane_belief))
    return float(total)


if __name__ == "__main__":
    # Simulation parameters
    # The parameters roughly model the following behaviors
    # - Within the network, traffic tends to stay on course,
    #   with a small portion pulling off, and an even smaller
    #   portion of new traffic entering the roadway.
    # - The outskirts of the network have higher chance of new
    # - Lane (:, 1) is a busy highway with lots of incoming 
    #   traffic
    n, m = 2, 2
    residual_probs = np.full((n, m, 4, 2), (0.2, 0.7)) # general traffic behavior
    residual_probs[0, :, S] = (0.0, 0.7) # southbound traffic entering the network
    residual_probs[n-1, :, N] = (0.0, 0.7) # northbound traffic entering the network
    residual_probs[:, 0, E] = (0.0, 0.7) # eastbound traffic entering the network
    residual_probs[:, m-1, W] = (0.0, 0.7) # westbound traffic entering the network
    # residual_probs[0, 1, S] = (0.0, 0.3) # busy highway
    # residual_probs[n-1, 1, N] = (0.0, 0.3)

    X0 = np.zeros((n, m, 4), dtype=int)

    net = TrafficNetwork(n, m, X0, residual_probs, seed=42)
    b = np.empty(X0.shape, dtype=object)
    for lane in np.ndindex(b.shape):
        b[lane] = [1.0]

    # Alternate phases every five steps and stagger neighboring intersections.
    phase_offset = np.indices((n, m)).sum(axis=0)

    def staggered_policy(t, belief, observation):
        east_west = (t // 10 + phase_offset) % 2
        return np.stack((1 - east_west, 1 - east_west, east_west, east_west), axis=-1)

    # from network_visualization import write_network_visualization
    # replay = write_network_visualization(net, b, staggered_policy, steps=200)
    # print(f"Network belief replay saved to {replay}")

    steps = 500
    observation = net.sense()
    expected_cars = [total_expected_cars(b)]
    for t in range(steps):
        signals = staggered_policy(t, b, observation)
        net.forward(signals)
        next_observation = net.sense()
        b = net.belief_update(b, observation, signals, next_observation)
        observation = next_observation
        expected_cars.append(total_expected_cars(b))

    fig, ax = plt.subplots(figsize=(6, 3), layout="constrained")
    ax.plot(range(steps + 1), expected_cars)
    ax.set(xlabel="Simulation step", ylabel="Expected cars in network")
    plt.show()
