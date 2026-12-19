# Jakarta EE Stack Profile

## Dependencies (Test Scope)

```xml
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>1.20.4</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>io.rest-assured</groupId>
    <artifactId>rest-assured</artifactId>
    <version>5.5.0</version>
    <scope>test</scope>
</dependency>
```

## Integration Test Pattern (JAX-RS + Testcontainers + REST Assured)

```java
@Testcontainers
class OrderResourceIT {

    @Container
    static PostgreSQLContainer<?> postgres = new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void shouldCreateOrderAndRejectInvalidPayload() {
        CreateOrderRequest valid = OrderTestData.validRequest();

        given()
            .baseUri(baseUrl())
            .contentType(ContentType.JSON)
            .body(valid)
        .when()
            .post("/api/orders")
        .then()
            .statusCode(201)
            .body("id", notNullValue());
    }
}
```
