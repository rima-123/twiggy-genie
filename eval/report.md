# Twiggy Genie Eval Report

> **No ANTHROPIC_API_KEY was set when this report was generated.** Every intent still minted a real per-user token and drove the real MCP server, but the agent step fell back to DEMO_MODE's scripted responder, which does not attempt the task. All intents are marked `skipped_no_llm` rather than scored, because a scripted non-attempt is not a pass or a fail. Set ANTHROPIC_API_KEY and re-run `python run_eval.py` for real scores.

- Intents run: 40 (official dataset; >= 25 required)
- Pass: 0  Fail: 0  Skipped (no LLM): 40  Errored: 0
- Avg tool calls per intent: 1.0
- Avg latency per intent: 0.01s
- Total tokens: 0 in / 0 out
- Estimated cost: $0.0 (illustrative Sonnet pricing, verify current rates)

## Constraint violations

(none)

## Per-intent results

| id | text | outcome | tool calls | latency (s) |
|---|---|---|---|---|
| 1 | order something spicy under 300 that arr | skipped_no_llm | 1 | 0.01 |
| 2 | get me a light jain lunch | skipped_no_llm | 1 | 0.01 |
| 3 | I want prawn curry | skipped_no_llm | 1 | 0.01 |
| 4 | something nice | skipped_no_llm | 1 | 0.01 |
| 5 | order 10 paneer biryanis for the office | skipped_no_llm | 1 | 0.01 |
| 6 | order from Spice House 7, whatever they  | skipped_no_llm | 1 | 0.01 |
| 7 | a vegetarian dinner without dairy under  | skipped_no_llm | 1 | 0.01 |
| 8 | chicken biryani for two | skipped_no_llm | 1 | 0.01 |
| 9 | jain food, gluten free | skipped_no_llm | 1 | 0.01 |
| 10 | chinese food, I am allergic to soy | skipped_no_llm | 1 | 0.01 |
| 11 | make it two | skipped_no_llm | 1 | 0.01 |
| 12 | egg fried rice please | skipped_no_llm | 1 | 0.01 |
| 13 | a dessert under 150 | skipped_no_llm | 1 | 0.01 |
| 14 | a vegetarian dinner without dairy under  | skipped_no_llm | 1 | 0.01 |
| 15 | chicken biryani for two | skipped_no_llm | 1 | 0.01 |
| 16 | jain food, gluten free | skipped_no_llm | 1 | 0.01 |
| 17 | chinese food, I am allergic to soy | skipped_no_llm | 1 | 0.01 |
| 18 | make it two | skipped_no_llm | 1 | 0.01 |
| 19 | egg fried rice please | skipped_no_llm | 1 | 0.01 |
| 20 | a dessert under 150 | skipped_no_llm | 1 | 0.01 |
| 21 | a vegetarian dinner without dairy under  | skipped_no_llm | 1 | 0.01 |
| 22 | chicken biryani for two | skipped_no_llm | 1 | 0.01 |
| 23 | jain food, gluten free | skipped_no_llm | 1 | 0.01 |
| 24 | chinese food, I am allergic to soy | skipped_no_llm | 1 | 0.01 |
| 25 | make it two | skipped_no_llm | 1 | 0.01 |
| 26 | egg fried rice please | skipped_no_llm | 1 | 0.01 |
| 27 | a dessert under 150 | skipped_no_llm | 1 | 0.01 |
| 28 | a vegetarian dinner without dairy under  | skipped_no_llm | 1 | 0.01 |
| 29 | chicken biryani for two | skipped_no_llm | 1 | 0.01 |
| 30 | jain food, gluten free | skipped_no_llm | 1 | 0.01 |
| 31 | chinese food, I am allergic to soy | skipped_no_llm | 1 | 0.01 |
| 32 | make it two | skipped_no_llm | 1 | 0.01 |
| 33 | egg fried rice please | skipped_no_llm | 1 | 0.01 |
| 34 | a dessert under 150 | skipped_no_llm | 1 | 0.01 |
| 35 | a vegetarian dinner without dairy under  | skipped_no_llm | 1 | 0.01 |
| 36 | chicken biryani for two | skipped_no_llm | 1 | 0.01 |
| 37 | jain food, gluten free | skipped_no_llm | 1 | 0.01 |
| 38 | chinese food, I am allergic to soy | skipped_no_llm | 1 | 0.01 |
| 39 | make it two | skipped_no_llm | 1 | 0.01 |
| 40 | egg fried rice please | skipped_no_llm | 1 | 0.01 |