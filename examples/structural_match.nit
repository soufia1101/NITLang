let pairs = [[1, 2], [3, 4]]
let sums = map(lambda (xs) -> match xs {
    case [a, b] -> a + b
    case _ -> 0
}, pairs)
print(sums)
print(match true { case true -> "yes" case false -> "no" })
