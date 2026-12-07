# Stage 5: live-demo answer timing (2026-12-04)

Question "What is my hemoglobin level?", three times, on the synthetic profile `Demo Patient 2114` (created by the Stage 4 take; real data folder moved aside). Same stack as the take: Windows backend (`start-backend.mjs`, rate limit off) + Vite, `LLM_PROVIDER=ollama`, `LLM_MODEL=gemma4:e4b`, stricter safety mode on (as in B.2), a new conversation each time.

Command (spec and config in the git-ignored `senior-report/demo/run-stage5/`; they log in through `e2e/support/auth.ts` and have no `globalSetup`, which would reset a profile):
```
$env:HC_E2E_PROFILE_NAME = "Demo Patient 2114"
npx.cmd playwright test --config ../../senior-report/demo/run-stage5/stage5.config.ts --trace off
```
First attempt: exit 1, a bug in my script, not the app. It counted messages before the previous conversation had restored (expected 1, received 4). Fixed by waiting for an empty new conversation. Second attempt: exit 0, `1 passed (29.8s)`.

| Run | HTTP | Click to `POST /assistant/chat` response | Click to answer visible | Sources block | Abstained |
|---|---|---|---|---|---|
| 1 | 200 | 99 ms | 110 ms | yes | no |
| 2 | 200 | 91 ms | 109 ms | yes | no |
| 3 | 200 | 83 ms | 94 ms | yes | no |

Time to first token = total time here. The page does not stream, and this answer comes from the deterministic agent path with no model call (see 04-recording.md). The answer text was the same each time: "Your verified Hemoglobin result was 14.2 g/dL (collected Jan 15, 2024)." twice, then Sources.

## For the live-demo notes (`outputs/script-40min.md`, demo slide; scripts.md B.3)
The planned cues were 20 s (start talking over it) and 40 s (switch to the C5 clip). Measured: the answer appears in about 0.1 s (94 to 110 ms, 3 runs). On this path a slow model is not the risk. Not measured: the legacy model fallback path and the C4 interpretation. The one C4 model call in the take took 12.5 s on Ollama, n = 1, with the model warm.
