# `ja` — reference

Terminal development environment for Java (Netflix). Source: https://github.com/Netflix/ja
Requires JDK 25+. The bundled tools are in *preview*: options may change, so confirm with `ja <cmd> --help`.

## Installation

```bash
# Development JDK with ja + jig + jfmt + jist + jdocserver on the PATH (default)
curl -fsSL https://raw.githubusercontent.com/Netflix/ja/main/install.sh | bash

# Only the `ja` command, leaving the current JDK untouched
curl -fsSL https://raw.githubusercontent.com/Netflix/ja/main/install.sh | bash -s -- --standalone
```

With the default install (macOS: `~/Library/Java/JavaVirtualMachines`; Linux: `~/.jdks`) the tools
become direct commands. In standalone mode use `ja tool <name>`. The installer does not change the
shell: it prints the activation/completion lines to add to the profile.

## Global options

```
--verbose                            log resolution and every invocation (stderr)
-p, --project <SELECTOR[/CONTEXT]>   select project and scope
-C <DIRECTORY>                       run in another directory
-h, --help / --version
```

The **working directory selects the project**. `ja projects` lists what can be selected:

```
$ ja projects
Build: /private/tmp/jt [maven] (current - working directory)
com.github.wesleyegberto:tax-api-impl/compile  tax-api-impl (current - working directory)
com.github.wesleyegberto:tax-api-impl/test     tax-api-impl
...
```

Selector = `groupId:artifactId` (Maven) + `/compile|runtime|test`:
`ja -p com.github.wesleyegberto:tax-api/compile describe type java.util.List`.

## Exploration commands (work on Maven, Gradle and module projects)

All accept symbols from the project, its dependencies and the JDK. Output format is
`package.Type(File.java:line): <code>`, easy to filter with `grep`/`head`.

| Command                              | Use                                                        |
|--------------------------------------|------------------------------------------------------------|
| `ja doc [SYMBOL]`                    | Javadoc + declaration                                      |
| `ja doc --browse [TYPE]`             | Starts `jdocserver` and opens the browser                  |
| `ja source SYMBOL`                   | Source: top-level type = whole file; method/nested type = its definition; anything else = signature. With no attached source it warns and shows the compiled declaration |
| `ja describe module SUBJECT`         | Describe a Java module                                     |
| `ja describe type SUBJECT`           | Type API (constructors, methods, fields)                   |
| `ja describe member SUBJECT`         | A method or field                                          |
| `ja describe file FILE`              | Declarations of a `.java`/`.class` file (with line numbers)|
| `ja find usages SUBJECT`             | References to a type or member                             |
| `ja find callers SUBJECT`            | Calls to a method/constructor                              |
| `ja find impl SUBJECT`               | Subtypes or overriding methods                             |
| `ja projects`                        | Discovered projects                                        |
| `ja fmt`                             | Format the modules of the current directory                |
| `ja tool [NAME] [args]`              | No name: list tools; with a name: run it                   |

Real examples:

```bash
ja describe type java.lang.String
ja source java.lang.String.intern
ja describe file src/main/java/impl/TaxCalculatorImpl.java
ja tool            # lists: ja jar javac javadoc javap jdeps jdocserver jfmt jig jist jlink jmh jmod jpackage ...
ja tool javap com.acme.Main
ja tool jdeps ...
```

Agent guideline: **prefer `ja source`/`ja describe`** over reading a `.jar` or the `~/.m2` cache.
For a class with no source (only `.class`), or to find which JAR a class comes from, use `java-jackknife`.

## `jist` — symbol search

`jist` command directly on the PATH (or `ja tool jist ...` in standalone mode). Searches by
**exact name**: no substring, no fuzzy matching, no ranking. Searches the JDK with no setup. On the
first run it prints `AOT training run, cache will be created ...` (builds a startup cache; one time only).

**Project context:** plain `jist` only sees the JDK unless it receives the compilation context
(`--class-path`, `--source-path`, `--module-path`...). For project symbols, **prefer
`ja describe/source/find`**, which inject that context automatically.

```bash
jist HttpClient                                  # simple name: every visible symbol with that name
jist java.net.http                               # package (includes subpackages and symbols)
jist java.lang.String.valueOf                    # all overloads
jist java.lang.String.new                        # constructors
jist path/Example.java                           # source file or .class
jist -l java.lang.String.valueOf                 # list matching symbols only (one signature per line)
jist -k method -k field java.lang.Integer        # filter by declaration kind (repeatable)
jist --visibility private java.lang.String.value # public|protected(default)|package|private|all
```

### Relationships (verified)

