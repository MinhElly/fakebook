# Fakebook — Read-Only Testing Audit Report

- **Date**: 2026-12-02
- **Workspace**: `C:/Code/fakebook`
- **Audit Mode**: Read-only verification (no source code or existing tests modified, no dependencies installed, no failures fixed, no production execution)
- **Skills Loaded** (`addyosmani/agent-skills` plugin):
  - `test-driven-development` (`C:/Users/admin/.gemini/config/plugins/agent-skills/skills/test-driven-development/SKILL.md`) — applied for stack-first test discovery, test sizing, isolation checks, and evidence-backed reporting.
  - Previously loaded in this session from the prior analysis step: `using-agent-skills` and `ci-cd-and-automation`.

---

## 1. Executive Summary

| Area / Suite | Test Classes / Files | Test Cases | Passed | Failed | Errors | Skipped | Status |
|---|---:|---:|---:|---:|---:|---:|---|
| **Backend Java Unit & ArchUnit (6 modules)** | 155 classes | 509 | 509 | 0 | 0 | 0 | **PASS** |
| **Backend Java Integration (6 modules)** | 59 classes | 610 | 610 | 0 | 0 | 0 | **PASS** *(with test-config warnings/timeouts)* |
| **Python GitOps Unit (`scripts/gitops`)** | 2 files (2 classes) | 11 | 11 | 0 | 0 | 0 | **PASS** |
| **Frontend Node.js Unit Scripts (`frontend/tests/*.test.cjs`)** | 2 scripts | 2 script suites *(10 assertion scenarios)* | 2 | 0 | 0 | 0 | **PASS** |
| **Frontend Playwright Scripts — Default `npm run test:*`** | 5 scripts | — | 0 | 1 verified *(4 same cause)* | 0 | 0 | **FAIL** *(Env/Dependency: `playwright` missing)* |
| **Frontend Playwright Scripts — Cached `PLAYWRIGHT_MODULE` (default shell color)** | 5 scripts | 5 scripts | 2 | 3 *(timeout >60s)* | 0 | 0 | **PARTIAL FAIL** *(Test Impl: ANSI `Local:` parse bug)* |
| **Frontend Playwright Scripts — Diagnostic `PLAYWRIGHT_MODULE` + `NO_COLOR=1`** | 3 timed-out scripts | 3 scripts *(13 PASS groups)* | 3 | 0 | 0 | 0 | **PASS** *(confirms ANSI harness defect)* |
| **Gateway Embedded Webapp (`gateway/src/main/webapp`, Vitest + ESLint)** | 13 spec files | Unknown *(blocked)* | 0 | 0 | 0 | 0 | **NOT RUN** *(Env/Dependency: `gateway/node_modules` has 0 files)* |
| **Full-Stack E2E / Local K8s Runtime Proof (`scripts/validation/`)** | — | — | — | — | — | — | **NOT RUN** *(requires running local Kind + infra stack)* |
| **Load / Performance Tests (k6)** | 0 files | — | — | — | — | — | **NOT RUN** *(removed from repo on 2026-10-05)* |

**Key Highlights**:
- **Zero business logic defects** were observed across all **1,119 Java test cases** (509 unit + 610 integration), **11 Python GitOps tests**, **2 frontend Node.js upload/publication scripts**, and **5 frontend Playwright browser scripts** (once invoked with cached Playwright and `NO_COLOR=1`).
- **Four concrete non-business defects** were uncovered:
  1. `gateway/node_modules` contains **0 files** (empty directory stubs only, missing `.bin/`), preventing `npm run webapp:test` (ESLint + 13 Vitest specs) from executing without reinstalling dependencies.
  2. `playwright` is not declared in `frontend/package.json` `devDependencies` (default `npm run test:browser` fails immediately with `MODULE_NOT_FOUND`), and 2 existing test scripts (`post-publication.test.cjs`, `video-player.browser.cjs`) are not registered in `frontend/package.json`.
  3. Three Playwright harnesses (`loading-history.browser.cjs`, `presence.browser.cjs`, `admin.browser.cjs`) deadlock indefinitely when ANSI color output is active because Vite 8.2.2 prints `\u001b[1mLocal\u001b[22m:` while the scripts check `data.toString().includes("Local:")`.
  4. `mediaService` and `commentService` integration test suites take **7m 09s** and **7m 18s** respectively because Spring Cloud Stream's Kafka binder attempts to provision topics against `localhost:9092` on every non-Kafka Spring test context (60s `TimeoutException` per context + 30s forced Surefire/Failsafe JVM shutdown kill).

