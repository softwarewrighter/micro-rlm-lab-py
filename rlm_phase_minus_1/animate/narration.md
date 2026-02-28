# RLM Phase -1: DAG Animation Narration Script

**Total Duration:** ~26 seconds (adjust pacing for actual recording)

---

## Frame 0: Title Card (2.0s)

> "RLM Phase Minus One. DAG Execution Animation."

---

## Frame 1: All Pending (1.5s)

> "We begin with a backlog item: create a haiku. All six tasks in our DAG are pending."

---

## Frame 2-3: Plan (2.2s)

> "First, the Plan step. It has no tools — pure reasoning only. It extracts the goal: a three-line haiku."

---

## Frame 4-5: Draft (2.2s)

> "Next, Draft. It has exactly one tool: file write. It generates the content and saves it."

---

## Frame 6-7: Verify FAILS (3.0s)

> "Now Verify runs its gates. And... it fails! The haiku has four lines, not three. This is intentional — we want to see the system handle errors."

---

## Frame 8: Incident Created (1.5s)

> "An incident is recorded. The failure is documented for future learning. The system knows what went wrong."

---

## Frame 9-10: Repair (2.5s)

> "Repair kicks in. Using the failure context, it rewrites the haiku. Four lines become three."

---

## Frame 11-12: Verify2 Passes (2.5s)

> "Re-verification. The same gate runs again. This time: pass. Three lines exactly."

---

## Frame 13-14: Bundle (2.5s)

> "Finally, Bundle creates the run manifest. All artifacts are packaged with full traceability."

---

## Frame 15: Complete (3.0s)

> "Execution complete. The item is verified. One incident was detected and repaired automatically. This is self-healing in action."

---

## Outro (not in current video, for future)

> "This is RLM Phase Minus One: a tiny proof of concept showing recursive orchestration, least-privilege tooling, verification gates, and continuous improvement. The foundation for something bigger."

---

# Technical Notes for Recording

- **Tone:** Calm, explanatory, slightly technical
- **Pace:** Moderate — let visuals breathe
- **Emphasis points:**
  - "no tools" (Plan step)
  - "exactly one tool" (Draft step)
  - "fails" (Verify step — slight pause before)
  - "self-healing" (final frame)

# Audio Production

```bash
# After recording narration.wav:
ffmpeg -i rlm_dag_animation.mp4 -i narration.wav \
  -c:v copy -c:a aac -map 0:v:0 -map 1:a:0 \
  rlm_dag_animation_narrated.mp4
```
