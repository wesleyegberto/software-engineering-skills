# Common Gradle Setup Snippets (`build.gradle` / `build.gradle.kts`)

```kotlin
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:1.3.0")
    testImplementation("net.jqwik:jqwik:1.9.2")
}

tasks.withType<Test> {
    useJUnitPlatform()
}
```

## Unit vs Integration Split (Gradle has no Failsafe)

Gradle uses one `Test` task type. Separate the integration tests with their own task so `./gradlew test` stays fast and `./gradlew check` runs both. Only add it when the project does not already have one (look for `integrationTest` or the `jvm-test-suite` plugin).

```kotlin
tasks.test {
    useJUnitPlatform()
    exclude("**/*IntegrationTest.class")
}

val integrationTest by tasks.registering(Test::class) {
    description = "Runs the *IntegrationTest classes."
    group = "verification"
    testClassesDirs = sourceSets.test.get().output.classesDirs
    classpath = sourceSets.test.get().runtimeClasspath
    useJUnitPlatform()
    include("**/*IntegrationTest.class")
    shouldRunAfter(tasks.test)
}

tasks.check { dependsOn(integrationTest) }
```

Run a single one with `./gradlew integrationTest --tests '*OrderIntegrationTest'`.

## JaCoCo (Coverage for Phase 5)

```kotlin
plugins {
    jacoco
}

tasks.jacocoTestReport {
    dependsOn(tasks.test)
    // With the integrationTest task above, cover both:
    // dependsOn(tasks.test, integrationTest)
    // executionData(tasks.test.get(), integrationTest.get())
    reports { xml.required.set(true) }
}
```

## NullAway + ErrorProne (OPT-IN ONLY - Confirm First)

Only add after explicit user confirmation. Scope via `NullAway:AnnotatedPackages`.
