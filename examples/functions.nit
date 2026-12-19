func fact(n:int):int = {
    if n == 0 then { return 1 } else { return n * fact(n - 1) }
}
func makeAdder(x:int) = {
    return lambda (y:int) -> x + y
}
let addFive = makeAdder(5)
print(fact(5))
print(addFive(3))
print(map(lambda (x:int) -> x * 2, [1,2,3,4]))
