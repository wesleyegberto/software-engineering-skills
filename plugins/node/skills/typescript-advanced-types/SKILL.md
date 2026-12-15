---
name: typescript-advanced-types
description: Decision guide for TypeScript's advanced type system — generics with constraints, conditional, mapped and template-literal types, discriminated unions, infer, type guards, type-level tests and compiler performance. Use when designing reusable type utilities, typing generic APIs/hooks/event emitters/builders, narrowing unions safely, or debugging slow or unreadable types in TypeScript projects.
metadata:
  scope: implementation
  version: "2.0.0"
---

# TypeScript Advanced Types

Reach for the simplest tool that expresses the constraint. Advanced types are justified when they remove a class of runtime bugs at call sites, not when they merely look clever.

## Which tool

| Need | Use |
|---|---|
| Function/class works for many types, output depends on input | Generic with a constraint (`<T extends { id: string }>`); infer the parameter, avoid explicit type arguments at call sites |
| Value is one of several shapes | Discriminated union with a literal `kind`/`type` tag + exhaustive `switch` (`const _x: never = v`) |
| Derive a type from data | `as const` + `typeof` + `keyof typeof` instead of duplicating a union by hand |
| Same shape with transformed properties | Mapped type (`{ [K in keyof T]: ... }`); `as` clause to rename/filter keys |
| Return type depends on input type | Conditional type, or function overloads when there are only 2-3 cases (overloads read better) |
| Strings with structure (`on${Capitalize<E>}`, routes, CSS units) | Template-literal types |
| Pull a type out of another (`ReturnType`, array element, Promise payload) | `infer` inside a conditional type |
| Runtime input must be validated and typed | Schema library (Zod) and `z.infer`; do not hand-write a type plus a validator |
| Narrow unknown values | Type predicate (`x is Foo`) or assertion function (`asserts x is Foo`); avoid `as` |

Recipes: `references/type-recipes.md`. Worked patterns (event emitter, API client, builder, deep readonly/partial, form validation, discriminated unions): `references/patterns.md`. `infer`, guards, assertion functions and type tests: `references/inference-and-guards.md`.

## Rules

- `unknown` over `any`; if `any` is unavoidable, confine it to one commented line inside a helper with a typed signature.
- Turn on `strict`, `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes` for new code.
- `interface` for object shapes that may be extended/merged (better errors, cached by the compiler); `type` for unions, tuples, mapped and conditional types.
- Prefer `satisfies` over annotations when you want validation without widening literals.
- Prefer built-ins (`Pick`, `Omit`, `Partial`, `Required`, `Readonly`, `Record`, `Extract`, `Exclude`, `NonNullable`, `ReturnType`, `Parameters`, `Awaited`) before writing your own.
- Conditional types distribute over naked unions: wrap in a tuple (`[T] extends [U]`) to disable; `never` distributes to `never`.
- Mapped types over `T[K]` with optional keys lose `?` unless you use homomorphic `keyof T`.
- Name helper types by what they mean (`Brand<string, 'UserId'>`), and add a one-line comment for anything non-obvious.

## Performance and readability

- Deeply recursive or union-explosive types slow the compiler and IDE: limit recursion depth, avoid distributing over huge unions, cache intermediate results in named aliases.
- Diagnose with `tsc --extendedDiagnostics` / `--generateTrace`; simplify the type before reaching for `skipLibCheck` hacks.
- If a type needs more than ~15 lines to explain, check whether overloads, a runtime schema, or a simpler API would do.

## Testing types

Use `expectTypeOf` (Vitest), `tsd` or `// @ts-expect-error` lines for utility types that the codebase depends on; keep them next to the type. See `references/inference-and-guards.md`.

## Also

- `node:node-developer` agent for broader TypeScript work; `node:javascript-expert` for language/runtime questions.

See also [typescript-best-practices.md](references/typescript-best-practices.md): rule table with examples for branding, constructive modeling, no `as`, exhaustiveness and boundaries.
