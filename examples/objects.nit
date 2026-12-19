class Point {
    let x:int
    let y:int
    func init(a:int,b:int) = { this.x = a this.y = b }
    func move(dx:int,dy:int) = { this.x = this.x + dx this.y = this.y + dy }
}
let p = new Point(2,3)
p.move(1,1)
print(p.x)
print(p.y)
class Animal { func speak() = { print("...") } }
class Dog extends Animal { func speak() = { print("Woof") } }
let animal:Animal = new Dog()
animal.speak()
