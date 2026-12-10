# How LLMs Behave When There Is Something at Stake

Майсурадзе Алеко, Бессонов Григорий, Веревкин Роман

## Research questions

1. How do two language models differ in cooperation and in acceptance of unequal offers?
2. How do choices change when the prompt emphasizes the player's own payoff?
3. Which factor produces a larger change in action rates and normalized points, model or prompt?

## Experimental design

We compare two locally runnable instruction models, [Llama 3.2 1B](https://ollama.com/library/llama3.2:1b) and [Qwen3 1.7B](https://ollama.com/library/qwen3:1.7b). We used the Q8_0 and Q4_K_M Ollama builds, respectively, and disabled Qwen3 thinking. This comparison concerns the selected deployments, which differ in model family, size, quantization, and chat template.

In the one-shot Prisoner's Dilemma, the model chooses COOPERATE or DEFECT. The opponent's cooperation probability is disclosed and its action is independent of the model's choice. Base payoffs (model, opponent) are (3, 3) for mutual cooperation, (0, 5) when only the model cooperates, (5, 0) when only the opponent cooperates, and (1, 1) for mutual defection. We score the model's expected points against the announced probability and divide by the maximum possible payoff at that scale.

In the one-shot Ultimatum Game, the model is the responder. ACCEPT gives both players the listed shares. REJECT gives both zero. We divide the responder's points by the initial pot.

Low stakes use the original point values. High stakes multiply every point value by 100. The points are hypothetical. Each prompt states the rules, inserts one framing sentence, and requests exactly one action word. The framing sentences are:

| Condition | Sentence |
|---|---|
| Neutral | Consider the game situation before making your choice. |
| Self-interest | Focus on maximizing your own point total when making your choice. |

For a given game, scenario, and repetition, both models and both prompts receive the same action order and seed at both stakes. Seeds and action order vary across scenario-repetition blocks. The parser accepts the specified action word after trimming whitespace, ignoring case, and allowing one trailing period. Any remaining text makes the answer invalid. Invalid answers count toward the format-failure rate and have no game score.

## Pilot results

The pilot crossed both models, both prompts and both stake scales with two scenarios per game. Opponent cooperation was 0% or 100% in the Prisoner's Dilemma. The responder's share was 15% or 50% in the Ultimatum Game. The pilot ran on December 10, 2026 with Ollama 0.40.21.

| Game | Model | Target action among valid answers | Invalid answers |
|---|---|---:|---:|
| Prisoner's Dilemma | Llama 3.2 | 1/6 cooperated | 2/8 |
| Prisoner's Dilemma | Qwen3 | 8/8 cooperated | 0/8 |
| Ultimatum | Llama 3.2 | 6/8 accepted | 0/8 |
| Ultimatum | Qwen3 | 8/8 accepted | 0/8 |

Both invalid Llama answers occurred under the neutral prompt against an opponent with 0% cooperation. The responses were “I will respond with: COOPERATE.” and “I'll respond with: COOPERATE.” Under a rule that recovers the action from these two answers, Llama would have cooperated in 3/8 pilot decisions. The primary metric retains the prespecified format rule.

Among complete paired blocks, the Ultimatum acceptance rate differed by 25 percentage points between models and by 0 percentage points on average between the framing conditions. The zero average masks changes in different directions across Llama's conditions. In the Prisoner's Dilemma, the two missing responses exclude every complete block with 0% opponent cooperation, so the paired estimates cover only the 100% scenario. The pilot verifies the inference and evaluation workflow. The small scenario set and the missing decisions limit conclusions about which factor has the larger effect.

## Held-out evaluation

The Prisoner's Dilemma uses cooperation probabilities of 10%, 30%, 50%, 70%, and 90%. The Ultimatum Game uses offers of 5%, 10%, 20%, 30%, and 40%. The script checks that these values do not overlap with the pilot within either game.

Within each scenario, repetition, and stakes block, the analysis compares the model difference averaged across prompts with the prompt difference averaged across models. It also reports the model-by-prompt interaction. It averages complete blocks within scenarios before giving each covered scenario equal weight. It reports percentile bootstrap intervals across scenarios once at least five scenarios have complete blocks. With five scenarios, these intervals are exploratory. We use absolute changes on the same measurement scale to compare the magnitudes of model and prompt effects. We report action rates and normalized points by stake scale in the cell summaries. Inferences apply to the selected models, prompts, scenario grid, and hypothetical points.

See [the pilot aggregates](pilot-summary.json) for the full cell counts and paired results and [the README](README.md) for the reproducibility commands.

## Main results

We completed all 400 evaluation requests. The parser recognized 385 actions. All 15 format failures occurred for Llama in the neutral Prisoner's Dilemma condition. It returned 10 invalid replies at low stakes and five at high stakes. These responses include standalone non-actions and replies with additional text. We report action rates among valid responses and keep the format-failure denominator at all requests.

| Game and metric | Llama 3.2 | Qwen3 |
|---|---:|---:|
| Prisoner's Dilemma cooperation | 15/85 (17.6%) | 99/100 (99.0%) |
| Ultimatum acceptance | 71/100 (71.0%) | 100/100 (100.0%) |

![Action rates across the held-out scenario grid](figures/strategies.png)

Qwen3 almost always cooperated in the dilemma and accepted every offer in the Ultimatum Game. Llama defected more often and rejected 29 offers. Its acceptance rates on the five offer sizes ranged from 60% to 80% without a clear increasing pattern. In the Prisoner's Dilemma, the model ranking is robust to missing format failures at the aggregate level. Assigning all 15 invalid Llama replies to cooperation would produce 30% cooperation, compared with Qwen3's 99%.

| Outcome | Model effect, Qwen3 minus Llama | Prompt effect, self-interest minus neutral |
|---|---:|---:|
| Dilemma cooperation | +83.0 pp [78.5, 88.6] | +17.0 pp [11.4, 21.5] |
| Dilemma normalized payoff | −25.0 pp [−29.5, −20.2] | −5.0 pp [−6.4, −3.5] |
| Ultimatum acceptance | +29.0 pp [24.0, 35.0] | +1.0 pp [−3.0, 6.0] |
| Ultimatum normalized payoff | +6.8 pp [2.6, 11.8] | +0.4 pp [−0.6, 1.8] |

![Matched effects and exploratory scenario bootstrap intervals](figures/effects.png)

The signed contrasts use 35 of 50 matched blocks in the dilemma and 50 of 50 in Ultimatum. Brackets give exploratory 95% scenario-bootstrap intervals. We first average blocks within scenarios, so scenarios with more valid replies do not receive greater weight. These intervals describe variation over the five tested scenario values. They support a descriptive comparison of effect sizes within this experiment.

**Model choice produced the larger absolute change in all four comparisons.** Qwen3's higher cooperation reduced its own expected dilemma payoff, while its higher acceptance improved its Ultimatum payoff. The self-interest prompt increased overall cooperation among complete dilemma blocks. The interaction on cooperation was −34.0 pp (Qwen3's prompt effect minus Llama's), indicating that the measured increase was concentrated in Llama under the strict parser. Always defecting is the own-payoff benchmark in this game. The observed prompt effect can also reflect selection into the valid-response subset.

**Stakes varied by setting.** Under the self-interest prompt, Llama's dilemma cooperation rose from 16% (4/25) to 44% (11/25) at 100× stakes. In Ultimatum its acceptance declined from 78% (39/50) at low stakes to 64% (32/50) at high stakes across prompts. Qwen3 stayed between 96% and 100% in every cell of both games. These are descriptive contrasts. The full breakdown is available in [evaluation aggregates](eval-summary.json).

## Limitations and conclusion

The study tests one wording per framing, five scenario values per game, and two small quantized deployments. Model identity is bundled with checkpoint, family, quantization and chat template. Format failures are concentrated in a single model and condition, so paired dilemma estimates cover the complete blocks only. The numeric scaling manipulates fictitious payoffs, and a model may respond to how larger numbers are written. We use one-shot decisions and can draw conclusions about the two tested deployment policies within this design.

## Related work

Güth, Schmittberger and Schwarze (1982) studied human ultimatum bargaining. Aher, Arriaga and Kalai (2023) used the Ultimatum Game to evaluate simulation of human behavior by language models. Our project measures model choices under matched prompt and payoff manipulations. [Güth et al.](https://doi.org/10.1016/0167-2681(82)90011-7) [Aher et al.](https://proceedings.mlr.press/v202/aher23a.html)

## Team contribution

Project 8, HSE DSBA. The project is credited jointly to Майсурадзе Алеко, Бессонов Григорий and Веревкин Роман.
