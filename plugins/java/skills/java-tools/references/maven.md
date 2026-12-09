# Maven — reference for agents

## Execution rules

1. **Wrapper first**: if `./mvnw` exists at the root, use it (the project pins the Maven version).
   Otherwise `mvn`. Confirm with `./mvnw -v` (shows the Maven and JDK versions in use).
2. **Run from the reactor root** (where the parent `pom.xml` lives) and select modules with `-pl`,
   instead of `cd`-ing into each module: this preserves parent inheritance, `dependencyManagement`
   and reactor order.
3. **Lean output**: `-q` (errors only), `-B` (batch mode, no colors, for logs), `-ntp` (no download
   progress, Maven 3.6.1+). E.g. `./mvnw -B -ntp -q test`. To investigate a failure, drop `-q`.
4. Actions that **publish or change versions** (`deploy`, `release:*`, `versions:set`,
   `versions:commit`) need user confirmation before running.
5. Do not use `-DskipTests`/`-Dmaven.test.skip=true` to "make it pass". `maven.test.skip` also
   skips **compiling** the tests; `skipTests` only skips running them.

## Lifecycle

```
validate → compile → test → package → verify → install → deploy
```

Each phase runs the previous ones. Pick the smallest phase that answers the question:

| Question                                  | Command                                  |
|-------------------------------------------|------------------------------------------|
| Does it compile?                          | `./mvnw -q compile` (or `test-compile` to include tests) |
| Do the unit tests pass?                   | `./mvnw test`                            |
| Do the integration tests (failsafe) pass? | `./mvnw verify`                          |
| Does it produce the artifact?             | `./mvnw package -DskipTests`             |
| Make it available in `~/.m2` to another project | `./mvnw install -DskipTests`       |
| Clean build                               | `./mvnw clean verify`                    |

`clean` deletes `target/`; use it when you suspect stale classes, not by default.

## Multi-module: choose what to build

```bash
./mvnw test -pl tax-api-impl                  # just the module
./mvnw test -pl tax-api-impl -am              # + modules it depends on (also-make)
./mvnw test -pl tax-api -amd                  # + modules that depend on it (also-make-dependents)
./mvnw test -pl '!tax-cli'                    # everything except one
./mvnw test -rf :tax-api-impl                 # resume the reactor from a module after a failure
./mvnw test -T 1C                             # one thread per core (careful with non-isolated tests)
./mvnw test -fae                              # fail-at-end: continue with independent modules
```

`-pl` accepts a relative path (`tax-api-impl`) or `groupId:artifactId` / `:artifactId`.
Changed one module and testing another that consumes it? Use `-am`, otherwise the consumer
resolves the old JAR from `~/.m2`.

## Tests

```bash
./mvnw test -Dtest=TaxCalculatorImplTest                       # one class
./mvnw test -Dtest=TaxCalculatorImplTest#calculate_ok          # one method
./mvnw test -Dtest='TaxCalculatorImplTest#calc*+other*'        # several methods
./mvnw test -Dtest='*ServiceTest,!SlowServiceTest'             # patterns and exclusion
./mvnw test -pl tax-api-impl -Dtest=XTest -Dsurefire.failIfNoSpecifiedTests=false   # multi-module
./mvnw verify -Dit.test=OrderIT                                # integration (failsafe)
./mvnw test -Dgroups=fast -DexcludedGroups=slow                # JUnit 5 tags
./mvnw test -Dsurefire.rerunFailingTestsCount=2                # rerun flaky tests (diagnosis only)
```

- In a multi-module build, `-Dtest=...` fails on modules that lack the test unless you pass
  `-Dsurefire.failIfNoSpecifiedTests=false` (Surefire ≥ 3; older versions use `-DfailIfNoTests=false`).
- Reports: `<module>/target/surefire-reports/*.txt` (summary) and `*.xml`. To see a failure, read
  the class's `.txt` instead of re-reading the whole log.
- Coverage (if JaCoCo is configured): `./mvnw verify`, report in `target/site/jacoco/`.
- To capture method arguments/returns inside tests without `println`: skill `java-jackknife`.

## Add a new module (multi-module)

1. **Parent with `pom` packaging and `<modules>`**:

```xml
<!-- pom.xml (root) -->
<packaging>pom</packaging>
<modules>
  <module>tax-api</module>
  <module>tax-api-impl</module>
  <module>tax-cli</module>   <!-- new -->
</modules>
```

2. **Child POM** inheriting from the parent (`groupId` and version are inherited; do not repeat them):

```xml
<!-- tax-cli/pom.xml -->
<project>
  <modelVersion>4.0.0</modelVersion>
  <parent>
    <groupId>com.acme</groupId>
    <artifactId>tax-parent</artifactId>
    <version>1.0.0-SNAPSHOT</version>
  </parent>
  <artifactId>tax-cli</artifactId>
  <dependencies>
    <dependency>
      <groupId>com.acme</groupId>
      <artifactId>tax-api-impl</artifactId>
      <version>${project.version}</version>
    </dependency>
  </dependencies>
</project>
```

