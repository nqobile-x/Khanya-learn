"""Short notes for every lesson, so each one teaches something with no AI and very little data.

Each entry: the big idea, points to remember, and the mistake to watch for. `Backticks` mark code.
"""

from __future__ import annotations

from typing import NamedTuple


class Notes(NamedTuple):
    idea: str
    points: tuple[str, ...]
    watch: str


NOTES: dict[str, Notes] = {
    # ── Python ──
    "python-1": Notes(
        "A function is a named piece of work. You give it inputs, it does one job, and it hands back a result with `return`.",
        (
            "`def is_even(n):` defines the function. Nothing runs until you call it, like `is_even(4)`.",
            "`if`, `elif` and `else` choose a path. `for` repeats once per item, `while` repeats until its condition is false.",
            "`%` gives the remainder, so `n % 2 == 0` is true for even numbers.",
        ),
        "`print` shows a value on screen, `return` gives it back to the caller. A function with no `return` gives back `None`.",
    ),
    "python-2": Notes(
        "A list keeps things in order. A dictionary looks things up by a key. Most everyday Python is moving data between the two.",
        (
            "`squares = [n * n for n in numbers if n % 2 == 0]` builds a new list in one line. Read it as: this, for each item, if it qualifies.",
            "`prices['bread']` raises `KeyError` if the key is missing. `prices.get('bread', 0)` gives you a default instead.",
            "Checking `x in some_dict` or `x in some_set` stays fast as the data grows. Checking a list gets slower.",
        ),
        "`b = a` does not copy a list. Both names point at the same one. Use `a.copy()` when you need your own.",
    ),
    "python-3": Notes(
        "Files can be missing, locked or full of surprises. Good code opens them safely and says something useful when it goes wrong.",
        (
            "`with open('notes.txt', encoding='utf-8') as f:` closes the file for you, even if an error happens inside.",
            "Catch the error you expect: `except FileNotFoundError:`. Let the ones you don't expect show themselves.",
            "Loop over the file with `for line in f:` to read big files without loading them whole.",
        ),
        "A bare `except:` followed by `pass` hides every problem, including typos in your own code.",
    ),
    "python-4": Notes(
        "A class describes a kind of thing: what it knows (attributes) and what it can do (methods). Each object is one real example of it.",
        (
            "`__init__` runs when you create an object. `self` is that particular object.",
            "Put the rules inside the class. If `withdraw()` checks the balance, no other code can forget to.",
            "`__repr__` decides how the object looks when you print it while debugging.",
        ),
        "A list written directly in the class body is shared by every object. Create it inside `__init__` instead.",
    ),
    "python-5": Notes(
        "A module is just a `.py` file you can import. A virtual environment keeps each project's packages separate, so upgrading one project can't break another.",
        (
            "`import helpers` finds `helpers.py` in the same folder, then you call `helpers.greet('Thabo')`.",
            "`python -m venv .venv` makes an environment. Activate it before you install anything.",
            "Write exact versions in a requirements file or lock file so everyone runs the same thing.",
        ),
        "Naming your own file `random.py` or `json.py` hides Python's built-in module of the same name.",
    ),
    "python-6": Notes(
        "An API lets your program ask another computer for data over the internet, usually as JSON. The network will fail one day, so plan for it.",
        (
            "Always pass a timeout: `requests.get(url, timeout=10)`. Without one, your program can wait forever.",
            "`response.raise_for_status()` turns a 404 or 500 into an error you can catch.",
            "`response.json()` gives you ordinary dictionaries and lists.",
        ),
        "Never write an API key in your code. Read it from an environment variable, or anyone who sees the code can use it.",
    ),
    "python-7": Notes(
        "A test is code that checks your code. It lets you change things later and know within seconds whether you broke something.",
        (
            "With pytest, any function named `test_...` in a file named `test_...py` is found and run.",
            "Arrange, act, assert: set up the data, call the function, check the result.",
            "Test the edges: empty input, zero, one item, a negative number, the wrong type.",
        ),
        "Watch a new test fail once before you trust it. A test that can't fail proves nothing.",
    ),
    "python-8": Notes(
        "Type hints say what a function expects and returns. A dataclass gives you a small class for holding data without the repetitive code.",
        (
            "`def total(items: list[Item]) -> float:` tells the reader and the editor what goes in and comes out.",
            "`@dataclass` writes `__init__`, `__repr__` and `==` for you from the fields you list.",
            "A checker such as mypy or Pyright reads the hints and finds mismatches before you run anything.",
        ),
        "Python doesn't enforce hints while running. `total('hello')` still runs, and fails somewhere less obvious.",
    ),
    # ── Java ──
    "java-1": Notes(
        "Encapsulation means an object looks after its own data. Fields are `private`, and other code has to go through methods that keep the rules.",
        (
            "The constructor sets up a valid object from the start.",
            "A `withdraw` method can refuse a bad amount. A public `balance` field can't refuse anything.",
            "Mark fields `final` when they should never change after construction.",
        ),
        "Adding a getter and a setter for every field brings you back to public fields. Offer actions, such as `deposit`, instead.",
    ),
    "java-2": Notes(
        "Collections hold groups of objects. Streams describe what you want done to them, step by step, without writing the loop.",
        (
            "`List` keeps order, `Set` refuses duplicates, `Map` finds a value by its key.",
            "`numbers.stream().filter(n -> n % 2 == 0).map(n -> n * n).toList()` reads top to bottom: keep the evens, square them, collect.",
            "Nothing happens until a final step such as `toList()`, `count()` or `forEach()`.",
        ),
        "`List.of(...)` can't be changed. Calling `add` on it throws `UnsupportedOperationException`.",
    ),
    "java-3": Notes(
        "An exception says that something couldn't be done. Handle it where you can do something useful, and otherwise let it travel up.",
        (
            "Catch the specific type, such as `NumberFormatException`, not `Exception`.",
            "Checked exceptions must be caught or declared with `throws`. Unchecked ones extend `RuntimeException`.",
            'When you rethrow, pass the original along: `throw new IllegalArgumentException("Age must be a number", e)`.',
        ),
        "Returning 0 after a failure hides it. Later code can't tell a real 0 from a broken one.",
    ),
    "java-4": Notes(
        "An interface is a promise about what something can do. Code that depends on the promise works with every class that keeps it.",
        (
            "`class Circle implements Shape` must provide every method the interface asks for.",
            "Use `@Override` so the compiler catches a misspelled method name.",
            "Composition, where a class has a field that does the work, is easier to change than a deep chain of `extends`.",
        ),
        "Only extend a class when the new one really is a kind of the old one. Sharing some code is not a good enough reason.",
    ),
    "java-5": Notes(
        '`Optional` makes "there might be nothing here" part of the method\'s signature. Generics let one method work safely with many types.',
        (
            "`Optional.ofNullable(emails.get(name))` wraps a value that could be null.",
            "`.map(String::toLowerCase).orElse(\"unknown\")` works on the value if it's there and gives a fallback if it isn't.",
            "`<T> T first(List<T> items)` returns the same type that the list holds, with no casting.",
        ),
        "Calling `optional.get()` without checking just swaps one crash for another. Use `orElse`, `orElseThrow` or `ifPresent`.",
    ),
    "java-6": Notes(
        "Files, connections and streams have to be closed. Try-with-resources does it for you, on success and on failure.",
        (
            "`try (var reader = Files.newBufferedReader(Path.of(path))) { ... }` closes the reader at the end of the block.",
            "Anything that implements `AutoCloseable` can go in those brackets.",
            "`Files.readString(path)` is enough for small files. `Files.lines(path)` streams large ones, and it needs closing too.",
        ),
        "Closing the file on the last line of a method doesn't help when an exception jumps past that line.",
    ),
    "java-7": Notes(
        "A unit test checks one behaviour in isolation. When it fails, its name should tell you what broke.",
        (
            "`@Test` marks the method. `assertEquals(expected, actual)` takes the expected value first.",
            "`assertThrows(IllegalArgumentException.class, () -> account.withdraw(-1))` checks that bad input is refused.",
            "`@BeforeEach` runs before every test, so each one starts from a clean object.",
        ),
        "Tests that rely on running in a certain order break as soon as someone adds another one.",
    ),
    "java-8": Notes(
        "Maven reads `pom.xml`, downloads what your project needs, and runs the same build steps on every machine.",
        (
            "The lifecycle runs in order: `mvn package` compiles, runs the tests, then builds the jar.",
            "A dependency is identified by `groupId`, `artifactId` and `version`.",
            "Give JUnit `<scope>test</scope>` so it doesn't ship inside your application.",
        ),
        "`-DskipTests` makes a red build look green. The bug is still there, and now it's in the jar.",
    ),
    # ── Spring Boot ──
    "spring-1": Notes(
        "Spring Boot sets up a working application from the libraries it finds. You write your own logic and override only what you need to change.",
        (
            "A starter, such as `spring-boot-starter-webmvc`, brings in a set of libraries that work together. Before Spring Boot 4 it was called `spring-boot-starter-web`.",
            "`@SpringBootApplication` combines three annotations: configuration, auto-configuration and component scanning.",
            "`SpringApplication.run(...)` starts the application and its built-in web server.",
        ),
        "Component scanning starts at the package of your main class. A `@Service` in a package beside or above it is never found.",
    ),
    "spring-2": Notes(
        "A controller connects a web address to a Java method. Spring turns the request into parameters and your return value into JSON.",
        (
            '`@GetMapping("/{name}")` with `@PathVariable String name` reads a value from the path.',
            '`@RequestParam(defaultValue = "en") String language` reads `?language=zu` and has a fallback.',
            "Use `GET` to read, `POST` to create, `PUT` to replace and `DELETE` to remove. Return 201 when you create something.",
        ),
        "Don't return your database entity directly. A field you add later, such as a password hash, would be sent to everyone.",
    ),
    "spring-3": Notes(
        "Each layer has one job. The controller speaks web, the service holds the business rules, and the repository talks to the database.",
        (
            "Constructor injection with `private final` fields shows what a class needs and makes it easy to test.",
            "With a single constructor, Spring injects it without `@Autowired`.",
            "Keep rules in the service. Then a web request and a scheduled job both obey them.",
        ),
        "`findById(id).get()` fails with a vague error when nothing is found. Use `orElseThrow(...)` with your own message.",
    ),
    "spring-4": Notes(
        "JPA maps a class to a table and an object to a row. Spring Data writes the common queries for you.",
        (
            "`@Entity` needs an `@Id`, and `@GeneratedValue` lets the database number the rows.",
            "`interface CustomerRepository extends JpaRepository<Customer, Long>` already has `save`, `findById` and `findAll`.",
            "`Optional<Customer> findByEmail(String email)` becomes a query from its name alone.",
        ),
        "Loading a list and then touching a related object on each row runs one query per row. Look for that in the SQL log and use a fetch join.",
    ),
    "spring-5": Notes(
        "Never trust what comes in. Check it at the edge, and answer every mistake in the same clear shape.",
        (
            "Put rules on the fields: `@NotBlank`, `@Email`, `@Size(min = 12)`. They only run when the parameter has `@Valid`.",
            "`@RestControllerAdvice` with `@ExceptionHandler` methods turns exceptions into responses in one place.",
            "`ProblemDetail` is Spring's built-in standard shape for errors.",
        ),
        "Don't send the stack trace or the database message to the caller. It helps attackers and confuses everyone else.",
    ),
    "spring-6": Notes(
        "Every request passes through a chain of filters before it reaches your controller. That's where you decide who may come in.",
        (
            "Start closed: `anyRequest().authenticated()`, then open specific paths with `requestMatchers(...).permitAll()`.",
            "Turning CSRF off is fine for an API that reads a token from a header. It's not fine when the browser sends a login cookie by itself.",
            "Check a JWT's signature, algorithm, issuer, audience and expiry. Anyone can read what's inside it, so put no secrets there.",
        ),
        "Being signed in isn't permission. Also check that this user owns the record they asked for, on every request.",
    ),
    "spring-7": Notes(
        "`@WebMvcTest` loads only the web layer, so you can test routes, validation and JSON quickly, with the service replaced by a stand-in.",
        (
            '`mockMvc.perform(get("/api/greetings/Thabo")).andExpect(status().isOk())` sends a pretend request.',
            "`@MockitoBean` puts a mock in the application. It replaced `@MockBean`, which older tutorials still show.",
            '`when(service.greet("Thabo")).thenReturn("Hello Thabo")` decides what the mock answers.',
        ),
        "If everything is mocked, you only test the mocks. Keep a few `@SpringBootTest` tests that use the real parts.",
    ),
    "spring-8": Notes(
        "The same jar should run on your laptop and in production. Only its configuration changes, and secrets come from outside the code.",
        (
            "`password: ${DB_PASSWORD}` reads an environment variable, and the application won't start without it.",
            "`application-dev.yml` applies when the `dev` profile is active.",
            "In a Dockerfile, build in one stage and copy only the jar into a small runtime image that runs as a normal user.",
        ),
        "A password committed to Git stays in the history after you delete the line. Change the password itself.",
    ),
    # ── Data science ──
    "ds-1": Notes(
        "Start from a decision, not from the data. A good question names what you'll measure and what answer would make someone act.",
        (
            '"Why are customers leaving?" becomes "Do customers in their first six months leave more often than the rest?"',
            "Write down what you expect before you look. It's harder to fool yourself afterwards.",
            "Ask who is missing. People who never signed up aren't in the customer table.",
        ),
        "Two things moving together doesn't mean one causes the other. Say \"linked to\" until you've tested it.",
    ),
    "ds-2": Notes(
        "A DataFrame is a table you can program. Most work is choosing rows, choosing columns, and summarising groups.",
        (
            "`df[df['plan'] == 'Pro']` keeps the matching rows. Use `df.loc[rows, columns]` to choose both.",
            "`df.groupby('city')['spend'].sum().sort_values(ascending=False)` totals each city, largest first.",
            "Look first: `df.head()`, `df.info()` and `df.describe()`.",
        ),
        "Combine conditions with `&` and `|`, and put each one in brackets. Python's `and` and `or` raise an error here.",
    ),
    "ds-3": Notes(
        "Cleaning changes what the data says, so every fix is a decision. Make it on purpose and write it down.",
        (
            "`pd.to_numeric(df['age'], errors='coerce')` turns text like `abc` into a missing value you can count.",
            "`df['city'].str.strip().str.title()` makes `cape town` and `Cape Town` the same city.",
            "Count missing values with `df.isna().sum()` before and after each step.",
        ),
        "Filling missing ages with 0 invents babies and drags the average down. Use the median, or keep them missing and say so.",
    ),
    "ds-4": Notes(
        "Before you model anything, get to know the data. Look at the shape, the extremes and what moves with what.",
        (
            "The mean is pulled by extreme values. The median isn't. A big gap between them points to outliers.",
            "An outlier can be a typing mistake or your best customer. Find out which before you remove it.",
            "Plot it. Very different data can have the same mean and spread.",
        ),
        "If you search enough columns, something will look linked by luck. Treat what you find as a question to test on new data.",
    ),
    "ds-5": Notes(
        "A chart makes an argument. Pick the form that answers the question, and make sure the picture is as large as the difference really is.",
        (
            "Bars compare amounts, lines show change over time, scatter plots show how two numbers relate.",
            "Start a bar chart's axis at zero, because people read the length of the bar.",
            "Label the axes with units and write the finding in the title.",
        ),
        "With the axis cut to 97 to 101, a 2% difference looks enormous. The numbers are true and the picture misleads.",
    ),
    "ds-6": Notes(
        "Your sample is one draw out of many you could have had. Statistics tells you how much the answer could have wobbled.",
        (
            "A confidence interval gives a range. A wide one means you don't know much yet.",
            "A p-value says how surprising your data would be if there were no real difference. It isn't the chance that you're right.",
            "More data narrows the range. Four times as much roughly halves it.",
        ),
        '"Not significant" doesn\'t mean "no difference". With five samples in each group, you may just not be able to see it.',
    ),
    "ds-7": Notes(
        "SQL asks a database for exactly the rows you need. Let the database do the filtering and adding up, then bring back the small answer.",
        (
            "`WHERE` filters rows before grouping. `HAVING` filters groups after.",
            "`JOIN` keeps rows that match on both sides. `LEFT JOIN` keeps every row on the left, with blanks where nothing matches.",
            "Every selected column must be in `GROUP BY` or inside something like `SUM` or `COUNT`.",
        ),
        "Never build a query by gluing text from a user into it. Pass values as parameters, or someone can run their own SQL.",
    ),
    "ds-8": Notes(
        "A model is only useful on data it hasn't seen. Keep some back, don't touch it, and use it once at the end as an honest exam.",
        (
            "Split first, then fit everything, scalers included, on the training part only.",
            "Use a `Pipeline` so scaling and the model always travel together.",
            "Compare with a baseline such as `DummyClassifier`. If you can't beat a guess, there's no result yet.",
        ),
        "Scaling before the split lets the test data influence training. The score looks better than real life will be.",
    ),
    "ds-9": Notes(
        "The right metric depends on what a mistake costs. Missing a fraud and annoying a customer are different mistakes.",
        (
            "Precision: of those you flagged, how many were right? Recall: of those that existed, how many did you find?",
            "A confusion matrix shows all four outcomes. Read it before any single number.",
            "When the classes are uneven, accuracy flatters. Look at recall, precision or F1.",
        ),
        "If 1 in 100 payments is fraud, a model that never says fraud is 99% accurate and completely useless.",
    ),
    "ds-10": Notes(
        "Your analysis only matters if someone can act on it. Lead with the finding, show the evidence, admit the limits, suggest a next step.",
        (
            "One sentence each: what you found, how you know, what could make it wrong, what to do.",
            'Use counts people can picture: "31 in every 100 free customers left, against 12 in every 100 on Pro."',
            "Give the sample size and the dates the data covers.",
        ),
        "Don't bury the bad news or the doubt. People will plan around what you leave out.",
    ),
}
