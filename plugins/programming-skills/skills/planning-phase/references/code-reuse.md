# Code reuse search

Detail for `planning-phase` step 2.

Search before designing. Patterns (use the project's language):

- **Similar features:** keywords of the feature and its synonyms (`auth|login|session`, `payment|checkout|order`).
- **Utilities and validators:** `*Validator`, `*Helper`, `*Util`, formatting/parsing functions.
- **Data models to extend:** existing entity/model with the same noun.
- **UI pieces:** components, hooks and forms with the same purpose.
- **API patterns:** an existing endpoint of the same kind (pagination, filters, error mapping).

Record each find as `path` + strategy (use as is / extend / copy the pattern) + a one-line reason. A mature codebase usually yields 5 to 15 finds; far fewer means the search was too narrow.
