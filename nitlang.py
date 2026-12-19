"""NITLang v3: educational language, Python 3.10+, standard library only.

Pipeline: lexer -> parser -> desugar -> static checker -> interpreter OR bytecode VM.
"""
import re, sys, argparse
from dataclasses import dataclass
# 1. Errors and control-flow signals
class NitError(Exception):
    pass
class SyntaxErr(NitError):
    pass
class TypeErr(NitError):
    pass
class RunErr(NitError):
    pass
class Returned(Exception):
    def __init__(self,v):
        self.v=v
class Thrown(Exception):
    def __init__(self,v):
        self.v=v

# 2. Lexer and recursive-descent / precedence parser
def lex(s):
    pattern=r'(?P<skip>[ \t\r\n]+|//[^\n]*|\#[^\n]*)|(?P<str>"(?:\\.|[^"\\])*")|(?P<num>\d+)|(?P<id>[A-Za-z_]\w*)|(?P<op>==|!=|<=|>=|:=|->|[+*/<>=!.,:;(){}\[\]-])'
    out=[]
    p=0
    positions=[]
    regex=re.compile(pattern)
    while p<len(s):
        m=regex.match(s,p)
        if not m:
            raise SyntaxErr(f'Unexpected character at line {s.count(chr(10),0,p)+1}: {s[p]!r}')
        if m.lastgroup!='skip':
            out.append(m.group())
            positions.append(s.count('\n',0,p)+1)
        p=m.end()
    return out+['<EOF>'], positions+[s.count('\n')+1]

class Parser:
    def __init__(self,s):
        self.t,self.lines=lex(s)
        self.i=0
    def peek(self):
        return self.t[self.i]
    def take(self):
        v=self.peek()
        if v=='<EOF>':
            raise SyntaxErr('Unexpected end of input')
        self.i+=1
        return v
    def eat(self,t):
        if self.peek()==t:
            self.i+=1
            return True
        return False
    def need(self,t):
        if not self.eat(t):
            raise SyntaxErr(f'Expected {t}, found {self.peek()}')
    def ident(self):
        n=self.take()
        if not re.fullmatch(r'[A-Za-z_]\w*',n) or n in {'let','func','class','if','then','else','while','do','for','in','range','return','lambda','new','true','false','ref','try','catch','throw','extends','match','case','and','or','not'}:
            raise SyntaxErr('Expected identifier: '+n)
        return n
    def typ(self):
        n='ref' if self.eat('ref') else self.ident()
        if self.eat('['):
            t=self.typ()
            self.need(']')
            return (n,t)
        return n
    def annotation(self):
        return self.typ() if self.eat(':') else None
    def params(self):
        self.need('(')
        a=[]
        if not self.eat(')'):
            while True:
                a.append((self.ident(),self.annotation()))
                if self.eat(')'):
                    break
                self.need(',')
        return a
    def block(self):
        self.need('{')
        a=self.seq('}')
        self.need('}')
        return a
    def seq(self,end='<EOF>'):
        a=[]
        while self.peek()!=end:
            if self.eat(';'):
                continue
            a.append(self.stmt())
        return a
    def fn(self):
        n=self.ident()
        p=self.params()
        t=self.annotation()
        self.need('=')
        return ('func',n,p,t,self.block())
    def stmt(self):
        if self.eat('let'):
            n=self.ident()
            t=self.annotation()
            self.need('=')
            return ('let',n,t,self.expr())
        if self.eat('func'):
            return self.fn()
        if self.eat('class'):
            n=self.ident()
            base=self.ident() if self.eat('extends') else None
            self.need('{')
            fs=[]
            ms=[]
            while not self.eat('}'):
                if self.eat(';'):
                    continue
                if self.eat('let'):
                    f=self.ident()
                    t=self.annotation()
                    v=self.expr() if self.eat('=') else None
                    fs.append((f,t,v))
                elif self.eat('func'):
                    ms.append(self.fn())
                else:
                    raise SyntaxErr('Expected field or method')
            return ('class',n,base,fs,ms)
        if self.eat('if'):
            c=self.expr()
            self.need('then')
            a=self.block()
            b=self.block() if self.eat('else') else []
            return ('if',c,a,b)
        if self.eat('while'):
            c=self.expr()
            self.need('do')
            return ('while',c,self.block())
        if self.eat('for'):
            n=self.ident()
            self.need('in')
            self.need('range')
            self.need('(')
            a=self.expr()
            self.need(',')
            b=self.expr()
            self.need(')')
            return ('for',n,a,b,self.block())
        if self.eat('return'):
            return ('return',self.expr())
        if self.eat('throw'):
            return ('throw',self.expr())
        if self.eat('try'):
            a=self.block()
            self.need('catch')
            n=self.ident()
            return ('try',a,n,self.block())
        if self.eat('{'):
            a=self.seq('}')
            self.need('}')
            return ('block',a)
        a=self.expr()
        if self.peek() in ('=',':='):
            return ('assign',self.take(),a,self.expr())
        return ('expr',a)
    def args(self,end=')'):
        a=[]
        if not self.eat(end):
            while True:
                a.append(self.expr())
                if self.eat(end):
                    break
                self.need(',')
        return a
    def pattern(self):
        if self.eat('['):
            items=[]
            if not self.eat(']'):
                while True:
                    items.append(self.pattern())
                    if self.eat(']'):
                        break
                    self.need(',')
            return ('plist',items)
        neg=self.eat('-')
        t=self.peek()
        if t.isdigit():
            self.take()
            try:
                return ('lit',-int(t) if neg else int(t))
            except ValueError:
                raise SyntaxErr('Integer pattern too large') from None
        if neg:
            raise SyntaxErr('Expected integer pattern')
        if t in ('true','false'):
            self.take()
            return ('lit',t=='true')
        if t.startswith('"'):
            import json
            self.take()
            try:
                return ('lit',json.loads(t))
            except ValueError:
                raise SyntaxErr('Invalid string pattern')
        return ('pbind',self.ident())
    def expr(self,m=0):
        t=self.take()
        if t.isdigit():
            try:
                a=('lit',int(t))
            except ValueError:
                raise SyntaxErr('Integer literal too large') from None
        elif t.startswith('"'):
            import json
            try:
                a=('lit',json.loads(t))
            except ValueError:
                raise SyntaxErr('Invalid string')
        elif t in ('true','false'):
            a=('lit',t=='true')
        elif t=='(':
            a=self.expr()
            self.need(')')
        elif t=='[':
            a=('list',self.args(']'))
        elif t in ('-','not','!','ref'):
            a=('un',t,self.expr(7))
        elif t=='lambda':
            p=self.params()
            self.need('->')
            a=('lambda',p,self.expr())
        elif t=='new':
            n=self.ident()
            self.need('(')
            a=('new',n,self.args())
        elif t=='match':
            v=self.expr()
            self.need('{')
            cases=[]
            while not self.eat('}'):
                self.need('case')
                p=self.pattern()
                self.need('->')
                r=self.expr()
                cases.append((p,r))
                self.eat(';')
            a=('match',v,cases)
        elif re.fullmatch(r'[A-Za-z_]\w*',t):
            self.i-=1
            a=('var',self.ident())
        else:
            raise SyntaxErr('Unexpected token '+t)
        prec={'or':1,'and':2,'==':3,'!=':3,'<':4,'>':4,'<=':4,'>=':4,'+':5,'-':5,'*':6,'/':6}
        while True:
            if self.eat('('):
                a=('call',a,self.args())
                continue
            if self.eat('.'):
                a=('field',a,self.ident())
                continue
            op=self.peek()
            p=prec.get(op,0)
            if p<=m:
                break
            self.take()
            a=('bin',op,a,self.expr(p))
        return a

