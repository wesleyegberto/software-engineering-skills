# Quarkus Stack Profile

## Dependencies (Test Scope)

```xml
<dependency>
    <groupId>io.quarkus</groupId>
    <artifactId>quarkus-junit5</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>io.rest-assured</groupId>
    <artifactId>rest-assured</artifactId>
    <scope>test</scope>
</dependency>
```

Quarkus Dev Services automatically starts a real database container in `@QuarkusTest` when Docker is available.

## Integration Test Pattern (`@QuarkusTest` + REST Assured + Real Objects)

```java
@QuarkusTest
class OrderResourceIntegrationTest {

    @Inject
    OrderRepository orderRepository;

    @Test
    void shouldCreateOrderAndPersistIt() {
        CreateOrderRequest request = OrderTestData.validRequest();

        given()
            .contentType(ContentType.JSON)
            .body(request)
        .when()
            .post("/orders")
        .then()
            .statusCode(201)
            .body("id", notNullValue());

        assertThat(orderRepository.count()).isEqualTo(1L);
    }
}
```