---

## 2. Local Environment Verification

| Tool / Requirement | Status | Observed Version / Details |
|---|---|---|
| **Java (JDK)** | Available | `21.0.11` LTS (Oracle Java HotSpot 64-Bit Server VM, `C:\Program Files\Java\jdk-21.0.11`) |
| **Maven Wrapper (`mvnw.cmd`)** | Available | Apache Maven `3.9.16` (cached under `C:\Users\admin\.m2\wrapper\dists\apache-maven-3.9.16`) |
| **Node.js & npm** | Available | Node.js `v24.16.0`, npm `11.7.0` |
| **Python** | Available | Python `3.13.0` |
| **Docker Engine** | Available | Docker Desktop `29.8.2` (Linux containers). Required Testcontainers images already cached locally: `mariadb:12.3.3`, `redis:8.10.1`, `apache/kafka-native:4.3.1`, `testcontainers/ryuk:0.14.0` |
| **Google Chrome** | Available | `C:\Program Files\Google\Chrome\Application\chrome.exe` present |
| **Playwright** | **Not installed in project / global npm** | `require.resolve('playwright')` failed (`Cannot find module 'playwright'`); `PLAYWRIGHT_MODULE` unset. Pre-existing cache found at `C:\Users\admin\AppData\Local\npm-cache\_npx\d537ee5ee2a13f03\node_modules\playwright` and `C:\Users\admin\AppData\Local\ms-playwright` (used read-only via `PLAYWRIGHT_MODULE` without installing packages) |
| **`frontend/node_modules`** | Available | Present and functional (Vite 8.2.2, TypeScript, etc.) |
| **`gateway/node_modules`** | **Broken / Empty** | Directory exists with sub-folders (`eslint`, `vitest`, etc.) but contains **0 files** and **no `.bin/` directory** |

### Read-Only & Isolation Safeguards Applied
- **Spotless safety**: All 6 Maven POMs bind `spotless-maven-plugin:3.10.0` goal `apply` to `process-sources`. Every Maven invocation passed `"-Dspotless.apply.skip=true"` and offline flag `-o` (preventing source modification and dependency downloads). Maven logs confirmed `[INFO] Spotless apply skipped` on every module.
- **Gateway npm safety**: Every Maven command on `gateway` passed `"-Dskip.installnodenpm" "-Dskip.npm"` so `frontend-maven-plugin` did not download Node/npm or run `npm ci`.
- **Integration test isolation**: Verified all 6 `src/test/resources/config/application.yml` files disable Consul (`consul.enabled: false`), disable external OIDC (`issuer-uri: http://DO_NOT_CALL:9080/realms/jhipster`), target `http://127.0.0.1:8080`, and use isolated Testcontainers (or H2 in `userService`).
- **Windows sandbox note**: Running Maven inside the restricted Windows sandbox failed on `spring-boot:build-info` writing to pre-existing `target\classes\META-INF\build-info.properties` (`Access is denied` due to Windows ACLs on host-created `target/`), and `docker info` failed on `npipe:////./pipe/docker_engine`. Maven, Docker-backed ITs, and Playwright browser runs were therefore executed outside the sandbox with `-o` and `-Dspotless.apply.skip=true`.

---

## 3. Module-by-Module Test Results

### 3.1 `gateway` (Java Backend)

#### Unit Tests
- **Command**: `.\mvnw.cmd -ntp -o test "-Dspotless.apply.skip=true" "-Dskip.installnodenpm" "-Dskip.npm"`
- **Execution Time**: `41.43s` (Maven total `39.487s`, Surefire test sum `18.68s`) | **Exit Code**: `0`
- **Test Classes vs. Test Cases**: **17 test classes** / **57 test cases**
- **Results**: 57 Passed, 0 Failed, 0 Errors, 0 Skipped
- **JaCoCo Coverage (`target/site/jacoco/jacoco.xml`)**:
  - Instruction: `18.81%` (1,612 / 8,568) | Branch: `11.91%` (81 / 680) | Line: `22.39%` (379 / 1,693) | Method: `26.89%` (153 / 569) | Class: `29.90%` (29 / 97)

