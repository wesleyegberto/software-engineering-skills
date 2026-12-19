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

## JaCoCo (Coverage for Phase 5)

```kotlin
plugins {
    jacoco
}

tasks.jacocoTestReport {
    dependsOn(tasks.test)
    reports { xml.required.set(true) }
}
```

## NullAway + ErrorProne (OPT-IN ONLY - Confirm First)

Only add after explicit user confirmation. Scope via `NullAway:AnnotatedPackages`.
