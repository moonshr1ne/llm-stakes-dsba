"""Regenerate report figures from the aggregate evaluation JSON."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("eval-summary.json"))
    parser.add_argument("--output-dir", type=Path, default=Path("figures"))
    args = parser.parse_args()
    effects = json.loads(args.input.read_text(encoding="utf-8"))["effects"]
    args.output_dir.mkdir(parents=True, exist_ok=True)
    colors = {"llama3.2:1b": "#295B80", "qwen3:1.7b": "#A44926"}
    titles = {"pd": ("Prisoner's Dilemma", "Opponent cooperation probability", "Cooperation rate"),
              "ultimatum": ("Ultimatum Game", "Offer to responder (% of pot)", "Acceptance rate")}
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), layout="constrained", sharey=True)
    for (game, (title, xlabel, ylabel)), ax in zip(titles.items(), axes):
        for model, color in colors.items():
            rows = [r for r in effects[game]["action_rate_by_scenario"] if r["model"] == model]
            ax.plot([r["scenario"] for r in rows], [r["action_rate"] * 100 for r in rows],
                    marker="o", label=model, color=color)
        ax.set(title=title, xlabel=xlabel, ylabel=ylabel + " (%)", ylim=(0, 105))
        ax.grid(axis="y", alpha=0.25)
    axes[0].legend(loc="center left")
    fig.savefig(args.output_dir / "strategies.png", dpi=180)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8), layout="constrained")
    for metric, ax in zip(("action_rate", "normalized_points"), axes):
        for idx, (game, (title, _, _)) in enumerate(titles.items()):
            pairs = list(effects[game][metric].items())[2:4]
            for j, (name, row) in enumerate(pairs):
                estimate = row["estimate"] * 100
                lo, hi = [n * 100 for n in row["bootstrap_95"]]
                ax.errorbar(estimate, idx * 2 + j, xerr=[[estimate - lo], [hi - estimate]],
                            fmt="o", color=("#295B80", "#A44926")[j], capsize=4)
        ax.axvline(0, color="#666666", linewidth=1)
        ax.set(yticks=range(4), yticklabels=["Dilemma: model", "Dilemma: prompt",
                 "Ultimatum: model", "Ultimatum: prompt"],
               xlabel="Percentage-point change",
               title="Choice rate" if metric == "action_rate" else "Normalized payoff")
        ax.invert_yaxis()
        ax.grid(axis="x", alpha=0.25)
    fig.savefig(args.output_dir / "effects.png", dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    main()
