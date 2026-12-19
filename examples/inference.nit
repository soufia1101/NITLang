// No parameter or return annotation: constraints determine int -> int.
func twice(x) = { return x * 2 }
func apply(f, x) = { return f(x) }
let result = apply(twice, 21)
print(result)
let values = map(lambda (n) -> n + 1, [1, 2, 3])
print(values)
