# Unit Testing with JUnit 5

Unit tests are for **pure logic** (calculators, policies, validators, state machines). Orchestration code (services that call repositories, notifiers, other services) belongs in an integration test — see `test-strategy.md`.

## Pure Logic Test (no Spring, no Mockito)

```java
class FeeCalculatorTest {

    private final FeeCalculator calculator = new FeeCalculator();

    @Test
    @DisplayName("Charges flat fee below the free-tier threshold")
    void flatFeeBelowThreshold() {
        assertThat(calculator.feeFor(Money.of("100.00"))).isEqualTo(Money.of("2.50"));
    }

    @Test
    @DisplayName("Charges no fee exactly at the threshold")
    void noFeeAtThreshold() {
        assertThat(calculator.feeFor(Money.of("1000.00"))).isEqualTo(Money.ZERO);
    }

    @Test
    @DisplayName("Rejects negative amounts")
    void rejectsNegativeAmount() {
        assertThatThrownBy(() -> calculator.feeFor(Money.of("-1.00")))
            .isInstanceOf(IllegalArgumentException.class);
    }
}
```

One test per rule or boundary. No mocks because there are no collaborators.

---

## Parameterized Tests — rule tables, not enumeration

Use when the **same rule** has several boundary values. Each row must represent a different equivalence class or boundary. Keep ≤ 8 rows.

```java
@ParameterizedTest(name = "{0} -> fee {1}")
@CsvSource({
    "0.01,    2.50",   // lower bound
    "999.99,  2.50",   // just below threshold
    "1000.00, 0.00",   // threshold
    "5000.00, 0.00"    // well above
})
void feeByAmount(String amount, String expectedFee) {
    assertThat(calculator.feeFor(Money.of(amount))).isEqualTo(Money.of(expectedFee));
}
```

Anti-patterns:
- `@EnumSource` × `@ValueSource` × `@MethodSource` combined into hundreds of executions.
- Rows that exercise the same branch with different literals (`10`, `20`, `30`).
- Parameterizing over every enum constant when only two behave differently — test the two behaviors.

---

## Orchestration code is NOT unit-tested with mocks

Avoid this shape (tests wiring; breaks on refactor):

```java
// DON'T for internal collaborators
@Mock UserRepository userRepository;
@Mock PasswordEncoder passwordEncoder;
...
verify(userRepository).save(any(User.class));
verify(passwordEncoder).encode(request.password());
```

Do this instead — real beans, real database, assert the outcome:

```java
class UserRegistrationIT extends AbstractIntegrationTest {   // reuse the project's base class

    @Autowired UserService userService;
    @Autowired UserRepository userRepository;

    @Test
    void registersUserWithEncodedPassword() {
        userService.create(new UserCreateRequest("a@example.com", "Password123", "alice", 25));

        assertThat(userRepository.findByEmail("a@example.com"))
            .hasValueSatisfying(u -> assertThat(u.getPassword()).isNotEqualTo("Password123"));
    }

    @Test
    void rejectsDuplicateEmail() {
        userService.create(new UserCreateRequest("a@example.com", "Password123", "alice", 25));

        assertThatThrownBy(() ->
            userService.create(new UserCreateRequest("a@example.com", "Password123", "bob", 30)))
            .isInstanceOf(DuplicateResourceException.class);
    }
}
```

Mocking is acceptable only for the process boundary (external HTTP client, message broker, clock). When the boundary has a project `Fake*` or `MockWebServer` helper, use it.

---

## Test Data Builder

Use only when several tests need many variations of the same non-trivial object. Do not create a builder for an object used in one or two tests.

```java
public class UserTestBuilder {

    private String email = "test@example.com";
    private boolean active = true;

    public static UserTestBuilder aUser() { return new UserTestBuilder(); }

    public UserTestBuilder withEmail(String email) { this.email = email; return this; }
    public UserTestBuilder inactive()              { this.active = false; return this; }

    public User build() {
        User user = new User(email, "testuser", "password");
        user.setActive(active);
        return user;
    }
}
```