#### Integration Tests
- **Command**: `.\mvnw.cmd -ntp -o verify "-Dspotless.apply.skip=true" "-Dskip.installnodenpm" "-Dskip.npm" "-DskipUnitTests"` *(Note: Surefire ignores `-DskipUnitTests` so full Surefire + Failsafe + Modernizer + Checkstyle ran)*
- **Execution Time**: `120.59s` (Maven total `01:58 min`, Failsafe test sum `70.43s`) | **Exit Code**: `0`
- **Test Classes vs. Test Cases**: **13 IT classes** / **91 test cases** *(using MariaDB 12.3.3 + Redis 8.10.1 Testcontainers + BlockHound)*
- **Results**: 91 Passed, 0 Failed, 0 Errors, 0 Skipped | Checkstyle: `0` violations
- **JaCoCo Coverage (`target/site/jacoco-it/jacoco.xml`)**:
  - Instruction: `53.59%` (4,592 / 8,568) | Branch: `39.26%` (267 / 680) | Line: `55.11%` (933 / 1,693) | Method: `60.11%` (342 / 569) | Class: `79.38%` (77 / 97)
- **Next Actions**: Add merged JaCoCo report (`jacoco:merge`) and baseline coverage checks; increase unit coverage for reactive filters/handlers.

---

### 3.2 `gateway` (Embedded JHipster Webapp — Vitest & ESLint)

- **Command Attempted**: `npm run webapp:test` (runs `pretest` → `eslint .`, then `vitest run --coverage`)
- **Diagnostic Check Attempted**: `node ./node_modules/eslint/bin/eslint.js .` and `node ./node_modules/vitest/vitest.mjs run --coverage`
- **Execution Time**: `1.85s` (`npm run webapp:test`) | **Exit Code**: `1`
- **Test Files / Test Cases**: **13 spec files** (`src/main/webapp/app/**/*.spec.{ts,tsx}`) — **NOT RUN** (0 executed)
- **Coverage**: **N/A** (`gateway/target/test-results/` does not exist)
- **Failure Evidence**:
  ```text
  > gateway@0.0.1-SNAPSHOT lint
  > eslint .
  'eslint' is not recognized as an internal or external command
  ```
  Filesystem audit confirmed `Test-Path gateway/node_modules/.bin` is `False` and `(Get-ChildItem -Recurse -File gateway/node_modules).Count` is `0`.
- **Classification**: **Environment / Dependency Failure**
- **Root Cause Hypothesis**: `gateway/node_modules` was left as empty directory skeletons (likely from an interrupted deletion/cleanup on 2026-11-05) without any JS files or `.bin` shims.
- **Recommended Next Actions**: Decide whether `gateway/src/main/webapp` is still supported (since `frontend/` is the active React 19 SPA). If supported, approve running `npm ci` in `gateway/` and wire `npm run webapp:test` into CI; otherwise disable the default `webapp` Maven profile.

---

### 3.3 `userService`

#### Unit Tests
- **Command**: `.\mvnw.cmd -ntp -o test "-Dspotless.apply.skip=true"`
- **Execution Time**: `64.12s` (Maven total `01:02 min`, Surefire test sum `37.75s`) | **Exit Code**: `0`
- **Test Classes vs. Test Cases**: **40 test classes** / **117 test cases**
- **Results**: 117 Passed, 0 Failed, 0 Errors, 0 Skipped
- **JaCoCo Coverage (`target/site/jacoco/jacoco.xml`)**:
  - Instruction: `46.22%` (7,130 / 15,427) | Branch: `30.61%` (382 / 1,248) | Line: `48.64%` (1,542 / 3,170) | Method: `58.69%` (537 / 915) | Class: `80.00%` (108 / 135)

#### Integration Tests
- **Command**: `.\mvnw.cmd -ntp -o verify "-Dspotless.apply.skip=true" "-DskipUnitTests"`
- **Execution Time**: `150.12s` (Maven total `02:28 min`, Failsafe test sum `82.80s`) | **Exit Code**: `0`
- **Test Classes vs. Test Cases**: **12 IT classes** / **154 test cases** *(H2 in-memory DB + `UserCacheRedisIT` with Redis 8.10.1 Testcontainer)*
- **Results**: 154 Passed, 0 Failed, 0 Errors, 0 Skipped | Checkstyle: `0` violations
- **JaCoCo Coverage (`target/site/jacoco-it/jacoco.xml`)**:
  - Instruction: `49.35%` (7,613 / 15,427) | Branch: `32.21%` (402 / 1,248) | Line: `55.14%` (1,748 / 3,170) | Method: `55.85%` (511 / 915) | Class: `74.81%` (101 / 135)
