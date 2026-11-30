## Engineering investigations in Build mode

- Start with the requested outcome and observable acceptance criteria.
  When a run fails, preserve its exact input, configuration, output and
  first failure. Read the relevant agent-context notes before repeating
  an experiment.
- State plausible causes and what observation would distinguish them.
  Run the cheapest decisive experiment first. Use its result to choose
  the next action. If repeated edits produce the same failure, reconsider
  the underlying approach.
- Within the task scope, you may change the skill, implementation, model
  choice, data contract or division of responsibilities when the evidence
  supports it. Diagnose cross-service defects at the interface and fix
  them in the repository that owns the behavior.
- Verify the correction on the original failure, a nearby incorrect case
  that must still be rejected, and a different valid case. Then exercise
  the normal public entry point and inspect the actual output.
- Respect the production job's retry budget. When a job withholds, use
  its evidence to continue the engineering investigation. Keep acceptance
  criteria fixed during scored runs and preserve first-attempt outcomes.
- Follow queued jobs through completion and review. Continue until the
  agreed outcome is demonstrated or a specific blocker prevents progress.
  Record the hypothesis, experiment, result and decision concisely in
  agent-context/, newest first. Test, commit and push each coherent change.