| Option                    | Result                                                |
|---------------------------|-------------------------------------------------------|
| `--usages SYMBOL`         | Semantic references (includes overrides). Zero results = success |
| `--subtypes TYPE`         | Who extends/implements it (`--direct` = direct only)  |
| `--supertypes TYPE`       | Parent types                                          |
| `--overrides MEMBER`      | Declarations that override it                         |
| `--callers MEMBER`        | Call sites (`caller -> target()`)                     |
| `--callees MEMBER`        | Calls made inside the member                          |
| `--referenced-types TARGET` | Types referenced by a class/source file (needs a context that resolves its imports) |

`ja find usages|callers|impl` are the shortcuts that include the project context. Relationship
options can be repeated.

### How much source to show: `-s/--source`

| Scope        | Output                                            |
|--------------|---------------------------------------------------|
| `none`       | Compiled declaration, without reading source      |
| `body`       | Method body lines (from the line-number table)    |
| `signature`  | Literal declaration header (**default**)          |
| `doc`        | Javadoc + header                                  |
| `definition` | Javadoc + full declaration                        |
| `symbol`     | Whatever fits the symbol                          |
| `type`       | Whole top-level type                              |
| `unit`       | Whole source file                                 |

Combine: `jist --usages com.acme.SessionManager.create --source definition` shows the whole
declaration that contains each usage.

### Output

`--heading` / `--no-heading` (one complete result per line), `--pretty` (colors + headings; avoid
when an agent captures output: it injects ANSI codes), `--color auto|always|never`, `-N` no line
number, `--qualified-path`, `--break`.

### Compilation context (`javac` flags)

`-cp/--class-path`, `-p/--module-path`, `--source-path`, `--module-source-path`, `-m/--module`,
`--add-modules`, `--add-exports`, `--add-reads`, `--limit-modules`, `--patch-module`,
`--upgrade-module-path`, `--system <jdk>|none`, `-C <dir>`, `@file`.
Persistence: per-directory arguments in `.java-tool-options/<path>/jist.args` (`jist` searches
upward for the nearest `.java-tool-options` and uses the most specific `jist.args`). For Gradle an
init script generates these files (`writeJavaToolOptions`).

## `jfmt` — formatter

```bash
ja fmt                                   # modules of the current directory, writes in place
ja tool jfmt A.java B.java               # specific files, writes in place
ja tool jfmt --check A.java B.java       # lists files that need formatting; non-zero exit if any
cat A.java | ja tool jfmt -              # stdin → stdout (no type-aware import normalization)
ja tool jfmt --module-source-path src -m com.acme.app,com.acme.lib
ja tool jfmt --class-path build/classes A.java   # helps resolve imports
```

What it does: 4-space indentation with 8-space continuation, breaks at syntactic boundaries with no
maximum line width, orders imports (static imports **after** regular ones), removes unused imports,
expands `import x.*` and shortens qualified names (resolved through `javac`). Pass related files in
the same call so the resolver can see their declarations. Errors inside method bodies do not
prevent formatting; a missing type in a declaration aborts before any file is changed.

Verified behavior:
- `jfmt --check` on an unformatted file prints `A.java: not formatted`; on a clean file it prints nothing.
- It **expands `import java.util.*` into explicit imports and adds braces to brace-less `if`**
  (`if (x == null) return;` becomes a `{ return; }` block): it changes style, not just whitespace.

Options: `--check`, `-cp/--class-path`, `-p/--module-path`, `--source-path`, `--module-source-path`,
`-m/--module`, `--add-modules`, `--limit-modules`, `--add-exports`, `--add-reads`, `--patch-module`,
`--release`, `--source`, `--enable-preview`, `--system`.

## `jdocserver` — local Javadoc

`jdocserver` command directly on the PATH. Uses the JDK's standard doclet: same navigation and
search as official Javadoc. Generates the overview in the background and type pages on demand.
With no compilation options it serves the running JDK (requires `lib/src.zip` in the JDK).

```bash
ja doc --browse                          # modules of the current directory (context injected by ja)
ja doc --browse com.acme.Main            # opens directly on a type
jdocserver --browse=java.lang.String     # JDK, opens the browser on the type
jdocserver --port 8765                   # without --browse: prints the URL and blocks
jdocserver --browse @main.args           # context via argfile (one argument per line)
```

Server options: `-b/--bind-address` (default `127.0.0.1`), `--port` (default `8000`),
`--browse[=TYPE]`. Input: `-p/--module-path`, `--module-source-path`, `--source-path`,
`-m/--module`, `--system`, `--add-modules`, `--limit-modules`, `@file`.

Verified: `jdocserver --port 8765` started, `GET /` returned `200`, and shutdown removed the
temporary workspace.

**It is a long-running process.** For an agent to look up an API, use `ja doc SYMBOL`/`ja source`
(text output). Start the server only when the user asks; if it must run in the background, start it
without `--browse` using `&`, check with `curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:PORT/`
and `kill` it when done. Keep the bind address on `127.0.0.1`.