- **Non-Failing Observations (Configuration / Test Implementation)**:
  - Runs `@IntegrationTest` against **H2** (`jdbc:h2:mem:userservice`), unlike all 5 other services which test against MariaDB 12.3.3 Testcontainers.
  - Background Kafka consumer `consumer-userservice-admin-audit` and Zipkin reporter repeatedly log connection warnings against `localhost:9092` and Zipkin during tests.
  - Compiler warnings for deprecated `GenericJackson2JsonRedisSerializer` in `UserProfileServiceTest.java:79-80`.
  - Duplicate class entries in `IntegrationTest.java` (`TestSecurityConfiguration.class`, `JacksonHibernateConfiguration.class`).
- **Recommended Next Actions**: Migrate `userService` `@IntegrationTest` to `DatabaseTestcontainer` (`mariadb:12.3.3`), disable Kafka listener auto-startup and Zipkin export in test profile, and deduplicate `IntegrationTest.java`.

---

### 3.4 `postService`

#### Unit Tests
- **Command**: `.\mvnw.cmd -ntp -o test "-Dspotless.apply.skip=true"`
- **Execution Time**: `38.65s` (Maven total `36.489s`, Surefire test sum `15.14s`) | **Exit Code**: `0`
- **Test Classes vs. Test Cases**: **32 test classes** / **111 test cases**
- **Results**: 111 Passed, 0 Failed, 0 Errors, 0 Skipped
- **JaCoCo Coverage (`target/site/jacoco/jacoco.xml`)**:
  - Instruction: `34.43%` (4,855 / 14,101) | Branch: `24.79%` (331 / 1,335) | Line: `39.51%` (1,106 / 2,799) | Method: `48.83%` (376 / 770) | Class: `41.22%` (54 / 131)

#### Integration Tests
- **Command**: `.\mvnw.cmd -ntp -o verify "-Dspotless.apply.skip=true" "-DskipUnitTests"`
- **Execution Time**: `142.28s` (Maven total `02:20 min`, Failsafe test sum `80.58s`) | **Exit Code**: `0`
- **Test Classes vs. Test Cases**: **12 IT classes** / **121 test cases** *(MariaDB 12.3.3 + Redis 8.10.1 Testcontainers)*
- **Results**: 121 Passed, 0 Failed, 0 Errors, 0 Skipped | Checkstyle: `0` violations
- **JaCoCo Coverage (`target/site/jacoco-it/jacoco.xml`)**:
  - Instruction: `56.37%` (7,949 / 14,101) | Branch: `36.70%` (490 / 1,335) | Line: `55.98%` (1,567 / 2,799) | Method: `59.09%` (455 / 770) | Class: `80.15%` (105 / 131)
- **Non-Failing Observations (Configuration)**:
  - Failsafe logged `[ERROR] Surefire is going to kill self fork JVM. The exit has elapsed 30 seconds after System.exit(0).` while `postService-producer-1` (Namastack Outbox Kafka producer) retried `localhost:9092`, adding 30s to every run.
  - MapStruct compile warning: `PostMapper.java:[11,8] Unmapped target property: "mediaIds"`.
- **Recommended Next Actions**: Disable outbox Kafka polling/producer auto-startup in non-Kafka IT profiles to eliminate the 30s shutdown hang; explicitly map or ignore `mediaIds` in `PostMapper`.

---

### 3.5 `mediaService`

#### Unit Tests
- **Command**: `.\mvnw.cmd -ntp -o test "-Dspotless.apply.skip=true"`
- **Execution Time**: `24.06s` (Maven total `21.231s`, Surefire test sum `11.81s`) | **Exit Code**: `0`
- **Test Classes vs. Test Cases**: **18 test classes** / **66 test cases**
- **Results**: 66 Passed, 0 Failed, 0 Errors, 0 Skipped
- **JaCoCo Coverage (`target/site/jacoco/jacoco.xml`)**:
  - Instruction: `41.65%` (3,540 / 8,499) | Branch: `32.51%` (288 / 886) | Line: `44.61%` (712 / 1,596) | Method: `48.43%` (216 / 446) | Class: `35.80%` (29 / 81)

#### Integration Tests
- **Command**: `.\mvnw.cmd -ntp -o verify "-Dspotless.apply.skip=true"`
- **Execution Time**: `431.19s` (Maven total `07:09 min`, Failsafe test sum `373.22s`) | **Exit Code**: `0`
- **Test Classes vs. Test Cases**: **7 IT classes** / **97 test cases** *(MariaDB 12.3.3 Testcontainer + `MediaCleanupKafkaIT` with `apache/kafka-native:4.3.1` Testcontainer)*
- **Results**: 97 Passed, 0 Failed, 0 Errors, 0 Skipped | Checkstyle: `0` violations
- **JaCoCo Coverage (`target/site/jacoco-it/jacoco.xml`)**:
  - Instruction: `42.77%` (3,635 / 8,499) | Branch: `27.09%` (240 / 886) | Line: `50.31%` (803 / 1,596) | Method: `58.30%` (260 / 446) | Class: `72.84%` (59 / 81)
