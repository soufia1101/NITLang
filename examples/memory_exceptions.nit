let a = 10
let b = ref a
b := 20
print(a)
try { throw "invalid value" } catch e { print(e) }
try { print(10 / 0) } catch e { print(e) }
