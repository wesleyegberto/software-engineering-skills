#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="${1:-.}"

if [[ ! -d "$PROJECT_ROOT" ]]; then
  echo "{\"error\": \"Directory not found: $PROJECT_ROOT\"}" >&2
  exit 1
fi

BUILD_TOOL="unknown"
BUILD_FILE=""
if [[ -f "$PROJECT_ROOT/pom.xml" ]]; then
  BUILD_TOOL="maven"
  BUILD_FILE="$PROJECT_ROOT/pom.xml"
elif [[ -f "$PROJECT_ROOT/build.gradle.kts" ]]; then
  BUILD_TOOL="gradle-kts"
  BUILD_FILE="$PROJECT_ROOT/build.gradle.kts"
elif [[ -f "$PROJECT_ROOT/build.gradle" ]]; then
  BUILD_TOOL="gradle"
  BUILD_FILE="$PROJECT_ROOT/build.gradle"
fi

has_dep() {
  local pattern="$1"
  if [[ -n "$BUILD_FILE" ]] && grep -Eiq "$pattern" "$BUILD_FILE"; then
    echo "true"
  else
    echo "false"
  fi
}

FRAMEWORK="plain-java"
if [[ -n "$BUILD_FILE" ]]; then
  if grep -Eiq "org\.springframework\.boot|spring-boot-starter" "$BUILD_FILE"; then
    FRAMEWORK="spring-boot"
  elif grep -Eiq "io\.quarkus|quarkus-bom|quarkus-junit5" "$BUILD_FILE"; then
    FRAMEWORK="quarkus"
  elif grep -Eiq "jakarta\.(enterprise|ws\.rs|ejb|platform)|microprofile|payara|wildfly|openliberty|arquillian|microshed" "$BUILD_FILE"; then
    FRAMEWORK="jakarta-ee"
  fi
fi

JAVA_VERSION="unknown"
if [[ "$BUILD_TOOL" == "maven" ]]; then
  JAVA_VERSION=$(grep -Eo '<(java\.version|maven\.compiler\.release|maven\.compiler\.source)>[^<]+<' "$BUILD_FILE" | head -n1 | sed -E 's/.*>([^<]+)<$/\1/' || true)
elif [[ "$BUILD_TOOL" == gradle* ]]; then
  JAVA_VERSION=$(grep -Eo '(JavaLanguageVersion\.of\([0-9]+\)|sourceCompatibility\s*=\s*["'\'']?[0-9.]+)' "$BUILD_FILE" | head -n1 | grep -Eo '[0-9.]+' || true)
fi
[[ -z "$JAVA_VERSION" ]] && JAVA_VERSION="unknown"

DOCKER_AVAILABLE="false"
if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
  DOCKER_AVAILABLE="true"
fi

PACKAGES_JSON="[]"
if [[ -d "$PROJECT_ROOT/src/main/java" ]]; then
  PKG_LIST=$(find "$PROJECT_ROOT/src/main/java" -type d \
    \( -iname "*controller*" -o -iname "*resource*" -o -iname "*endpoint*" \
       -o -iname "*service*" -o -iname "*usecase*" -o -iname "*repository*" \
       -o -iname "*dao*" -o -iname "*domain*" -o -iname "*model*" \
       -o -iname "*entity*" -o -iname "*dto*" -o -iname "*mapper*" \) \
    | sed "s|^$PROJECT_ROOT/||" | sort -u | head -n 40 || true)
  if [[ -n "$PKG_LIST" ]]; then
    PACKAGES_JSON=$(printf '%s\n' "$PKG_LIST" | awk 'BEGIN{printf "["} {if(NR>1) printf ","; printf "\"%s\"", $0} END{printf "]"}')
  fi
fi

FIXTURES_JSON="[]"
if [[ -d "$PROJECT_ROOT/src/test/java" ]]; then
  FIX_LIST=$(find "$PROJECT_ROOT/src/test/java" -type f \
    \( -iname "*Builder*.java" -o -iname "*Fixture*.java" -o -iname "*Mother*.java" -o -iname "*Factory*.java" \) \
    | sed "s|^$PROJECT_ROOT/||" | sort -u | head -n 30 || true)
  if [[ -n "$FIX_LIST" ]]; then
    FIXTURES_JSON=$(printf '%s\n' "$FIX_LIST" | awk 'BEGIN{printf "["} {if(NR>1) printf ","; printf "\"%s\"", $0} END{printf "]"}')
  fi
fi

cat <<EOF
{
  "project_root": "$PROJECT_ROOT",
  "framework": "$FRAMEWORK",
  "build_tool": "$BUILD_TOOL",
  "build_file": "${BUILD_FILE#$PROJECT_ROOT/}",
  "java_version": "$JAVA_VERSION",
  "docker_available": $DOCKER_AVAILABLE,
  "dependencies": {
    "junit5": $(has_dep "junit-jupiter|spring-boot-starter-test|quarkus-junit5"),
    "spring_boot_test": $(has_dep "spring-boot-starter-test"),
    "quarkus_junit5": $(has_dep "quarkus-junit5"),
    "rest_assured": $(has_dep "rest-assured"),
    "arquillian_or_microshed": $(has_dep "arquillian|microshed"),
    "testcontainers": $(has_dep "testcontainers"),
    "archunit": $(has_dep "archunit"),
    "jqwik": $(has_dep "jqwik"),
    "nullaway": $(has_dep "nullaway"),
    "errorprone": $(has_dep "error_prone|errorprone"),
    "jacoco": $(has_dep "jacoco")
  },
  "detected_packages": $PACKAGES_JSON,
  "existing_test_fixtures": $FIXTURES_JSON
}
EOF