- **Non-Failing Observations (Configuration Defect)**:
  - `MediaCleanupKafkaIT` passed in `42.15s` with its dedicated `KafkaContainer`, but every subsequent non-Kafka Spring test context (`HibernateTimeZoneIT`, `PlaybackResourceIT`, etc.) attempted to provision `processMediaCleanup-in-0` via `KafkaTopicProvisioner` against `localhost:9092`, hitting a **60-second `TimeoutException`** (`Failed to create consumer binding; retrying in 30 seconds`) per context, followed by a 30s forced JVM shutdown kill.
- **Recommended Next Actions**: Configure `spring.cloud.stream.bindings.processMediaCleanup-in-0.consumer.auto-startup=false` (or use `TestChannelBinderConfiguration` / disable Kafka binder auto-provisioning) in `mediaService/src/test/resources/config/application.yml` while keeping it enabled in the `kafka` profile used by `MediaCleanupKafkaIT`. This will cut `mediaService` verify time from ~7m down to ~1.5m.

---

### 3.6 `commentService`

#### Unit Tests
- **Command**: `.\mvnw.cmd -ntp -o test "-Dspotless.apply.skip=true"`
- **Execution Time**: `25.05s` (Maven total `23.156s`, Surefire test sum `11.66s`) | **Exit Code**: `0`
- **Test Classes vs. Test Cases**: **27 test classes** / **90 test cases**
- **Results**: 90 Passed, 0 Failed, 0 Errors, 0 Skipped
- **JaCoCo Coverage (`target/site/jacoco/jacoco.xml`)**:
  - Instruction: `38.27%` (3,390 / 8,857) | Branch: `32.41%` (245 / 756) | Line: `43.01%` (784 / 1,823) | Method: `49.82%` (271 / 544) | Class: `39.80%` (39 / 98)

#### Integration Tests
- **Command**: `.\mvnw.cmd -ntp -o verify "-Dspotless.apply.skip=true"`
- **Execution Time**: `441.03s` (Maven total `07:18 min`, Failsafe test sum `384.42s`) | **Exit Code**: `0`
- **Test Classes vs. Test Cases**: **8 IT classes** / **76 test cases** *(MariaDB 12.3.3 + Redis 8.10.1 Testcontainers)*
- **Results**: 76 Passed, 0 Failed, 0 Errors, 0 Skipped | Checkstyle: `0` violations
- **JaCoCo Coverage (`target/site/jacoco-it/jacoco.xml`)**:
  - Instruction: `47.32%` (4,191 / 8,857) | Branch: `28.17%` (213 / 756) | Line: `53.10%` (968 / 1,823) | Method: `60.66%` (330 / 544) | Class: `78.57%` (77 / 98)
- **Non-Failing Observations (Configuration Defect)**:
  - Same Kafka `AdminClient` timeout as `mediaService`: `HibernateTimeZoneIT` (`102.5s`), `CommentReactionResourceIT` (`73.23s`), `CommentResourceIT` (`69.56s`), `CommentSummaryCacheIT` (`60.52s`), plus 30s forced JVM shutdown kill from `commentService-producer-1` and `consumer-commentservice-moderation` retrying `localhost:9092`.
- **Recommended Next Actions**: Disable Kafka binder topic provisioning and outbox/listener auto-startup in `commentService/src/test/resources/config/application.yml` to save ~5+ minutes per run.

---

### 3.7 `feedService`

#### Unit Tests
- **Command**: `.\mvnw.cmd -ntp -o test "-Dspotless.apply.skip=true"`
- **Execution Time**: `18.74s` (Maven total `16.832s`, Surefire test sum `11.54s`) | **Exit Code**: `0`
- **Test Classes vs. Test Cases**: **21 test classes** / **68 test cases**
- **Results**: 68 Passed, 0 Failed, 0 Errors, 0 Skipped
- **JaCoCo Coverage (`target/site/jacoco/jacoco.xml`)**:
  - Instruction: `29.24%` (1,949 / 6,665) | Branch: `20.00%` (137 / 685) | Line: `34.15%` (419 / 1,227) | Method: `43.66%` (148 / 339) | Class: `42.67%` (32 / 75)

