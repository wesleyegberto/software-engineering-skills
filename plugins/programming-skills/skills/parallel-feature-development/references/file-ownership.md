# File Ownership Decision Framework

How to assign file ownership when decomposing features for parallel development.

## Ownership Decision Process

### Step 1: Map All Files

List every file that needs to be created or modified for the feature.

### Step 2: Identify Natural Clusters

Group files by:

- Directory proximity (files in the same directory)
- Functional relationship (files that import each other)
- Layer membership (all UI files, all API files)

### Step 3: Assign Clusters to Owners

Each cluster becomes one agent's ownership boundary:

- No file appears in multiple clusters
- Each cluster is internally cohesive
- Cross-cluster dependencies are minimized

### Step 4: Define Interface Points

Where clusters interact, define:

- Shared type definitions (owned by orchestrator or a designated agent)
- API contracts (function signatures, request/response shapes)
- Event contracts (event names and payload shapes)

## Ownership by Project Type

### React/Next.js Frontend

```
agent-1: src/components/{feature}/   (UI components)
agent-2: src/hooks/{feature}/        (custom hooks, state)
agent-3: src/api/{feature}/          (API client, types)
shared:        src/types/{feature}.ts      (owned by orchestrator)
```

### Express/Fastify Backend

```
agent-1: src/routes/{feature}.ts, src/controllers/{feature}.ts
agent-2: src/services/{feature}.ts, src/validators/{feature}.ts
agent-3: src/models/{feature}.ts, src/repositories/{feature}.ts
shared:        src/types/{feature}.ts      (owned by orchestrator)
```

### Full-Stack (Next.js)

```
agent-1: app/{feature}/page.tsx, app/{feature}/components/
agent-2: app/api/{feature}/route.ts, lib/{feature}/
agent-3: tests/{feature}/
shared:        types/{feature}.ts          (owned by orchestrator)
```

### Python Django

```
agent-1: {app}/views.py, {app}/urls.py, {app}/forms.py
agent-2: {app}/models.py, {app}/serializers.py, {app}/managers.py
agent-3: {app}/tests/
shared:        {app}/types.py              (owned by orchestrator)
```

## Conflict Resolution

When two agents need to modify the same file:

1. **Preferred: Split the file** — Extract the shared concern into its own file
2. **If can't split: Designate one owner** — The other agent sends change requests
3. **Last resort: Sequential access** — Agent A finishes, then agent B takes over
4. **Never**: Let both modify the same file simultaneously

## Separate Before Serializing

When concurrent actors might write the same file, branch, key or object, first ask whether they need one shared object or are publishing independent facts. Default to giving each actor its own file, key, branch or state directory, and merge only where the state is read. Two workers writing their own field into one `state.json` is still shared mutable state.

Only when one shared write target is a real invariant, serialize access structurally: a lockfile, a single writer, sequential phases or compare-and-swap. Instructions are not concurrency control, and "we need a lock" is a smell to check first.
