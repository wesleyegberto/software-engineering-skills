# Common Maven Setup Snippets (`pom.xml`)

## ArchUnit (JUnit 5)

```xml
<dependency>
    <groupId>com.tngtech.archunit</groupId>
    <artifactId>archunit-junit5</artifactId>
    <version>1.3.0</version>
    <scope>test</scope>
</dependency>
```

## jqwik (Property-Based Testing)

```xml
<dependency>
    <groupId>net.jqwik</groupId>
    <artifactId>jqwik</artifactId>
    <version>1.9.2</version>
    <scope>test</scope>
</dependency>
```

## Surefire + Failsafe (Unit vs Integration Split)

Surefire runs unit tests in the `test` phase; Failsafe runs `*IntegrationTest` classes (real DB, Testcontainers, framework boot) in `integration-test` and checks the result in `verify`. Without this split, `*IntegrationTest` classes run with the unit tests, or are skipped by Failsafe, whose default includes are only `IT*`, `*IT` and `*ITCase`.

Only add it when the project does not already separate them. Spring Boot projects usually have the versions managed by `spring-boot-starter-parent`: omit `<version>` then. Check `<pluginManagement>` first.

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.5.2</version>
    <configuration>
        <excludes>
            <exclude>**/*IntegrationTest.java</exclude>
        </excludes>
    </configuration>
</plugin>
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.2</version>
    <configuration>
        <includes>
            <include>**/*IntegrationTest.java</include>
        </includes>
    </configuration>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

- `mvn test` runs only unit tests. `mvn verify` runs both. Failing integration tests are reported by the `verify` goal, not by `integration-test`.
- Quarkus: `@QuarkusTest` classes work in either plugin; keep the same split and pass `-Djava.util.logging.manager=org.jboss.logmanager.LogManager` through `<systemPropertyVariables>` when the project's Quarkus BOM requires it.
- Run a single integration test with `mvn verify -Dit.test=OrderIntegrationTest -DskipTests=false` (Failsafe reads `it.test`, not `test`).

## JaCoCo (Coverage for Phase 5)

Unit tests only (no Failsafe in the project):

```xml
<plugin>
    <groupId>org.jacoco</groupId>
    <artifactId>jacoco-maven-plugin</artifactId>
    <version>0.8.12</version>
    <executions>
        <execution><goals><goal>prepare-agent</goal></goals></execution>
        <execution><id>report</id><phase>test</phase><goals><goal>report</goal></goals></execution>
    </executions>
</plugin>
```

With Failsafe, also instrument and report the integration tests, so the coverage given to `audit_test_gaps.py --jacoco` includes them (`target/site/jacoco-it/jacoco.xml`):

```xml
<execution>
    <id>prepare-agent-integration</id>
    <goals><goal>prepare-agent-integration</goal></goals>
</execution>
<execution>
    <id>report-integration</id>
    <phase>post-integration-test</phase>
    <goals><goal>report-integration</goal></goals>
</execution>
```

## NullAway + ErrorProne (OPT-IN ONLY - Confirm First)

Only add after explicit user confirmation. Scope to one package first via `-XepOpt:NullAway:AnnotatedPackages=...`.