#### Integration Tests
- **Command**: `.\mvnw.cmd -ntp -o verify "-Dspotless.apply.skip=true"`
- **Execution Time**: `100.22s` (Maven total `01:38 min`, Failsafe test sum `66.35s`) | **Exit Code**: `0`
- **Test Classes vs. Test Cases**: **7 IT classes** / **71 test cases** *(MariaDB 12.3.3 Testcontainer)*
- **Results**: 71 Passed, 0 Failed, 0 Errors, 0 Skipped | Checkstyle: `0` violations
- **JaCoCo Coverage (`target/site/jacoco-it/jacoco.xml`)**:
  - Instruction: `58.24%` (3,882 / 6,665) | Branch: `42.19%` (289 / 685) | Line: `59.41%` (729 / 1,227) | Method: `61.06%` (207 / 339) | Class: `77.33%` (58 / 75)
- **Non-Failing Observations**: Background `consumer-feedservice-moderation` logs `localhost:9092` disconnect warnings during tests (did not trigger shutdown hang).

---

### 3.8 `frontend` (Primary React 19 SPA)

#### Node.js Unit Test Scripts
| Script | Registered in `package.json`? | Command | Time | Exit Code | Result |
|---|---|---|---:|---:|---|
| `tests/post-upload.test.cjs` | Yes (`test:post-upload`) | `node tests/post-upload.test.cjs` | `1.50s` | `0` | **PASS** *(chunk boundaries, retry same chunk/id, no Bearer to provider, cached completion, resume after abort, publication binding)* |
| `tests/post-publication.test.cjs` | **No** | `node tests/post-publication.test.cjs` | `0.21s` | `0` | **PASS** *(recover committed lost response; reject PENDING/CANCELLED/offline/media mismatch)* |

- **Coverage**: **N/A** (custom `node:assert/strict` scripts transpiling TS via `typescript.transpileModule`, no coverage instrumentation or Vitest configured).

#### Playwright Browser Test Scripts
1. **Default Invocation (`npm run test:browser` with no env overrides)**:
   - **Command**: `npm run test:browser` (`node tests/loading-history.browser.cjs`)
   - **Execution Time**: `1.45s` | **Exit Code**: `1`
   - **Failure Evidence**: `Error: Cannot find module 'playwright'` at `tests/loading-history.browser.cjs:1:22`.
   - **Impact**: All 5 `tests/*.browser.cjs` scripts fail identically under default Node resolution because `playwright` is absent from `frontend/package.json` `devDependencies` and global `node_modules`.

2. **Execution Using Pre-Existing Local Cache (`PLAYWRIGHT_MODULE` set, default shell color env, 60s timeout per script)**:

| Script | Registered in `package.json`? | Vite Startup Mode | Time | Exit Code | Result |
|---|---|---|---:|---:|---|
| `tests/loading-history.browser.cjs` | Yes (`test:browser`) | `spawn(vite.js)` + stdout `includes("Local:")` | `>60.02s` | Timeout (killed) | **FAIL (Timeout)** |
| `tests/presence.browser.cjs` | Yes (`test:presence`) | `spawn(vite.js)` + stdout `includes("Local:")` | `>60.03s` | Timeout (killed) | **FAIL (Timeout)** |
| `tests/admin.browser.cjs` | Yes (`test:admin`) | `spawn(vite.js)` + stdout `includes("Local:")` | `>60.01s` | Timeout (killed) | **FAIL (Timeout)** |
| `tests/post-attachments.browser.cjs` | Yes (`test:post-attachments`) | Programmatic `vite.createServer({ port: 0 })` | `18.18s` | `0` | **PASS** *(8/8 PASS groups)* |
| `tests/video-player.browser.cjs` | **No** | Programmatic `vite.createServer({ port: 0 })` | `3.56s` | `0` | **PASS** *(1/1 PASS group)* |

