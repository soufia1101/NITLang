let a:int = 10 + 20 * 3
print(a)                                  
let flag:bool = a > 50 and a < 100
print(flag)                               
let flag2 = false or a == 70
print(flag2)                              

// ---- 2. shadowing ----
let x = 10
func shadow() = {
    let x = 20
    print(x)
}
shadow()                                  
print(x)                                  

// ---- 3. بازگشت ----
func fact(n:int):int = {
    if n == 0 then {
        return 1
    } else {
        return n * fact(n - 1)
    }
}
print(fact(5))                            

// ---- 4. closure و lambda و map ----
func makeAdder(k:int) = {
    return lambda (y:int) -> k + y
}
let addFive = makeAdder(5)
print(addFive(3))                         
let doubled = map(lambda (x:int) -> x * 2, [1, 2, 3, 4])
print(doubled)                            

// ---- 5. while و for (desugar) ----
let i = 0
let s = 0
while i < 4 do {
    s = s + i
    i = i + 1
}
print(s)                                  
let total = 0
for k in range(0, 5) {
    total = total + k
}
print(total)                              

// ---- 6. reference ----
let r1 = 10
let r2 = ref r1
r2 := 20
print(r1)                                 

// ---- 7. OOP ----
class Point {
    let x:int
    let y:int
    func init(a:int, b:int) = {
        this.x = a
        this.y = b
    }
    func move(dx:int, dy:int) = {
        this.x = this.x + dx
        this.y = this.y + dy
    }
    func sum():int = {
        return this.x + this.y
    }
}
let p = new Point(2, 3)
p.move(1, 1)
print(p.sum())                            

// ---- 8. وراثت و dynamic dispatch ----
class Animal {
    func speak() = { print("...") }
}
class Dog extends Animal {
    func speak() = { print("Woof") }
}
let animal:Animal = new Dog()
animal.speak()                            

// ---- 9. exception ----
func risky(n:int):int = {
    if n == 0 then {
        throw "zero!"
    } else {
        return 100 / n
    }
}
try {
    print(risky(4))                       
    print(risky(0))
    print("never")
} catch e {
    print(e)                              
}

// ---- 10. نتیجه‌ی نهایی ----
let result = fact(5) + addFive(3) + total + p.sum()
print(result)