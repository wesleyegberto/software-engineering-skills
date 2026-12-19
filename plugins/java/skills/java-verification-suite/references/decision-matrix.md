# Decision Matrix: Choosing the Right Verification Mix

Use this matrix during Phase 2 to select one or more verification layers for each target component, regardless of framework.

| Target Code | Primary Verification | Secondary Guardrail | What It Guarantees |
| :--- | :--- | :--- | :--- |
| **Controller / JAX-RS Resource** | Integration (`MockMvc` or `REST Assured` + real DB) | `ArchUnit` | JSON (de)serialization, `@Valid` enforcement, HTTP status codes (200/400/404/409), exception mapping |
| **Repository / DAO / Custom Query** | Integration (Testcontainers / Dev Services real DB) | `ArchUnit` | Valid SQL/JPQL, constraints, indexes, `tenant_id` filtering, transaction behavior |
| **DTO / Mapper / Converter** | Integration flow (`Endpoint -> DB`) | `NullAway` / immutable `record` | Field mapping accuracy, no accidental `null` propagation, API contract integrity |
| **Simple CRUD Service / Bean / EJB** | Integration with real DB | Real object fixtures | End-to-end persistence and wiring without brittle mock chains |
| **Complex Pure Business Rule** | Unit (`JUnit 5`) + Property-Based (`jqwik`) | Immutable `record` Value Objects | Edge cases, algebraic invariants (conservation, non-negativity), invalid state transitions |
| **Multi-layer / Multi-tenant Rules** | `ArchUnit` | Build failure | Layer isolation, no `@Entity` leaked in API, `@Valid` on mutating endpoints |

## Key Rule

Never run `jqwik` (hundreds/thousands of generated inputs) inside framework/container-booting tests (`@SpringBootTest`, `@QuarkusTest`, Arquillian, or Testcontainers). Keep property tests fast and pure in memory; keep integration tests small and representative (happy path + key error cases).
