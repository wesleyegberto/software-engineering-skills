---
name: java-tools
description: >
  Command-line toolbox for agents working on Java/JVM projects: `ja` (fmt, doc, source,
  describe, find, tool, plus the module commands compile/test/require) with its bundled tools
  `jig`, `jfmt`, `jist` and `jdocserver`, and Maven (`mvn`/`./mvnw`: build, tests, adding a new
  module, dependencies, troubleshooting). Use when you need to format Java code, look up the API
  or source of a type/member (JDK or dependencies), find usages, callers or implementations of a
  symbol, open local Javadoc, resolve module/classpath arguments, compile, run tests, add a Maven
  module or fix a dependency problem. To inspect JARs, decompile or instrument bytecode, use the
  `java-jackknife` skill.
metadata:
  author: "Wesley Egberto"
  scope: tooling
  version: "1.1.0"
  related-skills: java-jackknife, java-coding-standards, java-spring-boot-verification-loop, java-feature-development
---

# Java Tools

Four toolsets, four roles. Pick by task, not by habit.

| Toolset              | Role                                                                 |
|----------------------|----------------------------------------------------------------------|
| `ja` (+ `jist`)      | Look up symbols/source/Javadoc, find usages, format code             |
| `jig`                | Resolve classpath/module-path arguments, module lookups              |
| Maven (`./mvnw`)     | Build, test, package, dependencies, new modules                      |
| `java-jackknife`     | Dependency JARs: owning JAR, decompile, bytecode instrumentation (its own skill) |

Full details: [`references/ja.md`](references/ja.md) and [`references/maven.md`](references/maven.md).

## Index: what do I need → which command

Run `ja`/`jist` commands from **inside the module directory** (or add `-p`). `<fqn>` = fully
qualified name (`com.acme.tax.TaxCalculator`); `<Name>` = simple name (`TaxCalculator`).

### Find / look up

| I want to...                                              | Command                                                        |
|-----------------------------------------------------------|----------------------------------------------------------------|
| Find a class by **simple name** (project, deps, JDK)      | `ja tool jist <Name>` → declaration + `file:line`              |
| Find a class by **qualified name** and see its full API   | `ja describe type <fqn>`                                       |
| Find a method or field by name                            | `ja tool jist -k method <name>` / `-k field <name>`            |
| Describe one method or field                              | `ja describe member <fqn.member>`                              |
| Read the **source** of a class or method (JDK, deps, project) | `ja source <fqn>` / `ja source <fqn.member>`               |
| Read only the Javadoc                                     | `ja doc <fqn.member>`                                          |
| List all declarations in a `.java`/`.class` file          | `ja describe file <path>`                                      |
| Find **where a type/member is used**                      | `ja find usages <fqn[.member]>`                                |
| Find **who calls** a method or constructor                | `ja find callers <fqn.method>`                                 |
| Find **implementations / subtypes / overrides**           | `ja find impl <fqn[.member]>`                                  |
| Find parent types / what a method calls / types a class references | `jist --supertypes <fqn>` / `--callees <fqn.m>` / `--referenced-types <file>` |
| Find which **JAR** contains a class                       | `Grep "<Name>" .jackknife/manifest/` (skill `java-jackknife`)  |
| Find a class that is not a project dependency (in `~/.m2`)| `mvn jackknife:index -Dclass=<fqn>` (skill `java-jackknife`)   |
| Read a class that has **no source** (decompile)           | `mvn jackknife:decompile -Dclass=<fqn>` (skill `java-jackknife`) |
| See method args/returns/timing at runtime                 | `mvn jackknife:instrument ...` (skill `java-jackknife`)        |
| Search **text/regex** in project files, or files by name  | Grep / Glob (or Serena `search_for_pattern`): not a `ja` job   |
| List a project's modules/selectors                        | `ja projects` (Maven/Gradle/modules) · `jig maven --project-base-dir . --list-projects` |
| Browse Javadoc in a browser (only when the user asks)     | `ja doc --browse [<fqn>]`                                      |
| Inspect JDK tooling output (bytecode, module deps)        | `ja tool javap <fqn>` · `ja tool jdeps ...`                    |

