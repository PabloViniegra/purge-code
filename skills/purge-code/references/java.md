# Java reference

## Version first

Read the Java release from `maven.compiler.release`/`source`, `<release>` or Spring Boot's `<java.version>` in `pom.xml`, from `java.toolchain.languageVersion`, `sourceCompatibility` or `options.release` in `build.gradle(.kts)`, or from `.java-version`/`.sdkmanrc`. Many reductions below need a minimum version. Do not raise it. On Android, library APIs such as `List.of`, `Stream.toList()` and `String.isBlank()` depend on `minSdk` and desugaring, not on the source level. Kotlin projects share the JVM framework traps below; apply Kotlin's own idioms for the reductions.

## Finding candidates

- The build with its existing config: `./mvnw -q verify` or `./gradlew check`. These commands run the static analysis plugins the project already has bound (Checkstyle, PMD, SpotBugs, Error Prone). `verify` also runs integration tests (Failsafe), which may need Docker or a database. Use `test` instead if the user agrees.
- `javac -Xlint:all` warnings (rawtypes, unchecked, deprecation) if the build exposes them. javac has no unused-code lint.
- PMD rules if configured: `UnusedPrivateField`, `UnusedPrivateMethod`, `UnusedLocalVariable`, `UnusedFormalParameter`, `UnnecessaryImport`, `CPD` for duplication.
- Error Prone `UnusedVariable`/`UnusedMethod`, or IntelliJ's "unused declaration" inspection if the user can run it. Do not add plugins to the build.

## Dynamic-usage traps

- **Public API**: in a library, every `public`/`protected` member of an exported package may have external callers. With `module-info.java`, only `exports`ed packages are public, but `opens` packages are reflected on.
- **Reflection and frameworks**: `Class.forName`, `getMethod`, `MethodHandles`, and classes named in strings in config files (`application.yml`, `persistence.xml`, `web.xml`, `logback.xml`, Spring XML).
- **Spring**: beans declared only as interfaces (Feign clients, `@HttpExchange` clients, Spring Data repositories) have no implementation class to find. `@Component`/`@Service`/`@Repository`/`@Controller`/`@Configuration` classes and `@Bean` methods are instantiated by the container without a `new` anywhere. `@RequestMapping`/`@GetMapping` handlers, `@EventListener`, `@Scheduled`, `@PostConstruct`/`@PreDestroy`, `@ConditionalOn*`, `@Profile`, `@ConfigurationProperties` fields bound from YAML keys, SpEL in `@Value("#{...}")` and `@PreAuthorize`, AOP pointcuts that match methods by name or package, and `META-INF/spring/*.imports` or `spring.factories`.
- **Spring Data derived queries**: `findByEmailAndStatus` in a repository interface has no implementation because Spring generates it from the method name. Renaming it changes the query. `NamedQuery` names are referenced by strings.
- **Jakarta EE / CDI**: `@Inject`, `@Produces`, `@Observes`, JAX-RS `@Path` resources, servlets and filters registered by annotation or `web.xml`.
- **Serialization and mapping**: getters, setters, no-arg constructors and fields used by Jackson, Gson, JPA/Hibernate, JAXB, MapStruct and template engines (Thymeleaf `th:text="${user.name}"`, JSP EL, FreeMarker). A getter with no Java callers is often used by a serializer. `serialVersionUID`, `readObject`, `writeObject`, `readResolve` and `writeReplace` are called by Java serialization.
- **Annotation processors and code generation**: Lombok (`@Data`, `@Getter`, `@Builder` generate members you cannot see), MapStruct, Dagger, AutoValue, Immutables, generated sources in `target/generated-sources` or `build/generated`.
- **ServiceLoader**: implementations listed in `META-INF/services/<interface>`.
- **Tests and tooling**: JUnit lifecycle methods, `@MethodSource("name")` factories referenced by string, and bare `@MethodSource` factories bound to the test method with the same name, Mockito `@Mock`/`@InjectMocks`, ArchUnit rules, JMH `@Benchmark`.
- `main` methods, `native` methods called through JNI, `@FunctionalInterface` implementations passed as method references (`this::handle`).
- Overrides: a method with no direct callers may implement an interface or override a superclass method (`equals`, `hashCode`, `toString`, `compareTo`, `run`, `close`). Keep `@Override` methods unless the whole type goes.

## Idiomatic reductions

