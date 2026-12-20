---
metadata:
  author: https://github.com/Jeffallan
---

# Security implementation catalog - Spring Security 6/7

Code for the rules in `SKILL.md`. Rules and the release checklist live there; this file only shows the parts that are easy to get wrong. Boot 3.x ships Spring Security 6, Boot 4 ships Spring Security 7; the examples work on both unless a section says otherwise.

## Contents

1. Choosing the authentication approach
2. Security filter chain (stateless API)
3. OAuth2 resource server (JWT)
4. Self-issued JWT (alternative)
5. CORS
6. Method security
7. Reactive (WebFlux)
8. Testing security

## 1. Choosing the authentication approach

| Situation | Use |
|-----------|-----|
| An identity provider exists (Keycloak, Auth0, Cognito, Entra, an internal auth service) | **OAuth2 resource server** (default) |
| The service itself issues tokens and owns the user table | **Self-issued JWT** (alternative, more code to get right) |
| Server-rendered pages or browser forms | Session login with CSRF enabled |

Prefer the resource server. Validation, key rotation (JWKS), clock skew and algorithm checks are done by the framework, not by your code.

## 2. Security filter chain (stateless API)

```java
@Configuration
@EnableWebSecurity
@EnableMethodSecurity
public class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            // Stateless API authenticated only by a Bearer token (no cookies, no server session):
            // CSRF does not apply. Keep it enabled for controllers that serve browser sessions or forms.
            .csrf(csrf -> csrf.disable())
            .cors(Customizer.withDefaults())   // picks up the CorsConfigurationSource bean
            .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health/**").permitAll()
                .requestMatchers("/api/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())          // deny by default
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(jwt -> jwt.jwtAuthenticationConverter(jwtAuthenticationConverter())));
        return http.build();
    }

    // jwtAuthenticationConverter() and corsConfigurationSource() are beans from the sections below
}
```

Open only what must be open and end every chain with `anyRequest().authenticated()` (or `denyAll()`). Do not expose `/actuator/**` wholesale.

## 3. OAuth2 resource server (JWT)

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: ${JWT_ISSUER_URI}      # decoder, JWKS and issuer check come from here
          audiences: ${JWT_AUDIENCE}         # Boot 3.3+; rejects tokens minted for other APIs
```

With `issuer-uri` set, Boot builds the `JwtDecoder`. Declaring your own `JwtDecoder` bean **disables** the `audiences` property, so the audience check must then be in code, from the same `JWT_AUDIENCE` variable:

```java
@Bean
JwtDecoder jwtDecoder(@Value("${JWT_ISSUER_URI}") String issuer,
                      @Value("${JWT_AUDIENCE}") String audience) {
    NimbusJwtDecoder decoder = JwtDecoders.fromIssuerLocation(issuer);
    decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
            JwtValidators.createDefaultWithIssuer(issuer),     // timestamps + issuer
            new JwtClaimValidator<List<String>>("aud", aud -> aud != null && aud.contains(audience))));
    return decoder;
}

@Bean
JwtAuthenticationConverter jwtAuthenticationConverter() {
    JwtGrantedAuthoritiesConverter authorities = new JwtGrantedAuthoritiesConverter();
    authorities.setAuthoritiesClaimName("roles");   // claim name differs per provider
    authorities.setAuthorityPrefix("ROLE_");

    JwtAuthenticationConverter converter = new JwtAuthenticationConverter();
    converter.setJwtGrantedAuthoritiesConverter(authorities);
    return converter;
}
```

The principal of this chain is a `Jwt`; `authentication.getName()` is its `sub`. `Jwt.getId()` is the `jti`, not a user id.

## 4. Self-issued JWT (alternative)

Use only when the service is itself the authentication authority. Library: jjwt 0.12+ (`setSigningKey`, `parserBuilder`, `parseClaimsJws` and `SignatureAlgorithm` are deprecated). The examples use a symmetric HS256 key to stay short; use an RSA/EC key pair with a JWKS endpoint when other services validate the token.

Rules the code below applies:

- Access and refresh tokens carry a `token_use` claim and each endpoint accepts only its own kind. Without it, an access token is a valid refresh token.
- The secret is a Base64 value of at least 256 bits, from the environment.
- Refresh tokens are single-use: rotated on every refresh, stored by `jti`, revocable.
- The filter does not log the token and does not query the database on every request.

### Token parsing

```java
// Builder: key = Keys.hmacShaKeyFor(Decoders.BASE64.decode(base64Secret))  (throws if < 256 bits)
// claim "roles" holds full authority names, e.g. "ROLE_ADMIN"
String access = Jwts.builder()
        .subject(username).issuer(issuer)
        .claim("token_use", "access").claim("roles", roles)
        .issuedAt(Date.from(now)).expiration(Date.from(now.plus(accessTtl)))   // 5-15 minutes
        .signWith(key)                                                         // algorithm from key size
        .compact();
