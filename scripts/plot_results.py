"""Draw Figure 1 from the paired observations in results/held-out-runs.csv."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from check_results import ROOT, contrasts, delays_by_plan

NAVY = "#192d41"
MUTED = "#465a6b"


def signed(number):
    return ("+" if number >= 0 else "−") + f"{abs(number):.2f}"


def main():
    delays, _ = delays_by_plan()
    rows = list(contrasts(delays))
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})
    fig = plt.figure(figsize=(7.25, 2.94), facecolor="white")
    axes = fig.add_axes([.335, .178, .391, .717])
    axes.set(xlim=(-8, 38), ylim=(-.5, 4.5), yticks=[], xticks=[0, 10, 20, 30])
    axes.spines[:].set_visible(False)
    axes.tick_params(axis="x", length=0, pad=3.5, labelsize=9, colors=MUTED)
    for x in [10, 20, 30]:
        axes.axvline(x, color="#e0e7eb", lw=.7, zorder=0)
    axes.axvline(0, color="#576975", lw=1, ls=(0, (3, 2)), zorder=0)

    def text(x, y, label, size, weight="normal", color=NAVY, align="left"):
        fig.text(x, y, label, ha=align, va="center", fontsize=size, color=color, fontweight=weight)

    def rule(y, lw=.55, color="#dae3e6"):
        fig.add_artist(plt.Line2D([.005, .994], [y, y], lw=lw, color=color,
                                  transform=fig.transFigure, zorder=0))

    text(.009, .947, "Plan and reference", 9.2, "bold")
    text(.54, .947, "Delay saved (veh-h/h)", 9.2, "bold", align="center")
    text(.871, .947, "Mean and 95% CI", 9.2, "bold", align="center")
    rule(.895, 1, NAVY)
    for i, (label, reference, center, low, high, _) in enumerate(rows):
        y = 4 - i
        fy = .178 + .717 * (y + .5) / 5
        color = "#006d68" if low > 0 else ("#a34623" if high < 0 else "#133754")
        text(.009, fy + .026, label, 9.4, "bold")
        text(.009, fy - .031, "vs. " + reference, 8.55, "normal", MUTED)
        axes.errorbar([center], [y], xerr=[[center-low], [high-center]], color=color,
                      lw=1.9, capsize=3.5, capthick=1.25, marker="o", markersize=5.8, zorder=5)
        text(.87, fy + .026, signed(center), 9.9, "bold", color, "center")
        text(.87, fy - .031, f"[{signed(low)}, {signed(high)}]", 8.65, "normal", MUTED, "center")
        rule(.895 - (i + 1) * .717 / 5)
    text(.537, .032, "Positive values favor the first plan in each row.", 8.8, color=MUTED, align="center")
    output = ROOT / "build" / "paired-delay.png"
    output.parent.mkdir(exist_ok=True)
    fig.savefig(output, dpi=420, facecolor="white")
    plt.close(fig)
    print(output)


if __name__ == "__main__":
    main()
