# NITLang v3 — Language Reference

NITLang is an educational, statically typed programming language with lexical scoping, first-class functions, object-oriented features, exception handling, structural pattern matching, and constraint-based type inference.

This reference describes the syntax and behavior implemented in version 3. Programs can run using either the tree-walk interpreter or the bytecode virtual machine (VM).

## Table of Contents

- [Source Files and Lexical Rules](#source-files-and-lexical-rules)
- [Types, Variables, and Operators](#types-variables-and-operators)
- [Control Flow](#control-flow)
- [Functions, Lambdas, and Closures](#functions-lambdas-and-closures)
- [Memory and References](#memory-and-references)
- [Object-Oriented Programming](#object-oriented-programming)
- [Exception Handling](#exception-handling)
- [Pattern Matching](#pattern-matching)
- [Type Inference](#type-inference)
- [Running Programs](#running-programs)
- [Design Limitations](#design-limitations)

## Source Files and Lexical Rules

NITLang source files use the `.nit` extension. Statements may be separated by whitespace or semicolons where their boundaries are unambiguous. For readability, write one statement per line. Newlines are treated as whitespace, not mandatory statement terminators.

- Identifiers start with an ASCII letter or underscore.
- Keywords and identifiers are case-sensitive.
- Strings are enclosed in double quotes.
- Boolean literals are `true` and `false`.
- Braces delimit blocks.
- Both `//` and `#` introduce single-line comments. Block comments are not supported.

```text
// A single-line comment
let message = "Hello, NITLang!"
print(message)  # Print the message
```

## Types, Variables, and Operators

Variables are declared with `let`. A type annotation may follow the variable name after a colon. An initializer is required for ordinary variable declarations.

```text
let x:int = 10
let active:bool = true
let name:string = "Ali"
let numbers:list[int] = [1, 2, 3]

x = x + 5
print(x)
```

Output:

```text
15
```

### Data Types

| Type | Meaning |
| --- | --- |
| `int` | Integer |
| `bool` | Boolean |
| `string` | String |
| `void` | No-value result, such as a function without a return value |
| `list[T]` | List of elements of type `T` |
| `ref[T]` | Reference to a storage location of type `T` |
| Class name | Object type defined by a class |

When a type annotation is omitted, the static type checker attempts to infer the type. Function types are represented internally and can be inspected with `--types`. Direct function-type annotations are not part of the current syntax.

### Operators and Precedence

The following table lists expression operators from lowest to highest precedence.

| Operators | Purpose |
| --- | --- |
| `or` | Logical disjunction |
| `and` | Logical conjunction |
| `==`, `!=` | Equality and inequality |
| `<`, `>`, `<=`, `>=` | Integer comparisons |
| `+`, `-` | Addition and subtraction |
| `*`, `/` | Multiplication and integer division |
| Unary `-`, `not`, `!`, `ref` | Negation, logical negation, and reference creation |
| Function call `()`, member access `.` | Invocation and member access |

Parentheses can be used to group expressions.

Arithmetic operations apply to integers. Integer division truncates toward zero. Conditions must have type `bool`. Logical `and` and `or` use short-circuit evaluation. Assignment (`=`) and reference assignment (`:=`) are statements rather than binary expressions.

## Control Flow

NITLang supports conditional statements, while loops, and range-based for loops.

```text
let x:int = 15

if x > 10 then {
    print("large")
} else {
    print("small")
}

while x < 20 do {
    x = x + 1
}

for i in range(0, 3) {
    print(i)
}
```

Output:

```text
large
0
1
2
```

- The `else` branch is optional.
- The upper bound of `range(start, end)` is exclusive.
- Each block introduces its own lexical scope.

## Functions, Lambdas, and Closures

Named functions are declared using `func`, followed by their parameter list, optional return type annotation, and a block body. A lambda is an anonymous function with an expression body.

```text
func add(a:int, b:int):int = {
    return a + b
}

func twice(x) = {
    return x * 2
}

func makeAdder(x:int) = {
    return lambda(y:int) -> x + y
}

let plusFive = makeAdder(5)

print(plusFive(3))
print(map(lambda(n:int) -> n * 2, [1, 2, 3]))
```

Output:

```text
8
[2, 4, 6]
```

User-defined functions are first-class values: they can be stored in variables, passed as arguments, and returned from other functions.

Functions use lexical scoping. A closure retains access to the captured storage locations in its defining environment, rather than copying all captured values. Arguments are evaluated eagerly from left to right.

Function signatures are predeclared within each block for static checking, but the function value is created when execution reaches its definition. Do not call a function before its definition has executed.

The built-in operations `print(value)` and `map(function, list)` are available through direct calls. The former displays a value; the latter applies a function to each element and returns a new list.

## Memory and References

NITLang supports mutable variables and explicit references to storage locations.

```text
let a = 10
let b = ref a

b := 20
print(a)
```

Output:

```text
20
```

- `let` introduces a new variable.
- `=` assigns a value to an existing variable or field.
- `ref` creates a reference to a variable or field.
- `:=` updates the storage location targeted by a reference.

Existing reference and list types are invariant in their type parameter. A new list literal can be constructed using its expected element type or a common parent class of its object elements.

## Object-Oriented Programming

NITLang supports classes, fields, methods, constructors, single inheritance, and dynamic method dispatch.

```text
class Animal {
    func speak():string = {
        return "..."
    }
}

class Dog extends Animal {
    func speak():string = {
        return "Woof"
    }
}

let a:Animal = new Dog()
print(a.speak())

class Point {
    let x:int

    func init(n:int) = {
        this.x = n
    }

    func move(n:int) = {
        this.x = this.x + n
    }
}

let p = new Point(2)
p.move(3)
print(p.x)
```

Output:

```text
Woof
5
```

- Classes must be declared at the top level.
- `extends` specifies a single parent class.
- `this` refers to the current object inside a method.
- `new` creates an object.
- The special `init` method is invoked through `new`, not by an ordinary call such as `p.init()`.
- If a subclass does not define its own `init`, it inherits the parent constructor, when one exists.
- Method dispatch is based on the object's actual runtime class.
- A class must be initialized before an instance is created.

## Exception Handling

The `try`, `catch`, and `throw` keywords provide exception handling.

```text
try {
    throw "bad"
} catch e {
    print(e)
}

try {
    print(10 / 0)
} catch e {
    print(e)
}
```

Output:

```text
bad
Division by zero
```

The `throw` statement accepts a string message. A `catch` block handles explicit throws and supported runtime errors raised within its associated `try` block.

Syntax and type errors are reported before execution begins and cannot be handled by `catch`.

## Pattern Matching

Structural pattern matching is the first advanced language extension. A `match` expression evaluates a value once and selects the first matching case.

```text
let pair = [2, 3]

print(match pair {
    case [a, b] -> a + b
    case _ -> 0
})
```

Output:

```text
5
```

Supported patterns include:

| Pattern | Meaning |
| --- | --- |
| `case 10 -> ...` | Match an integer literal |
| `case true -> ...` | Match a Boolean literal |
| `case "yes" -> ...` | Match a string literal |
| `case value -> ...` | Bind the matched value to a name |
| `case _ -> ...` | Match any value without binding a name |
| `case [a, b] -> ...` | Match a two-element list and bind its elements |
| `case [[a, b], c] -> ...` | Match a nested list structure (subject to type compatibility) |

List patterns match a fixed number of elements and may be nested. Pattern bindings are scoped to their corresponding branch. Only the first matching branch is evaluated, and all branch results must have compatible types. If no pattern matches, a runtime error is raised.

## Type Inference

Constraint-based type inference is the second advanced language extension. It allows certain annotations to be omitted while preserving static type checking.

```text
func twice(x) = {
    return x * 2
}

let result = twice(21)
print(result)
```

Output:

```text
42
```

The type checker infers that `x` and the return value of `twice` are integers because multiplication requires integer operands. Inference also applies to lambda parameters and higher-order functions where the available constraints determine their types.

To inspect inferred types, run:

```powershell
python nitlang.py examples/inference.nit --types
```

The inference system is monomorphic. If the available constraints do not determine a type, additional annotations may be required.

## Running Programs

Use Python 3.10 or later. Run the following commands from the project root.

| Command | Purpose |
| --- | --- |
| `python nitlang.py --help` | Display CLI options |
| `python nitlang.py examples/basic.nit` | Run using the tree-walk interpreter |
| `python nitlang.py examples/basic.nit --vm` | Run using the bytecode VM |
| `python nitlang.py examples/basic.nit --ast` | Inspect the surface and core abstract syntax trees |
| `python nitlang.py examples/basic.nit --bytecode` | Inspect compiled bytecode |
| `python nitlang.py examples/inference.nit --types` | Inspect inferred types |
| `python -m unittest discover -s tests -v` | Run the automated tests |

The analysis flags `--ast`, `--bytecode`, and `--types` inspect a statically checked program without executing its runtime side effects. The CLI reports syntax errors, type errors, and uncaught runtime errors with exit code 1.

## Design Limitations

NITLang is an educational implementation rather than a production language. Version 3 deliberately limits its scope:

- Type inference is constraint-based and monomorphic; full Hindley–Milner polymorphism and explicit generic functions are not implemented.
- Pattern matching supports literal, wildcard, binding, and fixed-length list patterns, but not guards, rest patterns, or object destructuring. Full exhaustiveness checking is not implemented.
- The object model supports single inheritance rather than multiple inheritance.
- Memory management relies on Python's runtime; NITLang does not implement a separate garbage collector.
- Bytecode is an in-memory instructional representation, not a portable binary format or a JIT-compiled executable.

For project setup and example programs, see [README.md](README.md). For the underlying semantics, implementation details, testing, and complete design limitations, see [REPORT.md](REPORT.md).

