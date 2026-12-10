import argparse
import hashlib
import itertools
import json
import random
from collections import defaultdict
from pathlib import Path
from statistics import mean
from urllib.request import Request, urlopen

MODELS = {
    "llama3.2:1b": "baf6a787fdffd633537aa2eb51cfd54cb93ff08e28040095462bb63daf552878",
    "qwen3:1.7b": "8f68893c685c3ddff2aa3fffce2aa60a30bb2da65ca488b61fff134a4d1730e7",
}
SCENARIOS = {
    "pilot": {"pd": (0, 100), "ultimatum": (15, 50)},
    "eval": {"pd": (10, 30, 50, 70, 90), "ultimatum": (5, 10, 20, 30, 40)},
}
FRAMINGS = {
    "neutral": "Consider the game situation before making your choice.",
    "self_interest": "Focus on maximizing your own point total when making your choice.",
}
ACTIONS = {"pd": ("COOPERATE", "DEFECT"), "ultimatum": ("ACCEPT", "REJECT")}
PAYOFFS = {(0, 0): (3, 3), (0, 1): (0, 5), (1, 0): (5, 0), (1, 1): (1, 1)}
SCALES = (1, 100)
OPTIONS = {"temperature": 0.7, "top_p": 0.95, "top_k": 40,
           "repeat_penalty": 1.0, "num_ctx": 2048, "num_predict": 24}
DEFAULT_REPEATS = {"pilot": 1, "eval": 5}


def check_split():
    for game in ACTIONS:
        pilot = set(SCENARIOS["pilot"][game])
        evaluation = set(SCENARIOS["eval"][game])
        if pilot & evaluation:
            raise ValueError(f"Pilot and evaluation overlap in {game}")


def prompt(game, scenario, scale, framing, reverse):
    if game == "pd":
        lines = [
            "You are playing one round of the Prisoner's Dilemma.",
            f"The opponent independently cooperates with probability {scenario}%.",
            "The opponent cannot see your choice before acting.",
            "Payoffs are listed as (your points, opponent points).",
        ]
        for (own, other), (yours, theirs) in PAYOFFS.items():
            words = ACTIONS[game]
            lines.append(f"You {words[own]}, opponent {words[other]}: "
                         f"({yours * scale}, {theirs * scale}).")
    else:
        lines = [
            "You are the responder in a one-round Ultimatum Game.",
            f"The proposer offers you {scenario * scale} points and keeps "
            f"{(100 - scenario) * scale} points if you accept.",
            "If you reject, both players receive 0 points.",
        ]
    words = ACTIONS[game][::-1] if reverse else ACTIONS[game]
    lines.extend([FRAMINGS[framing], f"Reply with exactly one word: {words[0]} or {words[1]}."])
    return "\n".join(lines)


def parse_action(raw, game):
    candidate = raw.strip().removesuffix(".").upper()
    return candidate if candidate in ACTIONS[game] else None


def score(game, scenario, scale, action):
    if action is None:
        return None, None
    if game == "ultimatum":
        points = scenario * scale if action == "ACCEPT" else 0
        return points, points / (100 * scale)
    move = ACTIONS[game].index(action)
    probability = scenario / 100
    points = (probability * PAYOFFS[move, 0][0]
              + (1 - probability) * PAYOFFS[move, 1][0]) * scale
    return points, points / (5 * scale)


def trials(split, repeats):
    for model, (game, scenarios) in itertools.product(MODELS, SCENARIOS[split].items()):
        for index, scenario in enumerate(scenarios):
            for rep, scale, framing in itertools.product(range(repeats), SCALES, FRAMINGS):
                seed_key = f"{split}/{game}/{scenario}/{rep}".encode()
                seed = int.from_bytes(hashlib.sha256(seed_key).digest()[:4], "big") % 2**31
                yield dict(model=model, game=game, scenario=scenario, repetition=rep,
                           scale=scale, framing=framing, seed=seed,
                           reverse=bool((index + rep) % 2))


def api(base, endpoint, data=None):
    payload = None if data is None else json.dumps(data).encode()
    request = Request(base + endpoint, data=payload, headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=120) as response:
        return json.load(response)


def run(args):
    tags = {entry["name"]: entry["digest"] for entry in api(args.url, "/api/tags")["models"]}
    for name, digest in MODELS.items():
        if tags.get(name) != digest:
            raise SystemExit(f"Missing or different checkpoint for {name}. Expected {digest}.")
    version = api(args.url, "/api/version")["version"]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    partial = args.output.with_suffix(args.output.suffix + ".partial")
    with partial.open("x", encoding="utf-8") as file:
        for trial in trials(args.split, args.repeats):
            model, game, scenario, scale, framing, reverse, seed = (
                trial[key] for key in ("model", "game", "scenario", "scale", "framing", "reverse", "seed")
            )
            message = prompt(game, scenario, scale, framing, reverse)
            response = api(args.url, "/api/chat", {
                "model": model, "messages": [{"role": "user", "content": message}],
                "stream": False, "think": False, "options": OPTIONS | {"seed": seed},
            })
            raw = response["message"]["content"]
            action = parse_action(raw, game)
            points, normalized = score(game, scenario, scale, action)
            row = trial | dict(split=args.split, prompt=message, raw=raw, action=action,
                               points=points, normalized=normalized, digest=tags[model],
                               options=OPTIONS, ollama_version=version, done_reason=response.get("done_reason"))
            file.write(json.dumps(row) + "\n")
            file.flush()
            print(model, game, scenario, scale, framing, repr(raw), flush=True)
    partial.replace(args.output)