Which lookup for a **class**, in order:
1. Project/dependency symbol, name known → `ja tool jist <Name>` or `ja describe type <fqn>`.
2. Need the code → `ja source <fqn>`. If it warns "source unavailable" → `mvn jackknife:decompile`.
3. Not found at all → `Grep "<Name>" .jackknife/manifest/`, then `mvn jackknife:index -Dclass=<fqn>`.
4. Still unsure of the name → Grep/Glob over the source tree (`**/<Name>.java`).

### Dependencies and classpath

| I want to...                                              | Command                                                        |
|-----------------------------------------------------------|----------------------------------------------------------------|
| See the resolved dependency tree                          | `./mvnw dependency:tree -pl <module>`                          |
| Find **who brings in** a library / spot a version conflict| `./mvnw dependency:tree -Dverbose -Dincludes=<groupId>:<artifactId>` |
| Find unused / undeclared dependencies                     | `./mvnw dependency:analyze`                                    |
| List available updates (read-only)                        | `./mvnw versions:display-dependency-updates`                   |
| See the final POM / active profiles                       | `./mvnw help:effective-pom` · `./mvnw help:active-profiles`    |
| Get the Java module name of a Maven coordinate            | `jig --lookup-module pkg:maven/<group>/<artifact>@<version>`   |
| List versions available for a module                      | `jig --list-module-versions <module>`                          |
| Get the project's classpath as an argfile for other tools | `jig maven --project-base-dir . --project :<artifact> --scope runtime -r class-path -w cp.args` then `java @cp.args ...` |
| Download dependency sources                               | `./mvnw dependency:resolve -Dclassifier=sources`               |

### Execute

| I want to...                                              | Maven project                                  | Module project (`module-info.java`, no pom) |
|-----------------------------------------------------------|------------------------------------------------|---------------------------------------------|
| **Format** code                                           | `ja fmt` or `jfmt --check <files>`             | `ja fmt`                                    |
| **Compile**                                               | `./mvnw -q compile` (`-pl <mod> -am`)          | `ja compile`                                |
| Run **all tests**                                         | `./mvnw test`                                  | `ja test`                                   |
| Run **one test class / method**                           | `./mvnw test -Dtest=XTest#method -Dsurefire.failIfNoSpecifiedTests=false` | `ja test XTest.method` |
| Run **integration tests**                                 | `./mvnw verify` (`-Dit.test=XIT`)              | `ja test`                                   |
| Test one module and what it depends on                    | `./mvnw test -pl <mod> -am`                    | n/a                                         |
| **Package** the artifact                                  | `./mvnw package -DskipTests`                   | `ja assemble <dir>`                         |
| **Run** the application                                   | `./mvnw -pl app spring-boot:run` / `java -jar` | `ja run [-m <module>]`                      |
| **Add a dependency**                                      | Edit the POM (version in parent `dependencyManagement`) | `ja require <module>[@version]`    |
| **Create a new module**                                   | `references/maven.md` → "Add a new module"     | `ja init <module>`                          |
| **Update dependencies**                                   | `versions:display-dependency-updates`, then edit POM | `ja require --update`                 |
| Bump the project version                                  | `./mvnw versions:set -DnewVersion=X` (confirm first) | n/a                                   |
| Publish / deploy                                          | `./mvnw deploy` (**ask the user first**)       | `ja maven deploy` (**ask the user first**)  |

### Mistakes to avoid

- `ja compile`/`ja test` on a Maven project → error. Use `./mvnw`.
- To **run tests and read the result**, prefer the `java-test-log` skill over `./mvnw test` / `ja test`: it keeps the raw log out of the context and prints only the summary and the failures.
- `ja jig|jfmt|jist|jdocserver` → do not exist. Use `ja fmt`, `ja doc/source/describe/find`, or call the tool directly.
- Reading `.jar` files or digging through `~/.m2` by hand → use `ja source`/`ja describe` or `java-jackknife`.
- `ja` at a multi-module **root** → needs `-p` or a `cd <module>`.
- Skipping or deleting tests to get a green build → fix the cause.

## Golden rule: `ja` on a Maven project

`ja` detects the project from the working directory (Maven, Gradle or modules), but the build
commands only exist for module projects. Verified:

```
$ ja compile    # on a Maven project
ja: compile requires a module project; the selected project is maven
```

- **Maven project** → `ja` to explore and format; `mvn` for build/test/dependencies.
- **Module project** (`module-info.java`, no pom) → `ja` does everything.

## Map: tools bundled with `ja` → commands

