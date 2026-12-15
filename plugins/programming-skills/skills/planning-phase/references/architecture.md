# Architecture decisions

Detail for `planning-phase` step 3.

Per layer touched, name the concrete elements. Vague vs concrete:

```
Bad:  Architecture: we will have a backend and a frontend.

Good: Backend (Spring Boot, layered):
        - Entity: Enrollment (new), Student (extend: add status)
        - Service: EnrollmentService (create, cancel; @Transactional at service level)
        - Controller: POST /api/v1/enrollments, DELETE /api/v1/enrollments/{id}
        - Reuses: StudentValidator (extend), PageResponse (as is)
      Frontend (Next.js App Router):
        - Page: /dashboard/enrollments; components EnrollmentList, EnrollButton
        - Hook: useEnrollments (wraps the existing apiClient)
```

Rules of thumb: follow the pattern the project already uses; add a new pattern only with a stated reason; each layer depends only on the one below; keep transaction boundaries and error handling explicit; prefer deep modules (small stable interface hiding complexity).

## Sketch before you code

Trace every system the change touches, then sketch two shapes (types, signatures, module boundaries) and pick the one where each piece of state has one owner, each task has one way to do it, and callers need to know least. For a contested design, see `fan-out-patterns` (competing candidates).