# 3. Desugaring
# Surface AST -> core AST. Fresh names cannot be written in the source.
# Surface AST -> core AST. Fresh names cannot be written in the source.
def desugar(tree):
    counter=0
    def d(x):
        nonlocal counter
        if isinstance(x,list):
            return [d(y) for y in x]
        if not isinstance(x,tuple):
            return x
        if x and x[0]=='for':
            _,n,a,b,body=x
            counter+=1
            end=f'$end{counter}'
            start=f'$start{counter}'
            return ('block',[('let',start,'int',d(a)),('let',end,'int',d(b)),('let',n,'int',('var',start)),('while',('bin','<',('var',n),('var',end)),[('block',d(body)),('assign','=',('var',n),('bin','+',('var',n),('lit',1)))])])
        if x and x[0]=='bin' and x[1] in ('and','or'):
            _,op,a,b=x
            return ('choose',d(a),d(b) if op=='and' else ('lit',True),('lit',False) if op=='and' else d(b))
        return tuple(d(y) for y in x)
    return d(tree)

# 4. Static types, environments and constraint solving
VOID='void'
def ftype(ps,r):
    return ('fn',tuple(ps),r)
def literal_type(v):
    return {int:'int',bool:'bool',str:'string'}[type(v)]
class Env:
    def __init__(self,parent=None):
        self.parent=parent
        self.data={}
    def find(self,n):
        if n in self.data:
            return self
        if self.parent:
            return self.parent.find(n)
        raise KeyError(n)
    def get(self,n):
        return self.find(n).data[n]
    def put(self,n,v):
        self.data[n]=v
    def snapshot(self):
        copy=Env(self.parent.snapshot() if self.parent else None)
        copy.data=self.data.copy()
        return copy

class TypeVar:
    """A monomorphic inference variable, unified by constraints."""
    def __init__(self, blocked=False):
        self.link=None
        self.blocked=blocked
    def __repr__(self):
        return repr(resolve(self)) if self.link is not None else '?'
def resolve(t):
    if isinstance(t,TypeVar) and t.link is not None:
        t.link=resolve(t.link)
        return t.link
    return t
def concrete(t):
    t=resolve(t)
    if isinstance(t,tuple):
        if t[0]=='fn':
            return ftype([concrete(a) for a in t[1]],concrete(t[2]))
        return (t[0],concrete(t[1]))
    return t

