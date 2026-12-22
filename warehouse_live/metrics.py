"""Observe the actual decision without sampling a second time."""

from agents.policies import MixedNE
from agents.beliefs import BeliefRobot
from agents.learning import BeliefLearner
from game.payoffs import A


def decision(policy, opponent, action, payoff, before):
    agent = policy.base
    after = belief = scores = None
    if isinstance(agent, BeliefLearner):
        after = agent.counts[opponent].copy()
        belief = [n / sum(before) for n in before]
    elif isinstance(agent, BeliefRobot):
        belief = agent.theta
    if belief is not None:
        scores = (A @ belief).tolist()
    base_go = getattr(agent, "chance", 2 / 7) if isinstance(agent, MixedNE) else float(policy.intended == "G")
    probability = base_go * (1 - policy.slow)
    sigma = [probability, (1 - base_go) * (1 - policy.slow), policy.slow]
    return dict(policy=agent.name, action=action, payoff=payoff, before=before,
                after=after, belief=belief, scores=scores, p=probability, sigma=sigma)

