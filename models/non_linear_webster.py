"""Webster and platoon delay for a two-phase corridor. See compare_models.py."""
import numpy as np
from scipy.optimize import Bounds, LinearConstraint


def build_constraints(q, s, L, C_min=60.0, C_max=150.0, g_min=10.0, x_max=0.9):
    """
    q, s: NumPy arrays of shape (N, 4) in vehicles/hour [forward, reverse, cross 1, cross 2]
    L: total lost seconds per cycle, scalar or one value per light
    x_max: saturation limit, scalar or one value per approach in an (N, 4) array
    """
    N = q.shape[0]
    L = np.broadcast_to(L, (N,))
    x_max = np.broadcast_to(x_max, q.shape)
    num_vars = 1 + 2 * N  # [C, g_0..g_{N-1}, w_0..w_{N-1}]

    # 1. BOX BOUNDS
    var_lb = np.zeros(num_vars)
    var_ub = np.zeros(num_vars)

    var_lb[0] = C_min
    var_ub[0] = C_max

    var_lb[1 : N + 1] = g_min
    var_ub[1 : N + 1] = C_max - L - g_min

    var_lb[N + 1 :] = 0.0
    var_ub[N + 1 :] = 1.0 - 1e-6
    var_ub[N + 1] = 0.0  # Anchor w_1 = 0

    bounds = Bounds(var_lb, var_ub)

    # 2. LINEAR CONSTRAINTS: A @ x <= ub
    A_rows = []
    ub_rows = []

    # (a) Side-street pedestrian minimum green: -C + g_i <= -L - g_min
    for i in range(N):
        row = np.zeros(num_vars)
        row[0] = -1.0
        row[1 + i] = 1.0
        A_rows.append(row)
        ub_rows.append(-L[i] - g_min)

    # (b) Capacity constraints: q_ia * C <= x_max * s_ia * g_ia
    for i in range(N):
        # Main road (columns 0 and 1): g_ia = g_i
        for a in [0, 1]:
            row = np.zeros(num_vars)
            row[0] = q[i, a]
            row[1 + i] = -x_max[i, a] * s[i, a]
            A_rows.append(row)
            ub_rows.append(0.0)

        # Side streets (columns 2 and 3): g_ia = C - L - g_i
        for a in [2, 3]:
            row = np.zeros(num_vars)
            capacity = x_max[i, a] * s[i, a]
            row[0] = q[i, a] - capacity
            row[1 + i] = capacity
            A_rows.append(row)
            ub_rows.append(-capacity * L[i])

    A = np.array(A_rows)
    lb = np.full(len(ub_rows), -np.inf)
    ub = np.array(ub_rows)

    return bounds, LinearConstraint(A, lb, ub)


def platoon_delay_exact(phi, g_up, g_down, C):
    """Exact closed-form platoon delay d_P(phi) in seconds/vehicle."""
    r = C - g_down
    u = (phi - g_down) % C

    def red_area(a, b):
        b_clip = np.minimum(b, r)
        width = np.maximum(0.0, b_clip - a)
        return 0.5 * ((r - a) + (r - b_clip)) * width

    area_1 = red_area(u, np.minimum(u + g_up, C))
    area_2 = red_area(0.0, np.maximum(0.0, u + g_up - C))
    return (area_1 + area_2) / g_up


def objective(vars, inputs):
    """
    Total corridor delay in car-hours per hour.
    inputs: (q_vph, s_vph, N, travel_time, L, p_platoon)
    """
    q_vph, s_vph, N, travel_time, L, p_platoon = inputs

    # Unpack decision variables
    C = vars[0]
    g = vars[1 : N + 1]
    w = vars[N + 1 :]

    # Convert flows from veh/hr to veh/sec so delay formulas output seconds
    q_vps = q_vph / 3600.0
    s_vps = s_vph / 3600.0

    # Build (N, 4) matrix of effective green times [forward, reverse, cross 1, cross 2]
    g_side = C - L - g
    g_all = np.column_stack([g, g, g_side, g_side])  # shape (N, 4)

    # Standard Webster terms for all (N, 4) approaches
    lam = g_all / C                    # Green split ratio (g / C)
    y = q_vps / s_vps                  # Flow ratio (q / s)
    x = y / lam                        # Degree of saturation (q*C / s*g)

    # Guard against tiny numerical violations of x < 1 during line search
    x_safe = np.minimum(x, 0.995)

    uniform_delay = (C * (1.0 - lam) ** 2) / (2.0 * (1.0 - y))
    overflow_delay = (x_safe ** 2) / (2.0 * q_vps * (1.0 - x_safe))

    # Platoon delay on internal coordinated links
    offset = w * C  # shape (N,)

    # Forward: leaves light i ([:-1]), arrives at light i+1 ([1:])
    phi_forward = (offset[:-1] + travel_time - offset[1:]) % C
    dP_forward = platoon_delay_exact(phi_forward, g_up=g[:-1], g_down=g[1:], C=C)

    # Reverse: leaves light i+1 ([1:]), arrives at light i ([:-1])
    phi_reverse = (offset[1:] + travel_time - offset[:-1]) % C
    dP_reverse = platoon_delay_exact(phi_reverse, g_up=g[1:], g_down=g[:-1], C=C)

    # Start with uncoordinated delay (p = 0) everywhere
    total_delay_sec = uniform_delay + overflow_delay

    # Blend platoon delay on coordinated internal main-road approaches
    # Forward at intersections 1..N-1 (indices 1:)
    total_delay_sec[1:, 0] = (
        (1.0 - p_platoon) * uniform_delay[1:, 0]
        + p_platoon * dP_forward
        + overflow_delay[1:, 0]
    )
    # Reverse at intersections 0..N-2 (indices :-1)
    total_delay_sec[:-1, 1] = (
        (1.0 - p_platoon) * uniform_delay[:-1, 1]
        + p_platoon * dP_reverse
        + overflow_delay[:-1, 1]
    )

    # Objective: sum(q_ia * d_ia) in car-hours per hour
    # (veh/hr * sec/veh) / 3600 = car-hours/hr
    total_car_hours = np.sum(q_vph * total_delay_sec) / 3600.0
    return total_car_hours