| Verbose | Idiomatic | Min Java | Watch out |
|---|---|---|---|
| `if (x) return true; else return false;` | `return x;` | any | |
| `else` after `return`/`throw` | drop `else`, outdent | any | |
| `new ArrayList<String>()` | `new ArrayList<>()` | 7 | |
| `try { ... } finally { r.close(); }` | try-with-resources | 7 | exception suppression differs: a failure in `close()` no longer hides the original exception |
| anonymous class implementing a functional interface | lambda or method reference | 8 | `this` inside an anonymous class refers to the anonymous instance; a lambda has no stable identity, which breaks listeners removed by reference |
| `if (map.containsKey(k)) v = map.get(k); else v = d;` | `map.getOrDefault(k, d)` | 8 | differs when the key maps to `null` |
| `x != null ? x : d` | `Objects.requireNonNullElse(x, d)` | 9 | throws if `d` is `null`, and evaluates `d` eagerly. Use `requireNonNullElseGet(x, () -> d)` when `d` has side effects or cost |
| `Collections.unmodifiableList(Arrays.asList(...))` | `List.of(...)` | 9 | `List.of` rejects `null` elements and `contains(null)` throws |
| `Arrays.asList(a, b)` for a constant list | `List.of(a, b)` | 9 | `Arrays.asList` allows `set()`; `List.of` is fully immutable |
| explicit local type when the right side states it | `var` | 10 | only if the project already uses `var` |
| `s.trim().isEmpty()` | `s.isBlank()` | 11 | not equivalent in either direction: `isBlank` treats Unicode whitespace as blank, while `trim` also strips control characters such as `\u0000` |
| `switch` statement with `break` that assigns one variable | switch expression | 14 | a switch expression over an enum without `default` throws `MatchException`/`IncompatibleClassChangeError` for an unknown constant where the statement did nothing; there is no fall-through |
| concatenated multiline string literals | text block | 15 | text blocks strip common indentation and normalize line endings |
| `if (o instanceof Foo) { Foo f = (Foo) o; ... }` | `if (o instanceof Foo f)` | 16 | |
| `.collect(Collectors.toList())` | `.toList()` | 16 | `toList()` returns an unmodifiable list; keep `collect` if callers mutate it |
| final class with private final fields, constructor, accessors, `equals`/`hashCode`/`toString` | `record` | 16 | accessors become `x()` instead of `getX()`, and `toString`, `equals`/`hashCode` and serialization can change. JPA entities cannot be records. Always high risk; only when the class already has value semantics and its `toString` is not logged or asserted |
| `for` loop with `add` | stream | 8 | do not convert loops to streams just to save lines; keep loops with checked exceptions, `break` or side effects |

## Slop specific to Java

- `FooService` interface + `FooServiceImpl` with one implementation and no other consumer.
  *Trap:* keep it if annotations such as `@Transactional` or `@Cacheable` are declared on the interface methods, if the implementation or its methods are `final` (CGLIB proxies cannot subclass them), if tests mock the interface, or if the interface is a published API.
- Getters and setters for fields nobody reads or writes. Check serializers, mappers and templates first (see traps).
- Null checks on values that cannot be `null`: results of `new`, `Optional.orElseThrow()`, parameters already validated by `Objects.requireNonNull` or Lombok's `@NonNull`.
  *Trap:* JSR-305, Spring, JetBrains and Checker Framework `@NonNull` annotations are not enforced at run time. They do not prove a check is unreachable.
- `Optional` used as a field or parameter type, or `Optional.ofNullable(x).isPresent()` instead of `x != null`.
- `catch (Exception e) { throw e; }`. Catch-log-rethrow that logs the same exception several times up the stack is report-only, because removing a log entry changes output.
  *Trap:* `catch (Exception e) { throw new ServiceException(..., e); }` changes the exception type. That is behavior, keep it.
- `throws Exception` on methods that throw nothing checked. Removing it changes callers' compile behavior only if they catch it, so check callers.
- Utility classes that duplicate methods already available from the JDK or from libraries the project already uses (Apache Commons, Guava, Spring `StringUtils`/`CollectionUtils`).
- Builders, factories or strategy patterns for a class with two fields or one implementation.
- Javadoc that restates the signature (`/** Gets the name. @return the name */`). Keep Javadoc on public API of libraries if Checkstyle or the project's convention requires it.
- Hand-written `equals`/`hashCode`/`toString` next to Lombok `@Data`/`@EqualsAndHashCode`/`@ToString`: report only. Lombok skips methods that already exist, so the hand-written version is the live one, and removing it changes equality and printed output.
- Constants classes with duplicated values under different names.