3. **Root-Cause Diagnostic Proof (`PLAYWRIGHT_MODULE` + `NO_COLOR=1` + `FORCE_COLOR=0`, zero file edits)**:
   - Raw byte inspection of `node node_modules/vite/bin/vite.js` piped stdout returned:
     ```json
     "\n  \u001b[32m\u001b[1mVITE\u001b[22m v8.2.2\u001b[39m  \u001b[2mready in \u001b[0m\u001b[1m1441\u001b[22m\u001b[2m\u001b[0m ms\u001b[22m\n\n  \u001b[32m➜\u001b[39m  \u001b[1mLocal\u001b[22m:   \u001b[36mhttp://127.0.0.1:\u001b[1m5195\u001b[22m/\u001b[39m\n"
     ```
     Because Vite wraps `Local` in ANSI bold sequences (`\u001b[1mLocal\u001b[22m:`), `data.toString().includes("Local:")` evaluates to **`false`**, deadlocking the 3 scripts before Chrome ever launches.
   - Re-running those 3 scripts with `NO_COLOR=1` and `FORCE_COLOR=0`:
     - `tests/loading-history.browser.cjs`: **PASS** (`EXIT=0`, `41.13s`, 11/11 `PASS` groups)
     - `tests/presence.browser.cjs`: **PASS** (`EXIT=0`, `13.35s`, `Presence browser checks PASS`)
     - `tests/admin.browser.cjs`: **PASS** (`EXIT=0`, `20.46s`, `PASS: charts 7/30 days...`)
   - **Additional Artifact Side-Effect**: `post-attachments.browser.cjs` and `video-player.browser.cjs` wrote 6 PNG screenshots to `C:\Code\fakebook\work\*.png`, which is **not** in `.gitignore` (removed after verification to keep the working tree clean).

---

### 3.9 `scripts/gitops` (Python Unit Tests)

- **Command**: `python -m unittest discover -s scripts/gitops -p "test_*.py" -v`
- **Execution Time**: `6.03s` (unittest runner `5.529s`) | **Exit Code**: `0`
- **Test Classes vs. Test Cases**: **2 test classes** (`LocalReleaseTests` in `test_local_release.py` with 6 cases, `ReleaseTests` in `test_release.py` with 5 cases) / **11 test cases**
- **Results**: 11 Passed, 0 Failed, 0 Errors, 0 Skipped
- **Coverage**: **N/A** (stdlib `unittest` without `coverage.py`)

---

### 3.10 Unavailable / `NOT RUN` Suites

| Suite | Status | Reason |
|---|---|---|
| `gateway/src/main/webapp` Vitest (13 specs) & ESLint | **NOT RUN** | `gateway/node_modules` has 0 files / missing `.bin`; dependency installation prohibited without approval |
| `scripts/validation/*` (local K8s HTTP/SSE proof, backup/restore, pod recovery, friendship proof, observability) | **NOT RUN** | Requires live local Kind Kubernetes cluster + full Docker Compose infrastructure stack |
| k6 Load / Performance Tests | **NOT RUN** | Removed from repository on `2026-10-05` (`docs/08-testing/load-testing.md`) |
| Automated Full-Stack E2E Tests | **NOT RUN** | No full-stack E2E suite exists in repository |

---

## 4. Failure & Defect Classification

### A. Business Logic Defects
- **None observed** across all executed backend unit (509), backend integration (610), Python GitOps (11), frontend Node (2), and frontend Playwright browser tests (5, once run with `PLAYWRIGHT_MODULE` + `NO_COLOR=1`).

### B. Test Implementation Defects
1. **ANSI-sensitive Vite readiness check in 3 Playwright scripts** (`frontend/tests/loading-history.browser.cjs:91`, `presence.browser.cjs:48`, `admin.browser.cjs:38`): Checking `data.toString().includes("Local:")` deadlocks forever whenever ANSI color escapes (`\u001b[1mLocal\u001b[22m:`) are emitted by Vite 8.2.2.
   - *Fix*: Migrate these 3 harnesses to Vite's programmatic `createServer({ server: { port: 0 } })` API (matching `post-attachments.browser.cjs` and `video-player.browser.cjs`) or strip ANSI codes / pass `NO_COLOR=1`.
2. **Untracked screenshot output directory (`work/`)** in `frontend/tests/post-attachments.browser.cjs` and `frontend/tests/video-player.browser.cjs`: Writes 6 PNGs into repo-root `work/` instead of `.artifacts/` (which is gitignored).
   - *Fix*: Redirect output to `.artifacts/` (consistent with `loading-history`, `presence`, `admin`) or add `work/` to `.gitignore`.
3. **Duplicate `@SpringBootTest` class declarations** in `userService/src/test/java/com/minh/fakebook/user/IntegrationTest.java:16-24`.

