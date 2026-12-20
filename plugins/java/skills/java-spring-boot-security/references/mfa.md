---
metadata:
  author: https://github.com/danvega/skills
---

# Multi-factor authentication - Spring Security 7 (Boot 4)

Load when a Boot 4 / Security 7 task involves MFA, 2FA, step-up authentication, one-time tokens (OTT), magic links or factor-based authorization. Do not use it for single-factor login, OAuth2/OIDC client or resource-server setup, or `@PreAuthorize` rules unrelated to factors.

**Baseline:** Spring Boot 4.0+, Spring Security 7.0+, Java 17+ (25 recommended).

Security 7 adds `@EnableMultiFactorAuthentication`: declare the required factors and Spring routes the user through any factor not yet satisfied before granting access. Do not hand-build session flags, custom filters or redirects for "step 1, then step 2".

## The idiom

**1. Declare required factors:**

```java
@Configuration
@EnableWebSecurity
@EnableMultiFactorAuthentication(authorities = {
        FactorGrantedAuthority.PASSWORD_AUTHORITY,
        FactorGrantedAuthority.OTT_AUTHORITY          // password + one-time token
})
public class SecurityConfig {

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .oneTimeTokenLogin(Customizer.withDefaults())   // the second factor
            .build();
    }
}
```

Spring tracks which `FactorGrantedAuthority` values the session has and redirects to complete the
missing one — you don't write that routing.

**2. Customize the OTT** (storage, delivery, lifetime) by implementing `OneTimeTokenService`. Check the method signatures against the Security version in the project; the example follows the shape of the upstream demo.

```java
@Component
public class CustomOneTimeTokenService implements OneTimeTokenService {
    private final Map<String, OneTimeToken> tokens = new ConcurrentHashMap<>();   // demo only, see Gotchas
    private final SecureRandom random = new SecureRandom();                       // never java.util.Random

    @Override
    public OneTimeToken generate(GenerateOneTimeTokenRequest request) {
        byte[] bytes = new byte[32];                                              // 256 bits of entropy
        random.nextBytes(bytes);
        String token = Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
        var ott = new DefaultOneTimeToken(token, request.getUsername(),
                Instant.now().plus(5, ChronoUnit.MINUTES));
        tokens.put(token, ott);
        // deliver the link by email/SMS here; never log or print the token
        return ott;
    }

    @Override
    public Authentication consume(ConsumeOneTimeTokenRequest request) {
        OneTimeToken token = tokens.remove(request.getToken());                   // single use
        if (token == null || token.getExpiresAt().isBefore(Instant.now()))
            throw new InvalidOneTimeTokenException("Invalid or expired token");
        return new OneTimeTokenAuthenticationToken(token.getUsername());
    }
}
```

## Gotchas

- The factor flow is **driven by the declared authorities** — a user with only `PASSWORD_AUTHORITY`
  is redirected to satisfy `OTT_AUTHORITY` before reaching protected resources. Don't re-implement
  that gate manually.
- `consume` must **remove/invalidate** the token (single-use) and check expiry — the example does
  both; a token left in the map is a replay risk.
- The in-memory `Map` token store is demo-only: back it with a real store (DB/Redis) with a TTL in production,
  and deliver the link by email/SMS rather than logging it.
- Keep the token high-entropy. A short numeric PIN (for example 5 digits, 100 thousand values) can be
  brute-forced; use it only for a code the user types, bound to the username, with a per-user attempt limit
  and a short lifetime, and never as a link token.
- Rate limit the token generation and the consumption endpoints.
- This is distinct from method authorization: factors gate authentication completion, not
  `@PreAuthorize` rules.

## References

- Demo: https://github.com/danvega/mfa
- Video: https://youtu.be/KmNAqlaKwjw · Blog: https://www.danvega.dev/blog/spring-security-7-multi-factor-authentication
- Docs: https://docs.spring.io/spring-security/reference/servlet/authentication/mfa.html
- OTT: https://docs.spring.io/spring-security/reference/servlet/authentication/onetimetoken.html