## `jig` — module resolution and interoperability

`jig` command directly on the PATH (default `ja` JDK). In standalone mode use `ja tool jig ...` from
inside a module (`ja tool` requires a project context). Resolves arguments for JDK tools (`javac`,
`java`, `javadoc`, `jshell`, `jdeps`) from modules, Maven or Gradle. Output is a Java
*argument file* (`@file`). Verified against `jig --help`.

```
jig [options]                      resolve the module graph (validates and exits by default)
jig maven  --project-base-dir DIR [options]    # uses ./mvnw or mvn on the PATH
jig maven  install|deploy|deploy-central [options] <artifact-directory>
jig gradle --root-project-dir DIR [options]    # uses gradlew or gradle on the PATH
jig serve  [--listen host:port]                # local module proxy (random port on 127.0.0.1)
```

### Lookups (no project needed)

```bash
jig --lookup-module pkg:maven/org.junit.platform/junit-platform-console@6.1.3   # → org.junit.platform.console
jig --list-module-versions org.junit.platform.console                           # available versions
```

### Run a published module

```bash
jig --add-requires org.junit.platform.console@6.1.3 \
    --resolve-options module-path,module --write-argfile junit.args
java @junit.args --help
```

### From a Maven project (tested)

```bash
jig maven --project-base-dir . --list-projects              # one groupId:artifactId per line (--format tsv)
jig maven --project-base-dir . --project :tax-api-impl --scope runtime \
    --resolve-options class-path,module-path,add-modules --write-argfile runtime.args
java @runtime.args com.acme.Main
```

- `--project` accepts `groupId:artifactId` or `:artifactId`; it is required with `--resolve-options`.
- `--scope compile|runtime|test` (default `compile`). A non-modular project yields only `--class-path`.
- Results are cached; `--refresh` queries Maven again. `--verbose` shows cache hits and invocations.
- If `target/classes` does not exist, compile first (`./mvnw -q compile`): the classpath points there.

### From Gradle

```bash
jig gradle --root-project-dir . --list-project-paths | --list-source-sets
jig gradle --root-project-dir . --project-path :app --source-set main --classpath runtime \
    --resolve-options class-path,module-path,add-modules --write-argfile runtime.args
```

`--resolve-compiler-options` returns the effective `javac` options for the source set. The Gradle
examples were taken from the docs and `--help`, not run here.

### Other module-mode options

`-p/--module-path`, `-m/--module`, `--add-modules`, `--module-source-path`, `--module-version`,
`--target-platform`, `--prefer-jmod`, `--compile-time`, `--recompile`,
`--generate-module-poms <root>`, `--generate-consumer-pom <dir>`,
`--update-module-hashes` / `--verify-module-hashes` (`module-info.hash`),
`--validate-runtime-access`.

Prefer `--write-argfile` over `$(jig ...)`: shell command substitution does not preserve quoting.
`jdeps` does not support `@argfile` on JDK 25; in that case use `jig ... -r class-path | xargs jdeps app.jar`.

## Module projects (no `pom.xml`)

These only work on a project with `module-info.java`. On Maven they return
`ja: <cmd> requires a module project; the selected project is maven`.

```bash
ja init --main-class com.acme.hello.Main com.acme.hello   # new module (options: --release, --enable-preview, --add-opens, --add-exports)
ja require org.slf4j                       # add a dependency (latest stable)
ja require org.slf4j@2.0.17                # exact version (recorded as a `// @2.0.17` comment)
ja require 'pkg:maven/org.slf4j/slf4j-api@2.0.17'
ja require --static org.junit.jupiter      # compile-time only; activates the test runner
ja require --transitive com.acme.api@1.4.0
ja require --update | --update=patch | --update=major [module]
ja compile [--recompile]
ja run [-m module[/MainClass]] [args...]
ja test [Class[.method]...] [--all] [-t tag]   # reuses results of unchanged plain @Test methods
ja bench [Class[.method]...]               # requires `ja require --static org.openjdk.jmh.core`
ja generate                                # updates code generated by @processWith
ja list                                    # observable modules
ja assemble DIR [--module-version V] [--jmod] [--target-platform T]
ja install <module|pkg-url> [--name N] [--force] [--output PATH]   # install a module as a command
ja maven export | install | deploy | deploy-central   # bridge to Maven (POMs, local repo, Central)
```

Dependency hashes are stored in `module-info.hash` and verified on later resolutions.
Test output is summarized; test stdout/stderr go to structured reports linked from the failure output.

## When NOT to use `ja`

- Build/test/package of a Maven or Gradle project → the project's own build tool.
- Finding which JAR a class comes from, decompiling without source, instrumenting bytecode → `java-jackknife`.
- Formatting in a repository that already enforces a formatter (Spotless, Checkstyle,
  google-java-format) → use the project's formatter.