3. **Layout**: `tax-cli/src/main/java`, `tax-cli/src/test/java`, `tax-cli/src/main/resources`.
4. **Third-party library versions** live in the parent's `<dependencyManagement>`; in the child
   declare only `groupId` + `artifactId`. For internal modules use `${project.version}`.
5. **Validate**: `./mvnw -q -pl tax-cli -am verify`. Reactor order is computed from dependencies
   (the order in `<modules>` does not matter); a cycle between modules fails with "cyclic reference".
6. If there is an internal BOM/`dependencyManagement`, register the new module there too.

Quick skeleton via archetype (creates the folder and POM; then fix `<parent>` and add it to the parent):

```bash
./mvnw archetype:generate -B -DarchetypeGroupId=org.apache.maven.archetypes \
  -DarchetypeArtifactId=maven-archetype-quickstart -DarchetypeVersion=1.5 \
  -DgroupId=com.acme -DartifactId=tax-cli -Dversion=1.0.0-SNAPSHOT -Dpackage=com.acme.tax.cli
```

Inside an existing reactor the archetype may add the `<module>` entry automatically; **always
review the POM diff**. In a Spring Boot project, `spring-boot-maven-plugin` goes only in the
executable module (not in libraries, which must produce a plain JAR).

## Dependencies

```bash
./mvnw dependency:tree -pl tax-api-impl                         # resolved tree
./mvnw dependency:tree -Dincludes=com.fasterxml.jackson.core    # who brings this group in
./mvnw dependency:tree -Dverbose -Dincludes=:guava              # shows omitted versions/conflicts
./mvnw dependency:analyze                                       # declared-unused / used-undeclared
./mvnw dependency:resolve -Dclassifier=sources                  # download sources
./mvnw dependency:go-offline                                    # warm the cache for use with -o
./mvnw help:effective-pom -pl tax-api-impl                      # final POM (inheritance + profiles)
./mvnw help:active-profiles
./mvnw versions:display-dependency-updates                      # lists only; changes nothing
./mvnw versions:display-plugin-updates
```

- Version conflict: `dependency:tree -Dverbose`, then pin it in the parent's `dependencyManagement`.
- `NoSuchMethodError`/`ClassNotFoundException` at runtime: find the JAR and effective version with
  `dependency:tree`, then inspect the class with `java-jackknife` (`.jackknife/manifest/`,
  `mvn jackknife:decompile -Dclass=...`).
- Snapshot or corrupted metadata (`*.lastUpdated`, "Could not resolve"): `-U` forces an update.
  Check credentials/repository in `~/.m2/settings.xml` before deleting anything from `~/.m2`.
- Offline: `-o` (fails if something is not in the local cache).

## Project version

```bash
./mvnw help:evaluate -Dexpression=project.version -q -DforceStdout   # print the current version
./mvnw versions:set -DnewVersion=1.2.0 -DgenerateBackupPoms=false    # changes every POM in the reactor (confirm first)
./mvnw versions:set-property -Dproperty=spring-boot.version -DnewVersion=3.4.1
```

## Run the application

```bash
./mvnw -pl app spring-boot:run -Dspring-boot.run.profiles=local
./mvnw -pl app -am exec:java -Dexec.mainClass=com.acme.Main      # requires exec-maven-plugin
java -jar app/target/app-1.0.0-SNAPSHOT.jar                       # after package
```

`spring-boot:run` blocks the terminal: run it in the background and watch the log (skill
`terminal-monitor`, when available), stopping the process when done.

## Build troubleshooting

| Symptom                                             | Action                                                   |
|-----------------------------------------------------|----------------------------------------------------------|
| Obscure plugin error                                | `-e` (stack trace) or `-X` (debug; very verbose: redirect to a file and `grep`) |
| `release version N not supported`                   | JDK in use is older than `maven.compiler.release`: `./mvnw -v`, `JAVA_HOME` |
| `invalid target release` / `--release`              | Align `maven.compiler.release` in the parent             |
| Test passes alone but fails in the reactor          | Shared state/ordering; run `-pl <mod> -am`, without `-T` |
| Build uses old code from another module             | Missing `-am`, or stale `install` in `~/.m2`             |
| Expected profile is not active                      | `help:active-profiles`; activate with `-P name`          |
| Dependency resolves locally but not in CI           | `-U`, mirror/credentials in `settings.xml`, private repo |

To run tests and read only the result (summary, plus details of failed tests), use the `java-test-log` skill instead of piping `mvn test` through `grep`.

Scan a long log for errors without dumping all of it:

```bash
./mvnw -B -ntp test 2>&1 | tee /tmp/mvn.log | grep -E "ERROR|FAIL|Tests run:.*Fail" | head -40
```

## CI (default)

```bash
./mvnw -B -ntp -Dstyle.color=never clean verify
```

Cache `~/.m2/repository` between runs; never `deploy` outside the release job.