class Checker:
    def __init__(self):
        self.classes={}
        self.ret=[]
        self.env=Env()
        self.parameters=[]
        self.signatures={}
        self.root=None
        self.pending=[]
    def error(self,s):
        raise TypeErr(s)
    def get(self,e,n):
        try:
            return e.get(n)
        except KeyError:
            self.error('Undefined identifier '+n)
    def declare(self,e,n,t):
        if n in e.data:
            self.error('Duplicate binding '+n)
        e.put(n,t)
    def valid(self,t):
        if t is None or t in ('int','bool','string','void') or isinstance(t,str) and t in self.classes:
            return
        if isinstance(t,tuple) and len(t)==2 and t[0] in ('list','ref'):
            self.valid(t[1])
            return
        self.error(f'Unknown type {t}')
    def occurs(self,v,t):
        t=resolve(t)
        if t is v:
            return True
        if isinstance(t,tuple):
            return any(self.occurs(v,a) for a in (*t[1],t[2])) if t[0]=='fn' else self.occurs(v,t[1])
        return False
    def bind(self,v,t):
        if self.occurs(v,t):
            self.error('Infinite recursive type')
        v.link=t
    def subtype(self,g,w):
        while isinstance(g,str) and g in self.classes:
            g=self.classes[g][0]
            if g==w:
                return True
        return False
    def blocked(self,t):
        """A deferred result must not be unified until its producer is known."""
        t=resolve(t)
        return isinstance(t,TypeVar) and t.blocked
    def defer(self,label,ready,action):
        self.pending.append((label,ready,action))
    def delayed(self,label,ready,compute):
        result=TypeVar(blocked=True)
        def finish():
            actual=resolve(compute())
            if actual is result:
                self.error('Cyclic deferred type: '+label)
            self.bind(result,actual)
        self.defer(label,ready,finish)
        return result
    def solve_pending(self):
        # A worklist, not a second AST evaluation. New deferred constraints may
        # arise as member receivers become known through later calls.
        while self.pending:
            batch,self.pending=self.pending,[]
            progress=False
            for label,ready,action in batch:
                if ready():
                    action()
                    progress=True
                else:
                    self.pending.append((label,ready,action))
            if not progress:
                self.error('Cannot resolve type constraint: '+self.pending[0][0]+'; add an annotation')
    def require(self,w,g,exact=False):
        w,g=resolve(w),resolve(g)
        if w is g or w==g:
            return
        if self.blocked(w) or self.blocked(g):
            self.defer('type compatibility',lambda: not self.blocked(w) and not self.blocked(g),lambda: self.require(w,g,exact))
            return
        if isinstance(w,TypeVar):
            self.bind(w,g)
            return
        if isinstance(g,TypeVar):
            self.bind(g,w)
            return
        if isinstance(w,tuple) and isinstance(g,tuple) and w[0]==g[0]:
            if w[0]=='fn':
                if len(w[1])!=len(g[1]):
                    self.error('Wrong argument count')
                # A function accepting a more general parameter can safely be
                # used where a narrower parameter is expected (contravariance).
                for a,b in zip(w[1],g[1]):
                    self.require(b,a,exact)
                self.require(w[2],g[2],exact)
                return
            if w[0] in ('list','ref'):
                self.require(w[1],g[1],True)
                return
        if not exact and self.subtype(g,w):
            return
        self.error(f'Expected {concrete(w)}, got {concrete(g)}')
    def comparable(self,a,b):
        a,b=resolve(a),resolve(b)
        if self.blocked(a) or self.blocked(b):
            self.defer('comparison',lambda: not self.blocked(a) and not self.blocked(b),lambda: self.comparable(a,b))
            return
        if self.subtype(a,b) or self.subtype(b,a):
            return
        self.require(a,b,True)
    def join(self,a,b):
        """Least common class ancestor for fresh list/branch values; other types remain invariant."""
        a,b=resolve(a),resolve(b)
        if a is b or a==b:
            return a
        if self.blocked(a) or self.blocked(b):
            return self.delayed('common type',lambda: not self.blocked(a) and not self.blocked(b),lambda: self.join(a,b))
        if isinstance(a,TypeVar) or isinstance(b,TypeVar):
            self.require(a,b,True)
            return resolve(a)
        if isinstance(a,str) and isinstance(b,str) and a in self.classes and b in self.classes:
            candidate=a
            while candidate:
                if candidate==b or self.subtype(b,candidate):
                    return candidate
                candidate=self.classes[candidate][0]
        self.require(a,b,True)
        return a
    def ref_inner(self,t):
        t=resolve(t)
        if self.blocked(t):
            return self.delayed('reference target',lambda: not self.blocked(t),lambda: self.ref_inner(t))
        inner=TypeVar()
        self.require(('ref',inner),t)
        return inner
    def params(self,ps):
        types=[]
        seen=set()
        for n,t in ps:
            if n in seen or n=='this':
                self.error('Duplicate or reserved parameter '+n)
            seen.add(n)
            self.valid(t)
            v=t if t is not None else TypeVar()
            types.append(v)
            if t is None:
                self.parameters.append((n,v))
            if t=='void':
                self.error('Parameter cannot have void type')
        return types
    def sig(self,s):
        key=id(s)
        if key not in self.signatures:
            self.valid(s[3])
            self.signatures[key]=ftype(self.params(s[2]),s[3] if s[3] is not None else TypeVar())
        return self.signatures[key]
    def members(self,n):
        n=resolve(n)
        if not isinstance(n,str) or n not in self.classes:
            self.error(f'Not a known class: {n}; annotate receiver if needed')
        base,fs,ms=self.classes[n]
        fields,methods=self.members(base) if base else ({},{})
        return fields|fs,methods|ms
    def run(self,body):
        self.root=body
        # Register all names first, then validate the inheritance graph and signatures.
        for s in body:
            if s[0]=='class':
                _,n,b,fs,ms=s
                if n in self.classes or n in ('int','bool','string','void','any','list','ref'):
                    self.error('Duplicate or reserved class '+n)
                self.classes[n]=(b,{}, {})
        for n in self.classes:
            seen=set()
            k=n
            while k:
                if k not in self.classes:
                    self.error('Unknown parent '+k)
                if k in seen:
                    self.error('Inheritance cycle involving '+k)
                seen.add(k)
                k=self.classes[k][0]
        for s in body:
            if s[0]=='class':
                _,n,b,fs,ms=s
                fields,methods=self.classes[n][1:]
                for f,t,v in fs:
                    if f in fields:
                        self.error('Duplicate field '+f)
                    if f=='init':
                        self.error('init is reserved for the constructor')
                    self.valid(t)
                    if t is None and v is None:
                        self.error('Field needs type or initializer: '+f)
                    if t=='void':
                        self.error('Field cannot be void')
                    fields[f]=t if t is not None else TypeVar()
                for m in ms:
                    if m[1] in methods or m[1] in fields:
                        self.error('Duplicate member '+m[1])
                    methods[m[1]]=self.sig(m)
        overrides=[]
        for n,(b,fs,ms) in self.classes.items():
            if b:
                pf,pm=self.members(b)
                if set(fs)&(set(pf)|set(pm)) or set(ms)&set(pf):
                    self.error('Inherited member conflict in '+n)
                for m,t in ms.items():
                    if m in pm and m!='init':
                        old=pm[m]
                        if len(old[1])!=len(t[1]):
                            self.error('Invalid override '+m)
                        for a,c in zip(old[1],t[1]):
                            self.require(a,c,True)
                        overrides.append((old[2],t[2]))
            if 'init' in ms:
                self.require('void',ms['init'][2])
        self.seq(body,self.env,top=True)
        self.solve_pending()
        # Return covariance is checked after bodies have had a chance to infer
        # their own results, rather than forcing the base to the child's type.
        for base_result,child_result in overrides:
            self.require(base_result,child_result)
        self.solve_pending()
        for n,t in self.parameters:
            if self.unresolved(t):
                self.error('Cannot infer parameter '+n+'; add annotation or constrain its type')
    def unresolved(self,t):
        t=resolve(t)
        if isinstance(t,TypeVar):
            return True
        if isinstance(t,tuple):
            return any(self.unresolved(x) for x in (*t[1],t[2])) if t[0]=='fn' else self.unresolved(t[1])
        return False
    def seq(self,body,e,top=False):
        for s in body:
            if s[0]=='func':
                self.declare(e,s[1],self.sig(s))
        for s in body:
            self.stmt(s,e,top)
    def fn(self,s,e,this=None):
        _,n,ps,r,body=s
        local=Env(e)
        sig=self.sig(s)
        if this:
            local.put('this',this)
        for (p,_),t in zip(ps,sig[1]):
            self.declare(local,p,t)
        self.ret.append([sig[2],[]])
        self.seq(body,local)
        target,returns=self.ret.pop()
        if returns:
            if r is not None:
                for value in returns:
                    self.require(target,value)
            else:
                combined=returns[0]
                for value in returns[1:]:
                    combined=self.join(combined,value)
                self.require(target,combined)
        has_return=bool(returns)
        # Even an inferred function may not fall off the end with a non-void
        # signature. A known constant condition refines this conservative check.
        if not self.always_returns(body):
            if has_return and not isinstance(resolve(target),TypeVar) and resolve(target)!=VOID:
                self.error('Missing return in '+n)
            self.require(target,VOID)
        return sig
    def always_returns(self,body):
        """True if normal execution cannot fall through (return, throw or divergence)."""
        for s in body:
            k=s[0]
            if k in ('return','throw'):
                return True
            if k=='block' and self.always_returns(s[1]):
                return True
            if k=='if':
                if s[1]==('lit',True) and self.always_returns(s[2]):
                    return True
                if s[1]==('lit',False) and self.always_returns(s[3]):
                    return True
                if self.always_returns(s[2]) and self.always_returns(s[3]):
                    return True
            if k=='try' and self.always_returns(s[1]) and self.always_returns(s[3]):
                return True
            if k=='while' and s[1]==('lit',True):
                return True
        return False
    def member_type(self,owner,name,field_only=False):
        # Constructors are invoked only by new, not virtual method calls.
        if name=='init':
            self.error('Constructor init is only callable through new')
        if isinstance(resolve(owner),TypeVar):
            return self.delayed('member '+name,lambda: not isinstance(resolve(owner),TypeVar),lambda: self.member_type(owner,name,field_only))
        fs,ms=self.members(owner)
        if name in fs:
            return fs[name]
        if not field_only and name in ms:
            return ms[name]
        self.error(('Not a field: ' if field_only else 'Unknown member ')+name)
    def location(self,x,e):
        if x[0]=='var':
            if x[1]=='this':
                self.error('Cannot assign or reference this')
            return self.get(e,x[1])
        if x[0]=='field':
            return self.member_type(self.expr(x[1],e),x[2],True)
        self.error('Invalid memory location')
    def stmt(self,s,e,top=False):
        k=s[0]
        if k=='let':
            _,n,t,v=s
            self.valid(t)
            g=self.expr(v,e,t)
            if t is not None:
                self.require(t,g)
            self.declare(e,n,t if t is not None else g)
        elif k=='assign':
            _,op,a,b=s
            t=self.location(a,e)
            if op==':=':
                t=self.ref_inner(t)
            self.require(t,self.expr(b,e,t))
        elif k=='func':
            self.fn(s,e)
        elif k=='class':
            if not top:
                self.error('Classes must be declared at file level')
            _,n,b,fs,ms=s
            for f,t,v in fs:
                if v is not None:
                    self.require(self.classes[n][1][f],self.expr(v,e,self.classes[n][1][f]))
            for m in ms:
                self.fn(m,e,n)
        elif k in ('if','while'):
            self.require('bool',self.expr(s[1],e))
            self.seq(s[2],Env(e))
            if k=='if':
                self.seq(s[3],Env(e))
        elif k=='block':
            self.seq(s[1],Env(e))
        elif k=='return':
            if not self.ret:
                self.error('Return outside function')
            self.ret[-1][1].append(self.expr(s[1],e,self.ret[-1][0]))
        elif k=='try':
            self.seq(s[1],Env(e))
            a=Env(e)
            a.put(s[2],'string')
            self.seq(s[3],a)
        elif k=='throw':
            self.require('string',self.expr(s[1],e))
        elif k=='expr':
            self.expr(s[1],e)
    def argument_types(self,t,expressions,e):
        t=resolve(t)
        hints=t[1] if isinstance(t,tuple) and t[0]=='fn' else ()
        return [self.expr(x,e,hints[i] if i<len(hints) else None) for i,x in enumerate(expressions)]
    def call(self,t,args):
        t=resolve(t)
        if self.blocked(t):
            return self.delayed('method call',lambda: not self.blocked(t),lambda: self.call(t,args))
        if isinstance(t,TypeVar):
            r=TypeVar()
            self.bind(t,ftype(args,r))
            return r
        if not isinstance(t,tuple) or t[0]!='fn':
            self.error('Not callable')
        if len(t[1])!=len(args):
            self.error('Wrong argument count')
        for w,g in zip(t[1],args):
            self.require(w,g)
        return t[2]
    def pattern(self,p,t,e):
        if p[0]=='pbind':
            if p[1]!='_':
                self.declare(e,p[1],t)
        elif p[0]=='lit':
            self.require(t,literal_type(p[1]),True)
        elif p[0]=='plist':
            a=TypeVar()
            self.require(('list',a),t,True)
            for child in p[1]:
                self.pattern(child,a,e)
    def expr(self,x,e,expected=None):
        k=x[0]
        if k=='lit':
            return literal_type(x[1])
        if k=='var':
            return self.get(e,x[1])
        if k=='list':
            target=resolve(expected)
            if isinstance(target,tuple) and target[0]=='list':
                t=target[1]
                for y in x[1]:
                    self.require(t,self.expr(y,e,t))
                return ('list',t)
            t=TypeVar()
            for y in x[1]:
                t=self.join(t,self.expr(y,e))
            return ('list',t)
        if k=='un':
            _,op,a=x
            if op=='ref':
                return ('ref',self.location(a,e))
            t=self.expr(a,e)
            w='int' if op=='-' else 'bool'
            self.require(w,t)
            return w
        if k=='bin':
            _,op,a,b=x
            t,u=self.expr(a,e),self.expr(b,e)
            if op in ('+','-','*','/','<','>','<=','>='):
                self.require('int',t)
                self.require('int',u)
                return 'int' if op in ('+','-','*','/') else 'bool'
            self.comparable(t,u)
            return 'bool'
        if k=='choose':
            for y in x[1:]:
                self.require('bool',self.expr(y,e))
            return 'bool'
        if k=='lambda':
            a=Env(e)
            types=self.params(x[1])
            for (n,_),t in zip(x[1],types):
                self.declare(a,n,t)
            return ftype(types,self.expr(x[2],a))
        if k=='call':
            f=x[1]
            if f==('var','print') and not self.bound(e,'print'):
                if len(x[2])!=1:
                    self.error('print expects one argument')
                self.expr(x[2][0],e)
                return VOID
            if f==('var','map') and not self.bound(e,'map'):
                if len(x[2])!=2:
                    self.error('map expects function and list')
                args=[self.expr(y,e) for y in x[2]]
                t=TypeVar()
                self.require(('list',t),args[1])
                return ('list',self.call(args[0],[t]))
            callee=self.expr(f,e)
            return self.call(callee,self.argument_types(callee,x[2],e))
        if k=='new':
            _,ms=self.members(x[1])
            sig=ms.get('init',ftype([],VOID))
            self.call(sig,self.argument_types(sig,x[2],e))
            return x[1]
        if k=='field':
            return self.member_type(self.expr(x[1],e),x[2])
        if k=='match':
            t=self.expr(x[1],e)
            result=None
            covered=False
            literals=set()
            if not x[2]:
                self.error('Empty match')
            for p,r in x[2]:
                if covered:
                    self.error('Unreachable match case')
                local=Env(e)
                self.pattern(p,t,local)
                if p[0]=='pbind':
                    covered=True
                if p[0]=='lit':
                    key=(type(p[1]),p[1])
                    if key in literals:
                        self.error('Duplicate literal pattern')
                    literals.add(key)
                    if (bool,True) in literals and (bool,False) in literals:
                        covered=True
                branch=self.expr(r,local,expected)
                result=branch if result is None else self.join(result,branch)
            return result
        self.error('Unknown expression '+k)
    def bound(self,e,n):
        try:
            e.get(n)
            return True
        except KeyError:
            return False

