# ======================================================================
# Libraries
# ======================================================================
import numpy as np


# ======================================================================
# Traffic node system (dynamics and sensor functions)
# ======================================================================

def dynamics(x, u, p):
    return max(0, x - u) + np.random.choice([0, 1], p=[1-p, p])

def sensor(x):
    return (x > 0).astype(int)

# ======================================================================
# Bayesian filter
# ======================================================================

def belief_update(b, y, u, p):

    # Belief propagation
    r = list(b)
    if u == 1 and len(r) > 1:
        r = [r[0] + r[1], *r[2:]]
    q = [0] * (len(r) + 1)
    for k, mass in enumerate(r):
        q[k] += (1 - p) * mass
        q[k + 1] += p * mass

    # Measurement update
    if y == 0:
        if q[0] == 0:
            raise ValueError("The model predicted zero probability of an empty queue.")
        return [1.0]
    positive_masses = q[1:]
    prob_nonempty = sum(positive_masses)
    if prob_nonempty == 0:
        raise ValueError("The model predicted zero probability of a nonempty queue.")
    return [0.0] + [mass / prob_nonempty for mass in positive_masses]
            

if __name__ == "__main__":
    from argparse import ArgumentParser

    parser = ArgumentParser(description="Simulate four queues under a signal policy.")
    parser.add_argument("--static", action="store_true", help="Save a Matplotlib PNG figure.")
    args = parser.parse_args()

    p = 0.8

    # x = 0
    # b = np.array([1.0]) # exact prior
    # policy = [0, 0, 0, 1, 1, 1]

    # for i in range(len(policy)):
    #     x = dynamics(x, policy[i], p)
    #     y = sensor(x)
    #     b = belief_update(b, y, policy[i], p)
    #     print(b)

    probs = [0.5, 0.4, 0.6, 0.5]

    state = [0, 0, 0, 0] # N, S, E, W
    belief = [[1.0], [1.0], [1.0], [1.0]]
    history = [belief.copy()]
    signal_history = []

    policies = [[1, 1, 0, 0], # North/South green
                [0, 0, 1, 1]] # East/West green

    for k in range(100):

        u = policies[0] if k % (30) < 20 else policies[1]
        signal_history.append(tuple(u))

        for d in range(4):
            state[d] = dynamics(state[d], u[d], probs[d])
            y = sensor(state[d])
            belief[d] = belief_update(belief[d], y, u[d], probs[d])
        history.append(belief.copy())

    if args.static:
        from belief_figure import write_belief_figure

        chart = write_belief_figure(history, u)
    else:
        from belief_visualization import write_belief_visualization

        chart = write_belief_visualization(history, signal_history, probs)
    print(f"Belief distributions saved to {chart}")