// Refresh token: same builder, .id(jti), "token_use" = "refresh", TTL of days

/** Verifies signature, issuer and expiry, then the token kind. Throws JwtException on any failure. */
public Claims parse(String token, String expectedUse) {
    Claims claims = Jwts.parser().verifyWith(key).requireIssuer(issuer).build()
            .parseSignedClaims(token).getPayload();
    if (!expectedUse.equals(claims.get("token_use", String.class))) {
        throw new JwtException("Unexpected token type");
    }
    return claims;
}
```

### Authentication filter

Builds the principal from the verified claims, never queries the user repository, never logs the token, and leaves the 401 to the authentication entry point.

```java
@Override
protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response,
                                FilterChain chain) throws ServletException, IOException {
    String header = request.getHeader(HttpHeaders.AUTHORIZATION);
    if (header != null && header.startsWith("Bearer ")) {
        try {
            Claims claims = jwtService.parse(header.substring(7), "access");
            List<String> roles = claims.get("roles", List.class);
            var auth = UsernamePasswordAuthenticationToken.authenticated(
                    claims.getSubject(), null, roles.stream().map(SimpleGrantedAuthority::new).toList());
            auth.setDetails(new WebAuthenticationDetailsSource().buildDetails(request));
            SecurityContextHolder.getContext().setAuthentication(auth);
        } catch (JwtException | IllegalArgumentException e) {
            SecurityContextHolder.clearContext();
            log.debug("Rejected bearer token: {}", e.getClass().getSimpleName());   // no token, no stack trace
        }
    }
    chain.doFilter(request, response);
}
```

Register it with `.addFilterBefore(jwtAuthenticationFilter, UsernamePasswordAuthenticationFilter.class)` and an `authenticationEntryPoint` that returns 401 without internals. The principal of this chain is the username `String`.

Because the account is not reloaded per request, a disabled or deleted user keeps working until the access token expires. Keep access tokens short, enforce account state at refresh time, and check a revocation store keyed by `jti` if immediate revocation is required.

### Refresh and logout

```java
public interface RefreshTokenStore {
    void save(String tokenId, String username, Instant expiresAt);
    /** Atomically marks the token as used; false if unknown, expired or already used. */
    boolean consume(String tokenId, String username);
    void revokeAll(String username);
}

@Transactional
public AuthenticationResponse refresh(RefreshTokenRequest request) {
    Claims claims;
    try {
        claims = jwtService.parse(request.refreshToken(), "refresh");
    } catch (JwtException e) {
        throw new InvalidTokenException();
    }
    String username = claims.getSubject();
    if (!refreshTokens.consume(claims.getId(), username)) {
        refreshTokens.revokeAll(username);              // a used token came back: assume theft
        throw new InvalidTokenException();
    }
    User user = userRepository.findByEmail(username)
            .filter(User::isActive)                      // account state is enforced here
            .orElseThrow(InvalidTokenException::new);
    return issueTokens(user);                            // new access AND new refresh token
}

@Transactional
public void logout(String username) {
    refreshTokens.revokeAll(username);                   // the real logout for stateless JWT
}
```

- `consume` must be atomic (`UPDATE ... SET used = true WHERE jti = ? AND used = false`, check the row count); otherwise two parallel refreshes both succeed.
- Persist only the `jti` or a hash, never the raw token.
- Login: `authenticationManager.authenticate(UsernamePasswordAuthenticationToken.unauthenticated(email, password))`. Unknown user and wrong password must give the same `BadCredentialsException`; keep `DaoAuthenticationProvider.hideUserNotFoundExceptions` at `true`.
- Register: do not confirm whether an email exists (same response either way, real outcome sent by email).
- `UserDetailsService`: map `accountLocked` and `disabled` from the user's state.
- `logout` takes `@AuthenticationPrincipal String username`; clearing the `SecurityContext` revokes nothing.
- `/api/auth/register`, `/login` and `/refresh` are the only auth paths in `permitAll()`. Rate limit all of them (`java-spring-boot-expert` → `references/patterns.md`, "Rate Limiting").

## 5. CORS

```java
@Bean
CorsConfigurationSource corsConfigurationSource(
        @Value("${app.cors.allowed-origins}") List<String> allowedOrigins) {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(allowedOrigins);                             // explicit origins per environment
    config.setAllowedMethods(List.of("GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"));
    config.setAllowedHeaders(List.of("Authorization", "Content-Type"));   // never "*" with credentials
    config.setAllowCredentials(true);
    config.setMaxAge(Duration.ofHours(1));

    UrlBasedCorsConfigurationSource source = new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", config);
    return source;
}
```

`app.cors.allowed-origins` comes from per-environment configuration (`http://localhost:3000` only in the local profile).

