// Inherited fields, constructor signatures and inferred class receivers.
class Animal {
    func speak():string = { return "Animal" }
}
class Dog extends Animal {
    func speak():string = { return "Woof" }
}
class Cat extends Animal {
    func speak():string = { return "Meow" }
}
class Shelter {
    let resident:Animal = new Animal()
    func accept(a:Animal) = { this.resident = a }
}
func adopt(shelter) = {
    shelter.accept(new Dog())
    return shelter.resident.speak()
}
let shelter = new Shelter()
print(adopt(shelter))
let animals:list[Animal] = [new Dog(), new Cat()]
print(map(lambda(a:Animal) -> a.speak(), animals))
