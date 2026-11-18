"""Short explanations for the public study page."""

EXPLANATIONS = {
    "corridor": "Traffic traveling between these four signals can arrive at a green or red depending on how the neighboring lights are staggered.",
    "model": "Webster estimates delay for random arrivals. The progression term estimates the wait of vehicles released together from the upstream light.",
    "study": "The simulator search tunes a plan on two training scenarios. Both saved plans then face the same new traffic scenarios so each difference compares like with like.",
}


def block(key):
    return f'<details class="explain"><summary>Explain this section</summary><div class="exp"><p>{EXPLANATIONS[key]}</p></div></details>'