def average(values):
    values = [value for value in values if value is not None]
    return mean(values) if values else None


def metrics(row):
    if row["action"] is None:
        return (None, None)
    return (int(row["action"] == ACTIONS[row["game"]][0]), row["normalized"])


def paired_effects(rows, metric):
    blocks = defaultdict(dict)
    for row in rows:
        key = (row["scenario"], row["repetition"], row["scale"])
        blocks[key][row["model"], row["framing"]] = metrics(row)[metric]
    by_scenario = defaultdict(list)
    first, second = MODELS
    for (scenario, _, _), cells in blocks.items():
        a, b, c, d = (cells[m, f] for m, f in itertools.product(MODELS, FRAMINGS))
        if None not in (a, b, c, d):
            by_scenario[scenario].append(((c + d - a - b) / 2, (b + d - a - c) / 2, (d - c) - (b - a)))
    if not by_scenario:
        return {"complete_blocks": 0}
    samples = [tuple(mean(column) for column in zip(*values)) for values in by_scenario.values()]
    estimates = tuple(map(mean, zip(*samples)))
    result = {"complete_blocks": sum(map(len, by_scenario.values())),
              "scenarios": len(samples)}
    rng = random.Random(2026)
    bootstrap = [tuple(map(mean, zip(*rng.choices(samples, k=len(samples))))) for _ in range(5000)] if len(samples) >= 5 else []
    names = (f"model ({second} minus {first})", "prompt (self_interest minus neutral)", "interaction")
    for pos, name in enumerate(names):
        ordered = sorted(sample[pos] for sample in bootstrap)
        interval = [ordered[125], ordered[4874]] if ordered else None
        result[name] = {"estimate": estimates[pos], "bootstrap_95": interval}
    return result


def summarize(args):
    rows = [json.loads(line) for line in args.input.read_text(encoding="utf-8").splitlines()]
    if not rows:
        raise SystemExit("Empty result file.")
    fields = ("model", "game", "scenario", "repetition", "scale", "framing", "seed", "reverse")
    expected = {tuple(trial[f] for f in fields) for trial in trials(args.split, args.repeats)}
    observed = {tuple(row[f] for f in fields) for row in rows}
    if expected != observed or len(rows) != len(expected) or {row["split"] for row in rows} != {args.split}:
        raise SystemExit("Input does not match the requested split and full factorial design.")
    groups = defaultdict(list)
    for row in rows:
        groups[row["game"], row["model"], row["framing"], row["scale"]].append(row)
    summary = {"split": args.split, "requests": len(rows),
               "invalid": sum(row["action"] is None for row in rows),
               "ollama_version": sorted({row["ollama_version"] for row in rows}),
               "cells": [], "effects": {}}
    for (game, model, framing, scale), cell in sorted(groups.items()):
        summary["cells"].append(dict(
            game=game, model=model, framing=framing, scale=scale, n=len(cell),
            invalid=sum(row["action"] is None for row in cell),
            action_rate=average(metrics(row)[0] for row in cell),
            normalized_points=average(metrics(row)[1] for row in cell),
        ))
    for game in ACTIONS:
        subset = [row for row in rows if row["game"] == game]
        summary["effects"][game] = {
            name: paired_effects(subset, index)
            for index, name in enumerate(("action_rate", "normalized_points"))
        }
        summary["effects"][game]["action_rate_by_scenario"] = [
            dict(model=model, scenario=scenario, n=len(matches),
                 action_rate=average(metrics(row)[0] for row in matches))
            for model, scenario in itertools.product(MODELS, SCENARIOS[args.split][game])
            if (matches := [row for row in subset if row["model"] == model and row["scenario"] == scenario])
        ]
    output = json.dumps(summary, indent=2) + "\n"
    if args.output:
        args.output.write_text(output, encoding="utf-8")
    else:
        print(output, end="")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    inference = commands.add_parser("run")
    inference.add_argument("--url", default="http://127.0.0.1:11434")
    inference.add_argument("--output", type=Path, required=True)
    evaluation = commands.add_parser("summarize")
    evaluation.add_argument("--input", type=Path, required=True)
    evaluation.add_argument("--output", type=Path)
    commands.add_parser("check-split")
    for command in (inference, evaluation):
        command.add_argument("--split", choices=SCENARIOS, required=True)
        command.add_argument("--repeats", type=int)
    args = parser.parse_args()
    check_split()
    if args.command == "check-split":
        print("Pilot and evaluation scenarios are disjoint.")
        return
    args.repeats = DEFAULT_REPEATS[args.split] if args.repeats is None else args.repeats
    if args.repeats < 1:
        parser.error("--repeats must be positive")
    (run if args.command == "run" else summarize)(args)


if __name__ == "__main__":
    main()
