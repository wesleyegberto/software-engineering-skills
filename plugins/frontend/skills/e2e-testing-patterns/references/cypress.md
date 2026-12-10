# Cypress patterns

Load when the project uses Cypress (check `cypress.config.*`); for Playwright use `node:playwright-expert`.

## Config essentials

```ts
export default defineConfig({
  e2e: {
    baseUrl: 'http://localhost:3000',
    video: false,
    screenshotOnRunFailure: true,
    defaultCommandTimeout: 10000,
  },
})
```

## Log in through the API, not the UI

Drive the login UI in one dedicated spec; everywhere else cache a session:

```ts
Cypress.Commands.add('login', (email: string, password: string) => {
  cy.session([email, password], () => {
    cy.request('POST', '/api/login', { email, password })   // sets the cookie
  })
})
```

`cy.session` caches cookies/storage across specs. Seed data with `cy.request` (or a task), never through the UI.

## Typed custom commands

```ts
declare global { namespace Cypress { interface Chainable { login(email: string, password: string): Chainable<void> } } }
```

Prefer `cy.findByRole`/`findByLabelText` (Testing Library) or `data-cy`/`data-testid` over class/structure selectors.

## Network control

```ts
cy.intercept('GET', '/api/users', { statusCode: 200, body: [{ id: 1, name: 'John' }] }).as('getUsers')
cy.visit('/users'); cy.wait('@getUsers')                                   // wait on the alias, never cy.wait(3000)
cy.intercept('GET', '/api/data', (req) => req.reply((res) => { res.delay(3000); res.send() }))   // slow network
cy.intercept('POST', '/api/orders', { statusCode: 500 })                    // error path
```

## Pitfalls

- Cypress retries only the LAST command in a chain plus its assertion; do not store elements in variables and reuse them.
- No `async/await` on Cypress commands; chain with `.then`.
- One origin per test unless `cy.origin` is used (SSO redirects).
- Assert absence with `should('not.exist')`, not `not.be.visible`, for removed elements.
