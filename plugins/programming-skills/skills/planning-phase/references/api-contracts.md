# API contracts

Detail for `planning-phase` step 5.

Skip for deliveries with no API. Per endpoint (or message/topic) define:

- **Route and method** following the project's style and versioning (`/api/v1/...`).
- **Request schema** with validation: required/optional, types, lengths, ranges, formats.
- **Response schema** per success status (201 for create, 200 for read, 204 for delete).
- **Errors:** status, when it happens and the error body. Use the project's format; if none, RFC 7807 Problem Details:
  ```json
  { "type": "/errors/validation-error", "title": "Validation Failed", "status": 400,
    "detail": "email must be a valid address", "instance": "/api/v1/students" }
  ```
- **Auth:** who may call it (role, scope, ownership check).
- **Pagination, filtering, sorting** for collections; **idempotency** (key or natural) for non-safe operations that clients may retry; **concurrency** (ETag/version) if updates can race.

Example (incomplete vs complete):

```
Bad:  POST /api/users - create user

Good: POST /api/v1/users            (role ADMIN)
      Request:  { "email": "string, required, valid email, max 255",
                  "name":  "string, required, 2-100 chars",
                  "age":   "integer, optional, 13-120" }
      201:      { "id": "long", "email": "string", "name": "string",
                  "age": "integer|null", "createdAt": "ISO-8601" }
      Errors:   400 validation (field list), 401 unauthenticated,
                403 not ADMIN, 409 email already exists
```

Check the contract against the existing OpenAPI/endpoints for naming and error-shape consistency.
