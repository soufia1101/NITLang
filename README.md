# NITLang v3

NITLang is an educational programming language developed for an individual Programming Language Design project at Babol Noshirvani University of Technology. Its goal is to demonstrate how a language is parsed, statically checked, and executed rather than simply to implement a collection of example programs.

The project includes two advanced extensions: **structural pattern matching** and **constraint-based type inference**. It is implemented in Python 3.10+ and uses only the standard library.

## Features

- Lexer, parser, abstract syntax tree (AST), and desugaring
- Static type checking and monomorphic type inference
- Lexical scoping, closures, recursion, and higher-order functions
- Mutable variables, references, lists, and control flow
- Classes, single inheritance, and dynamic method dispatch
- Exception handling and eager, left-to-right argument evaluation
- Structural pattern matching, including nested list patterns
- Two execution paths: a tree-walk interpreter and an independent stack-based bytecode virtual machine
- Operational and denotational semantics and Hoare logic examples documented in the project report

## Getting started

### Requirements

- Python 3.10 or later
- A terminal or an editor such as Visual Studio Code
- No external Python packages

Extract the project ZIP, or clone the repository. Open the project folder in VS Code using **File > Open Folder**. Open a terminal in that folder, then run:

```powershell
python --version
python nitlang.py examples/basic.nit
```

Expected output:

```text
10
```

To run the same program using the bytecode VM:

```powershell
python nitlang.py examples/basic.nit --vm
```

On Windows, if `python` is not recognized, try `py` instead.

## Command-line interface

Run these commands from the project root.

| Command | Purpose |
| --- | --- |
| `python nitlang.py examples/basic.nit` | Run with the tree-walk interpreter (default). |
| `python nitlang.py examples/basic.nit --vm` | Compile and execute with the bytecode VM. |
| `python nitlang.py examples/basic.nit --ast` | Display surface and core ASTs without executing the program. |
| `python nitlang.py examples/basic.nit --bytecode` | Display compiled bytecode without executing the program. |
| `python nitlang.py examples/inference.nit --types` | Display inferred types without executing the program. |
| `python -m unittest discover -s tests -v` | Run the automated test suite. |

## Example programs

All ten examples can be run with either execution engine.

| File | Expected output lines |
| --- | --- |
| [basic.nit](examples/basic.nit) | `10` |
| [functions.nit](examples/functions.nit) | `120`, `8`, `[2, 4, 6, 8]` |
| [objects.nit](examples/objects.nit) | `3`, `4`, `Woof` |
| [memory_exceptions.nit](examples/memory_exceptions.nit) | `20`, `invalid value`, `Division by zero` |
| [pattern.nit](examples/pattern.nit) | `done` |
| [inference.nit](examples/inference.nit) | `42`, `[2, 3, 4]` |
| [structural_match.nit](examples/structural_match.nit) | `[3, 7]`, `yes` |
| [combined.nit](examples/combined.nit) | `30`, `3`, `handled` |
| [polymorphic_inference.nit](examples/polymorphic_inference.nit) | `Woof`, `[Woof, Meow]` |
| [hoare.nit](examples/hoare.nit) | `8`, `15` |

For example:

```powershell
python nitlang.py examples/polymorphic_inference.nit --vm
```

## Writing a NITLang program

Create a new file with the `.nit` extension in the `examples/` folder. This program demonstrates both advanced extensions:

```text
func twice(x) = { return x * 2 }
let n = 21
print(twice(n))
print(match [3,4] {
    case [a,b] -> a+b
    case _ -> 0
})
```

Expected output:

```text
42
7
```

Whitespace and newlines are accepted as separators; semicolons are optional. Comments begin with `//` or `#`. Identifiers start with an ASCII letter or underscore.

### Error handling

For a static type error:

```text
print(1)
let x:int = "hello"
```

The checker rejects the program before execution, so `1` is not printed. For a runtime error, try `print(10 / 0)`. The CLI identifies syntax, type, and runtime errors and returns exit code 1 on failure. Syntax errors include a source line number; type and runtime errors currently do not include precise AST source locations. The `throw` statement accepts a string message.

## Architecture

```mermaid
flowchart TD
    A["Source file (.nit)"] --> B["Lexer"]
    B --> C["Parser / surface AST"]
    C --> D["Desugaring / core AST"]
    D --> E["Static type checker"]
    E --> F["Tree-walk interpreter"]
    E --> G["Bytecode compiler"]
    G --> H["Virtual machine"]
    F --> I["Output or runtime error"]
    H --> I
```

Both execution paths share the language's runtime value model and certain validation helpers. The VM executes compiled bytecode independently of the tree-walk AST evaluator.

## Project structure

| Path | Description |
| --- | --- |
| [nitlang.py](nitlang.py) | Lexer, parser, AST, desugaring, type checker, interpreter, compiler, VM, and CLI. |
| [examples/](examples/) | Ten standalone executable NITLang programs. |
| [tests/](tests/) | Automated tests, including positive, negative, and cross-engine cases. |
| [test-results.txt](test-results.txt) | Recorded output of the automated test suite. |
| [REPORT.md](REPORT.md) | Technical report (Persian), including formal semantics and Hoare logic. |
| [NITLang_Report_v3.docx](NITLang_Report_v3.docx) | Editable Persian report for academic submission. |
| [NITLang_Report_v3.pdf](NITLang_Report_v3.pdf) | Formatted Persian report for reading or submission. |
| [LANGUAGE.md](LANGUAGE.md) | Language syntax and usage reference (Persian). |
| [CHECKLIST.md](CHECKLIST.md) | Mapping to the assignment requirements. |
| [DEFENSE.md](DEFENSE.md) | Preparation guide for the individual oral defense. |
| [CHANGELOG.md](CHANGELOG.md) | Version 3 changes and regression-test references. |
| [.gitignore](.gitignore) | Python caches, virtual environments, and local editor files excluded from Git. |

## Testing

```powershell
python -m unittest discover -s tests -v
```

Version 3 was verified with Python 3.12.16: **141 automated tests passed**, and all ten example programs produced their expected output in both execution engines. The source also parses under the Python 3.10 grammar. Run the tests again in your own Python environment before submission.

## Design limits

This is an educational implementation, not a production language. Type inference is monomorphic; full generics, lazy evaluation, and comprehensive exhaustiveness or control-flow analysis are not implemented. Bytecode exists in memory rather than a portable binary format. Constructors are called through `new`, and functions must be initialized before runtime invocation. Hidden grading tests have not been seen, so passing the included tests does not establish correctness for all possible programs.

See the project report for the full design decisions, formal rules, tests, and known limitations.
