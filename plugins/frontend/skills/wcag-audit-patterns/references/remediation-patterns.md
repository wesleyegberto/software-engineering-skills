# Remediation patterns and automation snippets

## axe-core in Playwright (CI gate)

```ts
import AxeBuilder from '@axe-core/playwright'

test('no WCAG A/AA violations', async ({ page }) => {
  await page.goto('/')
  const results = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'])
    .analyze()
  expect(results.violations).toEqual([])
})
```

Run it per route AND per state (modal open, error shown, menu expanded): scanning the initial page misses most failures. Automation catches roughly 30-50% of issues; the rest needs the manual checklist and a screen reader pass (`frontend-screen-reader-testing`).

```bash
npx @axe-core/cli https://example.com
npx pa11y https://example.com
lighthouse https://example.com --only-categories=accessibility
```

## Fix: missing form label

```html
<!-- Bad: placeholder is not a label -->
<input type="email" placeholder="Email">
<!-- Good -->
<label for="email">Email</label>
<input id="email" type="email" autocomplete="email" aria-describedby="email-err" aria-invalid="true">
<p id="email-err">Enter an address like name@example.com</p>
<!-- Icon-only control -->
<button type="button" aria-label="Close dialog"><svg aria-hidden="true">...</svg></button>
```

## Fix: contrast

Adjust the token, not the instance: derive a darker text variant (e.g. `#767676` is the lightest grey passing 4.5:1 on white). Check hover, focus, disabled-looking and placeholder states, and text over images (add a scrim). Verify with the DevTools contrast picker or `axe`.

## Fix: keyboard and focus

```css
:focus-visible { outline: 3px solid #1a56db; outline-offset: 2px; }  /* never `outline: none` without a replacement */
html { scroll-padding-top: 5rem; }                                      /* 2.4.11: sticky header must not hide focus */
```

- Replace `div onClick` with `<button>`/`<a href>`; if impossible: `role`, `tabindex="0"`, Enter + Space handlers.
- Skip link: first focusable element, `<a href="#main">Skip to content</a>`, target `<main id="main" tabindex="-1">`.
- Modal: focus first control on open, trap Tab, Esc closes, restore focus to opener (prefer native `<dialog>`).
- SPA route change: update `document.title`, move focus to the new `h1`, announce in a live region.

## Fix: status messages (4.1.3)

Render the live region container on page load, then change its text; inserting a region and its content at the same time is often not announced.

```html
<div role="status" aria-live="polite" id="status"></div>   <!-- errors: role="alert" -->
```
