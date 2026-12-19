"""Regression cases for v3; expected outputs are independent of the two engines."""
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from nitlang import (
    Checker, Compiler, Function, Interpreter, VM, Env, RunErr, TypeErr,
    execute, prepare, concrete,
)

CLASSES = "class A{} class B extends A{} class C extends A{} "
ROOT = Path(__file__).resolve().parents[1]


class V3Tests(unittest.TestCase):
    def outputs(self, source, expected):
        for mode in ("tree", "vm"):
            with self.subTest(mode=mode):
                output = []
                execute(source, mode, output.append)
                self.assertEqual(expected, output)

    def rejected(self, source, error=TypeErr, regex=None, output=None):
        for mode in ("tree", "vm"):
            with self.subTest(mode=mode):
                actual = []
                context = self.assertRaisesRegex(error, regex) if regex else self.assertRaises(error)
                with context:
                    execute(source, mode, actual.append)
                self.assertEqual(actual, [] if output is None else output)

    def test_inferred_field_write_subclass(self):
        self.outputs(CLASSES + """
            class H { let a:A = new A() }
            func set(h) = { h.a = new B() }
            let h = new H()
            set(h) print(h.a)
        """, ["<B>"])

    def test_inferred_field_write_rejects_wrong_type(self):
        self.rejected(CLASSES + """
            class H { let a:A = new A() }
            func set(h) = { h.a = true }
            print(1) set(new H())
        """)

    def test_inferred_method_argument_subclass(self):
        self.outputs(CLASSES + """
            class H { func set(a:A) = { print(a) } }
            func f(h) = { h.set(new B()) }
            f(new H())
        """, ["<B>"])

    def test_inferred_method_argument_wrong_type(self):
        self.rejected(CLASSES + """
            class H { func set(a:A) = { print(a) } }
            func f(h) = { h.set(false) }
            print(1) f(new H())
        """)

    def test_inferred_method_wrong_arity(self):
        self.rejected("""
            class H{func set(a:int,b:int)={}}
            func f(h)={h.set(1)} f(new H())
        """, regex="Wrong argument count")

    def test_inferred_member_missing(self):
        self.rejected("class H{} func f(h)={return h.x} f(new H())", regex="Unknown member")

    def test_nested_receiver(self):
        self.outputs("""
            class A{let n:int=7}
            class H{let a:A=new A()}
            func f(h)={return h.a.n} print(f(new H()))
        """, ["7"])

    def test_nested_receiver_missing(self):
        self.rejected("""
            class A{} class H{let a:A=new A()}
            func f(h)={return h.a.n} f(new H())
        """)

    def test_deferred_method_result_covariance(self):
        self.outputs(CLASSES + """
            class H{func get():B={return new B()}}
            func f(h):A={return h.get()}
            print(f(new H()))
        """, ["<B>"])

    def test_deferred_method_result_wrong_type(self):
        self.rejected("""
            class H{func get():string={return "no"}}
            func f(h):int={return h.get()}
            f(new H())
        """)

    def test_deferred_comparison(self):
        self.outputs(CLASSES + """
            class H{let a:A=new A()}
            func f(h)={return h.a==new B()}
            print(f(new H()))
        """, ["false"])

    def test_deferred_reference_write(self):
        self.outputs(CLASSES + """
            let a:A=new A()
            class H{let r:ref[A]=ref a}
            func set(h)={h.r:=new B()}
            set(new H()) print(a)
        """, ["<B>"])

    def test_deferred_reference_wrong_write(self):
        self.rejected("""
            let a=1 class H{let r:ref[int]=ref a}
            func set(h)={h.r:=false} set(new H())
        """)

    def test_reference_to_uninitialized_field(self):
        self.outputs("""
            class A{} class H{let a:A}
            func set(r:ref[A])={r:=new A()}
            let h=new H() set(ref h.a) print(h.a)
        """, ["<A>"])

    def test_distinct_constructor_signatures_new(self):
        self.outputs("""
            class A{func init(x:int)={print(x)}}
            class B extends A{func init(x:bool)={print(x)}}
            let a:A=new B(true)
            new A(3)
        """, ["true", "3"])

    def test_constructor_not_virtual_method(self):
        self.rejected("""
            class A{func init(x:int)={print(x)}}
            class B extends A{func init(x:bool)={print(x)}}
            let a:A=new B(true) a.init(1)
        """, regex="Constructor init")

    def test_constructor_not_first_class_member(self):
        self.rejected("class A{func init()={}} let a=new A() let f=a.init", regex="Constructor init")

    def test_constructor_name_reserved_for_methods(self):
        self.rejected("class A{let init:int}", regex="reserved")

    def test_override_covariant_return(self):
        self.outputs(CLASSES + """
            class P{func make():A={return new A()}}
            class Q extends P{func make():B={return new B()}}
            let p:P=new Q() print(p.make())
        """, ["<B>"])

    def test_override_wrong_return(self):
        self.rejected(CLASSES + """
            class P{func make():B={return new B()}}
            class Q extends P{func make():A={return new A()}}
        """)

    def test_nested_virtual_dispatch(self):
        self.outputs("""
            class A{func f():int={return 1} func g():int={return this.f()+2}}
            class B extends A{func f():int={return 10}}
            let a:A=new B() print(a.g())
        """, ["12"])

    def test_literal_list_uses_context(self):
        self.outputs(CLASSES + "let xs:list[A]=[new B()] print(xs)", ["[<B>]"])

    def test_fresh_literal_common_ancestor(self):
        self.outputs(CLASSES + "let xs=[new B(),new C()] print(xs)", ["[<B>, <C>]"])
        _,core=prepare(CLASSES+"let xs=[new B(),new C()]")
        checker=Checker(); checker.run(core)
        self.assertEqual(concrete(checker.env.get("xs")),("list","A"))

    def test_annotated_mixed_subclass_literal(self):
        self.outputs(CLASSES + "let xs:list[A]=[new B(),new C()] print(xs)", ["[<B>, <C>]"])

    def test_existing_list_is_invariant(self):
        self.rejected(CLASSES+"let xs:list[B]=[new B()] let ys:list[A]=xs")

    def test_list_argument_context(self):
        self.outputs(CLASSES+"""
            func show(xs:list[A])={print(xs)}
            show([new B()])
        """,["[<B>]"])

    def test_nested_list_context(self):
        self.outputs(CLASSES+"let xs:list[list[A]]=[[new B()],[new C()]] print(xs)",["[[<B>], [<C>]]"])

    def test_subclass_list_map(self):
        self.outputs(CLASSES+"""
            let xs=[new B(),new C()]
            print(map(lambda(a:A)->7,xs))
        """,["[7, 7]"])

    def test_sibling_match_join(self):
        self.outputs(CLASSES+"""
            let a:A=match false{case true->new B() case false->new C()}
            print(a)
        """,["<C>"])

    def test_higher_order_subtype(self):
        self.outputs(CLASSES+"""
            func apply(f,x)={return f(x)}
            print(apply(lambda(a:A)->7,new B()))
        """,["7"])

    def test_higher_order_wrong_subtype(self):
        self.rejected(CLASSES+"""
            func apply(f,x)={return f(x)}
            apply(lambda(b:B)->7,new A())
        """)

    def test_inferred_return_join(self):
        self.outputs(CLASSES+"""
            func pick(b:bool)={if b then {return new B()} else {return new C()}}
            let a:A=pick(false) print(a)
        """,["<C>"])

    def test_inferred_parent_return_covariance(self):
        self.outputs(CLASSES+"""
            class P{func make()={return new A()}}
            class Q extends P{func make():B={return new B()}}
            let p:P=new Q() print(p.make())
        """,["<B>"])

    def test_inferred_child_return_covariance(self):
        self.outputs(CLASSES+"""
            class P{func make():A={return new A()}}
            class Q extends P{func make()={return new B()}}
            let p:P=new Q() print(p.make())
        """,["<B>"])

    def test_const_true_return(self):
        self.outputs("func f():int={if true then {return 1}} print(f())",["1"])

    def test_const_false_else_return(self):
        self.outputs("func f():int={if false then {} else {return 2}} print(f())",["2"])

    def test_unknown_condition_missing_return(self):
        self.rejected("func f(b:bool):int={if b then {return 1}} f(false)")

    def test_nested_scope_and_reference_closure(self):
        self.outputs("""
            func outer(x:int)={let y=x func change(z:int)={y=y+z return y} return change}
            let f=outer(7) print(f(2)) print(f(4))
        """,["9","13"])

    def test_fibonacci_different_input(self):
        self.outputs("""
            func fib(n:int):int={if n<2 then {return n} else {return fib(n-1)+fib(n-2)}}
            print(fib(9))
        """,["34"])

    def test_exception_through_closure(self):
        self.outputs("""
            func outer()={return lambda(x:int)->1/x}
            let f=outer() try {print(f(0))} catch e {print(e)}
        """,["Division by zero"])

    def test_inherited_dispatch_with_pattern_matching(self):
        self.outputs("""
            class A{func n():int={return 1}}
            class B extends A{func n():int={return 9}}
            let a:A=new B()
            print(match map(lambda(x:int)->x+a.n(),[1,2]) {
                case [x,y]->x+y case _->0
            })
        """,["21"])

    def test_generated_loop_inputs(self):
        rng=random.Random(301)
        for _ in range(20):
            a,b=rng.randint(-6,6),rng.randint(-6,12)
            source=f"let s=0 for i in range({a},{b}){{s=s+i*i}} print(s)"
            with self.subTest(a=a,b=b):
                self.outputs(source,[str(sum(i*i for i in range(a,b)))])

    def test_generated_arithmetic_and_conditions(self):
        rng=random.Random(302)
        for _ in range(20):
            a,b,c=(rng.randint(-30,30) for _ in range(3))
            val=a+b*c
            with self.subTest(a=a,b=b,c=c):
                self.outputs(f"let v=({a})+({b})*({c}) if v>=0 then {{print(v)}} else {{print(-v)}}",[str(abs(val))])

    def test_same_runtime_annotation_guard(self):
        # Exercise both call implementations directly, independently of Checker.
        f=Function([("x","int")],[],Env(),result=None)
        for engine in (Interpreter(),VM()):
            with self.subTest(engine=type(engine).__name__):
                with self.assertRaisesRegex(RunErr,"Invalid argument type"):
                    engine.invoke(f,[True])

    def test_vm_is_independent_on_new_example(self):
        code=Compiler().compile(prepare((ROOT/"examples/polymorphic_inference.nit").read_text())[1])
        actual=[]
        with patch.object(Interpreter,"expr",side_effect=AssertionError("AST evaluation forbidden")):
            VM().run(code,actual.append)
        self.assertEqual(actual,["Woof","[Woof, Meow]"])

    def test_cli_errors_no_traceback(self):
        for text,kind in [("let x = )","Syntax Error"),("print(1) let x:int=true","Type Error"),("print(1/0)","Runtime Error")]:
            with tempfile.TemporaryDirectory() as d:
                f=Path(d)/"input.nit"; f.write_text(text,encoding="utf-8")
                for flag in ([],["--vm"]):
                    result=subprocess.run([sys.executable,str(ROOT/"nitlang.py"),str(f),*flag],capture_output=True,text=True,timeout=10)
                    self.assertEqual(result.returncode,1)
                    self.assertIn(kind,result.stderr)
                    self.assertNotIn("Traceback",result.stderr)
                    self.assertEqual(result.stdout,"")

if __name__=="__main__":
    unittest.main()
