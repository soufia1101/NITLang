class Counter {
    let value:int
    func init(n:int) = { this.value = n }
    func increment(n) = { this.value = this.value + n }
    func get():int = { return this.value }
}
class DoubleCounter extends Counter {
    func increment(n:int) = { this.value = this.value + n * 2 }
}
func makeStep(c:Counter) = { return lambda (n) -> c.increment(n) }
let counter:Counter = new DoubleCounter(10)
let step = makeStep(counter)
for i in range(1, 4) { step(i) }
let alias = ref counter.value
alias := 30
print(counter.get())
try {
    let answer = match [1, 2] { case [a, b] -> a + b case _ -> 0 }
    print(answer)
    throw "handled"
} catch e { print(e) }