## 6. Method security

Put the guard on the service method, so every caller (controller, listener, scheduler) goes through it. Check ownership **before** the work, not after.

The principal is a `String` (self-issued) or a `Jwt` (resource server): neither has an `id`. Resolve "is this the caller's own resource" in a bean instead of in the expression:

```java
@Component("authz")
public class Authz {
    private final UserRepository userRepository;

    public Authz(UserRepository userRepository) {
        this.userRepository = userRepository;
    }

    /** authentication.getName() is the token subject (the email in this project). */
    public boolean isSelf(Long userId, Authentication authentication) {
        return userRepository.findById(userId)
                .map(user -> user.getEmail().equals(authentication.getName()))
                .orElse(false);
    }
}
```

If the token carries the user id as a claim, compare it directly and skip the lookup.

```java
@PreAuthorize("hasRole('ADMIN')")
public List<User> getAllUsers() { ... }

@PreAuthorize("hasRole('ADMIN') or @authz.isSelf(#userId, authentication)")
public User getUserById(Long userId) { ... }

// Ownership is checked before the update runs. @PostAuthorize would run after the save,
// leaving the change persisted when the check fails.
@PreAuthorize("@authz.isSelf(#userId, authentication)")
@Transactional
public User updateProfile(Long userId, UserUpdateRequest request) { ... }
```

Use `@PostAuthorize` only for read methods where the decision depends on the loaded object. `@PreAuthorize` decides who may call, not which rows they see: for list endpoints filter in the query (`WHERE owner_id = :id`) instead of loading everything and removing with `@PostFilter`.

## 7. Reactive (WebFlux)

```java
@Configuration
@EnableWebFluxSecurity
@EnableReactiveMethodSecurity
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        return http
                .csrf(ServerHttpSecurity.CsrfSpec::disable)    // stateless Bearer API only
                .authorizeExchange(ex -> ex
                        .pathMatchers("/actuator/health/**").permitAll()
                        .anyExchange().authenticated())
                .oauth2ResourceServer(o -> o.jwt(Customizer.withDefaults()))
                .build();
    }
}
```

Never read `SecurityContextHolder` in reactive code; use `ReactiveSecurityContextHolder` or an `@AuthenticationPrincipal` argument.

## 8. Testing security

The slice test must import the security configuration, or the chain is not applied and the 401 never happens.

```java
@WebMvcTest(AdminController.class)
@Import(SecurityConfig.class)
class AdminControllerSecurityTest {

    @Autowired MockMvc mvc;

    @Test
    void anonymousIsRejected() throws Exception {
        mvc.perform(get("/api/admin/users")).andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(roles = "USER")
    void plainUserIsForbidden() throws Exception {
        mvc.perform(get("/api/admin/users")).andExpect(status().isForbidden());
    }

    @Test
    void adminWithJwtIsAllowed() throws Exception {
        mvc.perform(get("/api/admin/users")
                        .with(jwt().authorities(new SimpleGrantedAuthority("ROLE_ADMIN"))))
                .andExpect(status().isOk());
    }
}
```

Use `SecurityMockMvcRequestPostProcessors.jwt()` for resource-server chains and `@WithMockUser` for method security. Cover for each protected endpoint: no credentials (401), wrong role (403), right role (200) and another user's resource (403 or 404). Slices and `MockMvcTester`: `java-spring-boot-testing`.

## Annotation quick reference

| Annotation | Purpose |
|------------|---------|
| `@EnableWebSecurity` | Enables Spring Security for MVC |
| `@EnableWebFluxSecurity` / `@EnableReactiveMethodSecurity` | Reactive equivalents |
| `@EnableMethodSecurity` | Enables `@PreAuthorize`, `@PostAuthorize`, `@Secured` |
| `@PreAuthorize` | Checks authorization before the method runs (preferred) |
| `@PostAuthorize` | Checks after the method ran: read paths only |
| `@Secured` | Simple role check, no expressions |
| `@WithMockUser` | Authenticated user in tests |
| `@AuthenticationPrincipal` | Injects the current principal in a controller |