`ja` bundles four tools. There are **no** `ja jig|jfmt|jist|jdocserver` subcommands (they return
`Unknown command`). Use:

| Tool         | Role                                              | How to use                                                   |
|--------------|---------------------------------------------------|--------------------------------------------------------------|
| `jfmt`       | Formatter                                         | `ja fmt`, or `jfmt <args>` / `ja tool jfmt <args>`           |
| `jist`       | Symbol and source search (no index/LSP/MCP)       | `ja doc`, `ja source`, `ja describe`, `ja find`, or `jist <args>` |
| `jdocserver` | Local Javadoc server                              | `ja doc --browse [type]`, or `jdocserver <args>`             |
| `jig`        | Module resolution, argfiles, publishing           | `jig <args>`; also behind `ja require/compile/assemble/maven`|

With the default `ja` JDK install, `jfmt`, `jist`, `jdocserver` and `jig` are also on the `PATH`.
With the *standalone* install only `ja` exists; use `ja tool <name>`.

## Prerequisites and pitfalls

- `ja` requires **JDK 25+**. Check with `ja --version` and `java -version`.
- In a multi-module Maven build, `ja tool ...` and `ja fmt` at the **root** fail with
  `Tool argument resolution requires one project context; select one with -p`.
  Fix by entering the module directory (`cd tax-api-impl`) or using `-p`.
- `-p` takes `groupId:artifactId/context`, where context is `compile`, `runtime` or `test`.
  List valid ones with `ja projects`. A bare `artifactId` does **not** match.
- Noise: `WARNING: ...` lines appear on stderr (Maven/Jansi/Guava on JDK 25). Ignore them; to
  filter: `ja ... 2>&1 | grep -v '^WARNING'`. The first `jist`/`jfmt`/`jdocserver` run also prints
  an `AOT training run` line once.
- Searches by `ja`/`jist` include the JDK. `ja find usages java.util.List` also returns JDK
  internals; prefer project symbols, or narrow the context with `-p`/the working directory.
- Plain `jist` only sees the JDK unless given `--class-path`/`--source-path`. For project symbols
  use `ja describe/source/find`, which inject the context.
- `jfmt` is opinionated (adds braces to `if`, expands wildcard imports, no line-width limit). Do
  not run it over an existing codebase that has its own formatter without agreeing with the user.
- `jdocserver` and `jig serve` are long-running processes: start them only when asked, and stop them.

## Ready-made workflows

### Understand a symbol before using it

```bash
cd <module>
ja describe type java.util.concurrent.ConcurrentHashMap   # type API
ja source java.lang.String.intern                         # javadoc + implementation
ja doc java.lang.String.valueOf                           # documentation only
```

### Impact of a change

```bash
ja find usages com.acme.tax.TaxCalculator       # who references it
ja find callers com.acme.tax.TaxCalculator.calculate
ja find impl   com.acme.tax.TaxCalculator       # subtypes / overrides
```

### Format before committing

```bash
ja fmt                                           # module of the current directory
jfmt --check src/main/java/A.java                # check only (prints "A.java: not formatted")
```

`jfmt` follows the Oracle Code Conventions (4 spaces, 8 continuation, no maximum line width,
Javadoc at 80 columns) and **reorders imports, removes unused ones, expands `*` and shortens
qualified names**. That differs from google-java-format. If the project uses Spotless/Checkstyle
with another style, **do not run `ja fmt` on existing files** without checking with the user: it
produces a huge diff.

### Reuse the Maven classpath with another JDK tool

```bash
./mvnw -q compile
jig maven --project-base-dir . --project :tax-api-impl --scope runtime \
    --resolve-options class-path --write-argfile runtime.args
java @runtime.args com.acme.Main
```

### Build and test on a Maven project

```bash
./mvnw -q -o test -pl tax-api-impl -am           # module + its internal dependencies
./mvnw -q test -Dtest=TaxCalculatorImplTest#calculate_ok -Dsurefire.failIfNoSpecifiedTests=false
```

## Which reference to read

- Options of `ja`, `jist` (`--usages`, `--subtypes`, `--callers`, `--source`, `--kind`), `jfmt`,
  `jdocserver`, `jig`, module projects (`ja init/require/test/assemble`): `references/ja.md`
- Build, tests, new module, dependencies, dependency tree, profiles, CI: `references/maven.md`
