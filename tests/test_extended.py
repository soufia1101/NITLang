"""Additional tests: run successful and failing programs through both engines."""
import unittest
from pathlib import Path
from unittest.mock import patch
from nitlang import execute,prepare,Compiler,VM,Interpreter,TypeErr,SyntaxErr,RunErr,Checker,concrete

class ExtendedTests(unittest.TestCase):
    def outputs(self,source,expected):
        for engine in ('tree','vm'):
            with self.subTest(engine=engine):
                out=[]; execute(source,engine,out.append); self.assertEqual(out,expected)
    def bad(self,source,kind=TypeErr):
        for engine in ('tree','vm'):
            with self.subTest(engine=engine):
                out=[]
                with self.assertRaises(kind): execute(source,engine,out.append)
                if kind in (TypeErr,SyntaxErr): self.assertEqual(out,[])
    def test_inferred_parameter_and_return(self):
        self.outputs('func double(x)={return x*2} print(double(21))',['42'])
    def test_inference_wrong_arg(self): self.bad('print(1) func double(x)={return x*2} double(true)')
    def test_inference_from_callsite(self): self.outputs('func id(x)={return x} print(id("ok"))',['ok'])
    def test_monomorphic_inference(self): self.bad('func id(x)={return x} id(1) id(true)')
    def test_inferred_higher_order(self): self.outputs('func apply(f,x)={return f(x)} print(apply(lambda(y)->y+1, 8))',['9'])
    def test_inferred_higher_order_bad(self): self.bad('func apply(f,x)={return f(x)} apply(lambda(y)->y+1, false)')
    def test_inference_unconstrained(self): self.bad('func unused(x)={print(1)}')
    def test_inference_recursive(self): self.outputs('func fac(n)={if n==0 then {return 1} else {return n*fac(n-1)}} print(fac(6))',['720'])
    def test_mutual_recursion(self): self.outputs('func even(n)={if n==0 then {return true} else {return odd(n-1)}} func odd(n)={if n==0 then {return false} else {return even(n-1)}} print(even(8)) print(odd(8))',['true','false'])
    def test_forward_bad_type(self): self.bad('func first()={return second()+1} func second()={return "x"} print(first())')
    def test_forward_function_uninitialized(self): self.bad('f() func f()={print(1)}',RunErr)
    def test_inferred_list(self): self.outputs('let xs=[] xs=[1,2] print(xs) print(map(lambda(x)->x*2,xs))',['[1, 2]','[2, 4]'])
    def test_empty_list_conflict(self): self.bad('let xs=[] xs=[1] xs=[true]')
    def test_list_nested_conflict(self): self.bad('let xs=[[1],[true]]')
    def test_inferred_map_on_empty(self): self.outputs('print(map(lambda(x:int)->x+1,[]))',['[]'])
    def test_inference_result_dump(self):
        _,core=prepare('func twice(x)={return x*2}'); c=Checker(); c.run(core)
        self.assertEqual(concrete(c.env.get('twice')),('fn',('int',),'int'))
    def test_inferred_return_missing(self): self.bad('func f(x:bool)={if x then {return 1}} print(f(false))')
    def test_inferred_member(self): self.outputs('class P{let x=4} func read(p)={return p.x} print(read(new P()))',['4'])
    def test_invalid_inferred_member(self): self.bad('func read(p)={return p.x} read(5)')
    def test_pattern_binding(self): self.outputs('let n=99 print(match [3,4] {case [n,b] -> n*b case _ -> 0}) print(n)',['12','99'])
    def test_nested_pattern(self): self.outputs('print(match [[1,2],[3,4]] {case [[a,_],[_,b]] -> a+b case _ -> 0})',['5'])
    def test_pattern_negative(self): self.outputs('print(match -4 {case -4 -> 8 case _ -> 0})',['8'])
    def test_pattern_bool_exhaustive(self): self.outputs('print(match false {case true -> 1 case false -> 2})',['2'])
    def test_pattern_empty_list(self): self.outputs('print(match [] {case [] -> 1 case _ -> 0})',['1'])
    def test_pattern_type_error(self): self.bad('print(match [1] {case [true] -> 1 case _ -> 2})')
    def test_pattern_duplicate_binding(self): self.bad('print(match [1,2] {case [a,a] -> a})')
    def test_pattern_branch_mismatch(self): self.bad('print(match 1 {case 1 -> 2 case _ -> false})')
    def test_pattern_unreachable(self): self.bad('match 1 {case _ -> 1 case 1 -> 2}')
    def test_pattern_duplicate_literal(self): self.bad('match 1 {case 1 -> 1 case 1 -> 2}')
    def test_pattern_no_match(self): self.bad('match [1] {case [a,b] -> a+b}',RunErr)
    def test_pattern_single_evaluation(self): self.outputs('func side()={print(9) return 2} print(match side() {case 1 -> 0 case x -> x+1})',['9','3'])
    def test_pattern_lazy_branch(self): self.outputs('print(match 2 {case 1 -> 1/0 case _ -> 7})',['7'])
    def test_late_shadow_does_not_change_capture(self): self.outputs('let x=1 {func f()={return x} let x=2 print(f())}',['1'])
    def test_capture_mutation(self): self.outputs('func make()={let n=0 func inc()={n=n+1 return n} return inc} let a=make() let b=make() print(a()) print(a()) print(b())',['1','2','1'])
    def test_reference_invariant(self): self.bad('class A{} class B extends A{} let x=new B() let r:ref[A]=ref x')
    def test_reference_field(self): self.outputs('class A{let n:int} let a=new A() let r=ref a.n r:=8 print(a.n)',['8'])
    def test_reference_method_rejected(self): self.bad('class A{func f()={}} let a=new A() let x=ref a.f')
    def test_duplicate_variable(self): self.bad('let a=1 let a=2')
    def test_duplicate_function(self): self.bad('func f()={} func f()={}')
    def test_duplicate_param(self): self.bad('func f(a:int,a:int)={}')
    def test_forward_parent(self): self.outputs('class B extends A{func speak()={print("B")}} class A{func speak()={print("A")}} let a:A=new B() a.speak()',['B'])
    def test_cycle(self): self.bad('class A extends B{} class B extends A{}')
    def test_missing_parent(self): self.bad('class A extends B{}')
    def test_bad_override_param(self): self.bad('class A{func f(x:int)={}} class B extends A{func f(x:bool)={}}')
    def test_bad_override_return(self): self.bad('class A{func f():int={return 1}} class B extends A{func f():bool={return true}}')
    def test_duplicate_fields(self): self.bad('class A{let x:int let x:bool}')
    def test_field_method_conflict(self): self.bad('class A{let x:int func x()={}}')
    def test_field_inheritance_conflict(self): self.bad('class A{let x:int} class B extends A{let x:int}')
    def test_ctor_invalid(self): self.bad('class A{func init():int={return 1}}')
    def test_ctor_wrong_arg(self): self.bad('class A{func init(x:int)={}} new A(true)')
    def test_ctor_inheritance(self): self.outputs('class A{let x:int func init(n:int)={this.x=n}} class B extends A{} let b=new B(6) print(b.x)',['6'])
    def test_object_equality(self): self.outputs('class A{} let a=new A() let b=new A() print(a==b) print([a]==[a]) print([a]==[b])',['false','true','false'])
    def test_nested_class_rejected(self): self.bad('{class A{}}')
    def test_uninitialized_field(self): self.bad('class A{} class B{let a:A} let b=new B() print(b.a)',RunErr)
    def test_nested_exception_return(self): self.outputs('func f():int={try {try {throw "x"} catch e {throw e}} catch e {return 7}} print(f())',['7'])
    def test_throw_type(self): self.bad('throw 1')
    def test_catch_static_type(self): self.bad('try {throw "x"} catch e {print(e+1)}')
    def test_uncaught_runtime_both(self): self.bad('print(9/0)',RunErr)
    def test_short_circuit_both(self): self.outputs('print(false and (1/0==0)) print(true or (1/0==0))',['false','true'])
    def test_for_outer_bound(self): self.outputs('let i=3 for i in range(0,i) {print(i)} print(i)',['0','1','2','3'])
    def test_for_bound_eager_once(self): self.outputs('func end():int={print(9) return 2} for i in range(0,end()) {print(i)}',['9','0','1'])
    def test_builtin_shadow(self): self.outputs('let p=1 {func print(x:int):int={return x+1} p=print(5)} print(p)',['6'])
    def test_print_nested(self): self.outputs('print(print(4))',['4','void'])
    def test_syntax_line(self):
        with self.assertRaisesRegex(SyntaxErr,'Line 2'): prepare('let x=1\nlet y = )')
    def test_vm_independent(self):
        source='func f(x)={return x*2} print(f(7))'; code=Compiler().compile(prepare(source)[1]); out=[]
        with patch.object(Interpreter,'run',side_effect=AssertionError('VM used AST interpreter')):
            VM().run(code,out.append)
        self.assertEqual(out,['14'])
    def test_examples_all_engines(self):
        expected={'basic':['10'],'functions':['120','8','[2, 4, 6, 8]'],'memory_exceptions':['20','invalid value','Division by zero'],'objects':['3','4','Woof'],'pattern':['done'],'inference':['42','[2, 3, 4]'],'structural_match':['[3, 7]','yes'],'combined':['30','3','handled'],'polymorphic_inference':['Woof','[Woof, Meow]'],'hoare':['8','15']}
        for path in sorted((Path(__file__).resolve().parents[1]/'examples').glob('*.nit')):
            with self.subTest(file=path.name): self.outputs(path.read_text(encoding='utf-8'),expected[path.stem])

if __name__=='__main__': unittest.main()
