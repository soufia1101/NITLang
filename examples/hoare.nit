// Executable companions to the two Hoare triples in REPORT.md.
let x = 5
x = x + 3
print(x)
let n = 5
let i = 0
let total = 0
while i < n do {
    i = i + 1
    total = total + i
}
print(total)
