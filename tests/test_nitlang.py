import unittest
from nitlang import execute,prepare,Compiler,TypeErr,SyntaxErr,RunErr
class LanguageTests(unittest.TestCase):
    def check(self,s,expected,mode=None):
        for engine in ([mode] if mode else ['tree','vm']):
            with self.subTest(engine=engine):
                out=[]; execute(s,engine,out.append); self.assertEqual(out,expected)
    def test_normal(self): self.check('let x:int=10 print(x+20*3) print(x>=10)',['70','true'])
    def test_boundary(self): self.check('print(0) print(-7/3) for i in range(2,2) {print(i)}',['0','-2'])
    def test_scope(self): self.check('let x=10 func f()={let x=20 print(x)} f() print(x)',['20','10'])
    def test_static_scope(self): self.check('let x=1 func f():int={return x} func g():int={let x=2 return f()} print(g())',['1'])
    def test_recursion(self): self.check('func f(n:int):int={if n==0 then {return 1} else {return n*f(n-1)}} print(f(0)) print(f(5))',['1','120'])
    def test_closure(self): self.check('func make(x:int)={return lambda(y:int)->x+y} let a=make(5) let b=make(7) print(a(3)) print(b(3))',['8','10'])
    def test_map(self): self.check('print(map(lambda(x:int)->x*2,[1,2,3,4]))',['[2, 4, 6, 8]'])
    def test_memory(self): self.check('let a=10 let b=ref a let c=ref a b:=20 c:=30 print(a)',['30'])
    def test_short_circuit(self): self.check('print(false and (1/0==0)) print(true or (1/0==0))',['false','true'])
    def test_range(self): self.check('let i=99 for i in range(0,3){ print(i) } print(i)',['0','1','2','99'])
    def test_range_shadow(self): self.check('for i in range(0,2){let i=9 print(i)}',['9','9'])
    def test_type_before_execution(self):
        out=[]
        with self.assertRaises(TypeErr): execute('print(1) let x:int="hello"',emit=out.append)
        self.assertEqual(out,[])
    def test_invalid_types(self):
        for s in ['10+"hello"','let x=1 x=true','if 1 then {}','print(notDefined)','let l=[1,true]','func f(a:int):int={return false}','func f(a:int):int={return a} f()','func f(a:int):int={return a} f("x")','func f():int={}']:
            with self.subTest(s=s),self.assertRaises(TypeErr): prepare(s)
    def test_runtime_error(self):
        with self.assertRaises(RunErr): execute('print(10/0)')
    def test_syntax_error(self):
        with self.assertRaises(SyntaxErr): prepare('let x = (1 +')
    def test_oop(self): self.check('class P{let x:int func init(a:int)={this.x=a} func move(dx:int)={this.x=this.x+dx}} let p=new P(2) p.move(3) print(p.x)',['5'])
    def test_inheritance(self): self.check('class A{func speak()={print("A")}} class B extends A{func speak()={print("B")}} let a:A=new B() a.speak()',['B'])
    def test_method_type(self):
        with self.assertRaises(TypeErr): prepare('class A{func f(a:int)={print(a)}} let a=new A() a.f(true)')
    def test_exception(self): self.check('func f()={throw "bad"} try {f() print(0)} catch e {print(e)}',['bad'])
    def test_uncaught(self):
        with self.assertRaises(RunErr): execute('throw "bad"')
    def test_catch_runtime(self): self.check('try {print(1/0)} catch e {print(e)}',['Division by zero'])
    def test_vm(self):
        s='let x=0 let sum=0 while x<5 do {sum=sum+x x=x+1} if sum==10 then {print(sum)} else {print(0)}'
        self.check(s,['10']); self.check(s,['10'],'vm')
        code=Compiler().compile(prepare(s)[1]); self.assertIn('JUMP_IF_FALSE',[op for op,_ in code])
    def test_vm_range(self): self.check('for i in range(0,3){print(i)}',['0','1','2'],'vm')
    def test_vm_div_zero(self):
        with self.assertRaises(RunErr): execute('print(1/0)','vm')
    def test_extension(self): self.check('let n=2 print(match n {case 1 -> "one" case 2 -> "two" case _ -> "other"})',['two'])
    def test_match_default(self): self.check('print(match 7 {case 1 -> 5 case _ -> 9})',['9'])
    def test_match_error(self):
        with self.assertRaises(RunErr): execute('print(match 2 {case 1 -> 5})')
    def test_eager(self): self.check('func side():int={print(9) return 1} func ignore(a:int):int={return 0} print(ignore(side()))',['9','0'])
    def test_inference(self):
        with self.assertRaises(TypeErr): prepare('func make(x:int)={return lambda(y:int)->x+y} let f=make(1) f(true)')
if __name__=='__main__': unittest.main()