# 5. Runtime values, locations and shared checks
@dataclass
class Cell:
    value: object
@dataclass
class Ref:
    cell: Cell
@dataclass
class Function:
    params: list
    body: object
    env: Env
    expression: bool=False
    result: object=None
@dataclass
class Obj:
    name: str
    fields: dict

def display(v):
    if type(v)==bool:
        return str(v).lower()
    if isinstance(v,list):
        return '['+', '.join(display(x) for x in v)+']'
    if isinstance(v,Obj):
        return '<'+v.name+'>'
    if isinstance(v,Ref):
        return '<reference>'
    if isinstance(v,Function):
        return '<function>'
    try:
        return 'void' if v is None else str(v)
    except ValueError:
        raise RunErr('Value too large to display') from None
def equal(a,b):
    if type(a)!=type(b):
        return False
    if isinstance(a,(Obj,Function)):
        return a is b
    if isinstance(a,Ref):
        return a.cell is b.cell
    if isinstance(a,list):
        return len(a)==len(b) and all(equal(x,y) for x,y in zip(a,b))
    return a==b

def binary(op,a,b):
    if op in ('+','-','*','/','<','>','<=','>=') and (type(a)!=int or type(b)!=int):
        raise RunErr('Expected integer operands')
    if op=='/':
        if b==0:
            raise RunErr('Division by zero')
        return (abs(a)//abs(b))*(-1 if (a<0)!=(b<0) else 1)
    if op in ('==','!='):
        eq=equal(a,b)
        return eq if op=='==' else not eq
    return {'+':lambda:a+b,'-':lambda:a-b,'*':lambda:a*b,'<':lambda:a<b,'>':lambda:a>b,'<=':lambda:a<=b,'>=':lambda:a>=b}[op]()
def truth(v):
    if type(v)!=bool:
        raise RunErr('Expected boolean condition')
    return v
UNINITIALIZED=object()
def match_pattern(p,v,bindings):
    if p[0]=='pbind':
        if p[1]!='_':
            bindings[p[1]]=v
        return True
    if p[0]=='lit':
        return type(v)==type(p[1]) and v==p[1]
    return isinstance(v,list) and len(v)==len(p[1]) and all(match_pattern(a,b,bindings) for a,b in zip(p[1],v))

def read_cell(c):
    if c.value is UNINITIALIZED:
        raise RunErr('Read before initialization')
    return c.value

def runtime_is_type(t,v,parent_of):
    """Defensive annotation checks; reference invariance is enforced statically."""
    if t is None:
        return True
    if t=='void':
        return v is None
    if t in ('int','bool','string'):
        return type(v)=={'int':int,'bool':bool,'string':str}[t]
    if isinstance(t,tuple):
        if t[0]=='list':
            return isinstance(v,list) and all(runtime_is_type(t[1],i,parent_of) for i in v)
        if t[0]=='ref':
            return isinstance(v,Ref)
    if isinstance(v,Obj):
        name=v.name
        while name:
            if name==t:
                return True
            name=parent_of(name)
    return False

def call_environment(f,args,parent_of):
    if not isinstance(f,Function):
        raise RunErr('Not callable')
    if len(f.params)!=len(args):
        raise RunErr('Wrong argument count')
    local=Env(f.env)
    for (name,t),value in zip(f.params,args):
        if not runtime_is_type(t,value,parent_of):
            raise RunErr('Invalid argument type')
        local.put(name,Cell(value))
    return local

def checked_result(f,value,parent_of):
    if not runtime_is_type(f.result,value,parent_of):
        raise RunErr('Invalid return type')
    return value

def negate(v):
    if type(v)!=int:
        raise RunErr('Expected integer')
    return -v

# 6. Tree-walk interpreter
class Interpreter:
    def __init__(self,emit=print):
        self.env=Env()
        self.classes={}
        self.emit=emit
    def run(self,body):
        for s in body:
            if s[0]=='class':
                self.classes[s[1]]=(s,None)
        self.seq(body,self.env)
    def seq(self,body,e):
        for s in body:
            if s[0]=='func':
                e.put(s[1],Cell(UNINITIALIZED))
        for s in body:
            self.stmt(s,e)
    def cell(self,x,e):
        if x[0]=='var':
            try:
                return e.get(x[1])
            except KeyError:
                raise RunErr('Undefined identifier '+x[1]) from None
        if x[0]=='field':
            v=self.expr(x[1],e)
            if isinstance(v,Obj) and x[2] in v.fields:
                return v.fields[x[2]]
        raise RunErr('Not a memory location')
    def members(self,n):
        s,e=self.classes[n]
        _,_,b,fs,ms=s
        if e is None:
            raise RunErr('Class used before declaration: '+n)
        a,c=self.members(b) if b else ([],{})
        return a+[(f,t,v,e) for f,t,v in fs],c|{m[1]:(m,e) for m in ms}
    def method(self,o,n):
        _,ms=self.members(o.name)
        if n not in ms:
            raise RunErr('Unknown method '+n)
        m,e=ms[n]
        local=Env(e)
        local.put('this',Cell(o))
        return Function(m[2],m[4],local,result=m[3])
    def parent_of(self,n):
        return self.classes[n][0][2]
    def invoke(self,f,args):
        e=call_environment(f,args,self.parent_of)
        if f.expression:
            return self.expr(f.body,e)
        v=None
        try:
            self.seq(f.body,e)
        except Returned as r:
            v=r.v
        return checked_result(f,v,self.parent_of)
    def stmt(self,s,e):
        k=s[0]
        if k=='let':
            e.put(s[1],Cell(self.expr(s[3],e)))
        elif k=='func':
            e.get(s[1]).value=Function(s[2],s[4],e.snapshot(),result=s[3])
        elif k=='class':
            self.classes[s[1]]=(s,e.snapshot())
        elif k=='assign':
            _,op,a,b=s
            c=self.cell(a,e)
            v=self.expr(b,e)
            if op==':=':
                r=read_cell(c)
                if not isinstance(r,Ref):
                    raise RunErr('Expected reference')
                c=r.cell
            c.value=v
        elif k=='if':
            self.seq(s[2] if truth(self.expr(s[1],e)) else s[3],Env(e))
        elif k=='while':
            while truth(self.expr(s[1],e)):
                self.seq(s[2],Env(e))
        elif k=='block':
            self.seq(s[1],Env(e))
        elif k=='return':
            raise Returned(self.expr(s[1],e))
        elif k=='throw':
            raise Thrown(self.expr(s[1],e))
        elif k=='try':
            try:
                self.seq(s[1],Env(e))
            except (Thrown,RunErr) as ex:
                local=Env(e)
                local.put(s[2],Cell(ex.v if isinstance(ex,Thrown) else str(ex)))
                self.seq(s[3],local)
        elif k=='expr':
            self.expr(s[1],e)
    def expr(self,x,e):
        k=x[0]
        if k=='lit':
            return x[1]
        if k=='var':
            return read_cell(self.cell(x,e))
        if k=='list':
            return [self.expr(y,e) for y in x[1]]
        if k=='bin':
            return binary(x[1],self.expr(x[2],e),self.expr(x[3],e))
        if k=='un':
            op=x[1]
            if op=='ref':
                return Ref(self.cell(x[2],e))
            a=self.expr(x[2],e)
            if op=='-':
                return negate(a)
            return not truth(a)
        if k=='choose':
            return truth(self.expr(x[2] if truth(self.expr(x[1],e)) else x[3],e))
        if k=='lambda':
            return Function(x[1],x[2],e.snapshot(),True)
        if k=='call':
            f=x[1]
            if f[0]=='var' and f[1] in ('print','map'):
                try:
                    e.get(f[1])
                    builtin=False
                except KeyError:
                    builtin=True
                if builtin:
                    args=[self.expr(y,e) for y in x[2]]
                    if f[1]=='print':
                        self.emit(display(args[0]))
                        return None
                    return [self.invoke(args[0],[v]) for v in args[1]]
            fun=self.expr(f,e)
            return self.invoke(fun,[self.expr(y,e) for y in x[2]])
        if k=='new':
            args=[self.expr(y,e) for y in x[2]]
            fs,ms=self.members(x[1])
            o=Obj(x[1],{})
            for f,t,v,env in fs:
                o.fields[f]=Cell(self.expr(v,env) if v else {'int':0,'bool':False,'string':''}.get(t,UNINITIALIZED))
            if 'init' in ms:
                self.invoke(self.method(o,'init'),args)
            return o
        if k=='field':
            o=self.expr(x[1],e)
            if not isinstance(o,Obj):
                raise RunErr('Expected object')
            if x[2]=='init':
                raise RunErr('Constructor init is only callable through new')
            return read_cell(o.fields[x[2]]) if x[2] in o.fields else self.method(o,x[2])
        if k=='match':
            v=self.expr(x[1],e)
            for p,r in x[2]:
                bindings={}
                if match_pattern(p,v,bindings):
                    local=Env(e)
                    for n,val in bindings.items():
                        local.put(n,Cell(val))
                    return self.expr(r,local)
            raise RunErr('Non-exhaustive match')
        raise RunErr('Unknown expression '+k)

# 7. Bytecode compiler
# Stack bytecode. Nested function/handler bodies are bytecode, never AST.
# Stack bytecode. Nested function/handler bodies are bytecode, never AST.
class Compiler:
    def __init__(self):
        self.code=[]
    def emit(self,op,arg=None):
        self.code.append((op,arg))
        return len(self.code)-1
    def patch(self,i):
        self.code[i]=(self.code[i][0],len(self.code))
    def compile(self,body):
        for s in body:
            if s[0]=='class':
                self.emit('REGISTER_CLASS',s[1])
        self.seq(body)
        self.emit('HALT')
        return self.code
    @staticmethod
    def subblock(body):
        c=Compiler()
        c.seq(body)
        c.emit('HALT')
        return c.code
    @staticmethod
    def subexpr(x):
        c=Compiler()
        c.expr(x)
        c.emit('RESULT')
        return c.code
    def block(self,body):
        self.emit('ENTER')
        self.seq(body)
        self.emit('LEAVE')
    def function(self,s):
        return (s[2],self.subblock(s[4]),False,s[3])
    def location(self,x):
        if x[0]=='var':
            self.emit('LOCATION',x[1])
        elif x[0]=='field':
            self.expr(x[1])
            self.emit('FIELD_LOCATION',x[2])
        else:
            raise RunErr('Invalid bytecode location')
    def seq(self,body):
        for s in body:
            if s[0]=='func':
                self.emit('PREDECLARE',s[1])
        for s in body:
            k=s[0]
            if k=='let':
                self.expr(s[3])
                self.emit('DECLARE',s[1])
            elif k=='assign':
                self.location(s[2])
                self.expr(s[3])
                self.emit('STORE',s[1])
            elif k=='func':
                self.emit('MAKE_FUNCTION',self.function(s))
                self.emit('INIT_FUNCTION',s[1])
            elif k=='class':
                _,n,b,fs,ms=s
                fields=[(f,t,self.subexpr(v) if v is not None else None) for f,t,v in fs]
                methods={m[1]:self.function(m) for m in ms}
                self.emit('DEFINE_CLASS',(n,b,fields,methods))
            elif k=='expr':
                self.expr(s[1])
                self.emit('POP')
            elif k=='block':
                self.block(s[1])
            elif k=='if':
                self.expr(s[1])
                jf=self.emit('JUMP_IF_FALSE')
                self.block(s[2])
                j=self.emit('JUMP')
                self.patch(jf)
                self.block(s[3])
                self.patch(j)
            elif k=='while':
                start=len(self.code)
                self.expr(s[1])
                jf=self.emit('JUMP_IF_FALSE')
                self.block(s[2])
                self.emit('JUMP',start)
                self.patch(jf)
            elif k=='return':
                self.expr(s[1])
                self.emit('RETURN')
            elif k=='throw':
                self.expr(s[1])
                self.emit('THROW')
            elif k=='try':
                self.emit('TRY',(self.subblock(s[1]),s[2],self.subblock(s[3])))
            else:
                raise RunErr('Unknown core statement '+k)
    def expr(self,x):
        k=x[0]
        if k=='lit':
            self.emit('CONST',x[1])
        elif k=='var':
            self.emit('LOAD',x[1])
        elif k=='bin':
            self.expr(x[2])
            self.expr(x[3])
            self.emit({'+':'ADD','-':'SUB','*':'MUL','/':'DIV'}.get(x[1],'COMPARE'),x[1])
        elif k=='un':
            if x[1]=='ref':
                self.location(x[2])
                self.emit('REF')
            else:
                self.expr(x[2])
                self.emit('NEG' if x[1]=='-' else 'NOT')
        elif k=='choose':
            self.expr(x[1])
            jf=self.emit('JUMP_IF_FALSE')
            self.expr(x[2])
            j=self.emit('JUMP')
            self.patch(jf)
            self.expr(x[3])
            self.patch(j)
        elif k=='list':
            for v in x[1]:
                self.expr(v)
            self.emit('LIST',len(x[1]))
        elif k=='lambda':
            self.emit('MAKE_FUNCTION',(x[1],self.subexpr(x[2]),True,None))
        elif k=='call':
            self.expr(x[1])
            for v in x[2]:
                self.expr(v)
            self.emit('CALL',len(x[2]))
        elif k=='new':
            for v in x[2]:
                self.expr(v)
            self.emit('NEW',(x[1],len(x[2])))
        elif k=='field':
            self.expr(x[1])
            self.emit('GET_MEMBER',x[2])
        elif k=='match':
            self.expr(x[1])
            self.emit('MATCH',[(p,self.subexpr(r)) for p,r in x[2]])
        else:
            raise RunErr('Unknown core expression '+k)

@dataclass(frozen=True)
class Builtin:
    name: str

# 8. Independent stack virtual machine
class VM:
    """Independent bytecode engine; no call into Interpreter or its AST evaluator."""
    def run(self,code,emit=print):
        self.classes={}
        self.emit=emit
        return self._run(code,Env())
    def cell(self,e,n):
        try:
            return e.get(n)
        except KeyError:
            raise RunErr('Undefined identifier '+n) from None
    def load(self,e,n):
        try:
            return read_cell(e.get(n))
        except KeyError:
            if n in ('print','map'):
                return Builtin(n)
            raise RunErr('Undefined identifier '+n) from None
    def make_function(self,desc,e):
        ps,code,expression,result=desc
        return Function(ps,code,e.snapshot(),expression,result)
    def members(self,n):
        if n not in self.classes or self.classes[n] is None:
            raise RunErr('Class used before declaration: '+n)
        base,fs,ms,e=self.classes[n]
        fields,methods=self.members(base) if base else ([],{})
        return fields+[(f,t,c,e) for f,t,c in fs],methods|{name:(desc,e) for name,desc in ms.items()}
    def method(self,o,n):
        _,ms=self.members(o.name)
        if n not in ms:
            raise RunErr('Unknown method '+n)
        desc,e=ms[n]
        local=Env(e)
        local.put('this',Cell(o))
        return self.make_function(desc,local)
    def field(self,o,n):
        if not isinstance(o,Obj) or n not in o.fields:
            raise RunErr('Not a field: '+n)
        return o.fields[n]
    def parent_of(self,n):
        return self.classes[n][0]
    def invoke(self,f,args):
        if isinstance(f,Builtin):
            if f.name=='print':
                if len(args)!=1:
                    raise RunErr('print expects one argument')
                self.emit(display(args[0]))
                return None
            if len(args)!=2 or not isinstance(args[1],list):
                raise RunErr('map expects function and list')
            return [self.invoke(args[0],[v]) for v in args[1]]
        e=call_environment(f,args,self.parent_of)
        try:
            value=self._run(f.body,e)
        except Returned as r:
            value=r.v
        return checked_result(f,value,self.parent_of)
    def new(self,n,args):
        fs,ms=self.members(n)
        o=Obj(n,{})
        for f,t,c,e in fs:
            o.fields[f]=Cell(self._run(c,e) if c is not None else {'int':0,'bool':False,'string':''}.get(t,UNINITIALIZED))
        if 'init' in ms:
            self.invoke(self.method(o,'init'),args)
        return o
    def _run(self,code,e):
        stack=[]
        pc=0
        def popn(n):
            if not n:
                return []
            values=stack[-n:]
            del stack[-n:]
            return values
        while pc<len(code):
            op,arg=code[pc]
            pc+=1
            if op=='HALT':
                return None
            if op=='RESULT':
                return stack.pop()
            if op=='CONST':
                stack.append(arg)
            elif op=='LOAD':
                stack.append(self.load(e,arg))
            elif op=='DECLARE':
                e.put(arg,Cell(stack.pop()))
            elif op=='PREDECLARE':
                e.put(arg,Cell(UNINITIALIZED))
            elif op=='INIT_FUNCTION':
                self.cell(e,arg).value=stack.pop()
            elif op=='LOCATION':
                stack.append(self.cell(e,arg))
            elif op=='FIELD_LOCATION':
                stack.append(self.field(stack.pop(),arg))
            elif op=='STORE':
                v=stack.pop()
                cell=stack.pop()
                if arg==':=':
                    r=read_cell(cell)
                    if not isinstance(r,Ref):
                        raise RunErr('Expected reference')
                    cell=r.cell
                cell.value=v
            elif op=='REF':
                stack.append(Ref(stack.pop()))
            elif op in ('ADD','SUB','MUL','DIV','COMPARE'):
                b=stack.pop()
                a=stack.pop()
                stack.append(binary(arg,a,b))
            elif op=='NEG':
                stack.append(negate(stack.pop()))
            elif op=='NOT':
                stack.append(not truth(stack.pop()))
            elif op=='POP':
                stack.pop()
            elif op=='JUMP':
                pc=arg
            elif op=='JUMP_IF_FALSE':
                if not truth(stack.pop()):
                    pc=arg
            elif op=='ENTER':
                e=Env(e)
            elif op=='LEAVE':
                e=e.parent
            elif op=='LIST':
                stack.append(popn(arg))
            elif op=='MAKE_FUNCTION':
                stack.append(self.make_function(arg,e))
            elif op=='CALL':
                args=popn(arg)
                f=stack.pop()
                stack.append(self.invoke(f,args))
            elif op=='RETURN':
                raise Returned(stack.pop())
            elif op=='THROW':
                raise Thrown(stack.pop())
            elif op=='TRY':
                body,n,handler=arg
                try:
                    self._run(body,Env(e))
                except (Thrown,RunErr) as ex:
                    local=Env(e)
                    local.put(n,Cell(ex.v if isinstance(ex,Thrown) else str(ex)))
                    self._run(handler,local)
            elif op=='REGISTER_CLASS':
                self.classes[arg]=None
            elif op=='DEFINE_CLASS':
                n,b,fs,ms=arg
                self.classes[n]=(b,fs,ms,e.snapshot())
            elif op=='NEW':
                n,count=arg
                stack.append(self.new(n,popn(count)))
            elif op=='GET_MEMBER':
                o=stack.pop()
                if not isinstance(o,Obj):
                    raise RunErr('Expected object')
                if arg=='init':
                    raise RunErr('Constructor init is only callable through new')
                stack.append(read_cell(o.fields[arg]) if arg in o.fields else self.method(o,arg))
            elif op=='MATCH':
                v=stack.pop()
                for pattern,branch_code in arg:
                    bindings={}
                    if match_pattern(pattern,v,bindings):
                        local=Env(e)
                        for n,val in bindings.items():
                            local.put(n,Cell(val))
                        stack.append(self._run(branch_code,local))
                        break
                else:
                    raise RunErr('Non-exhaustive match')
            else:
                raise RunErr('Unknown instruction '+op)
        raise RunErr('Missing HALT instruction')

# 9. Public API and command-line interface
def prepare(source):
    parser=Parser(source)
    try:
        surface=parser.seq()
    except RecursionError:
        raise SyntaxErr('Syntax nesting limit exceeded') from None
    except SyntaxErr as e:
        raise SyntaxErr(f'Line {parser.lines[min(parser.i,len(parser.lines)-1)]}: {e}') from None
    try:
        core=desugar(surface)
        Checker().run(core)
    except RecursionError:
        raise TypeErr('Type or syntax nesting limit exceeded') from None
    return surface,core

def execute(source,mode='tree',emit=print):
    if mode not in ('tree','vm'):
        raise RunErr('Unknown execution mode '+str(mode))
    _,core=prepare(source)
    try:
        if mode=='vm':
            VM().run(Compiler().compile(core),emit)
        else:
            Interpreter(emit).run(core)
    except Thrown as e:
        raise RunErr('Uncaught exception: '+display(e.v)) from None
    except RecursionError:
        raise RunErr('Recursion limit exceeded') from None

def main():
    p=argparse.ArgumentParser(description='NITLang interpreter and VM')
    p.add_argument('file')
    p.add_argument('--vm',action='store_true')
    p.add_argument('--ast',action='store_true')
    p.add_argument('--bytecode',action='store_true')
    p.add_argument('--types',action='store_true')
    a=p.parse_args()
    try:
        with open(a.file,encoding='utf-8-sig') as f:
            source=f.read()
        if a.ast or a.bytecode or a.types:
            surface,core=prepare(source)
            if a.ast:
                from pprint import pprint
                print('Surface AST:')
                pprint(surface)
                print('Core AST:')
                pprint(core)
            if a.bytecode:
                for i,(op,arg) in enumerate(Compiler().compile(core)):
                    print(f'{i:03} {op:16} {arg if arg is not None else ""}')
            if a.types:
                checker=Checker()
                checker.run(core)
                for name,t in checker.env.data.items():
                    if not name.startswith('$'):
                        print(f'{name}: {concrete(t)}')
                for name,(_,fields,methods) in checker.classes.items():
                    for field,t in fields.items():
                        print(f'{name}.{field}: {concrete(t)}')
                    for method,t in methods.items():
                        print(f'{name}.{method}: {concrete(t)}')
        else:
            execute(source,'vm' if a.vm else 'tree')
    except (NitError,OSError,UnicodeError,RecursionError) as e:
        kind={SyntaxErr:'Syntax Error',TypeErr:'Type Error',RunErr:'Runtime Error',RecursionError:'Runtime Error'}.get(type(e),'File Error')
        print(f'{kind}: {e}',file=sys.stderr)
        return 1
    return 0
if __name__=='__main__':
    sys.exit(main())
