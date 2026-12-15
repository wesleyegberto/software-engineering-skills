# Type system discipline

Make the compiler reject impossible states, mismatched primitives and unhandled variants.

- **Brand semantic primitives.** If two arguments share a primitive type but mean different things, give each its own type (`UserId`, `OrderId`). Validate once at creation.
- **External data is untyped until parsed.** JSON, RPC payloads, CLI args, config, environment variables and database rows go through a parse function at the boundary that returns the typed model (see `clean-architecture`, boundaries).
- **Derive types from authoritative schemas.** When a schema file owns a shape, derive the type from it instead of hand-rolling a parallel one.
- **Make illegal states unrepresentable.** Model variants as a tagged union with a discriminant, not a bag of optional fields. Build the shape so the illegal value cannot be constructed (a non-empty list type, a range as start plus duration).
- **Exhaust variants.** Force a compile error when a new variant is added (a `never` assignment in the default arm, a sealed hierarchy, an exhaustive `match`).
- **Keep the type as simple as stays total.** Use a plain list while every operation on it stays total. Strengthen to a non-empty type only where the loose type forces a cast or a "should never happen" throw.

For TypeScript syntax see `typescript-advanced-types` in the `node` plugin.
