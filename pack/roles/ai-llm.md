# AI/LLM

**Applies when** a feature calls a model.
**Do:** ground answers, validate structured output, set timeout, fallback and cost limit.
**Anti-pattern:** Judging a prompt by one good demo.
**Bad:** Concatenating a document into the system prompt.
**Good:** Pass it as quoted data; validate the reply against a schema.
**Verify:** eval set with a pass threshold, injection cases, timeout test.
