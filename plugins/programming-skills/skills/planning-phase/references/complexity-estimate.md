# Complexity estimate

Detail for `planning-phase` step 7.

Count tasks per layer: frontend + backend + database + tests + docs. Tiers as a sanity check:

| Tier | Typical scope | Tasks |
|------|---------------|-------|
| Simple | Single-entity CRUD, no integrations, basic UI | 15 to 20 |
| Medium | 2 to 3 related entities, 1 to 2 external integrations, standard UI | 20 to 30 |
| Complex | 3+ entities with many-to-many, several integrations, custom UI | 30 to 40 |

Adjust upward: migration +2 each, external integration +3 each, authn/authz +5, file upload +3, real-time (WebSocket/SSE) +5. Adjust downward for reuse found in the code reuse search.

Above 40 tasks: the scope is too big. Split it, drop nice-to-haves, or check whether some entities already exist. Compare the estimate with the final task count to calibrate.