### C. Configuration Defects
1. **Kafka binder topic provisioning timeouts in `mediaService` and `commentService` integration tests**: Non-Kafka `@IntegrationTest` contexts fail to reach `localhost:9092` and wait 60s per context for `KafkaTopicProvisioner` timeouts + 30s forced Failsafe JVM shutdown kill, inflating build times to **7m 09s** and **7m 18s**.
2. **Outbox Kafka producer shutdown hang in `postService` ITs**: Adds a 30s forced JVM kill (`Surefire is going to kill self fork JVM`) at the end of Failsafe.
3. **Active Kafka consumers & Zipkin span export in `test` profile** (`userService`, `feedService`, `mediaService`, `commentService`): Produce continuous `ConnectException` / `localhost:9092` warning noise during offline test runs.
4. **Undeclared Playwright dependency & unregistered scripts in `frontend/package.json`**: `playwright` is not in `devDependencies`, and `tests/post-publication.test.cjs` + `tests/video-player.browser.cjs` are absent from `scripts`. None of the 7 `frontend/tests/*` scripts are wired into `.github/workflows/ci.yml`.
5. **Database parity gap in `userService`**: Only backend service still running `@IntegrationTest` on H2 instead of MariaDB 12.3.3 Testcontainers.
6. **No combined JaCoCo coverage report or coverage gate**: `jacoco:report` and `jacoco:report-integration` remain separate with no `jacoco:check` minimum threshold, and branch coverage on standalone reports is low (11.91%–42.19%).

### D. Environment / Dependency Failures
1. **Corrupted/empty `gateway/node_modules`**: Contains 0 files and no `.bin/` directory, causing `npm run webapp:test` to fail immediately with `'eslint' is not recognized`.
2. **Playwright not installed in project/global npm**: Default `npm run test:browser` fails with `MODULE_NOT_FOUND` unless `PLAYWRIGHT_MODULE` is pointed to an external installation/cache.
3. **Windows sandbox write ACLs on existing `target/` directories**: Pre-existing `target/` artifacts created under host ACLs block Maven `spring-boot:build-info` inside restricted sandboxes.

---

## 5. Prioritized Recommended Next Actions

1. **[P0 — High ROI] Fix `mediaService`, `commentService`, and `postService` test Kafka configuration**: Disable Kafka binder auto-startup / outbox polling in `src/test/resources/config/application.yml` (keeping Kafka enabled only under the `kafka` profile for `MediaCleanupKafkaIT`). Expected impact: **~10+ minutes shaved off CI/local `verify` runs** and elimination of forced 30s JVM kills.
2. **[P0 — Unblock Frontend Tests] Stabilize and wire `frontend/tests/*` into CI**:
   - Declare `playwright` in `frontend/package.json` `devDependencies` (after approval).
   - Register `post-publication.test.cjs` and `video-player.browser.cjs` in `frontend/package.json`.
   - Fix the ANSI `Local:` deadlock in `loading-history.browser.cjs`, `presence.browser.cjs`, and `admin.browser.cjs` (prefer `vite.createServer({ port: 0 })`).
   - Move `work/` screenshot outputs under `.artifacts/`.
   - Run all Node + Playwright tests in `.github/workflows/ci.yml`.
3. **[P1 — Clarify Gateway Webapp] Resolve `gateway/src/main/webapp` status**: Either run `npm ci` (with approval) and execute `npm run webapp:test` in CI, or remove the default `webapp` profile from `gateway/pom.xml`.
4. **[P1 — Database Parity & Coverage] Harden backend quality gates**: Migrate `userService` `@IntegrationTest` from H2 to `DatabaseTestcontainer` (`mariadb:12.3.3`), add `jacoco:merge` + non-regression `jacoco:check` floor thresholds, and fix the `PostMapper` unmapped `mediaIds` warning.
5. **[P2 — Test Pyramid Balance] Add Vitest + React Testing Library to `frontend/`**: Replace ad-hoc `ts.transpileModule` `.cjs` harnesses with proper Vitest unit/component tests and coverage reporting.

---

## 6. Final Git Diff & Read-Only Integrity Verification

Baseline `git status` recorded **before** any test commands were executed showed two pre-existing unstaged modifications:
- `M gateway/src/main/resources/config/application.yml` (+2 lines: `client-id` / `client-secret` env placeholders)
- `M userService/src/main/resources/config/application-dev.yml` (+3 lines: optional `infrastructure/.env` import)

Post-audit verification confirmed:
- Zero tracked source or test files were modified by Maven (`Spotless apply skipped` verified across all 6 services), Node.js, Playwright, or Python.
- The 6 temporary PNG screenshots written by `post-attachments.browser.cjs` and `video-player.browser.cjs` into untracked `work/` were removed after documenting the finding.
- The **only** new file introduced in the repository is this audit report: `docs/ai-audit/01-testing-report.md`.
