var __create = Object.create;
var __defProp = Object.defineProperty;
var __getOwnPropDesc = Object.getOwnPropertyDescriptor;
var __getOwnPropNames = Object.getOwnPropertyNames;
var __getProtoOf = Object.getPrototypeOf;
var __hasOwnProp = Object.prototype.hasOwnProperty;
var __commonJS = (cb, mod) => function __require() {
  return mod || (0, cb[__getOwnPropNames(cb)[0]])((mod = { exports: {} }).exports, mod), mod.exports;
};
var __copyProps = (to, from, except, desc) => {
  if (from && typeof from === "object" || typeof from === "function") {
    for (let key of __getOwnPropNames(from))
      if (!__hasOwnProp.call(to, key) && key !== except)
        __defProp(to, key, { get: () => from[key], enumerable: !(desc = __getOwnPropDesc(from, key)) || desc.enumerable });
  }
  return to;
};
var __toESM = (mod, isNodeMode, target) => (target = mod != null ? __create(__getProtoOf(mod)) : {}, __copyProps(
  // If the importer is in node compatibility mode or this is not an ESM
  // file that has been converted to a CommonJS file using a Babel-
  // compatible transform (i.e. "__esModule" has not been set), then set
  // "default" to the CommonJS "module.exports" for node compatibility.
  isNodeMode || !mod || !mod.__esModule ? __defProp(target, "default", { value: mod, enumerable: true }) : target,
  mod
));

// node_modules/ajv/dist/compile/codegen/code.js
var require_code = __commonJS({
  "node_modules/ajv/dist/compile/codegen/code.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    exports.regexpCode = exports.getEsmExportName = exports.getProperty = exports.safeStringify = exports.stringify = exports.strConcat = exports.addCodeArg = exports.str = exports._ = exports.nil = exports._Code = exports.Name = exports.IDENTIFIER = exports._CodeOrName = void 0;
    var _CodeOrName = class {
    };
    exports._CodeOrName = _CodeOrName;
    exports.IDENTIFIER = /^[a-z$_][a-z$_0-9]*$/i;
    var Name = class extends _CodeOrName {
      constructor(s3) {
        super();
        if (!exports.IDENTIFIER.test(s3))
          throw new Error("CodeGen: name must be a valid identifier");
        this.str = s3;
      }
      toString() {
        return this.str;
      }
      emptyStr() {
        return false;
      }
      get names() {
        return { [this.str]: 1 };
      }
    };
    exports.Name = Name;
    var _Code = class extends _CodeOrName {
      constructor(code) {
        super();
        this._items = typeof code === "string" ? [code] : code;
      }
      toString() {
        return this.str;
      }
      emptyStr() {
        if (this._items.length > 1)
          return false;
        const item = this._items[0];
        return item === "" || item === '""';
      }
      get str() {
        var _a;
        return (_a = this._str) !== null && _a !== void 0 ? _a : this._str = this._items.reduce((s3, c3) => `${s3}${c3}`, "");
      }
      get names() {
        var _a;
        return (_a = this._names) !== null && _a !== void 0 ? _a : this._names = this._items.reduce((names, c3) => {
          if (c3 instanceof Name)
            names[c3.str] = (names[c3.str] || 0) + 1;
          return names;
        }, {});
      }
    };
    exports._Code = _Code;
    exports.nil = new _Code("");
    function _2(strs, ...args) {
      const code = [strs[0]];
      let i2 = 0;
      while (i2 < args.length) {
        addCodeArg(code, args[i2]);
        code.push(strs[++i2]);
      }
      return new _Code(code);
    }
    exports._ = _2;
    var plus = new _Code("+");
    function str(strs, ...args) {
      const expr = [safeStringify(strs[0])];
      let i2 = 0;
      while (i2 < args.length) {
        expr.push(plus);
        addCodeArg(expr, args[i2]);
        expr.push(plus, safeStringify(strs[++i2]));
      }
      optimize(expr);
      return new _Code(expr);
    }
    exports.str = str;
    function addCodeArg(code, arg) {
      if (arg instanceof _Code)
        code.push(...arg._items);
      else if (arg instanceof Name)
        code.push(arg);
      else
        code.push(interpolate(arg));
    }
    exports.addCodeArg = addCodeArg;
    function optimize(expr) {
      let i2 = 1;
      while (i2 < expr.length - 1) {
        if (expr[i2] === plus) {
          const res = mergeExprItems(expr[i2 - 1], expr[i2 + 1]);
          if (res !== void 0) {
            expr.splice(i2 - 1, 3, res);
            continue;
          }
          expr[i2++] = "+";
        }
        i2++;
      }
    }
    function mergeExprItems(a2, b3) {
      if (b3 === '""')
        return a2;
      if (a2 === '""')
        return b3;
      if (typeof a2 == "string") {
        if (b3 instanceof Name || a2[a2.length - 1] !== '"')
          return;
        if (typeof b3 != "string")
          return `${a2.slice(0, -1)}${b3}"`;
        if (b3[0] === '"')
          return a2.slice(0, -1) + b3.slice(1);
        return;
      }
      if (typeof b3 == "string" && b3[0] === '"' && !(a2 instanceof Name))
        return `"${a2}${b3.slice(1)}`;
      return;
    }
    function strConcat(c1, c22) {
      return c22.emptyStr() ? c1 : c1.emptyStr() ? c22 : str`${c1}${c22}`;
    }
    exports.strConcat = strConcat;
    function interpolate(x4) {
      return typeof x4 == "number" || typeof x4 == "boolean" || x4 === null ? x4 : safeStringify(Array.isArray(x4) ? x4.join(",") : x4);
    }
    function stringify(x4) {
      return new _Code(safeStringify(x4));
    }
    exports.stringify = stringify;
    function safeStringify(x4) {
      return JSON.stringify(x4).replace(/\u2028/g, "\\u2028").replace(/\u2029/g, "\\u2029");
    }
    exports.safeStringify = safeStringify;
    function getProperty(key) {
      return typeof key == "string" && exports.IDENTIFIER.test(key) ? new _Code(`.${key}`) : _2`[${key}]`;
    }
    exports.getProperty = getProperty;
    function getEsmExportName(key) {
      if (typeof key == "string" && exports.IDENTIFIER.test(key)) {
        return new _Code(`${key}`);
      }
      throw new Error(`CodeGen: invalid export name: ${key}, use explicit $id name mapping`);
    }
    exports.getEsmExportName = getEsmExportName;
    function regexpCode(rx) {
      return new _Code(rx.toString());
    }
    exports.regexpCode = regexpCode;
  }
});

// node_modules/ajv/dist/compile/codegen/scope.js
var require_scope = __commonJS({
  "node_modules/ajv/dist/compile/codegen/scope.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    exports.ValueScope = exports.ValueScopeName = exports.Scope = exports.varKinds = exports.UsedValueState = void 0;
    var code_1 = require_code();
    var ValueError = class extends Error {
      constructor(name) {
        super(`CodeGen: "code" for ${name} not defined`);
        this.value = name.value;
      }
    };
    var UsedValueState;
    (function(UsedValueState2) {
      UsedValueState2[UsedValueState2["Started"] = 0] = "Started";
      UsedValueState2[UsedValueState2["Completed"] = 1] = "Completed";
    })(UsedValueState || (exports.UsedValueState = UsedValueState = {}));
    exports.varKinds = {
      const: new code_1.Name("const"),
      let: new code_1.Name("let"),
      var: new code_1.Name("var")
    };
    var Scope = class {
      constructor({ prefixes, parent } = {}) {
        this._names = {};
        this._prefixes = prefixes;
        this._parent = parent;
      }
      toName(nameOrPrefix) {
        return nameOrPrefix instanceof code_1.Name ? nameOrPrefix : this.name(nameOrPrefix);
      }
      name(prefix) {
        return new code_1.Name(this._newName(prefix));
      }
      _newName(prefix) {
        const ng = this._names[prefix] || this._nameGroup(prefix);
        return `${prefix}${ng.index++}`;
      }
      _nameGroup(prefix) {
        var _a, _b;
        if (((_b = (_a = this._parent) === null || _a === void 0 ? void 0 : _a._prefixes) === null || _b === void 0 ? void 0 : _b.has(prefix)) || this._prefixes && !this._prefixes.has(prefix)) {
          throw new Error(`CodeGen: prefix "${prefix}" is not allowed in this scope`);
        }
        return this._names[prefix] = { prefix, index: 0 };
      }
    };
    exports.Scope = Scope;
    var ValueScopeName = class extends code_1.Name {
      constructor(prefix, nameStr) {
        super(nameStr);
        this.prefix = prefix;
      }
      setValue(value, { property, itemIndex }) {
        this.value = value;
        this.scopePath = (0, code_1._)`.${new code_1.Name(property)}[${itemIndex}]`;
      }
    };
    exports.ValueScopeName = ValueScopeName;
    var line = (0, code_1._)`\n`;
    var ValueScope = class extends Scope {
      constructor(opts) {
        super(opts);
        this._values = {};
        this._scope = opts.scope;
        this.opts = { ...opts, _n: opts.lines ? line : code_1.nil };
      }
      get() {
        return this._scope;
      }
      name(prefix) {
        return new ValueScopeName(prefix, this._newName(prefix));
      }
      value(nameOrPrefix, value) {
        var _a;
        if (value.ref === void 0)
          throw new Error("CodeGen: ref must be passed in value");
        const name = this.toName(nameOrPrefix);
        const { prefix } = name;
        const valueKey = (_a = value.key) !== null && _a !== void 0 ? _a : value.ref;
        let vs = this._values[prefix];
        if (vs) {
          const _name = vs.get(valueKey);
          if (_name)
            return _name;
        } else {
          vs = this._values[prefix] = /* @__PURE__ */ new Map();
        }
        vs.set(valueKey, name);
        const s3 = this._scope[prefix] || (this._scope[prefix] = []);
        const itemIndex = s3.length;
        s3[itemIndex] = value.ref;
        name.setValue(value, { property: prefix, itemIndex });
        return name;
      }
      getValue(prefix, keyOrRef) {
        const vs = this._values[prefix];
        if (!vs)
          return;
        return vs.get(keyOrRef);
      }
      scopeRefs(scopeName, values = this._values) {
        return this._reduceValues(values, (name) => {
          if (name.scopePath === void 0)
            throw new Error(`CodeGen: name "${name}" has no value`);
          return (0, code_1._)`${scopeName}${name.scopePath}`;
        });
      }
      scopeCode(values = this._values, usedValues, getCode) {
        return this._reduceValues(values, (name) => {
          if (name.value === void 0)
            throw new Error(`CodeGen: name "${name}" has no value`);
          return name.value.code;
        }, usedValues, getCode);
      }
      _reduceValues(values, valueCode, usedValues = {}, getCode) {
        let code = code_1.nil;
        for (const prefix in values) {
          const vs = values[prefix];
          if (!vs)
            continue;
          const nameSet = usedValues[prefix] = usedValues[prefix] || /* @__PURE__ */ new Map();
          vs.forEach((name) => {
            if (nameSet.has(name))
              return;
            nameSet.set(name, UsedValueState.Started);
            let c3 = valueCode(name);
            if (c3) {
              const def = this.opts.es5 ? exports.varKinds.var : exports.varKinds.const;
              code = (0, code_1._)`${code}${def} ${name} = ${c3};${this.opts._n}`;
            } else if (c3 = getCode === null || getCode === void 0 ? void 0 : getCode(name)) {
              code = (0, code_1._)`${code}${c3}${this.opts._n}`;
            } else {
              throw new ValueError(name);
            }
            nameSet.set(name, UsedValueState.Completed);
          });
        }
        return code;
      }
    };
    exports.ValueScope = ValueScope;
  }
});

// node_modules/ajv/dist/compile/codegen/index.js
var require_codegen = __commonJS({
  "node_modules/ajv/dist/compile/codegen/index.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    exports.or = exports.and = exports.not = exports.CodeGen = exports.operators = exports.varKinds = exports.ValueScopeName = exports.ValueScope = exports.Scope = exports.Name = exports.regexpCode = exports.stringify = exports.getProperty = exports.nil = exports.strConcat = exports.str = exports._ = void 0;
    var code_1 = require_code();
    var scope_1 = require_scope();
    var code_2 = require_code();
    Object.defineProperty(exports, "_", { enumerable: true, get: function() {
      return code_2._;
    } });
    Object.defineProperty(exports, "str", { enumerable: true, get: function() {
      return code_2.str;
    } });
    Object.defineProperty(exports, "strConcat", { enumerable: true, get: function() {
      return code_2.strConcat;
    } });
    Object.defineProperty(exports, "nil", { enumerable: true, get: function() {
      return code_2.nil;
    } });
    Object.defineProperty(exports, "getProperty", { enumerable: true, get: function() {
      return code_2.getProperty;
    } });
    Object.defineProperty(exports, "stringify", { enumerable: true, get: function() {
      return code_2.stringify;
    } });
    Object.defineProperty(exports, "regexpCode", { enumerable: true, get: function() {
      return code_2.regexpCode;
    } });
    Object.defineProperty(exports, "Name", { enumerable: true, get: function() {
      return code_2.Name;
    } });
    var scope_2 = require_scope();
    Object.defineProperty(exports, "Scope", { enumerable: true, get: function() {
      return scope_2.Scope;
    } });
    Object.defineProperty(exports, "ValueScope", { enumerable: true, get: function() {
      return scope_2.ValueScope;
    } });
    Object.defineProperty(exports, "ValueScopeName", { enumerable: true, get: function() {
      return scope_2.ValueScopeName;
    } });
    Object.defineProperty(exports, "varKinds", { enumerable: true, get: function() {
      return scope_2.varKinds;
    } });
    exports.operators = {
      GT: new code_1._Code(">"),
      GTE: new code_1._Code(">="),
      LT: new code_1._Code("<"),
      LTE: new code_1._Code("<="),
      EQ: new code_1._Code("==="),
      NEQ: new code_1._Code("!=="),
      NOT: new code_1._Code("!"),
      OR: new code_1._Code("||"),
      AND: new code_1._Code("&&"),
      ADD: new code_1._Code("+")
    };
    var Node = class {
      optimizeNodes() {
        return this;
      }
      optimizeNames(_names, _constants) {
        return this;
      }
    };
    var Def = class extends Node {
      constructor(varKind, name, rhs) {
        super();
        this.varKind = varKind;
        this.name = name;
        this.rhs = rhs;
      }
      render({ es5, _n: _n2 }) {
        const varKind = es5 ? scope_1.varKinds.var : this.varKind;
        const rhs = this.rhs === void 0 ? "" : ` = ${this.rhs}`;
        return `${varKind} ${this.name}${rhs};` + _n2;
      }
      optimizeNames(names, constants) {
        if (!names[this.name.str])
          return;
        if (this.rhs)
          this.rhs = optimizeExpr(this.rhs, names, constants);
        return this;
      }
      get names() {
        return this.rhs instanceof code_1._CodeOrName ? this.rhs.names : {};
      }
    };
    var Assign = class extends Node {
      constructor(lhs, rhs, sideEffects) {
        super();
        this.lhs = lhs;
        this.rhs = rhs;
        this.sideEffects = sideEffects;
      }
      render({ _n: _n2 }) {
        return `${this.lhs} = ${this.rhs};` + _n2;
      }
      optimizeNames(names, constants) {
        if (this.lhs instanceof code_1.Name && !names[this.lhs.str] && !this.sideEffects)
          return;
        this.rhs = optimizeExpr(this.rhs, names, constants);
        return this;
      }
      get names() {
        const names = this.lhs instanceof code_1.Name ? {} : { ...this.lhs.names };
        return addExprNames(names, this.rhs);
      }
    };
    var AssignOp = class extends Assign {
      constructor(lhs, op, rhs, sideEffects) {
        super(lhs, rhs, sideEffects);
        this.op = op;
      }
      render({ _n: _n2 }) {
        return `${this.lhs} ${this.op}= ${this.rhs};` + _n2;
      }
    };
    var Label = class extends Node {
      constructor(label) {
        super();
        this.label = label;
        this.names = {};
      }
      render({ _n: _n2 }) {
        return `${this.label}:` + _n2;
      }
    };
    var Break = class extends Node {
      constructor(label) {
        super();
        this.label = label;
        this.names = {};
      }
      render({ _n: _n2 }) {
        const label = this.label ? ` ${this.label}` : "";
        return `break${label};` + _n2;
      }
    };
    var Throw = class extends Node {
      constructor(error) {
        super();
        this.error = error;
      }
      render({ _n: _n2 }) {
        return `throw ${this.error};` + _n2;
      }
      get names() {
        return this.error.names;
      }
    };
    var AnyCode = class extends Node {
      constructor(code) {
        super();
        this.code = code;
      }
      render({ _n: _n2 }) {
        return `${this.code};` + _n2;
      }
      optimizeNodes() {
        return `${this.code}` ? this : void 0;
      }
      optimizeNames(names, constants) {
        this.code = optimizeExpr(this.code, names, constants);
        return this;
      }
      get names() {
        return this.code instanceof code_1._CodeOrName ? this.code.names : {};
      }
    };
    var ParentNode = class extends Node {
      constructor(nodes = []) {
        super();
        this.nodes = nodes;
      }
      render(opts) {
        return this.nodes.reduce((code, n2) => code + n2.render(opts), "");
      }
      optimizeNodes() {
        const { nodes } = this;
        let i2 = nodes.length;
        while (i2--) {
          const n2 = nodes[i2].optimizeNodes();
          if (Array.isArray(n2))
            nodes.splice(i2, 1, ...n2);
          else if (n2)
            nodes[i2] = n2;
          else
            nodes.splice(i2, 1);
        }
        return nodes.length > 0 ? this : void 0;
      }
      optimizeNames(names, constants) {
        const { nodes } = this;
        let i2 = nodes.length;
        while (i2--) {
          const n2 = nodes[i2];
          if (n2.optimizeNames(names, constants))
            continue;
          subtractNames(names, n2.names);
          nodes.splice(i2, 1);
        }
        return nodes.length > 0 ? this : void 0;
      }
      get names() {
        return this.nodes.reduce((names, n2) => addNames(names, n2.names), {});
      }
    };
    var BlockNode = class extends ParentNode {
      render(opts) {
        return "{" + opts._n + super.render(opts) + "}" + opts._n;
      }
    };
    var Root = class extends ParentNode {
    };
    var Else = class extends BlockNode {
    };
    Else.kind = "else";
    var If = class _If extends BlockNode {
      constructor(condition, nodes) {
        super(nodes);
        this.condition = condition;
      }
      render(opts) {
        let code = `if(${this.condition})` + super.render(opts);
        if (this.else)
          code += "else " + this.else.render(opts);
        return code;
      }
      optimizeNodes() {
        super.optimizeNodes();
        const cond = this.condition;
        if (cond === true)
          return this.nodes;
        let e = this.else;
        if (e) {
          const ns = e.optimizeNodes();
          e = this.else = Array.isArray(ns) ? new Else(ns) : ns;
        }
        if (e) {
          if (cond === false)
            return e instanceof _If ? e : e.nodes;
          if (this.nodes.length)
            return this;
          return new _If(not(cond), e instanceof _If ? [e] : e.nodes);
        }
        if (cond === false || !this.nodes.length)
          return void 0;
        return this;
      }
      optimizeNames(names, constants) {
        var _a;
        this.else = (_a = this.else) === null || _a === void 0 ? void 0 : _a.optimizeNames(names, constants);
        if (!(super.optimizeNames(names, constants) || this.else))
          return;
        this.condition = optimizeExpr(this.condition, names, constants);
        return this;
      }
      get names() {
        const names = super.names;
        addExprNames(names, this.condition);
        if (this.else)
          addNames(names, this.else.names);
        return names;
      }
    };
    If.kind = "if";
    var For = class extends BlockNode {
    };
    For.kind = "for";
    var ForLoop = class extends For {
      constructor(iteration) {
        super();
        this.iteration = iteration;
      }
      render(opts) {
        return `for(${this.iteration})` + super.render(opts);
      }
      optimizeNames(names, constants) {
        if (!super.optimizeNames(names, constants))
          return;
        this.iteration = optimizeExpr(this.iteration, names, constants);
        return this;
      }
      get names() {
        return addNames(super.names, this.iteration.names);
      }
    };
    var ForRange = class extends For {
      constructor(varKind, name, from, to) {
        super();
        this.varKind = varKind;
        this.name = name;
        this.from = from;
        this.to = to;
      }
      render(opts) {
        const varKind = opts.es5 ? scope_1.varKinds.var : this.varKind;
        const { name, from, to } = this;
        return `for(${varKind} ${name}=${from}; ${name}<${to}; ${name}++)` + super.render(opts);
      }
      get names() {
        const names = addExprNames(super.names, this.from);
        return addExprNames(names, this.to);
      }
    };
    var ForIter = class extends For {
      constructor(loop, varKind, name, iterable) {
        super();
        this.loop = loop;
        this.varKind = varKind;
        this.name = name;
        this.iterable = iterable;
      }
      render(opts) {
        return `for(${this.varKind} ${this.name} ${this.loop} ${this.iterable})` + super.render(opts);
      }
      optimizeNames(names, constants) {
        if (!super.optimizeNames(names, constants))
          return;
        this.iterable = optimizeExpr(this.iterable, names, constants);
        return this;
      }
      get names() {
        return addNames(super.names, this.iterable.names);
      }
    };
    var Func = class extends BlockNode {
      constructor(name, args, async) {
        super();
        this.name = name;
        this.args = args;
        this.async = async;
      }
      render(opts) {
        const _async = this.async ? "async " : "";
        return `${_async}function ${this.name}(${this.args})` + super.render(opts);
      }
    };
    Func.kind = "func";
    var Return = class extends ParentNode {
      render(opts) {
        return "return " + super.render(opts);
      }
    };
    Return.kind = "return";
    var Try = class extends BlockNode {
      render(opts) {
        let code = "try" + super.render(opts);
        if (this.catch)
          code += this.catch.render(opts);
        if (this.finally)
          code += this.finally.render(opts);
        return code;
      }
      optimizeNodes() {
        var _a, _b;
        super.optimizeNodes();
        (_a = this.catch) === null || _a === void 0 ? void 0 : _a.optimizeNodes();
        (_b = this.finally) === null || _b === void 0 ? void 0 : _b.optimizeNodes();
        return this;
      }
      optimizeNames(names, constants) {
        var _a, _b;
        super.optimizeNames(names, constants);
        (_a = this.catch) === null || _a === void 0 ? void 0 : _a.optimizeNames(names, constants);
        (_b = this.finally) === null || _b === void 0 ? void 0 : _b.optimizeNames(names, constants);
        return this;
      }
      get names() {
        const names = super.names;
        if (this.catch)
          addNames(names, this.catch.names);
        if (this.finally)
          addNames(names, this.finally.names);
        return names;
      }
    };
    var Catch = class extends BlockNode {
      constructor(error) {
        super();
        this.error = error;
      }
      render(opts) {
        return `catch(${this.error})` + super.render(opts);
      }
    };
    Catch.kind = "catch";
    var Finally = class extends BlockNode {
      render(opts) {
        return "finally" + super.render(opts);
      }
    };
    Finally.kind = "finally";
    var CodeGen = class {
      constructor(extScope, opts = {}) {
        this._values = {};
        this._blockStarts = [];
        this._constants = {};
        this.opts = { ...opts, _n: opts.lines ? "\n" : "" };
        this._extScope = extScope;
        this._scope = new scope_1.Scope({ parent: extScope });
        this._nodes = [new Root()];
      }
      toString() {
        return this._root.render(this.opts);
      }
      // returns unique name in the internal scope
      name(prefix) {
        return this._scope.name(prefix);
      }
      // reserves unique name in the external scope
      scopeName(prefix) {
        return this._extScope.name(prefix);
      }
      // reserves unique name in the external scope and assigns value to it
      scopeValue(prefixOrName, value) {
        const name = this._extScope.value(prefixOrName, value);
        const vs = this._values[name.prefix] || (this._values[name.prefix] = /* @__PURE__ */ new Set());
        vs.add(name);
        return name;
      }
      getScopeValue(prefix, keyOrRef) {
        return this._extScope.getValue(prefix, keyOrRef);
      }
      // return code that assigns values in the external scope to the names that are used internally
      // (same names that were returned by gen.scopeName or gen.scopeValue)
      scopeRefs(scopeName) {
        return this._extScope.scopeRefs(scopeName, this._values);
      }
      scopeCode() {
        return this._extScope.scopeCode(this._values);
      }
      _def(varKind, nameOrPrefix, rhs, constant) {
        const name = this._scope.toName(nameOrPrefix);
        if (rhs !== void 0 && constant)
          this._constants[name.str] = rhs;
        this._leafNode(new Def(varKind, name, rhs));
        return name;
      }
      // `const` declaration (`var` in es5 mode)
      const(nameOrPrefix, rhs, _constant) {
        return this._def(scope_1.varKinds.const, nameOrPrefix, rhs, _constant);
      }
      // `let` declaration with optional assignment (`var` in es5 mode)
      let(nameOrPrefix, rhs, _constant) {
        return this._def(scope_1.varKinds.let, nameOrPrefix, rhs, _constant);
      }
      // `var` declaration with optional assignment
      var(nameOrPrefix, rhs, _constant) {
        return this._def(scope_1.varKinds.var, nameOrPrefix, rhs, _constant);
      }
      // assignment code
      assign(lhs, rhs, sideEffects) {
        return this._leafNode(new Assign(lhs, rhs, sideEffects));
      }
      // `+=` code
      add(lhs, rhs) {
        return this._leafNode(new AssignOp(lhs, exports.operators.ADD, rhs));
      }
      // appends passed SafeExpr to code or executes Block
      code(c3) {
        if (typeof c3 == "function")
          c3();
        else if (c3 !== code_1.nil)
          this._leafNode(new AnyCode(c3));
        return this;
      }
      // returns code for object literal for the passed argument list of key-value pairs
      object(...keyValues) {
        const code = ["{"];
        for (const [key, value] of keyValues) {
          if (code.length > 1)
            code.push(",");
          code.push(key);
          if (key !== value || this.opts.es5) {
            code.push(":");
            (0, code_1.addCodeArg)(code, value);
          }
        }
        code.push("}");
        return new code_1._Code(code);
      }
      // `if` clause (or statement if `thenBody` and, optionally, `elseBody` are passed)
      if(condition, thenBody, elseBody) {
        this._blockNode(new If(condition));
        if (thenBody && elseBody) {
          this.code(thenBody).else().code(elseBody).endIf();
        } else if (thenBody) {
          this.code(thenBody).endIf();
        } else if (elseBody) {
          throw new Error('CodeGen: "else" body without "then" body');
        }
        return this;
      }
      // `else if` clause - invalid without `if` or after `else` clauses
      elseIf(condition) {
        return this._elseNode(new If(condition));
      }
      // `else` clause - only valid after `if` or `else if` clauses
      else() {
        return this._elseNode(new Else());
      }
      // end `if` statement (needed if gen.if was used only with condition)
      endIf() {
        return this._endBlockNode(If, Else);
      }
      _for(node, forBody) {
        this._blockNode(node);
        if (forBody)
          this.code(forBody).endFor();
        return this;
      }
      // a generic `for` clause (or statement if `forBody` is passed)
      for(iteration, forBody) {
        return this._for(new ForLoop(iteration), forBody);
      }
      // `for` statement for a range of values
      forRange(nameOrPrefix, from, to, forBody, varKind = this.opts.es5 ? scope_1.varKinds.var : scope_1.varKinds.let) {
        const name = this._scope.toName(nameOrPrefix);
        return this._for(new ForRange(varKind, name, from, to), () => forBody(name));
      }
      // `for-of` statement (in es5 mode replace with a normal for loop)
      forOf(nameOrPrefix, iterable, forBody, varKind = scope_1.varKinds.const) {
        const name = this._scope.toName(nameOrPrefix);
        if (this.opts.es5) {
          const arr = iterable instanceof code_1.Name ? iterable : this.var("_arr", iterable);
          return this.forRange("_i", 0, (0, code_1._)`${arr}.length`, (i2) => {
            this.var(name, (0, code_1._)`${arr}[${i2}]`);
            forBody(name);
          });
        }
        return this._for(new ForIter("of", varKind, name, iterable), () => forBody(name));
      }
      // `for-in` statement.
      // With option `ownProperties` replaced with a `for-of` loop for object keys
      forIn(nameOrPrefix, obj, forBody, varKind = this.opts.es5 ? scope_1.varKinds.var : scope_1.varKinds.const) {
        if (this.opts.ownProperties) {
          return this.forOf(nameOrPrefix, (0, code_1._)`Object.keys(${obj})`, forBody);
        }
        const name = this._scope.toName(nameOrPrefix);
        return this._for(new ForIter("in", varKind, name, obj), () => forBody(name));
      }
      // end `for` loop
      endFor() {
        return this._endBlockNode(For);
      }
      // `label` statement
      label(label) {
        return this._leafNode(new Label(label));
      }
      // `break` statement
      break(label) {
        return this._leafNode(new Break(label));
      }
      // `return` statement
      return(value) {
        const node = new Return();
        this._blockNode(node);
        this.code(value);
        if (node.nodes.length !== 1)
          throw new Error('CodeGen: "return" should have one node');
        return this._endBlockNode(Return);
      }
      // `try` statement
      try(tryBody, catchCode, finallyCode) {
        if (!catchCode && !finallyCode)
          throw new Error('CodeGen: "try" without "catch" and "finally"');
        const node = new Try();
        this._blockNode(node);
        this.code(tryBody);
        if (catchCode) {
          const error = this.name("e");
          this._currNode = node.catch = new Catch(error);
          catchCode(error);
        }
        if (finallyCode) {
          this._currNode = node.finally = new Finally();
          this.code(finallyCode);
        }
        return this._endBlockNode(Catch, Finally);
      }
      // `throw` statement
      throw(error) {
        return this._leafNode(new Throw(error));
      }
      // start self-balancing block
      block(body, nodeCount) {
        this._blockStarts.push(this._nodes.length);
        if (body)
          this.code(body).endBlock(nodeCount);
        return this;
      }
      // end the current self-balancing block
      endBlock(nodeCount) {
        const len = this._blockStarts.pop();
        if (len === void 0)
          throw new Error("CodeGen: not in self-balancing block");
        const toClose = this._nodes.length - len;
        if (toClose < 0 || nodeCount !== void 0 && toClose !== nodeCount) {
          throw new Error(`CodeGen: wrong number of nodes: ${toClose} vs ${nodeCount} expected`);
        }
        this._nodes.length = len;
        return this;
      }
      // `function` heading (or definition if funcBody is passed)
      func(name, args = code_1.nil, async, funcBody) {
        this._blockNode(new Func(name, args, async));
        if (funcBody)
          this.code(funcBody).endFunc();
        return this;
      }
      // end function definition
      endFunc() {
        return this._endBlockNode(Func);
      }
      optimize(n2 = 1) {
        while (n2-- > 0) {
          this._root.optimizeNodes();
          this._root.optimizeNames(this._root.names, this._constants);
        }
      }
      _leafNode(node) {
        this._currNode.nodes.push(node);
        return this;
      }
      _blockNode(node) {
        this._currNode.nodes.push(node);
        this._nodes.push(node);
      }
      _endBlockNode(N1, N22) {
        const n2 = this._currNode;
        if (n2 instanceof N1 || N22 && n2 instanceof N22) {
          this._nodes.pop();
          return this;
        }
        throw new Error(`CodeGen: not in block "${N22 ? `${N1.kind}/${N22.kind}` : N1.kind}"`);
      }
      _elseNode(node) {
        const n2 = this._currNode;
        if (!(n2 instanceof If)) {
          throw new Error('CodeGen: "else" without "if"');
        }
        this._currNode = n2.else = node;
        return this;
      }
      get _root() {
        return this._nodes[0];
      }
      get _currNode() {
        const ns = this._nodes;
        return ns[ns.length - 1];
      }
      set _currNode(node) {
        const ns = this._nodes;
        ns[ns.length - 1] = node;
      }
    };
    exports.CodeGen = CodeGen;
    function addNames(names, from) {
      for (const n2 in from)
        names[n2] = (names[n2] || 0) + (from[n2] || 0);
      return names;
    }
    function addExprNames(names, from) {
      return from instanceof code_1._CodeOrName ? addNames(names, from.names) : names;
    }
    function optimizeExpr(expr, names, constants) {
      if (expr instanceof code_1.Name)
        return replaceName(expr);
      if (!canOptimize(expr))
        return expr;
      return new code_1._Code(expr._items.reduce((items, c3) => {
        if (c3 instanceof code_1.Name)
          c3 = replaceName(c3);
        if (c3 instanceof code_1._Code)
          items.push(...c3._items);
        else
          items.push(c3);
        return items;
      }, []));
      function replaceName(n2) {
        const c3 = constants[n2.str];
        if (c3 === void 0 || names[n2.str] !== 1)
          return n2;
        delete names[n2.str];
        return c3;
      }
      function canOptimize(e) {
        return e instanceof code_1._Code && e._items.some((c3) => c3 instanceof code_1.Name && names[c3.str] === 1 && constants[c3.str] !== void 0);
      }
    }
    function subtractNames(names, from) {
      for (const n2 in from)
        names[n2] = (names[n2] || 0) - (from[n2] || 0);
    }
    function not(x4) {
      return typeof x4 == "boolean" || typeof x4 == "number" || x4 === null ? !x4 : (0, code_1._)`!${par(x4)}`;
    }
    exports.not = not;
    var andCode = mappend(exports.operators.AND);
    function and(...args) {
      return args.reduce(andCode);
    }
    exports.and = and;
    var orCode = mappend(exports.operators.OR);
    function or2(...args) {
      return args.reduce(orCode);
    }
    exports.or = or2;
    function mappend(op) {
      return (x4, y3) => x4 === code_1.nil ? y3 : y3 === code_1.nil ? x4 : (0, code_1._)`${par(x4)} ${op} ${par(y3)}`;
    }
    function par(x4) {
      return x4 instanceof code_1.Name ? x4 : (0, code_1._)`(${x4})`;
    }
  }
});

// node_modules/ajv/dist/compile/util.js
var require_util = __commonJS({
  "node_modules/ajv/dist/compile/util.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    exports.checkStrictMode = exports.getErrorPath = exports.Type = exports.useFunc = exports.setEvaluated = exports.evaluatedPropsToName = exports.mergeEvaluated = exports.eachItem = exports.unescapeJsonPointer = exports.escapeJsonPointer = exports.escapeFragment = exports.unescapeFragment = exports.schemaRefOrVal = exports.schemaHasRulesButRef = exports.schemaHasRules = exports.checkUnknownRules = exports.alwaysValidSchema = exports.toHash = void 0;
    var codegen_1 = require_codegen();
    var code_1 = require_code();
    function toHash(arr) {
      const hash = {};
      for (const item of arr)
        hash[item] = true;
      return hash;
    }
    exports.toHash = toHash;
    function alwaysValidSchema(it2, schema) {
      if (typeof schema == "boolean")
        return schema;
      if (Object.keys(schema).length === 0)
        return true;
      checkUnknownRules(it2, schema);
      return !schemaHasRules(schema, it2.self.RULES.all);
    }
    exports.alwaysValidSchema = alwaysValidSchema;
    function checkUnknownRules(it2, schema = it2.schema) {
      const { opts, self } = it2;
      if (!opts.strictSchema)
        return;
      if (typeof schema === "boolean")
        return;
      const rules = self.RULES.keywords;
      for (const key in schema) {
        if (!rules[key])
          checkStrictMode(it2, `unknown keyword: "${key}"`);
      }
    }
    exports.checkUnknownRules = checkUnknownRules;
    function schemaHasRules(schema, rules) {
      if (typeof schema == "boolean")
        return !schema;
      for (const key in schema)
        if (rules[key])
          return true;
      return false;
    }
    exports.schemaHasRules = schemaHasRules;
    function schemaHasRulesButRef(schema, RULES) {
      if (typeof schema == "boolean")
        return !schema;
      for (const key in schema)
        if (key !== "$ref" && RULES.all[key])
          return true;
      return false;
    }
    exports.schemaHasRulesButRef = schemaHasRulesButRef;
    function schemaRefOrVal({ topSchemaRef, schemaPath }, schema, keyword, $data) {
      if (!$data) {
        if (typeof schema == "number" || typeof schema == "boolean")
          return schema;
        if (typeof schema == "string")
          return (0, codegen_1._)`${schema}`;
      }
      return (0, codegen_1._)`${topSchemaRef}${schemaPath}${(0, codegen_1.getProperty)(keyword)}`;
    }
    exports.schemaRefOrVal = schemaRefOrVal;
    function unescapeFragment(str) {
      return unescapeJsonPointer(decodeURIComponent(str));
    }
    exports.unescapeFragment = unescapeFragment;
    function escapeFragment(str) {
      return encodeURIComponent(escapeJsonPointer(str));
    }
    exports.escapeFragment = escapeFragment;
    function escapeJsonPointer(str) {
      if (typeof str == "number")
        return `${str}`;
      return str.replace(/~/g, "~0").replace(/\//g, "~1");
    }
    exports.escapeJsonPointer = escapeJsonPointer;
    function unescapeJsonPointer(str) {
      return str.replace(/~1/g, "/").replace(/~0/g, "~");
    }
    exports.unescapeJsonPointer = unescapeJsonPointer;
    function eachItem(xs, f3) {
      if (Array.isArray(xs)) {
        for (const x4 of xs)
          f3(x4);
      } else {
        f3(xs);
      }
    }
    exports.eachItem = eachItem;
    function makeMergeEvaluated({ mergeNames, mergeToName, mergeValues, resultToName }) {
      return (gen, from, to, toName) => {
        const res = to === void 0 ? from : to instanceof codegen_1.Name ? (from instanceof codegen_1.Name ? mergeNames(gen, from, to) : mergeToName(gen, from, to), to) : from instanceof codegen_1.Name ? (mergeToName(gen, to, from), from) : mergeValues(from, to);
        return toName === codegen_1.Name && !(res instanceof codegen_1.Name) ? resultToName(gen, res) : res;
      };
    }
    exports.mergeEvaluated = {
      props: makeMergeEvaluated({
        mergeNames: (gen, from, to) => gen.if((0, codegen_1._)`${to} !== true && ${from} !== undefined`, () => {
          gen.if((0, codegen_1._)`${from} === true`, () => gen.assign(to, true), () => gen.assign(to, (0, codegen_1._)`${to} || {}`).code((0, codegen_1._)`Object.assign(${to}, ${from})`));
        }),
        mergeToName: (gen, from, to) => gen.if((0, codegen_1._)`${to} !== true`, () => {
          if (from === true) {
            gen.assign(to, true);
          } else {
            gen.assign(to, (0, codegen_1._)`${to} || {}`);
            setEvaluated(gen, to, from);
          }
        }),
        mergeValues: (from, to) => from === true ? true : { ...from, ...to },
        resultToName: evaluatedPropsToName
      }),
      items: makeMergeEvaluated({
        mergeNames: (gen, from, to) => gen.if((0, codegen_1._)`${to} !== true && ${from} !== undefined`, () => gen.assign(to, (0, codegen_1._)`${from} === true ? true : ${to} > ${from} ? ${to} : ${from}`)),
        mergeToName: (gen, from, to) => gen.if((0, codegen_1._)`${to} !== true`, () => gen.assign(to, from === true ? true : (0, codegen_1._)`${to} > ${from} ? ${to} : ${from}`)),
        mergeValues: (from, to) => from === true ? true : Math.max(from, to),
        resultToName: (gen, items) => gen.var("items", items)
      })
    };
    function evaluatedPropsToName(gen, ps) {
      if (ps === true)
        return gen.var("props", true);
      const props = gen.var("props", (0, codegen_1._)`{}`);
      if (ps !== void 0)
        setEvaluated(gen, props, ps);
      return props;
    }
    exports.evaluatedPropsToName = evaluatedPropsToName;
    function setEvaluated(gen, props, ps) {
      Object.keys(ps).forEach((p3) => gen.assign((0, codegen_1._)`${props}${(0, codegen_1.getProperty)(p3)}`, true));
    }
    exports.setEvaluated = setEvaluated;
    var snippets = {};
    function useFunc(gen, f3) {
      return gen.scopeValue("func", {
        ref: f3,
        code: snippets[f3.code] || (snippets[f3.code] = new code_1._Code(f3.code))
      });
    }
    exports.useFunc = useFunc;
    var Type;
    (function(Type2) {
      Type2[Type2["Num"] = 0] = "Num";
      Type2[Type2["Str"] = 1] = "Str";
    })(Type || (exports.Type = Type = {}));
    function getErrorPath(dataProp, dataPropType, jsPropertySyntax) {
      if (dataProp instanceof codegen_1.Name) {
        const isNumber = dataPropType === Type.Num;
        return jsPropertySyntax ? isNumber ? (0, codegen_1._)`"[" + ${dataProp} + "]"` : (0, codegen_1._)`"['" + ${dataProp} + "']"` : isNumber ? (0, codegen_1._)`"/" + ${dataProp}` : (0, codegen_1._)`"/" + ${dataProp}.replace(/~/g, "~0").replace(/\\//g, "~1")`;
      }
      return jsPropertySyntax ? (0, codegen_1.getProperty)(dataProp).toString() : "/" + escapeJsonPointer(dataProp);
    }
    exports.getErrorPath = getErrorPath;
    function checkStrictMode(it2, msg, mode = it2.opts.strictSchema) {
      if (!mode)
        return;
      msg = `strict mode: ${msg}`;
      if (mode === true)
        throw new Error(msg);
      it2.self.logger.warn(msg);
    }
    exports.checkStrictMode = checkStrictMode;
  }
});

// node_modules/ajv/dist/compile/names.js
var require_names = __commonJS({
  "node_modules/ajv/dist/compile/names.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var codegen_1 = require_codegen();
    var names = {
      // validation function arguments
      data: new codegen_1.Name("data"),
      // data passed to validation function
      // args passed from referencing schema
      valCxt: new codegen_1.Name("valCxt"),
      // validation/data context - should not be used directly, it is destructured to the names below
      instancePath: new codegen_1.Name("instancePath"),
      parentData: new codegen_1.Name("parentData"),
      parentDataProperty: new codegen_1.Name("parentDataProperty"),
      rootData: new codegen_1.Name("rootData"),
      // root data - same as the data passed to the first/top validation function
      dynamicAnchors: new codegen_1.Name("dynamicAnchors"),
      // used to support recursiveRef and dynamicRef
      // function scoped variables
      vErrors: new codegen_1.Name("vErrors"),
      // null or array of validation errors
      errors: new codegen_1.Name("errors"),
      // counter of validation errors
      this: new codegen_1.Name("this"),
      // "globals"
      self: new codegen_1.Name("self"),
      scope: new codegen_1.Name("scope"),
      // JTD serialize/parse name for JSON string and position
      json: new codegen_1.Name("json"),
      jsonPos: new codegen_1.Name("jsonPos"),
      jsonLen: new codegen_1.Name("jsonLen"),
      jsonPart: new codegen_1.Name("jsonPart")
    };
    exports.default = names;
  }
});

// node_modules/ajv/dist/compile/errors.js
var require_errors = __commonJS({
  "node_modules/ajv/dist/compile/errors.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    exports.extendErrors = exports.resetErrorsCount = exports.reportExtraError = exports.reportError = exports.keyword$DataError = exports.keywordError = void 0;
    var codegen_1 = require_codegen();
    var util_1 = require_util();
    var names_1 = require_names();
    exports.keywordError = {
      message: ({ keyword }) => (0, codegen_1.str)`must pass "${keyword}" keyword validation`
    };
    exports.keyword$DataError = {
      message: ({ keyword, schemaType }) => schemaType ? (0, codegen_1.str)`"${keyword}" keyword must be ${schemaType} ($data)` : (0, codegen_1.str)`"${keyword}" keyword is invalid ($data)`
    };
    function reportError(cxt, error = exports.keywordError, errorPaths, overrideAllErrors) {
      const { it: it2 } = cxt;
      const { gen, compositeRule, allErrors } = it2;
      const errObj = errorObjectCode(cxt, error, errorPaths);
      if (overrideAllErrors !== null && overrideAllErrors !== void 0 ? overrideAllErrors : compositeRule || allErrors) {
        addError(gen, errObj);
      } else {
        returnErrors(it2, (0, codegen_1._)`[${errObj}]`);
      }
    }
    exports.reportError = reportError;
    function reportExtraError(cxt, error = exports.keywordError, errorPaths) {
      const { it: it2 } = cxt;
      const { gen, compositeRule, allErrors } = it2;
      const errObj = errorObjectCode(cxt, error, errorPaths);
      addError(gen, errObj);
      if (!(compositeRule || allErrors)) {
        returnErrors(it2, names_1.default.vErrors);
      }
    }
    exports.reportExtraError = reportExtraError;
    function resetErrorsCount(gen, errsCount) {
      gen.assign(names_1.default.errors, errsCount);
      gen.if((0, codegen_1._)`${names_1.default.vErrors} !== null`, () => gen.if(errsCount, () => gen.assign((0, codegen_1._)`${names_1.default.vErrors}.length`, errsCount), () => gen.assign(names_1.default.vErrors, null)));
    }
    exports.resetErrorsCount = resetErrorsCount;
    function extendErrors({ gen, keyword, schemaValue, data, errsCount, it: it2 }) {
      if (errsCount === void 0)
        throw new Error("ajv implementation error");
      const err = gen.name("err");
      gen.forRange("i", errsCount, names_1.default.errors, (i2) => {
        gen.const(err, (0, codegen_1._)`${names_1.default.vErrors}[${i2}]`);
        gen.if((0, codegen_1._)`${err}.instancePath === undefined`, () => gen.assign((0, codegen_1._)`${err}.instancePath`, (0, codegen_1.strConcat)(names_1.default.instancePath, it2.errorPath)));
        gen.assign((0, codegen_1._)`${err}.schemaPath`, (0, codegen_1.str)`${it2.errSchemaPath}/${keyword}`);
        if (it2.opts.verbose) {
          gen.assign((0, codegen_1._)`${err}.schema`, schemaValue);
          gen.assign((0, codegen_1._)`${err}.data`, data);
        }
      });
    }
    exports.extendErrors = extendErrors;
    function addError(gen, errObj) {
      const err = gen.const("err", errObj);
      gen.if((0, codegen_1._)`${names_1.default.vErrors} === null`, () => gen.assign(names_1.default.vErrors, (0, codegen_1._)`[${err}]`), (0, codegen_1._)`${names_1.default.vErrors}.push(${err})`);
      gen.code((0, codegen_1._)`${names_1.default.errors}++`);
    }
    function returnErrors(it2, errs) {
      const { gen, validateName, schemaEnv } = it2;
      if (schemaEnv.$async) {
        gen.throw((0, codegen_1._)`new ${it2.ValidationError}(${errs})`);
      } else {
        gen.assign((0, codegen_1._)`${validateName}.errors`, errs);
        gen.return(false);
      }
    }
    var E5 = {
      keyword: new codegen_1.Name("keyword"),
      schemaPath: new codegen_1.Name("schemaPath"),
      // also used in JTD errors
      params: new codegen_1.Name("params"),
      propertyName: new codegen_1.Name("propertyName"),
      message: new codegen_1.Name("message"),
      schema: new codegen_1.Name("schema"),
      parentSchema: new codegen_1.Name("parentSchema")
    };
    function errorObjectCode(cxt, error, errorPaths) {
      const { createErrors } = cxt.it;
      if (createErrors === false)
        return (0, codegen_1._)`{}`;
      return errorObject(cxt, error, errorPaths);
    }
    function errorObject(cxt, error, errorPaths = {}) {
      const { gen, it: it2 } = cxt;
      const keyValues = [
        errorInstancePath(it2, errorPaths),
        errorSchemaPath(cxt, errorPaths)
      ];
      extraErrorProps(cxt, error, keyValues);
      return gen.object(...keyValues);
    }
    function errorInstancePath({ errorPath }, { instancePath }) {
      const instPath = instancePath ? (0, codegen_1.str)`${errorPath}${(0, util_1.getErrorPath)(instancePath, util_1.Type.Str)}` : errorPath;
      return [names_1.default.instancePath, (0, codegen_1.strConcat)(names_1.default.instancePath, instPath)];
    }
    function errorSchemaPath({ keyword, it: { errSchemaPath } }, { schemaPath, parentSchema }) {
      let schPath = parentSchema ? errSchemaPath : (0, codegen_1.str)`${errSchemaPath}/${keyword}`;
      if (schemaPath) {
        schPath = (0, codegen_1.str)`${schPath}${(0, util_1.getErrorPath)(schemaPath, util_1.Type.Str)}`;
      }
      return [E5.schemaPath, schPath];
    }
    function extraErrorProps(cxt, { params, message }, keyValues) {
      const { keyword, data, schemaValue, it: it2 } = cxt;
      const { opts, propertyName, topSchemaRef, schemaPath } = it2;
      keyValues.push([E5.keyword, keyword], [E5.params, typeof params == "function" ? params(cxt) : params || (0, codegen_1._)`{}`]);
      if (opts.messages) {
        keyValues.push([E5.message, typeof message == "function" ? message(cxt) : message]);
      }
      if (opts.verbose) {
        keyValues.push([E5.schema, schemaValue], [E5.parentSchema, (0, codegen_1._)`${topSchemaRef}${schemaPath}`], [names_1.default.data, data]);
      }
      if (propertyName)
        keyValues.push([E5.propertyName, propertyName]);
    }
  }
});

// node_modules/ajv/dist/compile/validate/boolSchema.js
var require_boolSchema = __commonJS({
  "node_modules/ajv/dist/compile/validate/boolSchema.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    exports.boolOrEmptySchema = exports.topBoolOrEmptySchema = void 0;
    var errors_1 = require_errors();
    var codegen_1 = require_codegen();
    var names_1 = require_names();
    var boolError = {
      message: "boolean schema is false"
    };
    function topBoolOrEmptySchema(it2) {
      const { gen, schema, validateName } = it2;
      if (schema === false) {
        falseSchemaError(it2, false);
      } else if (typeof schema == "object" && schema.$async === true) {
        gen.return(names_1.default.data);
      } else {
        gen.assign((0, codegen_1._)`${validateName}.errors`, null);
        gen.return(true);
      }
    }
    exports.topBoolOrEmptySchema = topBoolOrEmptySchema;
    function boolOrEmptySchema(it2, valid) {
      const { gen, schema } = it2;
      if (schema === false) {
        gen.var(valid, false);
        falseSchemaError(it2);
      } else {
        gen.var(valid, true);
      }
    }
    exports.boolOrEmptySchema = boolOrEmptySchema;
    function falseSchemaError(it2, overrideAllErrors) {
      const { gen, data } = it2;
      const cxt = {
        gen,
        keyword: "false schema",
        data,
        schema: false,
        schemaCode: false,
        schemaValue: false,
        params: {},
        it: it2
      };
      (0, errors_1.reportError)(cxt, boolError, void 0, overrideAllErrors);
    }
  }
});

// node_modules/ajv/dist/compile/rules.js
var require_rules = __commonJS({
  "node_modules/ajv/dist/compile/rules.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    exports.getRules = exports.isJSONType = void 0;
    var _jsonTypes = ["string", "number", "integer", "boolean", "null", "object", "array"];
    var jsonTypes = new Set(_jsonTypes);
    function isJSONType(x4) {
      return typeof x4 == "string" && jsonTypes.has(x4);
    }
    exports.isJSONType = isJSONType;
    function getRules() {
      const groups = {
        number: { type: "number", rules: [] },
        string: { type: "string", rules: [] },
        array: { type: "array", rules: [] },
        object: { type: "object", rules: [] }
      };
      return {
        types: { ...groups, integer: true, boolean: true, null: true },
        rules: [{ rules: [] }, groups.number, groups.string, groups.array, groups.object],
        post: { rules: [] },
        all: {},
        keywords: {}
      };
    }
    exports.getRules = getRules;
  }
});

// node_modules/ajv/dist/compile/validate/applicability.js
var require_applicability = __commonJS({
  "node_modules/ajv/dist/compile/validate/applicability.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    exports.shouldUseRule = exports.shouldUseGroup = exports.schemaHasRulesForType = void 0;
    function schemaHasRulesForType({ schema, self }, type) {
      const group = self.RULES.types[type];
      return group && group !== true && shouldUseGroup(schema, group);
    }
    exports.schemaHasRulesForType = schemaHasRulesForType;
    function shouldUseGroup(schema, group) {
      return group.rules.some((rule) => shouldUseRule(schema, rule));
    }
    exports.shouldUseGroup = shouldUseGroup;
    function shouldUseRule(schema, rule) {
      var _a;
      return schema[rule.keyword] !== void 0 || ((_a = rule.definition.implements) === null || _a === void 0 ? void 0 : _a.some((kwd) => schema[kwd] !== void 0));
    }
    exports.shouldUseRule = shouldUseRule;
  }
});

// node_modules/ajv/dist/compile/validate/dataType.js
var require_dataType = __commonJS({
  "node_modules/ajv/dist/compile/validate/dataType.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    exports.reportTypeError = exports.checkDataTypes = exports.checkDataType = exports.coerceAndCheckDataType = exports.getJSONTypes = exports.getSchemaTypes = exports.DataType = void 0;
    var rules_1 = require_rules();
    var applicability_1 = require_applicability();
    var errors_1 = require_errors();
    var codegen_1 = require_codegen();
    var util_1 = require_util();
    var DataType;
    (function(DataType2) {
      DataType2[DataType2["Correct"] = 0] = "Correct";
      DataType2[DataType2["Wrong"] = 1] = "Wrong";
    })(DataType || (exports.DataType = DataType = {}));
    function getSchemaTypes(schema) {
      const types = getJSONTypes(schema.type);
      const hasNull = types.includes("null");
      if (hasNull) {
        if (schema.nullable === false)
          throw new Error("type: null contradicts nullable: false");
      } else {
        if (!types.length && schema.nullable !== void 0) {
          throw new Error('"nullable" cannot be used without "type"');
        }
        if (schema.nullable === true)
          types.push("null");
      }
      return types;
    }
    exports.getSchemaTypes = getSchemaTypes;
    function getJSONTypes(ts) {
      const types = Array.isArray(ts) ? ts : ts ? [ts] : [];
      if (types.every(rules_1.isJSONType))
        return types;
      throw new Error("type must be JSONType or JSONType[]: " + types.join(","));
    }
    exports.getJSONTypes = getJSONTypes;
    function coerceAndCheckDataType(it2, types) {
      const { gen, data, opts } = it2;
      const coerceTo = coerceToTypes(types, opts.coerceTypes);
      const checkTypes = types.length > 0 && !(coerceTo.length === 0 && types.length === 1 && (0, applicability_1.schemaHasRulesForType)(it2, types[0]));
      if (checkTypes) {
        const wrongType = checkDataTypes(types, data, opts.strictNumbers, DataType.Wrong);
        gen.if(wrongType, () => {
          if (coerceTo.length)
            coerceData(it2, types, coerceTo);
          else
            reportTypeError(it2);
        });
      }
      return checkTypes;
    }
    exports.coerceAndCheckDataType = coerceAndCheckDataType;
    var COERCIBLE = /* @__PURE__ */ new Set(["string", "number", "integer", "boolean", "null"]);
    function coerceToTypes(types, coerceTypes) {
      return coerceTypes ? types.filter((t) => COERCIBLE.has(t) || coerceTypes === "array" && t === "array") : [];
    }
    function coerceData(it2, types, coerceTo) {
      const { gen, data, opts } = it2;
      const dataType = gen.let("dataType", (0, codegen_1._)`typeof ${data}`);
      const coerced = gen.let("coerced", (0, codegen_1._)`undefined`);
      if (opts.coerceTypes === "array") {
        gen.if((0, codegen_1._)`${dataType} == 'object' && Array.isArray(${data}) && ${data}.length == 1`, () => gen.assign(data, (0, codegen_1._)`${data}[0]`).assign(dataType, (0, codegen_1._)`typeof ${data}`).if(checkDataTypes(types, data, opts.strictNumbers), () => gen.assign(coerced, data)));
      }
      gen.if((0, codegen_1._)`${coerced} !== undefined`);
      for (const t of coerceTo) {
        if (COERCIBLE.has(t) || t === "array" && opts.coerceTypes === "array") {
          coerceSpecificType(t);
        }
      }
      gen.else();
      reportTypeError(it2);
      gen.endIf();
      gen.if((0, codegen_1._)`${coerced} !== undefined`, () => {
        gen.assign(data, coerced);
        assignParentData(it2, coerced);
      });
      function coerceSpecificType(t) {
        switch (t) {
          case "string":
            gen.elseIf((0, codegen_1._)`${dataType} == "number" || ${dataType} == "boolean"`).assign(coerced, (0, codegen_1._)`"" + ${data}`).elseIf((0, codegen_1._)`${data} === null`).assign(coerced, (0, codegen_1._)`""`);
            return;
          case "number":
            gen.elseIf((0, codegen_1._)`${dataType} == "boolean" || ${data} === null
              || (${dataType} == "string" && ${data} && ${data} == +${data})`).assign(coerced, (0, codegen_1._)`+${data}`);
            return;
          case "integer":
            gen.elseIf((0, codegen_1._)`${dataType} === "boolean" || ${data} === null
              || (${dataType} === "string" && ${data} && ${data} == +${data} && !(${data} % 1))`).assign(coerced, (0, codegen_1._)`+${data}`);
            return;
          case "boolean":
            gen.elseIf((0, codegen_1._)`${data} === "false" || ${data} === 0 || ${data} === null`).assign(coerced, false).elseIf((0, codegen_1._)`${data} === "true" || ${data} === 1`).assign(coerced, true);
            return;
          case "null":
            gen.elseIf((0, codegen_1._)`${data} === "" || ${data} === 0 || ${data} === false`);
            gen.assign(coerced, null);
            return;
          case "array":
            gen.elseIf((0, codegen_1._)`${dataType} === "string" || ${dataType} === "number"
              || ${dataType} === "boolean" || ${data} === null`).assign(coerced, (0, codegen_1._)`[${data}]`);
        }
      }
    }
    function assignParentData({ gen, parentData, parentDataProperty }, expr) {
      gen.if((0, codegen_1._)`${parentData} !== undefined`, () => gen.assign((0, codegen_1._)`${parentData}[${parentDataProperty}]`, expr));
    }
    function checkDataType(dataType, data, strictNums, correct = DataType.Correct) {
      const EQ = correct === DataType.Correct ? codegen_1.operators.EQ : codegen_1.operators.NEQ;
      let cond;
      switch (dataType) {
        case "null":
          return (0, codegen_1._)`${data} ${EQ} null`;
        case "array":
          cond = (0, codegen_1._)`Array.isArray(${data})`;
          break;
        case "object":
          cond = (0, codegen_1._)`${data} && typeof ${data} == "object" && !Array.isArray(${data})`;
          break;
        case "integer":
          cond = numCond((0, codegen_1._)`!(${data} % 1) && !isNaN(${data})`);
          break;
        case "number":
          cond = numCond();
          break;
        default:
          return (0, codegen_1._)`typeof ${data} ${EQ} ${dataType}`;
      }
      return correct === DataType.Correct ? cond : (0, codegen_1.not)(cond);
      function numCond(_cond = codegen_1.nil) {
        return (0, codegen_1.and)((0, codegen_1._)`typeof ${data} == "number"`, _cond, strictNums ? (0, codegen_1._)`isFinite(${data})` : codegen_1.nil);
      }
    }
    exports.checkDataType = checkDataType;
    function checkDataTypes(dataTypes, data, strictNums, correct) {
      if (dataTypes.length === 1) {
        return checkDataType(dataTypes[0], data, strictNums, correct);
      }
      let cond;
      const types = (0, util_1.toHash)(dataTypes);
      if (types.array && types.object) {
        const notObj = (0, codegen_1._)`typeof ${data} != "object"`;
        cond = types.null ? notObj : (0, codegen_1._)`!${data} || ${notObj}`;
        delete types.null;
        delete types.array;
        delete types.object;
      } else {
        cond = codegen_1.nil;
      }
      if (types.number)
        delete types.integer;
      for (const t in types)
        cond = (0, codegen_1.and)(cond, checkDataType(t, data, strictNums, correct));
      return cond;
    }
    exports.checkDataTypes = checkDataTypes;
    var typeError = {
      message: ({ schema }) => `must be ${schema}`,
      params: ({ schema, schemaValue }) => typeof schema == "string" ? (0, codegen_1._)`{type: ${schema}}` : (0, codegen_1._)`{type: ${schemaValue}}`
    };
    function reportTypeError(it2) {
      const cxt = getTypeErrorContext(it2);
      (0, errors_1.reportError)(cxt, typeError);
    }
    exports.reportTypeError = reportTypeError;
    function getTypeErrorContext(it2) {
      const { gen, data, schema } = it2;
      const schemaCode = (0, util_1.schemaRefOrVal)(it2, schema, "type");
      return {
        gen,
        keyword: "type",
        data,
        schema: schema.type,
        schemaCode,
        schemaValue: schemaCode,
        parentSchema: schema,
        params: {},
        it: it2
      };
    }
  }
});

// node_modules/ajv/dist/compile/validate/defaults.js
var require_defaults = __commonJS({
  "node_modules/ajv/dist/compile/validate/defaults.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    exports.assignDefaults = void 0;
    var codegen_1 = require_codegen();
    var util_1 = require_util();
    function assignDefaults(it2, ty) {
      const { properties, items } = it2.schema;
      if (ty === "object" && properties) {
        for (const key in properties) {
          assignDefault(it2, key, properties[key].default);
        }
      } else if (ty === "array" && Array.isArray(items)) {
        items.forEach((sch, i2) => assignDefault(it2, i2, sch.default));
      }
    }
    exports.assignDefaults = assignDefaults;
    function assignDefault(it2, prop, defaultValue) {
      const { gen, compositeRule, data, opts } = it2;
      if (defaultValue === void 0)
        return;
      const childData = (0, codegen_1._)`${data}${(0, codegen_1.getProperty)(prop)}`;
      if (compositeRule) {
        (0, util_1.checkStrictMode)(it2, `default is ignored for: ${childData}`);
        return;
      }
      let condition = (0, codegen_1._)`${childData} === undefined`;
      if (opts.useDefaults === "empty") {
        condition = (0, codegen_1._)`${condition} || ${childData} === null || ${childData} === ""`;
      }
      gen.if(condition, (0, codegen_1._)`${childData} = ${(0, codegen_1.stringify)(defaultValue)}`);
    }
  }
});

// node_modules/ajv/dist/vocabularies/code.js
var require_code2 = __commonJS({
  "node_modules/ajv/dist/vocabularies/code.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    exports.validateUnion = exports.validateArray = exports.usePattern = exports.callValidateCode = exports.schemaProperties = exports.allSchemaProperties = exports.noPropertyInData = exports.propertyInData = exports.isOwnProperty = exports.hasPropFunc = exports.reportMissingProp = exports.checkMissingProp = exports.checkReportMissingProp = void 0;
    var codegen_1 = require_codegen();
    var util_1 = require_util();
    var names_1 = require_names();
    var util_2 = require_util();
    function checkReportMissingProp(cxt, prop) {
      const { gen, data, it: it2 } = cxt;
      gen.if(noPropertyInData(gen, data, prop, it2.opts.ownProperties), () => {
        cxt.setParams({ missingProperty: (0, codegen_1._)`${prop}` }, true);
        cxt.error();
      });
    }
    exports.checkReportMissingProp = checkReportMissingProp;
    function checkMissingProp({ gen, data, it: { opts } }, properties, missing) {
      return (0, codegen_1.or)(...properties.map((prop) => (0, codegen_1.and)(noPropertyInData(gen, data, prop, opts.ownProperties), (0, codegen_1._)`${missing} = ${prop}`)));
    }
    exports.checkMissingProp = checkMissingProp;
    function reportMissingProp(cxt, missing) {
      cxt.setParams({ missingProperty: missing }, true);
      cxt.error();
    }
    exports.reportMissingProp = reportMissingProp;
    function hasPropFunc(gen) {
      return gen.scopeValue("func", {
        // eslint-disable-next-line @typescript-eslint/unbound-method
        ref: Object.prototype.hasOwnProperty,
        code: (0, codegen_1._)`Object.prototype.hasOwnProperty`
      });
    }
    exports.hasPropFunc = hasPropFunc;
    function isOwnProperty(gen, data, property) {
      return (0, codegen_1._)`${hasPropFunc(gen)}.call(${data}, ${property})`;
    }
    exports.isOwnProperty = isOwnProperty;
    function propertyInData(gen, data, property, ownProperties) {
      const cond = (0, codegen_1._)`${data}${(0, codegen_1.getProperty)(property)} !== undefined`;
      return ownProperties ? (0, codegen_1._)`${cond} && ${isOwnProperty(gen, data, property)}` : cond;
    }
    exports.propertyInData = propertyInData;
    function noPropertyInData(gen, data, property, ownProperties) {
      const cond = (0, codegen_1._)`${data}${(0, codegen_1.getProperty)(property)} === undefined`;
      return ownProperties ? (0, codegen_1.or)(cond, (0, codegen_1.not)(isOwnProperty(gen, data, property))) : cond;
    }
    exports.noPropertyInData = noPropertyInData;
    function allSchemaProperties(schemaMap) {
      return schemaMap ? Object.keys(schemaMap).filter((p3) => p3 !== "__proto__") : [];
    }
    exports.allSchemaProperties = allSchemaProperties;
    function schemaProperties(it2, schemaMap) {
      return allSchemaProperties(schemaMap).filter((p3) => !(0, util_1.alwaysValidSchema)(it2, schemaMap[p3]));
    }
    exports.schemaProperties = schemaProperties;
    function callValidateCode({ schemaCode, data, it: { gen, topSchemaRef, schemaPath, errorPath }, it: it2 }, func, context, passSchema) {
      const dataAndSchema = passSchema ? (0, codegen_1._)`${schemaCode}, ${data}, ${topSchemaRef}${schemaPath}` : data;
      const valCxt = [
        [names_1.default.instancePath, (0, codegen_1.strConcat)(names_1.default.instancePath, errorPath)],
        [names_1.default.parentData, it2.parentData],
        [names_1.default.parentDataProperty, it2.parentDataProperty],
        [names_1.default.rootData, names_1.default.rootData]
      ];
      if (it2.opts.dynamicRef)
        valCxt.push([names_1.default.dynamicAnchors, names_1.default.dynamicAnchors]);
      const args = (0, codegen_1._)`${dataAndSchema}, ${gen.object(...valCxt)}`;
      return context !== codegen_1.nil ? (0, codegen_1._)`${func}.call(${context}, ${args})` : (0, codegen_1._)`${func}(${args})`;
    }
    exports.callValidateCode = callValidateCode;
    var newRegExp = (0, codegen_1._)`new RegExp`;
    function usePattern({ gen, it: { opts } }, pattern) {
      const u3 = opts.unicodeRegExp ? "u" : "";
      const { regExp } = opts.code;
      const rx = regExp(pattern, u3);
      return gen.scopeValue("pattern", {
        key: rx.toString(),
        ref: rx,
        code: (0, codegen_1._)`${regExp.code === "new RegExp" ? newRegExp : (0, util_2.useFunc)(gen, regExp)}(${pattern}, ${u3})`
      });
    }
    exports.usePattern = usePattern;
    function validateArray(cxt) {
      const { gen, data, keyword, it: it2 } = cxt;
      const valid = gen.name("valid");
      if (it2.allErrors) {
        const validArr = gen.let("valid", true);
        validateItems(() => gen.assign(validArr, false));
        return validArr;
      }
      gen.var(valid, true);
      validateItems(() => gen.break());
      return valid;
      function validateItems(notValid) {
        const len = gen.const("len", (0, codegen_1._)`${data}.length`);
        gen.forRange("i", 0, len, (i2) => {
          cxt.subschema({
            keyword,
            dataProp: i2,
            dataPropType: util_1.Type.Num
          }, valid);
          gen.if((0, codegen_1.not)(valid), notValid);
        });
      }
    }
    exports.validateArray = validateArray;
    function validateUnion(cxt) {
      const { gen, schema, keyword, it: it2 } = cxt;
      if (!Array.isArray(schema))
        throw new Error("ajv implementation error");
      const alwaysValid = schema.some((sch) => (0, util_1.alwaysValidSchema)(it2, sch));
      if (alwaysValid && !it2.opts.unevaluated)
        return;
      const valid = gen.let("valid", false);
      const schValid = gen.name("_valid");
      gen.block(() => schema.forEach((_sch, i2) => {
        const schCxt = cxt.subschema({
          keyword,
          schemaProp: i2,
          compositeRule: true
        }, schValid);
        gen.assign(valid, (0, codegen_1._)`${valid} || ${schValid}`);
        const merged = cxt.mergeValidEvaluated(schCxt, schValid);
        if (!merged)
          gen.if((0, codegen_1.not)(valid));
      }));
      cxt.result(valid, () => cxt.reset(), () => cxt.error(true));
    }
    exports.validateUnion = validateUnion;
  }
});

// node_modules/ajv/dist/compile/validate/keyword.js
var require_keyword = __commonJS({
  "node_modules/ajv/dist/compile/validate/keyword.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    exports.validateKeywordUsage = exports.validSchemaType = exports.funcKeywordCode = exports.macroKeywordCode = void 0;
    var codegen_1 = require_codegen();
    var names_1 = require_names();
    var code_1 = require_code2();
    var errors_1 = require_errors();
    function macroKeywordCode(cxt, def) {
      const { gen, keyword, schema, parentSchema, it: it2 } = cxt;
      const macroSchema = def.macro.call(it2.self, schema, parentSchema, it2);
      const schemaRef = useKeyword(gen, keyword, macroSchema);
      if (it2.opts.validateSchema !== false)
        it2.self.validateSchema(macroSchema, true);
      const valid = gen.name("valid");
      cxt.subschema({
        schema: macroSchema,
        schemaPath: codegen_1.nil,
        errSchemaPath: `${it2.errSchemaPath}/${keyword}`,
        topSchemaRef: schemaRef,
        compositeRule: true
      }, valid);
      cxt.pass(valid, () => cxt.error(true));
    }
    exports.macroKeywordCode = macroKeywordCode;
    function funcKeywordCode(cxt, def) {
      var _a;
      const { gen, keyword, schema, parentSchema, $data, it: it2 } = cxt;
      checkAsyncKeyword(it2, def);
      const validate = !$data && def.compile ? def.compile.call(it2.self, schema, parentSchema, it2) : def.validate;
      const validateRef = useKeyword(gen, keyword, validate);
      const valid = gen.let("valid");
      cxt.block$data(valid, validateKeyword);
      cxt.ok((_a = def.valid) !== null && _a !== void 0 ? _a : valid);
      function validateKeyword() {
        if (def.errors === false) {
          assignValid();
          if (def.modifying)
            modifyData(cxt);
          reportErrs(() => cxt.error());
        } else {
          const ruleErrs = def.async ? validateAsync() : validateSync();
          if (def.modifying)
            modifyData(cxt);
          reportErrs(() => addErrs(cxt, ruleErrs));
        }
      }
      function validateAsync() {
        const ruleErrs = gen.let("ruleErrs", null);
        gen.try(() => assignValid((0, codegen_1._)`await `), (e) => gen.assign(valid, false).if((0, codegen_1._)`${e} instanceof ${it2.ValidationError}`, () => gen.assign(ruleErrs, (0, codegen_1._)`${e}.errors`), () => gen.throw(e)));
        return ruleErrs;
      }
      function validateSync() {
        const validateErrs = (0, codegen_1._)`${validateRef}.errors`;
        gen.assign(validateErrs, null);
        assignValid(codegen_1.nil);
        return validateErrs;
      }
      function assignValid(_await = def.async ? (0, codegen_1._)`await ` : codegen_1.nil) {
        const passCxt = it2.opts.passContext ? names_1.default.this : names_1.default.self;
        const passSchema = !("compile" in def && !$data || def.schema === false);
        gen.assign(valid, (0, codegen_1._)`${_await}${(0, code_1.callValidateCode)(cxt, validateRef, passCxt, passSchema)}`, def.modifying);
      }
      function reportErrs(errors) {
        var _a2;
        gen.if((0, codegen_1.not)((_a2 = def.valid) !== null && _a2 !== void 0 ? _a2 : valid), errors);
      }
    }
    exports.funcKeywordCode = funcKeywordCode;
    function modifyData(cxt) {
      const { gen, data, it: it2 } = cxt;
      gen.if(it2.parentData, () => gen.assign(data, (0, codegen_1._)`${it2.parentData}[${it2.parentDataProperty}]`));
    }
    function addErrs(cxt, errs) {
      const { gen } = cxt;
      gen.if((0, codegen_1._)`Array.isArray(${errs})`, () => {
        gen.assign(names_1.default.vErrors, (0, codegen_1._)`${names_1.default.vErrors} === null ? ${errs} : ${names_1.default.vErrors}.concat(${errs})`).assign(names_1.default.errors, (0, codegen_1._)`${names_1.default.vErrors}.length`);
        (0, errors_1.extendErrors)(cxt);
      }, () => cxt.error());
    }
    function checkAsyncKeyword({ schemaEnv }, def) {
      if (def.async && !schemaEnv.$async)
        throw new Error("async keyword in sync schema");
    }
    function useKeyword(gen, keyword, result) {
      if (result === void 0)
        throw new Error(`keyword "${keyword}" failed to compile`);
      return gen.scopeValue("keyword", typeof result == "function" ? { ref: result } : { ref: result, code: (0, codegen_1.stringify)(result) });
    }
    function validSchemaType(schema, schemaType, allowUndefined = false) {
      return !schemaType.length || schemaType.some((st2) => st2 === "array" ? Array.isArray(schema) : st2 === "object" ? schema && typeof schema == "object" && !Array.isArray(schema) : typeof schema == st2 || allowUndefined && typeof schema == "undefined");
    }
    exports.validSchemaType = validSchemaType;
    function validateKeywordUsage({ schema, opts, self, errSchemaPath }, def, keyword) {
      if (Array.isArray(def.keyword) ? !def.keyword.includes(keyword) : def.keyword !== keyword) {
        throw new Error("ajv implementation error");
      }
      const deps = def.dependencies;
      if (deps === null || deps === void 0 ? void 0 : deps.some((kwd) => !Object.prototype.hasOwnProperty.call(schema, kwd))) {
        throw new Error(`parent schema must have dependencies of ${keyword}: ${deps.join(",")}`);
      }
      if (def.validateSchema) {
        const valid = def.validateSchema(schema[keyword]);
        if (!valid) {
          const msg = `keyword "${keyword}" value is invalid at path "${errSchemaPath}": ` + self.errorsText(def.validateSchema.errors);
          if (opts.validateSchema === "log")
            self.logger.error(msg);
          else
            throw new Error(msg);
        }
      }
    }
    exports.validateKeywordUsage = validateKeywordUsage;
  }
});

// node_modules/ajv/dist/compile/validate/subschema.js
var require_subschema = __commonJS({
  "node_modules/ajv/dist/compile/validate/subschema.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    exports.extendSubschemaMode = exports.extendSubschemaData = exports.getSubschema = void 0;
    var codegen_1 = require_codegen();
    var util_1 = require_util();
    function getSubschema(it2, { keyword, schemaProp, schema, schemaPath, errSchemaPath, topSchemaRef }) {
      if (keyword !== void 0 && schema !== void 0) {
        throw new Error('both "keyword" and "schema" passed, only one allowed');
      }
      if (keyword !== void 0) {
        const sch = it2.schema[keyword];
        return schemaProp === void 0 ? {
          schema: sch,
          schemaPath: (0, codegen_1._)`${it2.schemaPath}${(0, codegen_1.getProperty)(keyword)}`,
          errSchemaPath: `${it2.errSchemaPath}/${keyword}`
        } : {
          schema: sch[schemaProp],
          schemaPath: (0, codegen_1._)`${it2.schemaPath}${(0, codegen_1.getProperty)(keyword)}${(0, codegen_1.getProperty)(schemaProp)}`,
          errSchemaPath: `${it2.errSchemaPath}/${keyword}/${(0, util_1.escapeFragment)(schemaProp)}`
        };
      }
      if (schema !== void 0) {
        if (schemaPath === void 0 || errSchemaPath === void 0 || topSchemaRef === void 0) {
          throw new Error('"schemaPath", "errSchemaPath" and "topSchemaRef" are required with "schema"');
        }
        return {
          schema,
          schemaPath,
          topSchemaRef,
          errSchemaPath
        };
      }
      throw new Error('either "keyword" or "schema" must be passed');
    }
    exports.getSubschema = getSubschema;
    function extendSubschemaData(subschema, it2, { dataProp, dataPropType: dpType, data, dataTypes, propertyName }) {
      if (data !== void 0 && dataProp !== void 0) {
        throw new Error('both "data" and "dataProp" passed, only one allowed');
      }
      const { gen } = it2;
      if (dataProp !== void 0) {
        const { errorPath, dataPathArr, opts } = it2;
        const nextData = gen.let("data", (0, codegen_1._)`${it2.data}${(0, codegen_1.getProperty)(dataProp)}`, true);
        dataContextProps(nextData);
        subschema.errorPath = (0, codegen_1.str)`${errorPath}${(0, util_1.getErrorPath)(dataProp, dpType, opts.jsPropertySyntax)}`;
        subschema.parentDataProperty = (0, codegen_1._)`${dataProp}`;
        subschema.dataPathArr = [...dataPathArr, subschema.parentDataProperty];
      }
      if (data !== void 0) {
        const nextData = data instanceof codegen_1.Name ? data : gen.let("data", data, true);
        dataContextProps(nextData);
        if (propertyName !== void 0)
          subschema.propertyName = propertyName;
      }
      if (dataTypes)
        subschema.dataTypes = dataTypes;
      function dataContextProps(_nextData) {
        subschema.data = _nextData;
        subschema.dataLevel = it2.dataLevel + 1;
        subschema.dataTypes = [];
        it2.definedProperties = /* @__PURE__ */ new Set();
        subschema.parentData = it2.data;
        subschema.dataNames = [...it2.dataNames, _nextData];
      }
    }
    exports.extendSubschemaData = extendSubschemaData;
    function extendSubschemaMode(subschema, { jtdDiscriminator, jtdMetadata, compositeRule, createErrors, allErrors }) {
      if (compositeRule !== void 0)
        subschema.compositeRule = compositeRule;
      if (createErrors !== void 0)
        subschema.createErrors = createErrors;
      if (allErrors !== void 0)
        subschema.allErrors = allErrors;
      subschema.jtdDiscriminator = jtdDiscriminator;
      subschema.jtdMetadata = jtdMetadata;
    }
    exports.extendSubschemaMode = extendSubschemaMode;
  }
});

// node_modules/fast-deep-equal/index.js
var require_fast_deep_equal = __commonJS({
  "node_modules/fast-deep-equal/index.js"(exports, module) {
    "use strict";
    module.exports = function equal(a2, b3) {
      if (a2 === b3) return true;
      if (a2 && b3 && typeof a2 == "object" && typeof b3 == "object") {
        if (a2.constructor !== b3.constructor) return false;
        var length, i2, keys;
        if (Array.isArray(a2)) {
          length = a2.length;
          if (length != b3.length) return false;
          for (i2 = length; i2-- !== 0; )
            if (!equal(a2[i2], b3[i2])) return false;
          return true;
        }
        if (a2.constructor === RegExp) return a2.source === b3.source && a2.flags === b3.flags;
        if (a2.valueOf !== Object.prototype.valueOf) return a2.valueOf() === b3.valueOf();
        if (a2.toString !== Object.prototype.toString) return a2.toString() === b3.toString();
        keys = Object.keys(a2);
        length = keys.length;
        if (length !== Object.keys(b3).length) return false;
        for (i2 = length; i2-- !== 0; )
          if (!Object.prototype.hasOwnProperty.call(b3, keys[i2])) return false;
        for (i2 = length; i2-- !== 0; ) {
          var key = keys[i2];
          if (!equal(a2[key], b3[key])) return false;
        }
        return true;
      }
      return a2 !== a2 && b3 !== b3;
    };
  }
});

// node_modules/json-schema-traverse/index.js
var require_json_schema_traverse = __commonJS({
  "node_modules/json-schema-traverse/index.js"(exports, module) {
    "use strict";
    var traverse = module.exports = function(schema, opts, cb) {
      if (typeof opts == "function") {
        cb = opts;
        opts = {};
      }
      cb = opts.cb || cb;
      var pre = typeof cb == "function" ? cb : cb.pre || function() {
      };
      var post = cb.post || function() {
      };
      _traverse(opts, pre, post, schema, "", schema);
    };
    traverse.keywords = {
      additionalItems: true,
      items: true,
      contains: true,
      additionalProperties: true,
      propertyNames: true,
      not: true,
      if: true,
      then: true,
      else: true
    };
    traverse.arrayKeywords = {
      items: true,
      allOf: true,
      anyOf: true,
      oneOf: true
    };
    traverse.propsKeywords = {
      $defs: true,
      definitions: true,
      properties: true,
      patternProperties: true,
      dependencies: true
    };
    traverse.skipKeywords = {
      default: true,
      enum: true,
      const: true,
      required: true,
      maximum: true,
      minimum: true,
      exclusiveMaximum: true,
      exclusiveMinimum: true,
      multipleOf: true,
      maxLength: true,
      minLength: true,
      pattern: true,
      format: true,
      maxItems: true,
      minItems: true,
      uniqueItems: true,
      maxProperties: true,
      minProperties: true
    };
    function _traverse(opts, pre, post, schema, jsonPtr, rootSchema, parentJsonPtr, parentKeyword, parentSchema, keyIndex) {
      if (schema && typeof schema == "object" && !Array.isArray(schema)) {
        pre(schema, jsonPtr, rootSchema, parentJsonPtr, parentKeyword, parentSchema, keyIndex);
        for (var key in schema) {
          var sch = schema[key];
          if (Array.isArray(sch)) {
            if (key in traverse.arrayKeywords) {
              for (var i2 = 0; i2 < sch.length; i2++)
                _traverse(opts, pre, post, sch[i2], jsonPtr + "/" + key + "/" + i2, rootSchema, jsonPtr, key, schema, i2);
            }
          } else if (key in traverse.propsKeywords) {
            if (sch && typeof sch == "object") {
              for (var prop in sch)
                _traverse(opts, pre, post, sch[prop], jsonPtr + "/" + key + "/" + escapeJsonPtr(prop), rootSchema, jsonPtr, key, schema, prop);
            }
          } else if (key in traverse.keywords || opts.allKeys && !(key in traverse.skipKeywords)) {
            _traverse(opts, pre, post, sch, jsonPtr + "/" + key, rootSchema, jsonPtr, key, schema);
          }
        }
        post(schema, jsonPtr, rootSchema, parentJsonPtr, parentKeyword, parentSchema, keyIndex);
      }
    }
    function escapeJsonPtr(str) {
      return str.replace(/~/g, "~0").replace(/\//g, "~1");
    }
  }
});

// node_modules/ajv/dist/compile/resolve.js
var require_resolve = __commonJS({
  "node_modules/ajv/dist/compile/resolve.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    exports.getSchemaRefs = exports.resolveUrl = exports.normalizeId = exports._getFullPath = exports.getFullPath = exports.inlineRef = void 0;
    var util_1 = require_util();
    var equal = require_fast_deep_equal();
    var traverse = require_json_schema_traverse();
    var SIMPLE_INLINED = /* @__PURE__ */ new Set([
      "type",
      "format",
      "pattern",
      "maxLength",
      "minLength",
      "maxProperties",
      "minProperties",
      "maxItems",
      "minItems",
      "maximum",
      "minimum",
      "uniqueItems",
      "multipleOf",
      "required",
      "enum",
      "const"
    ]);
    function inlineRef(schema, limit = true) {
      if (typeof schema == "boolean")
        return true;
      if (limit === true)
        return !hasRef(schema);
      if (!limit)
        return false;
      return countKeys(schema) <= limit;
    }
    exports.inlineRef = inlineRef;
    var REF_KEYWORDS = /* @__PURE__ */ new Set([
      "$ref",
      "$recursiveRef",
      "$recursiveAnchor",
      "$dynamicRef",
      "$dynamicAnchor"
    ]);
    function hasRef(schema) {
      for (const key in schema) {
        if (REF_KEYWORDS.has(key))
          return true;
        const sch = schema[key];
        if (Array.isArray(sch) && sch.some(hasRef))
          return true;
        if (typeof sch == "object" && hasRef(sch))
          return true;
      }
      return false;
    }
    function countKeys(schema) {
      let count = 0;
      for (const key in schema) {
        if (key === "$ref")
          return Infinity;
        count++;
        if (SIMPLE_INLINED.has(key))
          continue;
        if (typeof schema[key] == "object") {
          (0, util_1.eachItem)(schema[key], (sch) => count += countKeys(sch));
        }
        if (count === Infinity)
          return Infinity;
      }
      return count;
    }
    function getFullPath(resolver, id = "", normalize) {
      if (normalize !== false)
        id = normalizeId(id);
      const p3 = resolver.parse(id);
      return _getFullPath(resolver, p3);
    }
    exports.getFullPath = getFullPath;
    function _getFullPath(resolver, p3) {
      const serialized = resolver.serialize(p3);
      return serialized.split("#")[0] + "#";
    }
    exports._getFullPath = _getFullPath;
    var TRAILING_SLASH_HASH = /#\/?$/;
    function normalizeId(id) {
      return id ? id.replace(TRAILING_SLASH_HASH, "") : "";
    }
    exports.normalizeId = normalizeId;
    function resolveUrl(resolver, baseId, id) {
      id = normalizeId(id);
      return resolver.resolve(baseId, id);
    }
    exports.resolveUrl = resolveUrl;
    var ANCHOR = /^[a-z_][-a-z0-9._]*$/i;
    function getSchemaRefs(schema, baseId) {
      if (typeof schema == "boolean")
        return {};
      const { schemaId, uriResolver } = this.opts;
      const schId = normalizeId(schema[schemaId] || baseId);
      const baseIds = { "": schId };
      const pathPrefix = getFullPath(uriResolver, schId, false);
      const localRefs = {};
      const schemaRefs = /* @__PURE__ */ new Set();
      traverse(schema, { allKeys: true }, (sch, jsonPtr, _2, parentJsonPtr) => {
        if (parentJsonPtr === void 0)
          return;
        const fullPath = pathPrefix + jsonPtr;
        let innerBaseId = baseIds[parentJsonPtr];
        if (typeof sch[schemaId] == "string")
          innerBaseId = addRef.call(this, sch[schemaId]);
        addAnchor.call(this, sch.$anchor);
        addAnchor.call(this, sch.$dynamicAnchor);
        baseIds[jsonPtr] = innerBaseId;
        function addRef(ref) {
          const _resolve = this.opts.uriResolver.resolve;
          ref = normalizeId(innerBaseId ? _resolve(innerBaseId, ref) : ref);
          if (schemaRefs.has(ref))
            throw ambiguos(ref);
          schemaRefs.add(ref);
          let schOrRef = this.refs[ref];
          if (typeof schOrRef == "string")
            schOrRef = this.refs[schOrRef];
          if (typeof schOrRef == "object") {
            checkAmbiguosRef(sch, schOrRef.schema, ref);
          } else if (ref !== normalizeId(fullPath)) {
            if (ref[0] === "#") {
              checkAmbiguosRef(sch, localRefs[ref], ref);
              localRefs[ref] = sch;
            } else {
              this.refs[ref] = fullPath;
            }
          }
          return ref;
        }
        function addAnchor(anchor) {
          if (typeof anchor == "string") {
            if (!ANCHOR.test(anchor))
              throw new Error(`invalid anchor "${anchor}"`);
            addRef.call(this, `#${anchor}`);
          }
        }
      });
      return localRefs;
      function checkAmbiguosRef(sch1, sch2, ref) {
        if (sch2 !== void 0 && !equal(sch1, sch2))
          throw ambiguos(ref);
      }
      function ambiguos(ref) {
        return new Error(`reference "${ref}" resolves to more than one schema`);
      }
    }
    exports.getSchemaRefs = getSchemaRefs;
  }
});

// node_modules/ajv/dist/compile/validate/index.js
var require_validate = __commonJS({
  "node_modules/ajv/dist/compile/validate/index.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    exports.getData = exports.KeywordCxt = exports.validateFunctionCode = void 0;
    var boolSchema_1 = require_boolSchema();
    var dataType_1 = require_dataType();
    var applicability_1 = require_applicability();
    var dataType_2 = require_dataType();
    var defaults_1 = require_defaults();
    var keyword_1 = require_keyword();
    var subschema_1 = require_subschema();
    var codegen_1 = require_codegen();
    var names_1 = require_names();
    var resolve_1 = require_resolve();
    var util_1 = require_util();
    var errors_1 = require_errors();
    function validateFunctionCode(it2) {
      if (isSchemaObj(it2)) {
        checkKeywords(it2);
        if (schemaCxtHasRules(it2)) {
          topSchemaObjCode(it2);
          return;
        }
      }
      validateFunction(it2, () => (0, boolSchema_1.topBoolOrEmptySchema)(it2));
    }
    exports.validateFunctionCode = validateFunctionCode;
    function validateFunction({ gen, validateName, schema, schemaEnv, opts }, body) {
      if (opts.code.es5) {
        gen.func(validateName, (0, codegen_1._)`${names_1.default.data}, ${names_1.default.valCxt}`, schemaEnv.$async, () => {
          gen.code((0, codegen_1._)`"use strict"; ${funcSourceUrl(schema, opts)}`);
          destructureValCxtES5(gen, opts);
          gen.code(body);
        });
      } else {
        gen.func(validateName, (0, codegen_1._)`${names_1.default.data}, ${destructureValCxt(opts)}`, schemaEnv.$async, () => gen.code(funcSourceUrl(schema, opts)).code(body));
      }
    }
    function destructureValCxt(opts) {
      return (0, codegen_1._)`{${names_1.default.instancePath}="", ${names_1.default.parentData}, ${names_1.default.parentDataProperty}, ${names_1.default.rootData}=${names_1.default.data}${opts.dynamicRef ? (0, codegen_1._)`, ${names_1.default.dynamicAnchors}={}` : codegen_1.nil}}={}`;
    }
    function destructureValCxtES5(gen, opts) {
      gen.if(names_1.default.valCxt, () => {
        gen.var(names_1.default.instancePath, (0, codegen_1._)`${names_1.default.valCxt}.${names_1.default.instancePath}`);
        gen.var(names_1.default.parentData, (0, codegen_1._)`${names_1.default.valCxt}.${names_1.default.parentData}`);
        gen.var(names_1.default.parentDataProperty, (0, codegen_1._)`${names_1.default.valCxt}.${names_1.default.parentDataProperty}`);
        gen.var(names_1.default.rootData, (0, codegen_1._)`${names_1.default.valCxt}.${names_1.default.rootData}`);
        if (opts.dynamicRef)
          gen.var(names_1.default.dynamicAnchors, (0, codegen_1._)`${names_1.default.valCxt}.${names_1.default.dynamicAnchors}`);
      }, () => {
        gen.var(names_1.default.instancePath, (0, codegen_1._)`""`);
        gen.var(names_1.default.parentData, (0, codegen_1._)`undefined`);
        gen.var(names_1.default.parentDataProperty, (0, codegen_1._)`undefined`);
        gen.var(names_1.default.rootData, names_1.default.data);
        if (opts.dynamicRef)
          gen.var(names_1.default.dynamicAnchors, (0, codegen_1._)`{}`);
      });
    }
    function topSchemaObjCode(it2) {
      const { schema, opts, gen } = it2;
      validateFunction(it2, () => {
        if (opts.$comment && schema.$comment)
          commentKeyword(it2);
        checkNoDefault(it2);
        gen.let(names_1.default.vErrors, null);
        gen.let(names_1.default.errors, 0);
        if (opts.unevaluated)
          resetEvaluated(it2);
        typeAndKeywords(it2);
        returnResults(it2);
      });
      return;
    }
    function resetEvaluated(it2) {
      const { gen, validateName } = it2;
      it2.evaluated = gen.const("evaluated", (0, codegen_1._)`${validateName}.evaluated`);
      gen.if((0, codegen_1._)`${it2.evaluated}.dynamicProps`, () => gen.assign((0, codegen_1._)`${it2.evaluated}.props`, (0, codegen_1._)`undefined`));
      gen.if((0, codegen_1._)`${it2.evaluated}.dynamicItems`, () => gen.assign((0, codegen_1._)`${it2.evaluated}.items`, (0, codegen_1._)`undefined`));
    }
    function funcSourceUrl(schema, opts) {
      const schId = typeof schema == "object" && schema[opts.schemaId];
      return schId && (opts.code.source || opts.code.process) ? (0, codegen_1._)`/*# sourceURL=${schId} */` : codegen_1.nil;
    }
    function subschemaCode(it2, valid) {
      if (isSchemaObj(it2)) {
        checkKeywords(it2);
        if (schemaCxtHasRules(it2)) {
          subSchemaObjCode(it2, valid);
          return;
        }
      }
      (0, boolSchema_1.boolOrEmptySchema)(it2, valid);
    }
    function schemaCxtHasRules({ schema, self }) {
      if (typeof schema == "boolean")
        return !schema;
      for (const key in schema)
        if (self.RULES.all[key])
          return true;
      return false;
    }
    function isSchemaObj(it2) {
      return typeof it2.schema != "boolean";
    }
    function subSchemaObjCode(it2, valid) {
      const { schema, gen, opts } = it2;
      if (opts.$comment && schema.$comment)
        commentKeyword(it2);
      updateContext(it2);
      checkAsyncSchema(it2);
      const errsCount = gen.const("_errs", names_1.default.errors);
      typeAndKeywords(it2, errsCount);
      gen.var(valid, (0, codegen_1._)`${errsCount} === ${names_1.default.errors}`);
    }
    function checkKeywords(it2) {
      (0, util_1.checkUnknownRules)(it2);
      checkRefsAndKeywords(it2);
    }
    function typeAndKeywords(it2, errsCount) {
      if (it2.opts.jtd)
        return schemaKeywords(it2, [], false, errsCount);
      const types = (0, dataType_1.getSchemaTypes)(it2.schema);
      const checkedTypes = (0, dataType_1.coerceAndCheckDataType)(it2, types);
      schemaKeywords(it2, types, !checkedTypes, errsCount);
    }
    function checkRefsAndKeywords(it2) {
      const { schema, errSchemaPath, opts, self } = it2;
      if (schema.$ref && opts.ignoreKeywordsWithRef && (0, util_1.schemaHasRulesButRef)(schema, self.RULES)) {
        self.logger.warn(`$ref: keywords ignored in schema at path "${errSchemaPath}"`);
      }
    }
    function checkNoDefault(it2) {
      const { schema, opts } = it2;
      if (schema.default !== void 0 && opts.useDefaults && opts.strictSchema) {
        (0, util_1.checkStrictMode)(it2, "default is ignored in the schema root");
      }
    }
    function updateContext(it2) {
      const schId = it2.schema[it2.opts.schemaId];
      if (schId)
        it2.baseId = (0, resolve_1.resolveUrl)(it2.opts.uriResolver, it2.baseId, schId);
    }
    function checkAsyncSchema(it2) {
      if (it2.schema.$async && !it2.schemaEnv.$async)
        throw new Error("async schema in sync schema");
    }
    function commentKeyword({ gen, schemaEnv, schema, errSchemaPath, opts }) {
      const msg = schema.$comment;
      if (opts.$comment === true) {
        gen.code((0, codegen_1._)`${names_1.default.self}.logger.log(${msg})`);
      } else if (typeof opts.$comment == "function") {
        const schemaPath = (0, codegen_1.str)`${errSchemaPath}/$comment`;
        const rootName = gen.scopeValue("root", { ref: schemaEnv.root });
        gen.code((0, codegen_1._)`${names_1.default.self}.opts.$comment(${msg}, ${schemaPath}, ${rootName}.schema)`);
      }
    }
    function returnResults(it2) {
      const { gen, schemaEnv, validateName, ValidationError, opts } = it2;
      if (schemaEnv.$async) {
        gen.if((0, codegen_1._)`${names_1.default.errors} === 0`, () => gen.return(names_1.default.data), () => gen.throw((0, codegen_1._)`new ${ValidationError}(${names_1.default.vErrors})`));
      } else {
        gen.assign((0, codegen_1._)`${validateName}.errors`, names_1.default.vErrors);
        if (opts.unevaluated)
          assignEvaluated(it2);
        gen.return((0, codegen_1._)`${names_1.default.errors} === 0`);
      }
    }
    function assignEvaluated({ gen, evaluated, props, items }) {
      if (props instanceof codegen_1.Name)
        gen.assign((0, codegen_1._)`${evaluated}.props`, props);
      if (items instanceof codegen_1.Name)
        gen.assign((0, codegen_1._)`${evaluated}.items`, items);
    }
    function schemaKeywords(it2, types, typeErrors, errsCount) {
      const { gen, schema, data, allErrors, opts, self } = it2;
      const { RULES } = self;
      if (schema.$ref && (opts.ignoreKeywordsWithRef || !(0, util_1.schemaHasRulesButRef)(schema, RULES))) {
        gen.block(() => keywordCode(it2, "$ref", RULES.all.$ref.definition));
        return;
      }
      if (!opts.jtd)
        checkStrictTypes(it2, types);
      gen.block(() => {
        for (const group of RULES.rules)
          groupKeywords(group);
        groupKeywords(RULES.post);
      });
      function groupKeywords(group) {
        if (!(0, applicability_1.shouldUseGroup)(schema, group))
          return;
        if (group.type) {
          gen.if((0, dataType_2.checkDataType)(group.type, data, opts.strictNumbers));
          iterateKeywords(it2, group);
          if (types.length === 1 && types[0] === group.type && typeErrors) {
            gen.else();
            (0, dataType_2.reportTypeError)(it2);
          }
          gen.endIf();
        } else {
          iterateKeywords(it2, group);
        }
        if (!allErrors)
          gen.if((0, codegen_1._)`${names_1.default.errors} === ${errsCount || 0}`);
      }
    }
    function iterateKeywords(it2, group) {
      const { gen, schema, opts: { useDefaults } } = it2;
      if (useDefaults)
        (0, defaults_1.assignDefaults)(it2, group.type);
      gen.block(() => {
        for (const rule of group.rules) {
          if ((0, applicability_1.shouldUseRule)(schema, rule)) {
            keywordCode(it2, rule.keyword, rule.definition, group.type);
          }
        }
      });
    }
    function checkStrictTypes(it2, types) {
      if (it2.schemaEnv.meta || !it2.opts.strictTypes)
        return;
      checkContextTypes(it2, types);
      if (!it2.opts.allowUnionTypes)
        checkMultipleTypes(it2, types);
      checkKeywordTypes(it2, it2.dataTypes);
    }
    function checkContextTypes(it2, types) {
      if (!types.length)
        return;
      if (!it2.dataTypes.length) {
        it2.dataTypes = types;
        return;
      }
      types.forEach((t) => {
        if (!includesType(it2.dataTypes, t)) {
          strictTypesError(it2, `type "${t}" not allowed by context "${it2.dataTypes.join(",")}"`);
        }
      });
      narrowSchemaTypes(it2, types);
    }
    function checkMultipleTypes(it2, ts) {
      if (ts.length > 1 && !(ts.length === 2 && ts.includes("null"))) {
        strictTypesError(it2, "use allowUnionTypes to allow union type keyword");
      }
    }
    function checkKeywordTypes(it2, ts) {
      const rules = it2.self.RULES.all;
      for (const keyword in rules) {
        const rule = rules[keyword];
        if (typeof rule == "object" && (0, applicability_1.shouldUseRule)(it2.schema, rule)) {
          const { type } = rule.definition;
          if (type.length && !type.some((t) => hasApplicableType(ts, t))) {
            strictTypesError(it2, `missing type "${type.join(",")}" for keyword "${keyword}"`);
          }
        }
      }
    }
    function hasApplicableType(schTs, kwdT) {
      return schTs.includes(kwdT) || kwdT === "number" && schTs.includes("integer");
    }
    function includesType(ts, t) {
      return ts.includes(t) || t === "integer" && ts.includes("number");
    }
    function narrowSchemaTypes(it2, withTypes) {
      const ts = [];
      for (const t of it2.dataTypes) {
        if (includesType(withTypes, t))
          ts.push(t);
        else if (withTypes.includes("integer") && t === "number")
          ts.push("integer");
      }
      it2.dataTypes = ts;
    }
    function strictTypesError(it2, msg) {
      const schemaPath = it2.schemaEnv.baseId + it2.errSchemaPath;
      msg += ` at "${schemaPath}" (strictTypes)`;
      (0, util_1.checkStrictMode)(it2, msg, it2.opts.strictTypes);
    }
    var KeywordCxt = class {
      constructor(it2, def, keyword) {
        (0, keyword_1.validateKeywordUsage)(it2, def, keyword);
        this.gen = it2.gen;
        this.allErrors = it2.allErrors;
        this.keyword = keyword;
        this.data = it2.data;
        this.schema = it2.schema[keyword];
        this.$data = def.$data && it2.opts.$data && this.schema && this.schema.$data;
        this.schemaValue = (0, util_1.schemaRefOrVal)(it2, this.schema, keyword, this.$data);
        this.schemaType = def.schemaType;
        this.parentSchema = it2.schema;
        this.params = {};
        this.it = it2;
        this.def = def;
        if (this.$data) {
          this.schemaCode = it2.gen.const("vSchema", getData(this.$data, it2));
        } else {
          this.schemaCode = this.schemaValue;
          if (!(0, keyword_1.validSchemaType)(this.schema, def.schemaType, def.allowUndefined)) {
            throw new Error(`${keyword} value must be ${JSON.stringify(def.schemaType)}`);
          }
        }
        if ("code" in def ? def.trackErrors : def.errors !== false) {
          this.errsCount = it2.gen.const("_errs", names_1.default.errors);
        }
      }
      result(condition, successAction, failAction) {
        this.failResult((0, codegen_1.not)(condition), successAction, failAction);
      }
      failResult(condition, successAction, failAction) {
        this.gen.if(condition);
        if (failAction)
          failAction();
        else
          this.error();
        if (successAction) {
          this.gen.else();
          successAction();
          if (this.allErrors)
            this.gen.endIf();
        } else {
          if (this.allErrors)
            this.gen.endIf();
          else
            this.gen.else();
        }
      }
      pass(condition, failAction) {
        this.failResult((0, codegen_1.not)(condition), void 0, failAction);
      }
      fail(condition) {
        if (condition === void 0) {
          this.error();
          if (!this.allErrors)
            this.gen.if(false);
          return;
        }
        this.gen.if(condition);
        this.error();
        if (this.allErrors)
          this.gen.endIf();
        else
          this.gen.else();
      }
      fail$data(condition) {
        if (!this.$data)
          return this.fail(condition);
        const { schemaCode } = this;
        this.fail((0, codegen_1._)`${schemaCode} !== undefined && (${(0, codegen_1.or)(this.invalid$data(), condition)})`);
      }
      error(append, errorParams, errorPaths) {
        if (errorParams) {
          this.setParams(errorParams);
          this._error(append, errorPaths);
          this.setParams({});
          return;
        }
        this._error(append, errorPaths);
      }
      _error(append, errorPaths) {
        ;
        (append ? errors_1.reportExtraError : errors_1.reportError)(this, this.def.error, errorPaths);
      }
      $dataError() {
        (0, errors_1.reportError)(this, this.def.$dataError || errors_1.keyword$DataError);
      }
      reset() {
        if (this.errsCount === void 0)
          throw new Error('add "trackErrors" to keyword definition');
        (0, errors_1.resetErrorsCount)(this.gen, this.errsCount);
      }
      ok(cond) {
        if (!this.allErrors)
          this.gen.if(cond);
      }
      setParams(obj, assign) {
        if (assign)
          Object.assign(this.params, obj);
        else
          this.params = obj;
      }
      block$data(valid, codeBlock, $dataValid = codegen_1.nil) {
        this.gen.block(() => {
          this.check$data(valid, $dataValid);
          codeBlock();
        });
      }
      check$data(valid = codegen_1.nil, $dataValid = codegen_1.nil) {
        if (!this.$data)
          return;
        const { gen, schemaCode, schemaType, def } = this;
        gen.if((0, codegen_1.or)((0, codegen_1._)`${schemaCode} === undefined`, $dataValid));
        if (valid !== codegen_1.nil)
          gen.assign(valid, true);
        if (schemaType.length || def.validateSchema) {
          gen.elseIf(this.invalid$data());
          this.$dataError();
          if (valid !== codegen_1.nil)
            gen.assign(valid, false);
        }
        gen.else();
      }
      invalid$data() {
        const { gen, schemaCode, schemaType, def, it: it2 } = this;
        return (0, codegen_1.or)(wrong$DataType(), invalid$DataSchema());
        function wrong$DataType() {
          if (schemaType.length) {
            if (!(schemaCode instanceof codegen_1.Name))
              throw new Error("ajv implementation error");
            const st2 = Array.isArray(schemaType) ? schemaType : [schemaType];
            return (0, codegen_1._)`${(0, dataType_2.checkDataTypes)(st2, schemaCode, it2.opts.strictNumbers, dataType_2.DataType.Wrong)}`;
          }
          return codegen_1.nil;
        }
        function invalid$DataSchema() {
          if (def.validateSchema) {
            const validateSchemaRef = gen.scopeValue("validate$data", { ref: def.validateSchema });
            return (0, codegen_1._)`!${validateSchemaRef}(${schemaCode})`;
          }
          return codegen_1.nil;
        }
      }
      subschema(appl, valid) {
        const subschema = (0, subschema_1.getSubschema)(this.it, appl);
        (0, subschema_1.extendSubschemaData)(subschema, this.it, appl);
        (0, subschema_1.extendSubschemaMode)(subschema, appl);
        const nextContext = { ...this.it, ...subschema, items: void 0, props: void 0 };
        subschemaCode(nextContext, valid);
        return nextContext;
      }
      mergeEvaluated(schemaCxt, toName) {
        const { it: it2, gen } = this;
        if (!it2.opts.unevaluated)
          return;
        if (it2.props !== true && schemaCxt.props !== void 0) {
          it2.props = util_1.mergeEvaluated.props(gen, schemaCxt.props, it2.props, toName);
        }
        if (it2.items !== true && schemaCxt.items !== void 0) {
          it2.items = util_1.mergeEvaluated.items(gen, schemaCxt.items, it2.items, toName);
        }
      }
      mergeValidEvaluated(schemaCxt, valid) {
        const { it: it2, gen } = this;
        if (it2.opts.unevaluated && (it2.props !== true || it2.items !== true)) {
          gen.if(valid, () => this.mergeEvaluated(schemaCxt, codegen_1.Name));
          return true;
        }
      }
    };
    exports.KeywordCxt = KeywordCxt;
    function keywordCode(it2, keyword, def, ruleType) {
      const cxt = new KeywordCxt(it2, def, keyword);
      if ("code" in def) {
        def.code(cxt, ruleType);
      } else if (cxt.$data && def.validate) {
        (0, keyword_1.funcKeywordCode)(cxt, def);
      } else if ("macro" in def) {
        (0, keyword_1.macroKeywordCode)(cxt, def);
      } else if (def.compile || def.validate) {
        (0, keyword_1.funcKeywordCode)(cxt, def);
      }
    }
    var JSON_POINTER = /^\/(?:[^~]|~0|~1)*$/;
    var RELATIVE_JSON_POINTER = /^([0-9]+)(#|\/(?:[^~]|~0|~1)*)?$/;
    function getData($data, { dataLevel, dataNames, dataPathArr }) {
      let jsonPointer;
      let data;
      if ($data === "")
        return names_1.default.rootData;
      if ($data[0] === "/") {
        if (!JSON_POINTER.test($data))
          throw new Error(`Invalid JSON-pointer: ${$data}`);
        jsonPointer = $data;
        data = names_1.default.rootData;
      } else {
        const matches = RELATIVE_JSON_POINTER.exec($data);
        if (!matches)
          throw new Error(`Invalid JSON-pointer: ${$data}`);
        const up = +matches[1];
        jsonPointer = matches[2];
        if (jsonPointer === "#") {
          if (up >= dataLevel)
            throw new Error(errorMsg("property/index", up));
          return dataPathArr[dataLevel - up];
        }
        if (up > dataLevel)
          throw new Error(errorMsg("data", up));
        data = dataNames[dataLevel - up];
        if (!jsonPointer)
          return data;
      }
      let expr = data;
      const segments = jsonPointer.split("/");
      for (const segment of segments) {
        if (segment) {
          data = (0, codegen_1._)`${data}${(0, codegen_1.getProperty)((0, util_1.unescapeJsonPointer)(segment))}`;
          expr = (0, codegen_1._)`${expr} && ${data}`;
        }
      }
      return expr;
      function errorMsg(pointerType, up) {
        return `Cannot access ${pointerType} ${up} levels up, current level is ${dataLevel}`;
      }
    }
    exports.getData = getData;
  }
});

// node_modules/ajv/dist/runtime/validation_error.js
var require_validation_error = __commonJS({
  "node_modules/ajv/dist/runtime/validation_error.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var ValidationError = class extends Error {
      constructor(errors) {
        super("validation failed");
        this.errors = errors;
        this.ajv = this.validation = true;
      }
    };
    exports.default = ValidationError;
  }
});

// node_modules/ajv/dist/compile/ref_error.js
var require_ref_error = __commonJS({
  "node_modules/ajv/dist/compile/ref_error.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var resolve_1 = require_resolve();
    var MissingRefError = class extends Error {
      constructor(resolver, baseId, ref, msg) {
        super(msg || `can't resolve reference ${ref} from id ${baseId}`);
        this.missingRef = (0, resolve_1.resolveUrl)(resolver, baseId, ref);
        this.missingSchema = (0, resolve_1.normalizeId)((0, resolve_1.getFullPath)(resolver, this.missingRef));
      }
    };
    exports.default = MissingRefError;
  }
});

// node_modules/ajv/dist/compile/index.js
var require_compile = __commonJS({
  "node_modules/ajv/dist/compile/index.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    exports.resolveSchema = exports.getCompilingSchema = exports.resolveRef = exports.compileSchema = exports.SchemaEnv = void 0;
    var codegen_1 = require_codegen();
    var validation_error_1 = require_validation_error();
    var names_1 = require_names();
    var resolve_1 = require_resolve();
    var util_1 = require_util();
    var validate_1 = require_validate();
    var SchemaEnv = class {
      constructor(env) {
        var _a;
        this.refs = {};
        this.dynamicAnchors = {};
        let schema;
        if (typeof env.schema == "object")
          schema = env.schema;
        this.schema = env.schema;
        this.schemaId = env.schemaId;
        this.root = env.root || this;
        this.baseId = (_a = env.baseId) !== null && _a !== void 0 ? _a : (0, resolve_1.normalizeId)(schema === null || schema === void 0 ? void 0 : schema[env.schemaId || "$id"]);
        this.schemaPath = env.schemaPath;
        this.localRefs = env.localRefs;
        this.meta = env.meta;
        this.$async = schema === null || schema === void 0 ? void 0 : schema.$async;
        this.refs = {};
      }
    };
    exports.SchemaEnv = SchemaEnv;
    function compileSchema(sch) {
      const _sch = getCompilingSchema.call(this, sch);
      if (_sch)
        return _sch;
      const rootId = (0, resolve_1.getFullPath)(this.opts.uriResolver, sch.root.baseId);
      const { es5, lines } = this.opts.code;
      const { ownProperties } = this.opts;
      const gen = new codegen_1.CodeGen(this.scope, { es5, lines, ownProperties });
      let _ValidationError;
      if (sch.$async) {
        _ValidationError = gen.scopeValue("Error", {
          ref: validation_error_1.default,
          code: (0, codegen_1._)`require("ajv/dist/runtime/validation_error").default`
        });
      }
      const validateName = gen.scopeName("validate");
      sch.validateName = validateName;
      const schemaCxt = {
        gen,
        allErrors: this.opts.allErrors,
        data: names_1.default.data,
        parentData: names_1.default.parentData,
        parentDataProperty: names_1.default.parentDataProperty,
        dataNames: [names_1.default.data],
        dataPathArr: [codegen_1.nil],
        // TODO can its length be used as dataLevel if nil is removed?
        dataLevel: 0,
        dataTypes: [],
        definedProperties: /* @__PURE__ */ new Set(),
        topSchemaRef: gen.scopeValue("schema", this.opts.code.source === true ? { ref: sch.schema, code: (0, codegen_1.stringify)(sch.schema) } : { ref: sch.schema }),
        validateName,
        ValidationError: _ValidationError,
        schema: sch.schema,
        schemaEnv: sch,
        rootId,
        baseId: sch.baseId || rootId,
        schemaPath: codegen_1.nil,
        errSchemaPath: sch.schemaPath || (this.opts.jtd ? "" : "#"),
        errorPath: (0, codegen_1._)`""`,
        opts: this.opts,
        self: this
      };
      let sourceCode;
      try {
        this._compilations.add(sch);
        (0, validate_1.validateFunctionCode)(schemaCxt);
        gen.optimize(this.opts.code.optimize);
        const validateCode = gen.toString();
        sourceCode = `${gen.scopeRefs(names_1.default.scope)}return ${validateCode}`;
        if (this.opts.code.process)
          sourceCode = this.opts.code.process(sourceCode, sch);
        const makeValidate = new Function(`${names_1.default.self}`, `${names_1.default.scope}`, sourceCode);
        const validate = makeValidate(this, this.scope.get());
        this.scope.value(validateName, { ref: validate });
        validate.errors = null;
        validate.schema = sch.schema;
        validate.schemaEnv = sch;
        if (sch.$async)
          validate.$async = true;
        if (this.opts.code.source === true) {
          validate.source = { validateName, validateCode, scopeValues: gen._values };
        }
        if (this.opts.unevaluated) {
          const { props, items } = schemaCxt;
          validate.evaluated = {
            props: props instanceof codegen_1.Name ? void 0 : props,
            items: items instanceof codegen_1.Name ? void 0 : items,
            dynamicProps: props instanceof codegen_1.Name,
            dynamicItems: items instanceof codegen_1.Name
          };
          if (validate.source)
            validate.source.evaluated = (0, codegen_1.stringify)(validate.evaluated);
        }
        sch.validate = validate;
        return sch;
      } catch (e) {
        delete sch.validate;
        delete sch.validateName;
        if (sourceCode)
          this.logger.error("Error compiling schema, function code:", sourceCode);
        throw e;
      } finally {
        this._compilations.delete(sch);
      }
    }
    exports.compileSchema = compileSchema;
    function resolveRef(root, baseId, ref) {
      var _a;
      ref = (0, resolve_1.resolveUrl)(this.opts.uriResolver, baseId, ref);
      const schOrFunc = root.refs[ref];
      if (schOrFunc)
        return schOrFunc;
      let _sch = resolve.call(this, root, ref);
      if (_sch === void 0) {
        const schema = (_a = root.localRefs) === null || _a === void 0 ? void 0 : _a[ref];
        const { schemaId } = this.opts;
        if (schema)
          _sch = new SchemaEnv({ schema, schemaId, root, baseId });
      }
      if (_sch === void 0)
        return;
      return root.refs[ref] = inlineOrCompile.call(this, _sch);
    }
    exports.resolveRef = resolveRef;
    function inlineOrCompile(sch) {
      if ((0, resolve_1.inlineRef)(sch.schema, this.opts.inlineRefs))
        return sch.schema;
      return sch.validate ? sch : compileSchema.call(this, sch);
    }
    function getCompilingSchema(schEnv) {
      for (const sch of this._compilations) {
        if (sameSchemaEnv(sch, schEnv))
          return sch;
      }
    }
    exports.getCompilingSchema = getCompilingSchema;
    function sameSchemaEnv(s1, s22) {
      return s1.schema === s22.schema && s1.root === s22.root && s1.baseId === s22.baseId;
    }
    function resolve(root, ref) {
      let sch;
      while (typeof (sch = this.refs[ref]) == "string")
        ref = sch;
      return sch || this.schemas[ref] || resolveSchema.call(this, root, ref);
    }
    function resolveSchema(root, ref) {
      const p3 = this.opts.uriResolver.parse(ref);
      const refPath = (0, resolve_1._getFullPath)(this.opts.uriResolver, p3);
      let baseId = (0, resolve_1.getFullPath)(this.opts.uriResolver, root.baseId, void 0);
      if (Object.keys(root.schema).length > 0 && refPath === baseId) {
        return getJsonPointer.call(this, p3, root);
      }
      const id = (0, resolve_1.normalizeId)(refPath);
      const schOrRef = this.refs[id] || this.schemas[id];
      if (typeof schOrRef == "string") {
        const sch = resolveSchema.call(this, root, schOrRef);
        if (typeof (sch === null || sch === void 0 ? void 0 : sch.schema) !== "object")
          return;
        return getJsonPointer.call(this, p3, sch);
      }
      if (typeof (schOrRef === null || schOrRef === void 0 ? void 0 : schOrRef.schema) !== "object")
        return;
      if (!schOrRef.validate)
        compileSchema.call(this, schOrRef);
      if (id === (0, resolve_1.normalizeId)(ref)) {
        const { schema } = schOrRef;
        const { schemaId } = this.opts;
        const schId = schema[schemaId];
        if (schId)
          baseId = (0, resolve_1.resolveUrl)(this.opts.uriResolver, baseId, schId);
        return new SchemaEnv({ schema, schemaId, root, baseId });
      }
      return getJsonPointer.call(this, p3, schOrRef);
    }
    exports.resolveSchema = resolveSchema;
    var PREVENT_SCOPE_CHANGE = /* @__PURE__ */ new Set([
      "properties",
      "patternProperties",
      "enum",
      "dependencies",
      "definitions"
    ]);
    function getJsonPointer(parsedRef, { baseId, schema, root }) {
      var _a;
      if (((_a = parsedRef.fragment) === null || _a === void 0 ? void 0 : _a[0]) !== "/")
        return;
      for (const part of parsedRef.fragment.slice(1).split("/")) {
        if (typeof schema === "boolean")
          return;
        const partSchema = schema[(0, util_1.unescapeFragment)(part)];
        if (partSchema === void 0)
          return;
        schema = partSchema;
        const schId = typeof schema === "object" && schema[this.opts.schemaId];
        if (!PREVENT_SCOPE_CHANGE.has(part) && schId) {
          baseId = (0, resolve_1.resolveUrl)(this.opts.uriResolver, baseId, schId);
        }
      }
      let env;
      if (typeof schema != "boolean" && schema.$ref && !(0, util_1.schemaHasRulesButRef)(schema, this.RULES)) {
        const $ref = (0, resolve_1.resolveUrl)(this.opts.uriResolver, baseId, schema.$ref);
        env = resolveSchema.call(this, root, $ref);
      }
      const { schemaId } = this.opts;
      env = env || new SchemaEnv({ schema, schemaId, root, baseId });
      if (env.schema !== env.root.schema)
        return env;
      return void 0;
    }
  }
});

// node_modules/ajv/dist/refs/data.json
var require_data = __commonJS({
  "node_modules/ajv/dist/refs/data.json"(exports, module) {
    module.exports = {
      $id: "https://raw.githubusercontent.com/ajv-validator/ajv/master/lib/refs/data.json#",
      description: "Meta-schema for $data reference (JSON AnySchema extension proposal)",
      type: "object",
      required: ["$data"],
      properties: {
        $data: {
          type: "string",
          anyOf: [{ format: "relative-json-pointer" }, { format: "json-pointer" }]
        }
      },
      additionalProperties: false
    };
  }
});

// node_modules/fast-uri/lib/utils.js
var require_utils = __commonJS({
  "node_modules/fast-uri/lib/utils.js"(exports, module) {
    "use strict";
    var isUUID = RegExp.prototype.test.bind(/^[\da-f]{8}-[\da-f]{4}-[\da-f]{4}-[\da-f]{4}-[\da-f]{12}$/iu);
    var isIPv4 = RegExp.prototype.test.bind(/^(?:(?:25[0-5]|2[0-4]\d|1\d{2}|[1-9]\d|\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d{2}|[1-9]\d|\d)$/u);
    var isPort = RegExp.prototype.test.bind(/^\d*$/u);
    var isHexPair = RegExp.prototype.test.bind(/^[\da-f]{2}$/iu);
    var isUnreserved = RegExp.prototype.test.bind(/^[\da-z\-._~]$/iu);
    var isPathCharacter = RegExp.prototype.test.bind(/^[A-Za-z0-9\-._~!$&'()*+,;=:@/]$/u);
    var isQueryFragmentCharacter = RegExp.prototype.test.bind(/^[A-Za-z0-9\-._~!$&'()*+,;=:@/?]$/u);
    var isUserinfoCharacter = RegExp.prototype.test.bind(/^[A-Za-z0-9\-._~!$&'()*+,;=:]$/u);
    var BYTE_HEX = new Array(256);
    {
      const HEX_DIGITS = "0123456789ABCDEF";
      for (let i2 = 0; i2 < 256; i2++) {
        BYTE_HEX[i2] = "%" + HEX_DIGITS[i2 >> 4] + HEX_DIGITS[i2 & 15];
      }
    }
    function percentEncodeNonAscii(cp) {
      if (cp < 2048) {
        return BYTE_HEX[192 | cp >> 6] + BYTE_HEX[128 | cp & 63];
      }
      if (cp < 65536) {
        return BYTE_HEX[224 | cp >> 12] + BYTE_HEX[128 | cp >> 6 & 63] + BYTE_HEX[128 | cp & 63];
      }
      return BYTE_HEX[240 | cp >> 18] + BYTE_HEX[128 | cp >> 12 & 63] + BYTE_HEX[128 | cp >> 6 & 63] + BYTE_HEX[128 | cp & 63];
    }
    function stringArrayToHexStripped(input) {
      let acc = "";
      let code = 0;
      let i2 = 0;
      for (i2 = 0; i2 < input.length; i2++) {
        code = input[i2].charCodeAt(0);
        if (code === 48) {
          continue;
        }
        if (!(code >= 48 && code <= 57 || code >= 65 && code <= 70 || code >= 97 && code <= 102)) {
          return "";
        }
        acc += input[i2];
        break;
      }
      for (i2 += 1; i2 < input.length; i2++) {
        code = input[i2].charCodeAt(0);
        if (!(code >= 48 && code <= 57 || code >= 65 && code <= 70 || code >= 97 && code <= 102)) {
          return "";
        }
        acc += input[i2];
      }
      return acc;
    }
    var isHextet = RegExp.prototype.test.bind(/^[\dA-Fa-f]{1,4}$/);
    var isIPvFuture = RegExp.prototype.test.bind(/^[vV][\dA-Fa-f]+\.[A-Za-z\d\-._~!$&'()*+,;=:]+$/);
    var isZoneCharacter = RegExp.prototype.test.bind(/^[A-Za-z\d\-._~]$/);
    var nonSimpleDomain = RegExp.prototype.test.bind(/[^!"$&'()*+,\-.;=_`a-z{}~]/u);
    function isZoneIdentifier(zone) {
      if (zone.length === 0) return false;
      for (let i2 = 0; i2 < zone.length; i2++) {
        if (isZoneCharacter(zone[i2])) continue;
        if (zone[i2] === "%" && i2 + 2 < zone.length && isHexPair(zone.slice(i2 + 1, i2 + 3))) {
          i2 += 2;
          continue;
        }
        return false;
      }
      return true;
    }
    function compressIPv6ZeroRun(hextets) {
      let bestStart = -1;
      let bestLength = 0;
      let runStart = -1;
      let runLength = 0;
      for (let i2 = 0; i2 < hextets.length; i2++) {
        if (hextets[i2] === "0") {
          if (runStart === -1) runStart = i2;
          runLength++;
          if (runLength > bestLength) {
            bestLength = runLength;
            bestStart = runStart;
          }
        } else {
          runStart = -1;
          runLength = 0;
        }
      }
      if (bestLength < 2) return hextets.join(":");
      const head = hextets.slice(0, bestStart).join(":");
      const tail = hextets.slice(bestStart + bestLength).join(":");
      return head + "::" + tail;
    }
    function normalizeIPv6Address(input) {
      const compression = input.indexOf("::");
      if (compression !== -1 && input.indexOf("::", compression + 1) !== -1) return void 0;
      const left = compression === -1 ? input.split(":") : input.slice(0, compression).split(":");
      const right = compression === -1 ? [] : input.slice(compression + 2).split(":");
      if (compression !== -1) {
        if (left.length === 1 && left[0] === "") left.length = 0;
        if (right.length === 1 && right[0] === "") right.length = 0;
      }
      const parts = left.concat(right);
      let hextetCount = 0;
      for (let i2 = 0; i2 < parts.length; i2++) {
        const part = parts[i2];
        if (part === "") return void 0;
        if (part.indexOf(".") !== -1) {
          if (i2 !== parts.length - 1 || compression !== -1 && right.length === 0 || !isIPv4(part)) return void 0;
          hextetCount += 2;
          continue;
        }
        if (!isHextet(part)) return void 0;
        parts[i2] = parseInt(part, 16).toString(16);
        hextetCount++;
      }
      if (compression === -1) {
        if (hextetCount !== 8) return void 0;
        return compressIPv6ZeroRun(parts);
      }
      if (hextetCount >= 8) return void 0;
      const expanded = parts.slice(0, left.length);
      for (let i2 = hextetCount; i2 < 8; i2++) expanded.push("0");
      for (let i2 = left.length; i2 < parts.length; i2++) expanded.push(parts[i2]);
      return compressIPv6ZeroRun(expanded);
    }
    function normalizeIPv6(host) {
      const bracketed = host[0] === "[" && host[host.length - 1] === "]";
      const hasBracket = host[0] === "[" || host[host.length - 1] === "]";
      if (hasBracket && !bracketed) return { host, isIPV6: false, error: true };
      let input = bracketed ? host.slice(1, -1) : host;
      if (bracketed && isIPvFuture(input)) {
        input = input.toLowerCase();
        return { host: `[${input}]`, escapedHost: input, isIPV6: false, isIPVFuture: true };
      }
      if (findToken(input, ":") < 2) {
        return { host, isIPV6: false, error: bracketed };
      }
      let zoneIdentifier = "";
      const zoneSeparator = input.indexOf("%");
      if (zoneSeparator !== -1) {
        const separatorLength = input.slice(zoneSeparator, zoneSeparator + 3).toLowerCase() === "%25" ? 3 : 1;
        zoneIdentifier = input.slice(zoneSeparator + separatorLength);
        if (!isZoneIdentifier(zoneIdentifier)) return { host, isIPV6: false, error: true };
        input = input.slice(0, zoneSeparator);
      }
      const address = normalizeIPv6Address(input);
      if (address === void 0) return { host, isIPV6: false, error: true };
      return {
        host: address + (zoneIdentifier ? "%" + zoneIdentifier : ""),
        escapedHost: address + (zoneIdentifier ? "%25" + zoneIdentifier : ""),
        isIPV6: true
      };
    }
    function findToken(str, token) {
      let ind = 0;
      for (let i2 = 0; i2 < str.length; i2++) {
        if (str[i2] === token) ind++;
      }
      return ind;
    }
    function removeDotSegments(path) {
      let input = path;
      const output = [];
      let nextSlash = -1;
      let len = 0;
      while (len = input.length) {
        if (len === 1) {
          if (input === ".") {
            break;
          } else if (input === "/") {
            output.push("/");
            break;
          } else {
            output.push(input);
            break;
          }
        } else if (len === 2) {
          if (input[0] === ".") {
            if (input[1] === ".") {
              break;
            } else if (input[1] === "/") {
              input = input.slice(2);
              continue;
            }
          } else if (input[0] === "/") {
            if (input[1] === "." || input[1] === "/") {
              output.push("/");
              break;
            }
          }
        } else if (len === 3) {
          if (input === "/..") {
            if (output.length !== 0) {
              output.pop();
            }
            output.push("/");
            break;
          }
        }
        if (input[0] === ".") {
          if (input[1] === ".") {
            if (input[2] === "/") {
              input = input.slice(3);
              continue;
            }
          } else if (input[1] === "/") {
            input = input.slice(2);
            continue;
          }
        } else if (input[0] === "/") {
          if (input[1] === ".") {
            if (input[2] === "/") {
              input = input.slice(2);
              continue;
            } else if (input[2] === ".") {
              if (input[3] === "/") {
                input = input.slice(3);
                if (output.length !== 0) {
                  output.pop();
                }
                continue;
              }
            }
          }
        }
        if ((nextSlash = input.indexOf("/", 1)) === -1) {
          output.push(input);
          break;
        } else {
          output.push(input.slice(0, nextSlash));
          input = input.slice(nextSlash);
        }
      }
      return output.join("");
    }
    function removeDotSegmentsRelative(path) {
      if (path === "" || path[0] === "/") {
        return removeDotSegments(path);
      }
      const segments = path.split("/");
      const last = segments.length - 1;
      const output = [];
      let trailingDirectory = false;
      for (let i2 = 0; i2 <= last; i2++) {
        const segment = segments[i2];
        if (segment === "." || segment === "..") {
          if (segment === "..") {
            if (output.length !== 0 && output[output.length - 1] !== "..") {
              output.pop();
            } else {
              output.push("..");
            }
          }
          trailingDirectory = i2 === last;
        } else {
          output.push(segment);
        }
      }
      if (trailingDirectory && output[output.length - 1] !== "..") {
        output.push("");
      }
      if (output.length === 0 || output[0] === "" || output[0].includes(":")) {
        output.unshift(".");
      }
      return output.join("/");
    }
    var HOST_DELIMS = { "@": "%40", "/": "%2F", "?": "%3F", "#": "%23", ":": "%3A" };
    var HOST_DELIM_RE = /[@/?#:]/g;
    var HOST_DELIM_NO_COLON_RE = /[@/?#]/g;
    function reescapeHostDelimiters(host, isIP) {
      const re3 = isIP ? HOST_DELIM_NO_COLON_RE : HOST_DELIM_RE;
      re3.lastIndex = 0;
      return host.replace(re3, (ch) => HOST_DELIMS[ch]);
    }
    function normalizePercentEncoding(input, decodeUnreserved = false) {
      if (input.indexOf("%") === -1) {
        return input;
      }
      let output = "";
      for (let i2 = 0; i2 < input.length; i2++) {
        if (input[i2] === "%" && i2 + 2 < input.length) {
          const hex = input.slice(i2 + 1, i2 + 3);
          if (isHexPair(hex)) {
            const normalizedHex = hex.toUpperCase();
            const decoded = String.fromCharCode(parseInt(normalizedHex, 16));
            if (decodeUnreserved && isUnreserved(decoded)) {
              output += decoded;
            } else {
              output += "%" + normalizedHex;
            }
            i2 += 2;
            continue;
          }
        }
        output += input[i2];
      }
      return output;
    }
    function normalizePathEncoding(input) {
      let output = "";
      for (let i2 = 0; i2 < input.length; i2++) {
        const ch = input[i2];
        if (ch === "%" && i2 + 2 < input.length) {
          const hex = input.slice(i2 + 1, i2 + 3);
          if (isHexPair(hex)) {
            const normalizedHex = hex.toUpperCase();
            const decoded = String.fromCharCode(parseInt(normalizedHex, 16));
            if (decoded !== "." && isUnreserved(decoded)) {
              output += decoded;
            } else {
              output += "%" + normalizedHex;
            }
            i2 += 2;
            continue;
          }
        }
        if (isPathCharacter(ch)) {
          output += ch;
        } else {
          const code = input.charCodeAt(i2);
          if (code < 128) {
            output += isEscapeSafe(code) ? ch : BYTE_HEX[code];
          } else if (code < 55296 || code > 57343) {
            output += percentEncodeNonAscii(code);
          } else if (code <= 56319 && i2 + 1 < input.length) {
            const low = input.charCodeAt(i2 + 1);
            if (low >= 56320 && low <= 57343) {
              output += percentEncodeNonAscii(65536 + (code - 55296 << 10) + (low - 56320));
              i2++;
            } else {
              output += percentEncodeNonAscii(65533);
            }
          } else {
            output += percentEncodeNonAscii(65533);
          }
        }
      }
      return output;
    }
    function serializePathEncoding(input, pathNoScheme = false) {
      let output = "";
      let firstSegment = pathNoScheme && input[0] !== "/";
      for (let i2 = 0; i2 < input.length; i2++) {
        const ch = input[i2];
        if (ch === "%" && i2 + 2 < input.length) {
          const hex = input.slice(i2 + 1, i2 + 3);
          if (isHexPair(hex)) {
            output += "%" + hex.toUpperCase();
            i2 += 2;
            continue;
          }
        }
        if (ch === "/") {
          firstSegment = false;
        }
        if (isPathCharacter(ch) && (ch !== ":" || !firstSegment)) {
          output += ch;
        } else {
          const code = input.charCodeAt(i2);
          if (code < 128) {
            output += BYTE_HEX[code];
          } else if (code < 55296 || code > 57343) {
            output += percentEncodeNonAscii(code);
          } else if (code <= 56319 && i2 + 1 < input.length) {
            const low = input.charCodeAt(i2 + 1);
            if (low >= 56320 && low <= 57343) {
              output += percentEncodeNonAscii(65536 + (code - 55296 << 10) + (low - 56320));
              i2++;
            } else {
              output += percentEncodeNonAscii(65533);
            }
          } else {
            output += percentEncodeNonAscii(65533);
          }
        }
      }
      return output;
    }
    function encodeComponent(input, isAllowed) {
      let output = "";
      for (let i2 = 0; i2 < input.length; i2++) {
        const ch = input[i2];
        if (ch === "%" && i2 + 2 < input.length) {
          const hex = input.slice(i2 + 1, i2 + 3);
          if (isHexPair(hex)) {
            output += "%" + hex.toUpperCase();
            i2 += 2;
            continue;
          }
        }
        if (isAllowed(ch)) {
          output += ch;
        } else {
          const code = input.charCodeAt(i2);
          if (code < 128) {
            output += BYTE_HEX[code];
          } else if (code < 55296 || code > 57343) {
            output += percentEncodeNonAscii(code);
          } else if (code <= 56319 && i2 + 1 < input.length) {
            const low = input.charCodeAt(i2 + 1);
            if (low >= 56320 && low <= 57343) {
              output += percentEncodeNonAscii(65536 + (code - 55296 << 10) + (low - 56320));
              i2++;
            } else {
              output += percentEncodeNonAscii(65533);
            }
          } else {
            output += percentEncodeNonAscii(65533);
          }
        }
      }
      return output;
    }
    function encodeUserinfo(input) {
      return encodeComponent(input, isUserinfoCharacter);
    }
    function encodeQuery(input) {
      return encodeComponent(input, isQueryFragmentCharacter);
    }
    function encodeFragment(input) {
      return encodeComponent(input, isQueryFragmentCharacter);
    }
    function isEscapeSafe(cp) {
      return cp >= 48 && cp <= 57 || cp >= 65 && cp <= 90 || cp >= 97 && cp <= 122 || cp === 42 || cp === 43 || cp === 45 || cp === 46 || cp === 47 || cp === 64 || cp === 95;
    }
    function normalizeQueryFragmentEncoding(input) {
      let output = "";
      for (let i2 = 0; i2 < input.length; i2++) {
        const ch = input[i2];
        if (ch === "%" && i2 + 2 < input.length) {
          const hex = input.slice(i2 + 1, i2 + 3);
          if (isHexPair(hex)) {
            const normalizedHex = hex.toUpperCase();
            const decoded = String.fromCharCode(parseInt(normalizedHex, 16));
            if (isUnreserved(decoded)) {
              output += decoded;
            } else {
              output += "%" + normalizedHex;
            }
            i2 += 2;
            continue;
          }
        }
        if (isQueryFragmentCharacter(ch)) {
          output += ch;
        } else {
          const code = input.charCodeAt(i2);
          if (code < 128) {
            output += isEscapeSafe(code) ? ch : BYTE_HEX[code];
          } else if (code < 55296 || code > 57343) {
            output += percentEncodeNonAscii(code);
          } else if (code <= 56319 && i2 + 1 < input.length) {
            const low = input.charCodeAt(i2 + 1);
            if (low >= 56320 && low <= 57343) {
              output += percentEncodeNonAscii(65536 + (code - 55296 << 10) + (low - 56320));
              i2++;
            } else {
              output += percentEncodeNonAscii(65533);
            }
          } else {
            output += percentEncodeNonAscii(65533);
          }
        }
      }
      return output;
    }
    function escapePreservingEscapes(input) {
      let output = "";
      for (let i2 = 0; i2 < input.length; i2++) {
        if (input[i2] === "%" && i2 + 2 < input.length) {
          const hex = input.slice(i2 + 1, i2 + 3);
          if (isHexPair(hex)) {
            output += "%" + hex.toUpperCase();
            i2 += 2;
            continue;
          }
        }
        output += escape(input[i2]);
      }
      return output;
    }
    function recomposeAuthority(component) {
      const uriTokens = [];
      if (component.userinfo !== void 0) {
        uriTokens.push(encodeUserinfo(component.userinfo));
        uriTokens.push("@");
      }
      if (component.host !== void 0) {
        let host = component.host;
        if (!isIPv4(host)) {
          let ipV6res = normalizeIPv6(host);
          if (ipV6res.isIPV6 !== true && ipV6res.isIPVFuture !== true) {
            host = normalizePercentEncoding(host, true);
            ipV6res = normalizeIPv6(host);
          }
          if (ipV6res.isIPV6 === true || ipV6res.isIPVFuture === true) {
            host = `[${ipV6res.escapedHost}]`;
          } else {
            host = reescapeHostDelimiters(host, false);
          }
        }
        uriTokens.push(host);
      }
      if (typeof component.port === "number" || typeof component.port === "string") {
        const port = String(component.port);
        if (!isPort(port)) {
          throw new TypeError("URI port is malformed.");
        }
        uriTokens.push(":");
        uriTokens.push(port);
      }
      return uriTokens.length ? uriTokens.join("") : void 0;
    }
    module.exports = {
      nonSimpleDomain,
      recomposeAuthority,
      reescapeHostDelimiters,
      normalizePercentEncoding,
      normalizePathEncoding,
      serializePathEncoding,
      normalizeQueryFragmentEncoding,
      encodeUserinfo,
      encodeQuery,
      encodeFragment,
      escapePreservingEscapes,
      removeDotSegments,
      removeDotSegmentsRelative,
      isIPv4,
      isUUID,
      normalizeIPv6,
      stringArrayToHexStripped
    };
  }
});

// node_modules/fast-uri/lib/schemes.js
var require_schemes = __commonJS({
  "node_modules/fast-uri/lib/schemes.js"(exports, module) {
    "use strict";
    var { isUUID } = require_utils();
    var URN_REG = /^([\da-z][\d\-a-z]{0,31}):((?:[\w!$'()*+,\-./:;=@]|%[\da-f]{2})+)$/iu;
    var supportedSchemeNames = (
      /** @type {const} */
      [
        "http",
        "https",
        "ws",
        "wss",
        "urn",
        "urn:uuid"
      ]
    );
    function isValidSchemeName(name) {
      return supportedSchemeNames.indexOf(
        /** @type {*} */
        name
      ) !== -1;
    }
    function wsIsSecure(wsComponent) {
      if (wsComponent.secure === true) {
        return true;
      } else if (wsComponent.secure === false) {
        return false;
      } else if (wsComponent.scheme) {
        return wsComponent.scheme.length === 3 && (wsComponent.scheme[0] === "w" || wsComponent.scheme[0] === "W") && (wsComponent.scheme[1] === "s" || wsComponent.scheme[1] === "S") && (wsComponent.scheme[2] === "s" || wsComponent.scheme[2] === "S");
      } else {
        return false;
      }
    }
    function httpParse(component) {
      if (!component.host) {
        component.error = component.error || "HTTP URIs must have a host.";
      }
      return component;
    }
    function httpSerialize(component) {
      const secure = String(component.scheme).toLowerCase() === "https";
      if (component.port === (secure ? 443 : 80) || component.port === "") {
        component.port = void 0;
      }
      if (!component.path) {
        component.path = "/";
      }
      return component;
    }
    function wsParse(wsComponent) {
      wsComponent.secure = wsIsSecure(wsComponent);
      wsComponent.resourceName = (wsComponent.path || "/") + (wsComponent.query ? "?" + wsComponent.query : "");
      wsComponent.path = void 0;
      wsComponent.query = void 0;
      return wsComponent;
    }
    function wsSerialize(wsComponent) {
      if (wsComponent.port === (wsIsSecure(wsComponent) ? 443 : 80) || wsComponent.port === "") {
        wsComponent.port = void 0;
      }
      if (typeof wsComponent.secure === "boolean") {
        wsComponent.scheme = wsComponent.secure ? "wss" : "ws";
        wsComponent.secure = void 0;
      }
      if (wsComponent.resourceName) {
        const queryIndex = wsComponent.resourceName.indexOf("?");
        const path = queryIndex === -1 ? wsComponent.resourceName : wsComponent.resourceName.slice(0, queryIndex);
        wsComponent.path = path && path !== "/" ? path : void 0;
        wsComponent.query = queryIndex === -1 ? void 0 : wsComponent.resourceName.slice(queryIndex + 1);
        wsComponent.resourceName = void 0;
      }
      wsComponent.fragment = void 0;
      return wsComponent;
    }
    function urnParse(urnComponent, options) {
      if (!urnComponent.path) {
        urnComponent.error = "URN can not be parsed";
        return urnComponent;
      }
      const matches = urnComponent.path.match(URN_REG);
      if (matches && matches[0] === urnComponent.path) {
        const scheme = options.scheme || urnComponent.scheme || "urn";
        urnComponent.nid = matches[1].toLowerCase();
        urnComponent.nss = matches[2];
        const urnScheme = `${scheme}:${options.nid || urnComponent.nid}`;
        const schemeHandler = getSchemeHandler(urnScheme);
        urnComponent.path = void 0;
        if (schemeHandler) {
          urnComponent = schemeHandler.parse(urnComponent, options);
        }
      } else {
        urnComponent.error = urnComponent.error || "URN can not be parsed.";
      }
      return urnComponent;
    }
    function urnSerialize(urnComponent, options) {
      if (urnComponent.nid === void 0) {
        throw new Error("URN without nid cannot be serialized");
      }
      const scheme = options.scheme || urnComponent.scheme || "urn";
      const nid = urnComponent.nid.toLowerCase();
      const urnScheme = `${scheme}:${options.nid || nid}`;
      const schemeHandler = getSchemeHandler(urnScheme);
      if (schemeHandler) {
        urnComponent = schemeHandler.serialize(urnComponent, options);
      }
      const uriComponent = urnComponent;
      const nss = urnComponent.nss;
      uriComponent.path = `${nid || options.nid}:${nss}`;
      options.skipEscape = true;
      return uriComponent;
    }
    function urnuuidParse(urnComponent, options) {
      const uuidComponent = urnComponent;
      uuidComponent.uuid = uuidComponent.nss;
      uuidComponent.nss = void 0;
      if (!options.tolerant && (!uuidComponent.uuid || !isUUID(uuidComponent.uuid))) {
        uuidComponent.error = uuidComponent.error || "UUID is not valid.";
      }
      return uuidComponent;
    }
    function urnuuidSerialize(uuidComponent) {
      const urnComponent = uuidComponent;
      urnComponent.nss = (uuidComponent.uuid || "").toLowerCase();
      return urnComponent;
    }
    var http = (
      /** @type {SchemeHandler} */
      {
        scheme: "http",
        domainHost: true,
        parse: httpParse,
        serialize: httpSerialize
      }
    );
    var https = (
      /** @type {SchemeHandler} */
      {
        scheme: "https",
        domainHost: http.domainHost,
        parse: httpParse,
        serialize: httpSerialize
      }
    );
    var ws = (
      /** @type {SchemeHandler} */
      {
        scheme: "ws",
        domainHost: true,
        parse: wsParse,
        serialize: wsSerialize
      }
    );
    var wss = (
      /** @type {SchemeHandler} */
      {
        scheme: "wss",
        domainHost: ws.domainHost,
        parse: ws.parse,
        serialize: ws.serialize
      }
    );
    var urn = (
      /** @type {SchemeHandler} */
      {
        scheme: "urn",
        parse: urnParse,
        serialize: urnSerialize,
        skipNormalize: true
      }
    );
    var urnuuid = (
      /** @type {SchemeHandler} */
      {
        scheme: "urn:uuid",
        parse: urnuuidParse,
        serialize: urnuuidSerialize,
        skipNormalize: true
      }
    );
    var SCHEMES = (
      /** @type {Record<SchemeName, SchemeHandler>} */
      {
        http,
        https,
        ws,
        wss,
        urn,
        "urn:uuid": urnuuid
      }
    );
    Object.setPrototypeOf(SCHEMES, null);
    function getSchemeHandler(scheme) {
      return scheme && (SCHEMES[
        /** @type {SchemeName} */
        scheme
      ] || SCHEMES[
        /** @type {SchemeName} */
        scheme.toLowerCase()
      ]) || void 0;
    }
    module.exports = {
      wsIsSecure,
      SCHEMES,
      isValidSchemeName,
      getSchemeHandler
    };
  }
});

// node_modules/fast-uri/index.js
var require_fast_uri = __commonJS({
  "node_modules/fast-uri/index.js"(exports, module) {
    "use strict";
    var { normalizeIPv6, removeDotSegments, removeDotSegmentsRelative, recomposeAuthority, normalizePercentEncoding, normalizePathEncoding, serializePathEncoding, normalizeQueryFragmentEncoding, encodeQuery, encodeFragment, reescapeHostDelimiters, isIPv4, nonSimpleDomain } = require_utils();
    var { SCHEMES, getSchemeHandler } = require_schemes();
    var VALID_SCHEME = /^[A-Za-z][A-Za-z0-9+.-]*$/u;
    var MALFORMED_SCHEME_ERROR = "URI scheme is malformed.";
    var MALFORMED_HOST_ERROR = "URI host is malformed.";
    var FORBIDDEN_DOMAIN_HOST_CHARACTER = /[\0-\x20"#/:<>?@[\\\]^`{|}\x7F]/u;
    function validateScheme(scheme) {
      const stringScheme = String(scheme);
      if (!VALID_SCHEME.test(stringScheme)) {
        throw new TypeError(MALFORMED_SCHEME_ERROR);
      }
      return stringScheme;
    }
    function normalize(uri, options) {
      if (typeof uri === "string") {
        uri = /** @type {T} */
        normalizeString(uri, options);
      } else if (typeof uri === "object") {
        uri = /** @type {T} */
        parse(serialize(uri, options), options);
      }
      return uri;
    }
    function resolve(baseURI, relativeURI, options) {
      const schemelessOptions = options ? Object.assign({ scheme: "null" }, options) : { scheme: "null" };
      const {
        parsed: baseParsed,
        malformedAuthorityOrPort: baseMalformed,
        malformedPercentEncoding: baseMalformedPercentEncoding,
        malformedSchemeSpecific: baseMalformedSchemeSpecific,
        malformedHost: baseMalformedHost,
        malformedScheme: baseMalformedScheme
      } = parseWithStatus(baseURI, schemelessOptions);
      const {
        parsed: relativeParsed,
        malformedAuthorityOrPort: relativeMalformed,
        malformedPercentEncoding: relativeMalformedPercentEncoding,
        malformedSchemeSpecific: relativeMalformedSchemeSpecific,
        malformedHost: relativeMalformedHost,
        malformedScheme: relativeMalformedScheme
      } = parseWithStatus(relativeURI, schemelessOptions);
      if (baseMalformed || relativeMalformed || baseMalformedPercentEncoding || relativeMalformedPercentEncoding || baseMalformedSchemeSpecific || relativeMalformedSchemeSpecific || baseMalformedHost || relativeMalformedHost || baseMalformedScheme || relativeMalformedScheme) {
        throw new Error(baseParsed.error || relativeParsed.error || "URI is malformed.");
      }
      const resolved = resolveComponent(baseParsed, relativeParsed, schemelessOptions, true);
      const resolvedSchemeHandler = getSchemeHandler(options && options.scheme || resolved.scheme);
      const resolvedHost = resolved.host;
      const resolvedHostIsIP = resolvedHost !== void 0 && resolvedHost !== "" && (isIPv4(resolvedHost) || normalizeIPv6(resolvedHost).isIPV6);
      if (hasForbiddenDomainHost(resolved, options || {}, resolvedSchemeHandler, resolvedHostIsIP)) {
        throw new Error(MALFORMED_HOST_ERROR);
      }
      canonicalizeHost(resolved, options || {}, resolvedSchemeHandler, resolvedHostIsIP);
      const encodedASCIIHost = resolvedHost && resolvedHost.indexOf("%") !== -1 && !/\P{ASCII}/u.test(resolvedHost);
      if (resolved.error && !encodedASCIIHost) {
        throw new Error(resolved.error);
      }
      schemelessOptions.skipEscape = true;
      return serialize(resolved, schemelessOptions);
    }
    function resolveComponent(base, relative, options, skipNormalization) {
      const target = {};
      if (!skipNormalization) {
        base = parse(serialize(base, options), options);
        relative = parse(serialize(relative, options), options);
      }
      options = options || {};
      if (!options.tolerant && relative.scheme) {
        target.scheme = relative.scheme;
        target.userinfo = relative.userinfo;
        target.host = relative.host;
        target.port = relative.port;
        target.path = removeDotSegments(relative.path || "");
        target.query = relative.query;
      } else {
        if (relative.userinfo !== void 0 || relative.host !== void 0 || relative.port !== void 0) {
          target.userinfo = relative.userinfo;
          target.host = relative.host;
          target.port = relative.port;
          target.path = removeDotSegments(relative.path || "");
          target.query = relative.query;
        } else {
          if (!relative.path) {
            target.path = base.path;
            if (relative.query !== void 0) {
              target.query = relative.query;
            } else {
              target.query = base.query;
            }
          } else {
            if (relative.path[0] === "/") {
              target.path = removeDotSegments(relative.path);
            } else {
              const baseHasAuthority = base.userinfo !== void 0 || base.host !== void 0 || base.port !== void 0;
              if (baseHasAuthority && !base.path) {
                target.path = "/" + relative.path;
              } else if (!base.path) {
                target.path = relative.path;
              } else {
                target.path = base.path.slice(0, base.path.lastIndexOf("/") + 1) + relative.path;
              }
              target.path = base.scheme === void 0 && !baseHasAuthority && target.path[0] !== "/" ? removeDotSegmentsRelative(target.path) : removeDotSegments(target.path);
            }
            target.query = relative.query;
          }
          target.userinfo = base.userinfo;
          target.host = base.host;
          target.port = base.port;
        }
        target.scheme = base.scheme;
      }
      target.fragment = relative.fragment;
      return target;
    }
    function equal(uriA, uriB, options) {
      const normalizedA = normalizeComparableURI(uriA, options);
      const normalizedB = normalizeComparableURI(uriB, options);
      return normalizedA !== void 0 && normalizedB !== void 0 && normalizedA === normalizedB;
    }
    function serialize(cmpts, opts) {
      const component = {
        host: cmpts.host,
        scheme: cmpts.scheme,
        userinfo: cmpts.userinfo,
        port: cmpts.port,
        path: cmpts.path,
        query: cmpts.query,
        nid: cmpts.nid,
        nss: cmpts.nss,
        uuid: cmpts.uuid,
        fragment: cmpts.fragment,
        reference: cmpts.reference,
        resourceName: cmpts.resourceName,
        secure: cmpts.secure,
        error: ""
      };
      const options = Object.assign({}, opts);
      const uriTokens = [];
      if (component.scheme) {
        component.scheme = validateScheme(component.scheme);
      }
      const schemeHandler = getSchemeHandler(options.scheme || component.scheme);
      if (schemeHandler && schemeHandler.serialize) schemeHandler.serialize(component, options);
      const hasAuthority = component.userinfo !== void 0 || component.host !== void 0 || component.port !== void 0;
      const schemelessReference = (component.scheme === void 0 || options.reference === "suffix") && !hasAuthority;
      const pathNoScheme = !options.skipEscape && schemelessReference;
      if (component.path !== void 0) {
        if (!options.skipEscape) {
          component.path = serializePathEncoding(component.path, pathNoScheme);
        } else {
          component.path = normalizePercentEncoding(component.path);
        }
      }
      if (options.reference !== "suffix" && component.scheme) {
        component.scheme = validateScheme(component.scheme);
        uriTokens.push(component.scheme, ":");
      }
      const authority = recomposeAuthority(component);
      if (authority !== void 0) {
        if (options.reference !== "suffix") {
          uriTokens.push("//");
        }
        uriTokens.push(authority);
        if (component.path && component.path[0] !== "/") {
          uriTokens.push("/");
        }
      }
      if (component.path !== void 0) {
        let s3 = component.path;
        if (!options.absolutePath && (!schemeHandler || !schemeHandler.absolutePath)) {
          s3 = schemelessReference && s3[0] !== "/" ? removeDotSegmentsRelative(s3) : removeDotSegments(s3);
        }
        if (schemelessReference) {
          s3 = serializePathEncoding(s3, true);
        }
        if (authority === void 0 && s3[0] === "/" && s3[1] === "/") {
          s3 = "/%2F" + s3.slice(2);
        }
        uriTokens.push(s3);
      }
      if (component.query !== void 0) {
        uriTokens.push("?", encodeQuery(component.query));
      }
      if (component.fragment !== void 0) {
        uriTokens.push("#", encodeFragment(component.fragment));
      }
      return uriTokens.join("");
    }
    var URI_PARSE = /^(?:([^#/:?]+):)?(?:\/\/((?:([^#/?@]*)@)?(\[[^#/?\]]+\]|[^#/:?]*)(?::(\d*))?))?([^#?]*)(?:\?([^#]*))?(?:#((?:.|[\n\r])*))?/u;
    var AUTHORITY_PREFIX = /^(?:[^#/:?]+:)?\/\/([^/?#]*)/;
    var AUTHORITY_INTRODUCER_REGION = /^(?:[^#/:?]+:)?([/\\\t\n\r]*)/;
    function getParseError(parsed, matches) {
      if (matches[2] !== void 0 && parsed.path && parsed.path[0] !== "/") {
        return 'URI path must start with "/" when authority is present.';
      }
      if (typeof parsed.port === "number" && (parsed.port < 0 || parsed.port > 65535)) {
        return "URI port is malformed.";
      }
      return void 0;
    }
    function hasMalformedPercentEncoding(component) {
      if (component === void 0) return false;
      let percent = component.indexOf("%");
      while (percent !== -1) {
        if (percent + 2 >= component.length || !/^[\da-f]{2}$/iu.test(component.slice(percent + 1, percent + 3))) {
          return true;
        }
        percent = component.indexOf("%", percent + 3);
      }
      return false;
    }
    function isIPLiteral(host) {
      return host[0] === "[" && host[host.length - 1] === "]";
    }
    function hasMalformedComponentPercentEncoding(matches) {
      const host = matches[4];
      return hasMalformedPercentEncoding(matches[3]) || host !== void 0 && !isIPLiteral(host) && hasMalformedPercentEncoding(host) || hasMalformedPercentEncoding(matches[6]) || hasMalformedPercentEncoding(matches[7]) || hasMalformedPercentEncoding(matches[8]);
    }
    function canonicalizeHost(parsed, options, schemeHandler, isIP) {
      if (hasForbiddenDomainHost(parsed, options, schemeHandler, isIP)) {
        parsed.error = parsed.error || MALFORMED_HOST_ERROR;
        return true;
      }
      if (!options.unicodeSupport && (!schemeHandler || !schemeHandler.unicodeSupport) && parsed.host && !isIPLiteral(parsed.host) && (options.domainHost || schemeHandler && schemeHandler.domainHost) && isIP === false && nonSimpleDomain(parsed.host)) {
        let url;
        try {
          url = new URL("http://" + parsed.host);
        } catch (e) {
          parsed.error = parsed.error || "Host's domain name can not be converted to ASCII: " + e;
          return true;
        }
        if (!isHostOnlyURL(url)) {
          parsed.error = parsed.error || MALFORMED_HOST_ERROR;
          return true;
        }
        parsed.host = url.hostname;
      }
      return false;
    }
    function hasForbiddenDomainHost(parsed, options, schemeHandler, isIP) {
      return Boolean(
        parsed.host && isIP === false && !isIPLiteral(parsed.host) && (options.domainHost || schemeHandler && schemeHandler.domainHost) && FORBIDDEN_DOMAIN_HOST_CHARACTER.test(parsed.host)
      );
    }
    function isHostOnlyURL(url) {
      return url.username === "" && url.password === "" && url.port === "" && url.pathname === "/" && url.search === "" && url.hash === "" && url.hostname !== "";
    }
    function parseWithStatus(uri, opts) {
      const options = Object.assign({}, opts);
      const parsed = {
        scheme: void 0,
        userinfo: void 0,
        host: "",
        port: void 0,
        path: "",
        query: void 0,
        fragment: void 0
      };
      let malformedAuthorityOrPort = false;
      let malformedPercentEncoding = false;
      let malformedSchemeSpecific = false;
      let malformedHost = false;
      let malformedIPLiteral = false;
      let malformedScheme = false;
      let isIP = false;
      if (options.reference === "suffix") {
        if (options.scheme) {
          uri = options.scheme + ":" + uri;
        } else {
          uri = "//" + uri;
        }
      }
      const authorityMatch = uri.match(AUTHORITY_PREFIX);
      if (authorityMatch !== null && authorityMatch[1].indexOf("\\") !== -1) {
        parsed.error = "URI authority must not contain a literal backslash.";
        malformedAuthorityOrPort = true;
      }
      const introducerMatch = uri.match(AUTHORITY_INTRODUCER_REGION);
      if (introducerMatch !== null) {
        const region = introducerMatch[1];
        const normalizedRegion = region.replace(/[\t\n\r]/g, "");
        if (normalizedRegion.length >= 2) {
          if (normalizedRegion.slice(0, 2) !== "//") {
            parsed.error = parsed.error || "URI authority must not contain a literal backslash.";
            malformedAuthorityOrPort = true;
          } else if (region.length !== normalizedRegion.length) {
            parsed.error = parsed.error || "URI authority introducer must not contain whitespace.";
            malformedAuthorityOrPort = true;
          }
        }
      }
      const matches = uri.match(URI_PARSE);
      if (matches) {
        parsed.scheme = matches[1];
        parsed.userinfo = matches[3];
        parsed.host = matches[4];
        parsed.port = parseInt(matches[5], 10);
        parsed.path = matches[6] || "";
        parsed.query = matches[7];
        parsed.fragment = matches[8];
        if (parsed.scheme !== void 0) {
          if (VALID_SCHEME.test(parsed.scheme)) {
            parsed.scheme = parsed.scheme.toLowerCase();
          } else {
            parsed.error = parsed.error || MALFORMED_SCHEME_ERROR;
            malformedScheme = true;
          }
        }
        malformedPercentEncoding = hasMalformedComponentPercentEncoding(matches);
        if (malformedPercentEncoding) {
          parsed.error = parsed.error || "URI contains malformed percent-encoding.";
        }
        if (isNaN(parsed.port)) {
          parsed.port = matches[5];
        }
        const parseError = getParseError(parsed, matches);
        if (parseError !== void 0) {
          parsed.error = parsed.error || parseError;
          malformedAuthorityOrPort = true;
        }
        if (parsed.host) {
          const ipv4result = isIPv4(parsed.host);
          if (ipv4result === false) {
            const bracketedIPLiteral = isIPLiteral(parsed.host);
            const hasIPLiteralBracket = parsed.host.indexOf("[") !== -1 || parsed.host.indexOf("]") !== -1;
            const ipv6result = normalizeIPv6(parsed.host);
            isIP = ipv6result.isIPV6 || ipv6result.isIPVFuture === true;
            malformedIPLiteral = hasIPLiteralBracket && (!bracketedIPLiteral || ipv6result.error === true);
            parsed.host = isIP ? ipv6result.host : ipv6result.host.toLowerCase();
            if (malformedIPLiteral) {
              parsed.error = parsed.error || MALFORMED_HOST_ERROR;
              malformedAuthorityOrPort = true;
            }
          } else {
            isIP = true;
          }
        }
        if (parsed.scheme === void 0 && parsed.userinfo === void 0 && parsed.host === void 0 && parsed.port === void 0 && parsed.query === void 0 && !parsed.path) {
          parsed.reference = "same-document";
        } else if (parsed.scheme === void 0) {
          parsed.reference = "relative";
        } else if (parsed.fragment === void 0) {
          parsed.reference = "absolute";
        } else {
          parsed.reference = "uri";
        }
        if (options.reference && options.reference !== "suffix" && options.reference !== parsed.reference) {
          parsed.error = parsed.error || "URI is not a " + options.reference + " reference.";
        }
        const schemeHandler = getSchemeHandler(options.scheme || parsed.scheme);
        if (!malformedIPLiteral) {
          malformedHost = canonicalizeHost(parsed, options, schemeHandler, isIP);
        }
        if (uri.indexOf("%") !== -1 && parsed.host !== void 0 && !malformedIPLiteral) {
          let host = isIP ? parsed.host : normalizePercentEncoding(parsed.host, true);
          if (!isIP) {
            host = normalizePercentEncoding(host.toLowerCase());
          }
          parsed.host = isIP || options.scheme !== "null" ? reescapeHostDelimiters(host, isIP) : host;
        }
        if (!schemeHandler || schemeHandler && !schemeHandler.skipNormalize) {
          if (parsed.path) {
            parsed.path = normalizePathEncoding(parsed.path);
          }
          if (parsed.query) {
            parsed.query = normalizeQueryFragmentEncoding(parsed.query);
          }
          if (parsed.fragment) {
            parsed.fragment = normalizeQueryFragmentEncoding(parsed.fragment);
          }
        }
        if (schemeHandler && schemeHandler.parse) {
          schemeHandler.parse(parsed, options);
          if (schemeHandler === SCHEMES.urn && parsed.nid === void 0) {
            malformedSchemeSpecific = true;
          }
        }
      } else {
        parsed.error = parsed.error || "URI can not be parsed.";
      }
      return { parsed, malformedAuthorityOrPort, malformedPercentEncoding, malformedSchemeSpecific, malformedHost, malformedScheme };
    }
    function parse(uri, opts) {
      return parseWithStatus(uri, opts).parsed;
    }
    function normalizeString(uri, opts) {
      return normalizeStringWithStatus(uri, opts).normalized;
    }
    function normalizeStringWithStatus(uri, opts) {
      const { parsed, malformedAuthorityOrPort, malformedPercentEncoding, malformedSchemeSpecific, malformedHost, malformedScheme } = parseWithStatus(uri, opts);
      return {
        normalized: malformedAuthorityOrPort || malformedPercentEncoding || malformedSchemeSpecific || malformedHost || malformedScheme ? uri : serialize(parsed, opts),
        malformedAuthorityOrPort,
        malformedPercentEncoding,
        malformedSchemeSpecific,
        malformedHost,
        malformedScheme
      };
    }
    function normalizeComparableURI(uri, opts) {
      if (typeof uri !== "string" && typeof uri !== "object") {
        return void 0;
      }
      let value;
      try {
        value = typeof uri === "string" ? uri : serialize(uri, opts);
      } catch {
        return void 0;
      }
      const { normalized, malformedAuthorityOrPort, malformedPercentEncoding, malformedSchemeSpecific, malformedHost, malformedScheme } = normalizeStringWithStatus(value, opts);
      return malformedAuthorityOrPort || malformedPercentEncoding || malformedSchemeSpecific || malformedHost || malformedScheme ? void 0 : normalized;
    }
    var fastUri = {
      SCHEMES,
      normalize,
      resolve,
      resolveComponent,
      equal,
      serialize,
      parse
    };
    module.exports = fastUri;
    module.exports.default = fastUri;
    module.exports.fastUri = fastUri;
  }
});

// node_modules/ajv/dist/runtime/uri.js
var require_uri = __commonJS({
  "node_modules/ajv/dist/runtime/uri.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var uri = require_fast_uri();
    uri.code = 'require("ajv/dist/runtime/uri").default';
    exports.default = uri;
  }
});

// node_modules/ajv/dist/core.js
var require_core = __commonJS({
  "node_modules/ajv/dist/core.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    exports.CodeGen = exports.Name = exports.nil = exports.stringify = exports.str = exports._ = exports.KeywordCxt = void 0;
    var validate_1 = require_validate();
    Object.defineProperty(exports, "KeywordCxt", { enumerable: true, get: function() {
      return validate_1.KeywordCxt;
    } });
    var codegen_1 = require_codegen();
    Object.defineProperty(exports, "_", { enumerable: true, get: function() {
      return codegen_1._;
    } });
    Object.defineProperty(exports, "str", { enumerable: true, get: function() {
      return codegen_1.str;
    } });
    Object.defineProperty(exports, "stringify", { enumerable: true, get: function() {
      return codegen_1.stringify;
    } });
    Object.defineProperty(exports, "nil", { enumerable: true, get: function() {
      return codegen_1.nil;
    } });
    Object.defineProperty(exports, "Name", { enumerable: true, get: function() {
      return codegen_1.Name;
    } });
    Object.defineProperty(exports, "CodeGen", { enumerable: true, get: function() {
      return codegen_1.CodeGen;
    } });
    var validation_error_1 = require_validation_error();
    var ref_error_1 = require_ref_error();
    var rules_1 = require_rules();
    var compile_1 = require_compile();
    var codegen_2 = require_codegen();
    var resolve_1 = require_resolve();
    var dataType_1 = require_dataType();
    var util_1 = require_util();
    var $dataRefSchema = require_data();
    var uri_1 = require_uri();
    var defaultRegExp = (str, flags) => new RegExp(str, flags);
    defaultRegExp.code = "new RegExp";
    var META_IGNORE_OPTIONS = ["removeAdditional", "useDefaults", "coerceTypes"];
    var EXT_SCOPE_NAMES = /* @__PURE__ */ new Set([
      "validate",
      "serialize",
      "parse",
      "wrapper",
      "root",
      "schema",
      "keyword",
      "pattern",
      "formats",
      "validate$data",
      "func",
      "obj",
      "Error"
    ]);
    var removedOptions = {
      errorDataPath: "",
      format: "`validateFormats: false` can be used instead.",
      nullable: '"nullable" keyword is supported by default.',
      jsonPointers: "Deprecated jsPropertySyntax can be used instead.",
      extendRefs: "Deprecated ignoreKeywordsWithRef can be used instead.",
      missingRefs: "Pass empty schema with $id that should be ignored to ajv.addSchema.",
      processCode: "Use option `code: {process: (code, schemaEnv: object) => string}`",
      sourceCode: "Use option `code: {source: true}`",
      strictDefaults: "It is default now, see option `strict`.",
      strictKeywords: "It is default now, see option `strict`.",
      uniqueItems: '"uniqueItems" keyword is always validated.',
      unknownFormats: "Disable strict mode or pass `true` to `ajv.addFormat` (or `formats` option).",
      cache: "Map is used as cache, schema object as key.",
      serialize: "Map is used as cache, schema object as key.",
      ajvErrors: "It is default now."
    };
    var deprecatedOptions = {
      ignoreKeywordsWithRef: "",
      jsPropertySyntax: "",
      unicode: '"minLength"/"maxLength" account for unicode characters by default.'
    };
    var MAX_EXPRESSION = 200;
    function requiredOptions(o3) {
      var _a, _b, _c, _d, _e3, _f, _g, _h, _j, _k, _l, _m, _o, _p, _q, _r2, _s, _t2, _u, _v, _w, _x, _y, _z, _0;
      const s3 = o3.strict;
      const _optz = (_a = o3.code) === null || _a === void 0 ? void 0 : _a.optimize;
      const optimize = _optz === true || _optz === void 0 ? 1 : _optz || 0;
      const regExp = (_c = (_b = o3.code) === null || _b === void 0 ? void 0 : _b.regExp) !== null && _c !== void 0 ? _c : defaultRegExp;
      const uriResolver = (_d = o3.uriResolver) !== null && _d !== void 0 ? _d : uri_1.default;
      return {
        strictSchema: (_f = (_e3 = o3.strictSchema) !== null && _e3 !== void 0 ? _e3 : s3) !== null && _f !== void 0 ? _f : true,
        strictNumbers: (_h = (_g = o3.strictNumbers) !== null && _g !== void 0 ? _g : s3) !== null && _h !== void 0 ? _h : true,
        strictTypes: (_k = (_j = o3.strictTypes) !== null && _j !== void 0 ? _j : s3) !== null && _k !== void 0 ? _k : "log",
        strictTuples: (_m = (_l = o3.strictTuples) !== null && _l !== void 0 ? _l : s3) !== null && _m !== void 0 ? _m : "log",
        strictRequired: (_p = (_o = o3.strictRequired) !== null && _o !== void 0 ? _o : s3) !== null && _p !== void 0 ? _p : false,
        code: o3.code ? { ...o3.code, optimize, regExp } : { optimize, regExp },
        loopRequired: (_q = o3.loopRequired) !== null && _q !== void 0 ? _q : MAX_EXPRESSION,
        loopEnum: (_r2 = o3.loopEnum) !== null && _r2 !== void 0 ? _r2 : MAX_EXPRESSION,
        meta: (_s = o3.meta) !== null && _s !== void 0 ? _s : true,
        messages: (_t2 = o3.messages) !== null && _t2 !== void 0 ? _t2 : true,
        inlineRefs: (_u = o3.inlineRefs) !== null && _u !== void 0 ? _u : true,
        schemaId: (_v = o3.schemaId) !== null && _v !== void 0 ? _v : "$id",
        addUsedSchema: (_w = o3.addUsedSchema) !== null && _w !== void 0 ? _w : true,
        validateSchema: (_x = o3.validateSchema) !== null && _x !== void 0 ? _x : true,
        validateFormats: (_y = o3.validateFormats) !== null && _y !== void 0 ? _y : true,
        unicodeRegExp: (_z = o3.unicodeRegExp) !== null && _z !== void 0 ? _z : true,
        int32range: (_0 = o3.int32range) !== null && _0 !== void 0 ? _0 : true,
        uriResolver
      };
    }
    var Ajv = class {
      constructor(opts = {}) {
        this.schemas = {};
        this.refs = {};
        this.formats = /* @__PURE__ */ Object.create(null);
        this._compilations = /* @__PURE__ */ new Set();
        this._loading = {};
        this._cache = /* @__PURE__ */ new Map();
        opts = this.opts = { ...opts, ...requiredOptions(opts) };
        const { es5, lines } = this.opts.code;
        this.scope = new codegen_2.ValueScope({ scope: {}, prefixes: EXT_SCOPE_NAMES, es5, lines });
        this.logger = getLogger(opts.logger);
        const formatOpt = opts.validateFormats;
        opts.validateFormats = false;
        this.RULES = (0, rules_1.getRules)();
        checkOptions.call(this, removedOptions, opts, "NOT SUPPORTED");
        checkOptions.call(this, deprecatedOptions, opts, "DEPRECATED", "warn");
        this._metaOpts = getMetaSchemaOptions.call(this);
        if (opts.formats)
          addInitialFormats.call(this);
        this._addVocabularies();
        this._addDefaultMetaSchema();
        if (opts.keywords)
          addInitialKeywords.call(this, opts.keywords);
        if (typeof opts.meta == "object")
          this.addMetaSchema(opts.meta);
        addInitialSchemas.call(this);
        opts.validateFormats = formatOpt;
      }
      _addVocabularies() {
        this.addKeyword("$async");
      }
      _addDefaultMetaSchema() {
        const { $data, meta, schemaId } = this.opts;
        let _dataRefSchema = $dataRefSchema;
        if (schemaId === "id") {
          _dataRefSchema = { ...$dataRefSchema };
          _dataRefSchema.id = _dataRefSchema.$id;
          delete _dataRefSchema.$id;
        }
        if (meta && $data)
          this.addMetaSchema(_dataRefSchema, _dataRefSchema[schemaId], false);
      }
      defaultMeta() {
        const { meta, schemaId } = this.opts;
        return this.opts.defaultMeta = typeof meta == "object" ? meta[schemaId] || meta : void 0;
      }
      validate(schemaKeyRef, data) {
        let v3;
        if (typeof schemaKeyRef == "string") {
          v3 = this.getSchema(schemaKeyRef);
          if (!v3)
            throw new Error(`no schema with key or ref "${schemaKeyRef}"`);
        } else {
          v3 = this.compile(schemaKeyRef);
        }
        const valid = v3(data);
        if (!("$async" in v3))
          this.errors = v3.errors;
        return valid;
      }
      compile(schema, _meta) {
        const sch = this._addSchema(schema, _meta);
        return sch.validate || this._compileSchemaEnv(sch);
      }
      compileAsync(schema, meta) {
        if (typeof this.opts.loadSchema != "function") {
          throw new Error("options.loadSchema should be a function");
        }
        const { loadSchema } = this.opts;
        return runCompileAsync.call(this, schema, meta);
        async function runCompileAsync(_schema, _meta) {
          await loadMetaSchema.call(this, _schema.$schema);
          const sch = this._addSchema(_schema, _meta);
          return sch.validate || _compileAsync.call(this, sch);
        }
        async function loadMetaSchema($ref) {
          if ($ref && !this.getSchema($ref)) {
            await runCompileAsync.call(this, { $ref }, true);
          }
        }
        async function _compileAsync(sch) {
          try {
            return this._compileSchemaEnv(sch);
          } catch (e) {
            if (!(e instanceof ref_error_1.default))
              throw e;
            checkLoaded.call(this, e);
            await loadMissingSchema.call(this, e.missingSchema);
            return _compileAsync.call(this, sch);
          }
        }
        function checkLoaded({ missingSchema: ref, missingRef }) {
          if (this.refs[ref]) {
            throw new Error(`AnySchema ${ref} is loaded but ${missingRef} cannot be resolved`);
          }
        }
        async function loadMissingSchema(ref) {
          const _schema = await _loadSchema.call(this, ref);
          if (!this.refs[ref])
            await loadMetaSchema.call(this, _schema.$schema);
          if (!this.refs[ref])
            this.addSchema(_schema, ref, meta);
        }
        async function _loadSchema(ref) {
          const p3 = this._loading[ref];
          if (p3)
            return p3;
          try {
            return await (this._loading[ref] = loadSchema(ref));
          } finally {
            delete this._loading[ref];
          }
        }
      }
      // Adds schema to the instance
      addSchema(schema, key, _meta, _validateSchema = this.opts.validateSchema) {
        if (Array.isArray(schema)) {
          for (const sch of schema)
            this.addSchema(sch, void 0, _meta, _validateSchema);
          return this;
        }
        let id;
        if (typeof schema === "object") {
          const { schemaId } = this.opts;
          id = schema[schemaId];
          if (id !== void 0 && typeof id != "string") {
            throw new Error(`schema ${schemaId} must be string`);
          }
        }
        key = (0, resolve_1.normalizeId)(key || id);
        this._checkUnique(key);
        this.schemas[key] = this._addSchema(schema, _meta, key, _validateSchema, true);
        return this;
      }
      // Add schema that will be used to validate other schemas
      // options in META_IGNORE_OPTIONS are alway set to false
      addMetaSchema(schema, key, _validateSchema = this.opts.validateSchema) {
        this.addSchema(schema, key, true, _validateSchema);
        return this;
      }
      //  Validate schema against its meta-schema
      validateSchema(schema, throwOrLogError) {
        if (typeof schema == "boolean")
          return true;
        let $schema;
        $schema = schema.$schema;
        if ($schema !== void 0 && typeof $schema != "string") {
          throw new Error("$schema must be a string");
        }
        $schema = $schema || this.opts.defaultMeta || this.defaultMeta();
        if (!$schema) {
          this.logger.warn("meta-schema not available");
          this.errors = null;
          return true;
        }
        const valid = this.validate($schema, schema);
        if (!valid && throwOrLogError) {
          const message = "schema is invalid: " + this.errorsText();
          if (this.opts.validateSchema === "log")
            this.logger.error(message);
          else
            throw new Error(message);
        }
        return valid;
      }
      // Get compiled schema by `key` or `ref`.
      // (`key` that was passed to `addSchema` or full schema reference - `schema.$id` or resolved id)
      getSchema(keyRef) {
        let sch;
        while (typeof (sch = getSchEnv.call(this, keyRef)) == "string")
          keyRef = sch;
        if (sch === void 0) {
          const { schemaId } = this.opts;
          const root = new compile_1.SchemaEnv({ schema: {}, schemaId });
          sch = compile_1.resolveSchema.call(this, root, keyRef);
          if (!sch)
            return;
          this.refs[keyRef] = sch;
        }
        return sch.validate || this._compileSchemaEnv(sch);
      }
      // Remove cached schema(s).
      // If no parameter is passed all schemas but meta-schemas are removed.
      // If RegExp is passed all schemas with key/id matching pattern but meta-schemas are removed.
      // Even if schema is referenced by other schemas it still can be removed as other schemas have local references.
      removeSchema(schemaKeyRef) {
        if (schemaKeyRef instanceof RegExp) {
          this._removeAllSchemas(this.schemas, schemaKeyRef);
          this._removeAllSchemas(this.refs, schemaKeyRef);
          return this;
        }
        switch (typeof schemaKeyRef) {
          case "undefined":
            this._removeAllSchemas(this.schemas);
            this._removeAllSchemas(this.refs);
            this._cache.clear();
            return this;
          case "string": {
            const sch = getSchEnv.call(this, schemaKeyRef);
            if (typeof sch == "object")
              this._cache.delete(sch.schema);
            delete this.schemas[schemaKeyRef];
            delete this.refs[schemaKeyRef];
            return this;
          }
          case "object": {
            const cacheKey = schemaKeyRef;
            this._cache.delete(cacheKey);
            let id = schemaKeyRef[this.opts.schemaId];
            if (id) {
              id = (0, resolve_1.normalizeId)(id);
              delete this.schemas[id];
              delete this.refs[id];
            }
            return this;
          }
          default:
            throw new Error("ajv.removeSchema: invalid parameter");
        }
      }
      // add "vocabulary" - a collection of keywords
      addVocabulary(definitions) {
        for (const def of definitions)
          this.addKeyword(def);
        return this;
      }
      addKeyword(kwdOrDef, def) {
        let keyword;
        if (typeof kwdOrDef == "string") {
          keyword = kwdOrDef;
          if (typeof def == "object") {
            this.logger.warn("these parameters are deprecated, see docs for addKeyword");
            def.keyword = keyword;
          }
        } else if (typeof kwdOrDef == "object" && def === void 0) {
          def = kwdOrDef;
          keyword = def.keyword;
          if (Array.isArray(keyword) && !keyword.length) {
            throw new Error("addKeywords: keyword must be string or non-empty array");
          }
        } else {
          throw new Error("invalid addKeywords parameters");
        }
        checkKeyword.call(this, keyword, def);
        if (!def) {
          (0, util_1.eachItem)(keyword, (kwd) => addRule.call(this, kwd));
          return this;
        }
        keywordMetaschema.call(this, def);
        const definition = {
          ...def,
          type: (0, dataType_1.getJSONTypes)(def.type),
          schemaType: (0, dataType_1.getJSONTypes)(def.schemaType)
        };
        (0, util_1.eachItem)(keyword, definition.type.length === 0 ? (k5) => addRule.call(this, k5, definition) : (k5) => definition.type.forEach((t) => addRule.call(this, k5, definition, t)));
        return this;
      }
      getKeyword(keyword) {
        const rule = this.RULES.all[keyword];
        return typeof rule == "object" ? rule.definition : !!rule;
      }
      // Remove keyword
      removeKeyword(keyword) {
        const { RULES } = this;
        delete RULES.keywords[keyword];
        delete RULES.all[keyword];
        for (const group of RULES.rules) {
          const i2 = group.rules.findIndex((rule) => rule.keyword === keyword);
          if (i2 >= 0)
            group.rules.splice(i2, 1);
        }
        return this;
      }
      // Add format
      addFormat(name, format) {
        if (typeof format == "string")
          format = new RegExp(format);
        this.formats[name] = format;
        return this;
      }
      errorsText(errors = this.errors, { separator = ", ", dataVar = "data" } = {}) {
        if (!errors || errors.length === 0)
          return "No errors";
        return errors.map((e) => `${dataVar}${e.instancePath} ${e.message}`).reduce((text, msg) => text + separator + msg);
      }
      $dataMetaSchema(metaSchema, keywordsJsonPointers) {
        const rules = this.RULES.all;
        metaSchema = JSON.parse(JSON.stringify(metaSchema));
        for (const jsonPointer of keywordsJsonPointers) {
          const segments = jsonPointer.split("/").slice(1);
          let keywords = metaSchema;
          for (const seg of segments)
            keywords = keywords[seg];
          for (const key in rules) {
            const rule = rules[key];
            if (typeof rule != "object")
              continue;
            const { $data } = rule.definition;
            const schema = keywords[key];
            if ($data && schema)
              keywords[key] = schemaOrData(schema);
          }
        }
        return metaSchema;
      }
      _removeAllSchemas(schemas, regex) {
        for (const keyRef in schemas) {
          const sch = schemas[keyRef];
          if (!regex || regex.test(keyRef)) {
            if (typeof sch == "string") {
              delete schemas[keyRef];
            } else if (sch && !sch.meta) {
              this._cache.delete(sch.schema);
              delete schemas[keyRef];
            }
          }
        }
      }
      _addSchema(schema, meta, baseId, validateSchema = this.opts.validateSchema, addSchema = this.opts.addUsedSchema) {
        let id;
        const { schemaId } = this.opts;
        if (typeof schema == "object") {
          id = schema[schemaId];
        } else {
          if (this.opts.jtd)
            throw new Error("schema must be object");
          else if (typeof schema != "boolean")
            throw new Error("schema must be object or boolean");
        }
        let sch = this._cache.get(schema);
        if (sch !== void 0)
          return sch;
        baseId = (0, resolve_1.normalizeId)(id || baseId);
        const localRefs = resolve_1.getSchemaRefs.call(this, schema, baseId);
        sch = new compile_1.SchemaEnv({ schema, schemaId, meta, baseId, localRefs });
        this._cache.set(sch.schema, sch);
        if (addSchema && !baseId.startsWith("#")) {
          if (baseId)
            this._checkUnique(baseId);
          this.refs[baseId] = sch;
        }
        if (validateSchema)
          this.validateSchema(schema, true);
        return sch;
      }
      _checkUnique(id) {
        if (this.schemas[id] || this.refs[id]) {
          throw new Error(`schema with key or id "${id}" already exists`);
        }
      }
      _compileSchemaEnv(sch) {
        if (sch.meta)
          this._compileMetaSchema(sch);
        else
          compile_1.compileSchema.call(this, sch);
        if (!sch.validate)
          throw new Error("ajv implementation error");
        return sch.validate;
      }
      _compileMetaSchema(sch) {
        const currentOpts = this.opts;
        this.opts = this._metaOpts;
        try {
          compile_1.compileSchema.call(this, sch);
        } finally {
          this.opts = currentOpts;
        }
      }
    };
    Ajv.ValidationError = validation_error_1.default;
    Ajv.MissingRefError = ref_error_1.default;
    exports.default = Ajv;
    function checkOptions(checkOpts, options, msg, log = "error") {
      for (const key in checkOpts) {
        const opt = key;
        if (opt in options)
          this.logger[log](`${msg}: option ${key}. ${checkOpts[opt]}`);
      }
    }
    function getSchEnv(keyRef) {
      keyRef = (0, resolve_1.normalizeId)(keyRef);
      return this.schemas[keyRef] || this.refs[keyRef];
    }
    function addInitialSchemas() {
      const optsSchemas = this.opts.schemas;
      if (!optsSchemas)
        return;
      if (Array.isArray(optsSchemas))
        this.addSchema(optsSchemas);
      else
        for (const key in optsSchemas)
          this.addSchema(optsSchemas[key], key);
    }
    function addInitialFormats() {
      for (const name in this.opts.formats) {
        const format = this.opts.formats[name];
        if (format)
          this.addFormat(name, format);
      }
    }
    function addInitialKeywords(defs) {
      if (Array.isArray(defs)) {
        this.addVocabulary(defs);
        return;
      }
      this.logger.warn("keywords option as map is deprecated, pass array");
      for (const keyword in defs) {
        const def = defs[keyword];
        if (!def.keyword)
          def.keyword = keyword;
        this.addKeyword(def);
      }
    }
    function getMetaSchemaOptions() {
      const metaOpts = { ...this.opts };
      for (const opt of META_IGNORE_OPTIONS)
        delete metaOpts[opt];
      return metaOpts;
    }
    var noLogs = { log() {
    }, warn() {
    }, error() {
    } };
    function getLogger(logger) {
      if (logger === false)
        return noLogs;
      if (logger === void 0)
        return console;
      if (logger.log && logger.warn && logger.error)
        return logger;
      throw new Error("logger must implement log, warn and error methods");
    }
    var KEYWORD_NAME = /^[a-z_$][a-z0-9_$:-]*$/i;
    function checkKeyword(keyword, def) {
      const { RULES } = this;
      (0, util_1.eachItem)(keyword, (kwd) => {
        if (RULES.keywords[kwd])
          throw new Error(`Keyword ${kwd} is already defined`);
        if (!KEYWORD_NAME.test(kwd))
          throw new Error(`Keyword ${kwd} has invalid name`);
      });
      if (!def)
        return;
      if (def.$data && !("code" in def || "validate" in def)) {
        throw new Error('$data keyword must have "code" or "validate" function');
      }
    }
    function addRule(keyword, definition, dataType) {
      var _a;
      const post = definition === null || definition === void 0 ? void 0 : definition.post;
      if (dataType && post)
        throw new Error('keyword with "post" flag cannot have "type"');
      const { RULES } = this;
      let ruleGroup = post ? RULES.post : RULES.rules.find(({ type: t }) => t === dataType);
      if (!ruleGroup) {
        ruleGroup = { type: dataType, rules: [] };
        RULES.rules.push(ruleGroup);
      }
      RULES.keywords[keyword] = true;
      if (!definition)
        return;
      const rule = {
        keyword,
        definition: {
          ...definition,
          type: (0, dataType_1.getJSONTypes)(definition.type),
          schemaType: (0, dataType_1.getJSONTypes)(definition.schemaType)
        }
      };
      if (definition.before)
        addBeforeRule.call(this, ruleGroup, rule, definition.before);
      else
        ruleGroup.rules.push(rule);
      RULES.all[keyword] = rule;
      (_a = definition.implements) === null || _a === void 0 ? void 0 : _a.forEach((kwd) => this.addKeyword(kwd));
    }
    function addBeforeRule(ruleGroup, rule, before) {
      const i2 = ruleGroup.rules.findIndex((_rule) => _rule.keyword === before);
      if (i2 >= 0) {
        ruleGroup.rules.splice(i2, 0, rule);
      } else {
        ruleGroup.rules.push(rule);
        this.logger.warn(`rule ${before} is not defined`);
      }
    }
    function keywordMetaschema(def) {
      let { metaSchema } = def;
      if (metaSchema === void 0)
        return;
      if (def.$data && this.opts.$data)
        metaSchema = schemaOrData(metaSchema);
      def.validateSchema = this.compile(metaSchema, true);
    }
    var $dataRef = {
      $ref: "https://raw.githubusercontent.com/ajv-validator/ajv/master/lib/refs/data.json#"
    };
    function schemaOrData(schema) {
      return { anyOf: [schema, $dataRef] };
    }
  }
});

// node_modules/ajv/dist/vocabularies/core/id.js
var require_id = __commonJS({
  "node_modules/ajv/dist/vocabularies/core/id.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var def = {
      keyword: "id",
      code() {
        throw new Error('NOT SUPPORTED: keyword "id", use "$id" for schema ID');
      }
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/core/ref.js
var require_ref = __commonJS({
  "node_modules/ajv/dist/vocabularies/core/ref.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    exports.callRef = exports.getValidate = void 0;
    var ref_error_1 = require_ref_error();
    var code_1 = require_code2();
    var codegen_1 = require_codegen();
    var names_1 = require_names();
    var compile_1 = require_compile();
    var util_1 = require_util();
    var def = {
      keyword: "$ref",
      schemaType: "string",
      code(cxt) {
        const { gen, schema: $ref, it: it2 } = cxt;
        const { baseId, schemaEnv: env, validateName, opts, self } = it2;
        const { root } = env;
        if (($ref === "#" || $ref === "#/") && baseId === root.baseId)
          return callRootRef();
        const schOrEnv = compile_1.resolveRef.call(self, root, baseId, $ref);
        if (schOrEnv === void 0)
          throw new ref_error_1.default(it2.opts.uriResolver, baseId, $ref);
        if (schOrEnv instanceof compile_1.SchemaEnv)
          return callValidate(schOrEnv);
        return inlineRefSchema(schOrEnv);
        function callRootRef() {
          if (env === root)
            return callRef(cxt, validateName, env, env.$async);
          const rootName = gen.scopeValue("root", { ref: root });
          return callRef(cxt, (0, codegen_1._)`${rootName}.validate`, root, root.$async);
        }
        function callValidate(sch) {
          const v3 = getValidate(cxt, sch);
          callRef(cxt, v3, sch, sch.$async);
        }
        function inlineRefSchema(sch) {
          const schName = gen.scopeValue("schema", opts.code.source === true ? { ref: sch, code: (0, codegen_1.stringify)(sch) } : { ref: sch });
          const valid = gen.name("valid");
          const schCxt = cxt.subschema({
            schema: sch,
            dataTypes: [],
            schemaPath: codegen_1.nil,
            topSchemaRef: schName,
            errSchemaPath: $ref
          }, valid);
          cxt.mergeEvaluated(schCxt);
          cxt.ok(valid);
        }
      }
    };
    function getValidate(cxt, sch) {
      const { gen } = cxt;
      return sch.validate ? gen.scopeValue("validate", { ref: sch.validate }) : (0, codegen_1._)`${gen.scopeValue("wrapper", { ref: sch })}.validate`;
    }
    exports.getValidate = getValidate;
    function callRef(cxt, v3, sch, $async) {
      const { gen, it: it2 } = cxt;
      const { allErrors, schemaEnv: env, opts } = it2;
      const passCxt = opts.passContext ? names_1.default.this : codegen_1.nil;
      if ($async)
        callAsyncRef();
      else
        callSyncRef();
      function callAsyncRef() {
        if (!env.$async)
          throw new Error("async schema referenced by sync schema");
        const valid = gen.let("valid");
        gen.try(() => {
          gen.code((0, codegen_1._)`await ${(0, code_1.callValidateCode)(cxt, v3, passCxt)}`);
          addEvaluatedFrom(v3);
          if (!allErrors)
            gen.assign(valid, true);
        }, (e) => {
          gen.if((0, codegen_1._)`!(${e} instanceof ${it2.ValidationError})`, () => gen.throw(e));
          addErrorsFrom(e);
          if (!allErrors)
            gen.assign(valid, false);
        });
        cxt.ok(valid);
      }
      function callSyncRef() {
        cxt.result((0, code_1.callValidateCode)(cxt, v3, passCxt), () => addEvaluatedFrom(v3), () => addErrorsFrom(v3));
      }
      function addErrorsFrom(source) {
        const errs = (0, codegen_1._)`${source}.errors`;
        gen.assign(names_1.default.vErrors, (0, codegen_1._)`${names_1.default.vErrors} === null ? ${errs} : ${names_1.default.vErrors}.concat(${errs})`);
        gen.assign(names_1.default.errors, (0, codegen_1._)`${names_1.default.vErrors}.length`);
      }
      function addEvaluatedFrom(source) {
        var _a;
        if (!it2.opts.unevaluated)
          return;
        const schEvaluated = (_a = sch === null || sch === void 0 ? void 0 : sch.validate) === null || _a === void 0 ? void 0 : _a.evaluated;
        if (it2.props !== true) {
          if (schEvaluated && !schEvaluated.dynamicProps) {
            if (schEvaluated.props !== void 0) {
              it2.props = util_1.mergeEvaluated.props(gen, schEvaluated.props, it2.props);
            }
          } else {
            const props = gen.var("props", (0, codegen_1._)`${source}.evaluated.props`);
            it2.props = util_1.mergeEvaluated.props(gen, props, it2.props, codegen_1.Name);
          }
        }
        if (it2.items !== true) {
          if (schEvaluated && !schEvaluated.dynamicItems) {
            if (schEvaluated.items !== void 0) {
              it2.items = util_1.mergeEvaluated.items(gen, schEvaluated.items, it2.items);
            }
          } else {
            const items = gen.var("items", (0, codegen_1._)`${source}.evaluated.items`);
            it2.items = util_1.mergeEvaluated.items(gen, items, it2.items, codegen_1.Name);
          }
        }
      }
    }
    exports.callRef = callRef;
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/core/index.js
var require_core2 = __commonJS({
  "node_modules/ajv/dist/vocabularies/core/index.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var id_1 = require_id();
    var ref_1 = require_ref();
    var core = [
      "$schema",
      "$id",
      "$defs",
      "$vocabulary",
      { keyword: "$comment" },
      "definitions",
      id_1.default,
      ref_1.default
    ];
    exports.default = core;
  }
});

// node_modules/ajv/dist/vocabularies/validation/limitNumber.js
var require_limitNumber = __commonJS({
  "node_modules/ajv/dist/vocabularies/validation/limitNumber.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var codegen_1 = require_codegen();
    var ops = codegen_1.operators;
    var KWDs = {
      maximum: { okStr: "<=", ok: ops.LTE, fail: ops.GT },
      minimum: { okStr: ">=", ok: ops.GTE, fail: ops.LT },
      exclusiveMaximum: { okStr: "<", ok: ops.LT, fail: ops.GTE },
      exclusiveMinimum: { okStr: ">", ok: ops.GT, fail: ops.LTE }
    };
    var error = {
      message: ({ keyword, schemaCode }) => (0, codegen_1.str)`must be ${KWDs[keyword].okStr} ${schemaCode}`,
      params: ({ keyword, schemaCode }) => (0, codegen_1._)`{comparison: ${KWDs[keyword].okStr}, limit: ${schemaCode}}`
    };
    var def = {
      keyword: Object.keys(KWDs),
      type: "number",
      schemaType: "number",
      $data: true,
      error,
      code(cxt) {
        const { keyword, data, schemaCode } = cxt;
        cxt.fail$data((0, codegen_1._)`${data} ${KWDs[keyword].fail} ${schemaCode} || isNaN(${data})`);
      }
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/validation/multipleOf.js
var require_multipleOf = __commonJS({
  "node_modules/ajv/dist/vocabularies/validation/multipleOf.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var codegen_1 = require_codegen();
    var error = {
      message: ({ schemaCode }) => (0, codegen_1.str)`must be multiple of ${schemaCode}`,
      params: ({ schemaCode }) => (0, codegen_1._)`{multipleOf: ${schemaCode}}`
    };
    var def = {
      keyword: "multipleOf",
      type: "number",
      schemaType: "number",
      $data: true,
      error,
      code(cxt) {
        const { gen, data, schemaCode, it: it2 } = cxt;
        const prec = it2.opts.multipleOfPrecision;
        const res = gen.let("res");
        const invalid = prec ? (0, codegen_1._)`Math.abs(Math.round(${res}) - ${res}) > 1e-${prec}` : (0, codegen_1._)`${res} !== parseInt(${res})`;
        cxt.fail$data((0, codegen_1._)`(${schemaCode} === 0 || (${res} = ${data}/${schemaCode}, ${invalid}))`);
      }
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/runtime/ucs2length.js
var require_ucs2length = __commonJS({
  "node_modules/ajv/dist/runtime/ucs2length.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    function ucs2length(str) {
      const len = str.length;
      let length = 0;
      let pos = 0;
      let value;
      while (pos < len) {
        length++;
        value = str.charCodeAt(pos++);
        if (value >= 55296 && value <= 56319 && pos < len) {
          value = str.charCodeAt(pos);
          if ((value & 64512) === 56320)
            pos++;
        }
      }
      return length;
    }
    exports.default = ucs2length;
    ucs2length.code = 'require("ajv/dist/runtime/ucs2length").default';
  }
});

// node_modules/ajv/dist/vocabularies/validation/limitLength.js
var require_limitLength = __commonJS({
  "node_modules/ajv/dist/vocabularies/validation/limitLength.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var codegen_1 = require_codegen();
    var util_1 = require_util();
    var ucs2length_1 = require_ucs2length();
    var error = {
      message({ keyword, schemaCode }) {
        const comp = keyword === "maxLength" ? "more" : "fewer";
        return (0, codegen_1.str)`must NOT have ${comp} than ${schemaCode} characters`;
      },
      params: ({ schemaCode }) => (0, codegen_1._)`{limit: ${schemaCode}}`
    };
    var def = {
      keyword: ["maxLength", "minLength"],
      type: "string",
      schemaType: "number",
      $data: true,
      error,
      code(cxt) {
        const { keyword, data, schemaCode, it: it2 } = cxt;
        const op = keyword === "maxLength" ? codegen_1.operators.GT : codegen_1.operators.LT;
        const len = it2.opts.unicode === false ? (0, codegen_1._)`${data}.length` : (0, codegen_1._)`${(0, util_1.useFunc)(cxt.gen, ucs2length_1.default)}(${data})`;
        cxt.fail$data((0, codegen_1._)`${len} ${op} ${schemaCode}`);
      }
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/validation/pattern.js
var require_pattern = __commonJS({
  "node_modules/ajv/dist/vocabularies/validation/pattern.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var code_1 = require_code2();
    var util_1 = require_util();
    var codegen_1 = require_codegen();
    var error = {
      message: ({ schemaCode }) => (0, codegen_1.str)`must match pattern "${schemaCode}"`,
      params: ({ schemaCode }) => (0, codegen_1._)`{pattern: ${schemaCode}}`
    };
    var def = {
      keyword: "pattern",
      type: "string",
      schemaType: "string",
      $data: true,
      error,
      code(cxt) {
        const { gen, data, $data, schema, schemaCode, it: it2 } = cxt;
        const u3 = it2.opts.unicodeRegExp ? "u" : "";
        if ($data) {
          const { regExp } = it2.opts.code;
          const regExpCode = regExp.code === "new RegExp" ? (0, codegen_1._)`new RegExp` : (0, util_1.useFunc)(gen, regExp);
          const valid = gen.let("valid");
          gen.try(() => gen.assign(valid, (0, codegen_1._)`${regExpCode}(${schemaCode}, ${u3}).test(${data})`), () => gen.assign(valid, false));
          cxt.fail$data((0, codegen_1._)`!${valid}`);
        } else {
          const regExp = (0, code_1.usePattern)(cxt, schema);
          cxt.fail$data((0, codegen_1._)`!${regExp}.test(${data})`);
        }
      }
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/validation/limitProperties.js
var require_limitProperties = __commonJS({
  "node_modules/ajv/dist/vocabularies/validation/limitProperties.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var codegen_1 = require_codegen();
    var error = {
      message({ keyword, schemaCode }) {
        const comp = keyword === "maxProperties" ? "more" : "fewer";
        return (0, codegen_1.str)`must NOT have ${comp} than ${schemaCode} properties`;
      },
      params: ({ schemaCode }) => (0, codegen_1._)`{limit: ${schemaCode}}`
    };
    var def = {
      keyword: ["maxProperties", "minProperties"],
      type: "object",
      schemaType: "number",
      $data: true,
      error,
      code(cxt) {
        const { keyword, data, schemaCode } = cxt;
        const op = keyword === "maxProperties" ? codegen_1.operators.GT : codegen_1.operators.LT;
        cxt.fail$data((0, codegen_1._)`Object.keys(${data}).length ${op} ${schemaCode}`);
      }
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/validation/required.js
var require_required = __commonJS({
  "node_modules/ajv/dist/vocabularies/validation/required.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var code_1 = require_code2();
    var codegen_1 = require_codegen();
    var util_1 = require_util();
    var error = {
      message: ({ params: { missingProperty } }) => (0, codegen_1.str)`must have required property '${missingProperty}'`,
      params: ({ params: { missingProperty } }) => (0, codegen_1._)`{missingProperty: ${missingProperty}}`
    };
    var def = {
      keyword: "required",
      type: "object",
      schemaType: "array",
      $data: true,
      error,
      code(cxt) {
        const { gen, schema, schemaCode, data, $data, it: it2 } = cxt;
        const { opts } = it2;
        if (!$data && schema.length === 0)
          return;
        const useLoop = schema.length >= opts.loopRequired;
        if (it2.allErrors)
          allErrorsMode();
        else
          exitOnErrorMode();
        if (opts.strictRequired) {
          const props = cxt.parentSchema.properties;
          const { definedProperties } = cxt.it;
          for (const requiredKey of schema) {
            if ((props === null || props === void 0 ? void 0 : props[requiredKey]) === void 0 && !definedProperties.has(requiredKey)) {
              const schemaPath = it2.schemaEnv.baseId + it2.errSchemaPath;
              const msg = `required property "${requiredKey}" is not defined at "${schemaPath}" (strictRequired)`;
              (0, util_1.checkStrictMode)(it2, msg, it2.opts.strictRequired);
            }
          }
        }
        function allErrorsMode() {
          if (useLoop || $data) {
            cxt.block$data(codegen_1.nil, loopAllRequired);
          } else {
            for (const prop of schema) {
              (0, code_1.checkReportMissingProp)(cxt, prop);
            }
          }
        }
        function exitOnErrorMode() {
          const missing = gen.let("missing");
          if (useLoop || $data) {
            const valid = gen.let("valid", true);
            cxt.block$data(valid, () => loopUntilMissing(missing, valid));
            cxt.ok(valid);
          } else {
            gen.if((0, code_1.checkMissingProp)(cxt, schema, missing));
            (0, code_1.reportMissingProp)(cxt, missing);
            gen.else();
          }
        }
        function loopAllRequired() {
          gen.forOf("prop", schemaCode, (prop) => {
            cxt.setParams({ missingProperty: prop });
            gen.if((0, code_1.noPropertyInData)(gen, data, prop, opts.ownProperties), () => cxt.error());
          });
        }
        function loopUntilMissing(missing, valid) {
          cxt.setParams({ missingProperty: missing });
          gen.forOf(missing, schemaCode, () => {
            gen.assign(valid, (0, code_1.propertyInData)(gen, data, missing, opts.ownProperties));
            gen.if((0, codegen_1.not)(valid), () => {
              cxt.error();
              gen.break();
            });
          }, codegen_1.nil);
        }
      }
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/validation/limitItems.js
var require_limitItems = __commonJS({
  "node_modules/ajv/dist/vocabularies/validation/limitItems.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var codegen_1 = require_codegen();
    var error = {
      message({ keyword, schemaCode }) {
        const comp = keyword === "maxItems" ? "more" : "fewer";
        return (0, codegen_1.str)`must NOT have ${comp} than ${schemaCode} items`;
      },
      params: ({ schemaCode }) => (0, codegen_1._)`{limit: ${schemaCode}}`
    };
    var def = {
      keyword: ["maxItems", "minItems"],
      type: "array",
      schemaType: "number",
      $data: true,
      error,
      code(cxt) {
        const { keyword, data, schemaCode } = cxt;
        const op = keyword === "maxItems" ? codegen_1.operators.GT : codegen_1.operators.LT;
        cxt.fail$data((0, codegen_1._)`${data}.length ${op} ${schemaCode}`);
      }
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/runtime/equal.js
var require_equal = __commonJS({
  "node_modules/ajv/dist/runtime/equal.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var equal = require_fast_deep_equal();
    equal.code = 'require("ajv/dist/runtime/equal").default';
    exports.default = equal;
  }
});

// node_modules/ajv/dist/vocabularies/validation/uniqueItems.js
var require_uniqueItems = __commonJS({
  "node_modules/ajv/dist/vocabularies/validation/uniqueItems.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var dataType_1 = require_dataType();
    var codegen_1 = require_codegen();
    var util_1 = require_util();
    var equal_1 = require_equal();
    var error = {
      message: ({ params: { i: i2, j: j4 } }) => (0, codegen_1.str)`must NOT have duplicate items (items ## ${j4} and ${i2} are identical)`,
      params: ({ params: { i: i2, j: j4 } }) => (0, codegen_1._)`{i: ${i2}, j: ${j4}}`
    };
    var def = {
      keyword: "uniqueItems",
      type: "array",
      schemaType: "boolean",
      $data: true,
      error,
      code(cxt) {
        const { gen, data, $data, schema, parentSchema, schemaCode, it: it2 } = cxt;
        if (!$data && !schema)
          return;
        const valid = gen.let("valid");
        const itemTypes = parentSchema.items ? (0, dataType_1.getSchemaTypes)(parentSchema.items) : [];
        cxt.block$data(valid, validateUniqueItems, (0, codegen_1._)`${schemaCode} === false`);
        cxt.ok(valid);
        function validateUniqueItems() {
          const i2 = gen.let("i", (0, codegen_1._)`${data}.length`);
          const j4 = gen.let("j");
          cxt.setParams({ i: i2, j: j4 });
          gen.assign(valid, true);
          gen.if((0, codegen_1._)`${i2} > 1`, () => (canOptimize() ? loopN : loopN2)(i2, j4));
        }
        function canOptimize() {
          return itemTypes.length > 0 && !itemTypes.some((t) => t === "object" || t === "array");
        }
        function loopN(i2, j4) {
          const item = gen.name("item");
          const wrongType = (0, dataType_1.checkDataTypes)(itemTypes, item, it2.opts.strictNumbers, dataType_1.DataType.Wrong);
          const indices = gen.const("indices", (0, codegen_1._)`{}`);
          gen.for((0, codegen_1._)`;${i2}--;`, () => {
            gen.let(item, (0, codegen_1._)`${data}[${i2}]`);
            gen.if(wrongType, (0, codegen_1._)`continue`);
            if (itemTypes.length > 1)
              gen.if((0, codegen_1._)`typeof ${item} == "string"`, (0, codegen_1._)`${item} += "_"`);
            gen.if((0, codegen_1._)`typeof ${indices}[${item}] == "number"`, () => {
              gen.assign(j4, (0, codegen_1._)`${indices}[${item}]`);
              cxt.error();
              gen.assign(valid, false).break();
            }).code((0, codegen_1._)`${indices}[${item}] = ${i2}`);
          });
        }
        function loopN2(i2, j4) {
          const eql = (0, util_1.useFunc)(gen, equal_1.default);
          const outer = gen.name("outer");
          gen.label(outer).for((0, codegen_1._)`;${i2}--;`, () => gen.for((0, codegen_1._)`${j4} = ${i2}; ${j4}--;`, () => gen.if((0, codegen_1._)`${eql}(${data}[${i2}], ${data}[${j4}])`, () => {
            cxt.error();
            gen.assign(valid, false).break(outer);
          })));
        }
      }
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/validation/const.js
var require_const = __commonJS({
  "node_modules/ajv/dist/vocabularies/validation/const.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var codegen_1 = require_codegen();
    var util_1 = require_util();
    var equal_1 = require_equal();
    var error = {
      message: "must be equal to constant",
      params: ({ schemaCode }) => (0, codegen_1._)`{allowedValue: ${schemaCode}}`
    };
    var def = {
      keyword: "const",
      $data: true,
      error,
      code(cxt) {
        const { gen, data, $data, schemaCode, schema } = cxt;
        if ($data || schema && typeof schema == "object") {
          cxt.fail$data((0, codegen_1._)`!${(0, util_1.useFunc)(gen, equal_1.default)}(${data}, ${schemaCode})`);
        } else {
          cxt.fail((0, codegen_1._)`${schema} !== ${data}`);
        }
      }
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/validation/enum.js
var require_enum = __commonJS({
  "node_modules/ajv/dist/vocabularies/validation/enum.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var codegen_1 = require_codegen();
    var util_1 = require_util();
    var equal_1 = require_equal();
    var error = {
      message: "must be equal to one of the allowed values",
      params: ({ schemaCode }) => (0, codegen_1._)`{allowedValues: ${schemaCode}}`
    };
    var def = {
      keyword: "enum",
      schemaType: "array",
      $data: true,
      error,
      code(cxt) {
        const { gen, data, $data, schema, schemaCode, it: it2 } = cxt;
        if (!$data && schema.length === 0)
          throw new Error("enum must have non-empty array");
        const useLoop = schema.length >= it2.opts.loopEnum;
        let eql;
        const getEql = () => eql !== null && eql !== void 0 ? eql : eql = (0, util_1.useFunc)(gen, equal_1.default);
        let valid;
        if (useLoop || $data) {
          valid = gen.let("valid");
          cxt.block$data(valid, loopEnum);
        } else {
          if (!Array.isArray(schema))
            throw new Error("ajv implementation error");
          const vSchema = gen.const("vSchema", schemaCode);
          valid = (0, codegen_1.or)(...schema.map((_x, i2) => equalCode(vSchema, i2)));
        }
        cxt.pass(valid);
        function loopEnum() {
          gen.assign(valid, false);
          gen.forOf("v", schemaCode, (v3) => gen.if((0, codegen_1._)`${getEql()}(${data}, ${v3})`, () => gen.assign(valid, true).break()));
        }
        function equalCode(vSchema, i2) {
          const sch = schema[i2];
          return typeof sch === "object" && sch !== null ? (0, codegen_1._)`${getEql()}(${data}, ${vSchema}[${i2}])` : (0, codegen_1._)`${data} === ${sch}`;
        }
      }
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/validation/index.js
var require_validation = __commonJS({
  "node_modules/ajv/dist/vocabularies/validation/index.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var limitNumber_1 = require_limitNumber();
    var multipleOf_1 = require_multipleOf();
    var limitLength_1 = require_limitLength();
    var pattern_1 = require_pattern();
    var limitProperties_1 = require_limitProperties();
    var required_1 = require_required();
    var limitItems_1 = require_limitItems();
    var uniqueItems_1 = require_uniqueItems();
    var const_1 = require_const();
    var enum_1 = require_enum();
    var validation = [
      // number
      limitNumber_1.default,
      multipleOf_1.default,
      // string
      limitLength_1.default,
      pattern_1.default,
      // object
      limitProperties_1.default,
      required_1.default,
      // array
      limitItems_1.default,
      uniqueItems_1.default,
      // any
      { keyword: "type", schemaType: ["string", "array"] },
      { keyword: "nullable", schemaType: "boolean" },
      const_1.default,
      enum_1.default
    ];
    exports.default = validation;
  }
});

// node_modules/ajv/dist/vocabularies/applicator/additionalItems.js
var require_additionalItems = __commonJS({
  "node_modules/ajv/dist/vocabularies/applicator/additionalItems.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    exports.validateAdditionalItems = void 0;
    var codegen_1 = require_codegen();
    var util_1 = require_util();
    var error = {
      message: ({ params: { len } }) => (0, codegen_1.str)`must NOT have more than ${len} items`,
      params: ({ params: { len } }) => (0, codegen_1._)`{limit: ${len}}`
    };
    var def = {
      keyword: "additionalItems",
      type: "array",
      schemaType: ["boolean", "object"],
      before: "uniqueItems",
      error,
      code(cxt) {
        const { parentSchema, it: it2 } = cxt;
        const { items } = parentSchema;
        if (!Array.isArray(items)) {
          (0, util_1.checkStrictMode)(it2, '"additionalItems" is ignored when "items" is not an array of schemas');
          return;
        }
        validateAdditionalItems(cxt, items);
      }
    };
    function validateAdditionalItems(cxt, items) {
      const { gen, schema, data, keyword, it: it2 } = cxt;
      it2.items = true;
      const len = gen.const("len", (0, codegen_1._)`${data}.length`);
      if (schema === false) {
        cxt.setParams({ len: items.length });
        cxt.pass((0, codegen_1._)`${len} <= ${items.length}`);
      } else if (typeof schema == "object" && !(0, util_1.alwaysValidSchema)(it2, schema)) {
        const valid = gen.var("valid", (0, codegen_1._)`${len} <= ${items.length}`);
        gen.if((0, codegen_1.not)(valid), () => validateItems(valid));
        cxt.ok(valid);
      }
      function validateItems(valid) {
        gen.forRange("i", items.length, len, (i2) => {
          cxt.subschema({ keyword, dataProp: i2, dataPropType: util_1.Type.Num }, valid);
          if (!it2.allErrors)
            gen.if((0, codegen_1.not)(valid), () => gen.break());
        });
      }
    }
    exports.validateAdditionalItems = validateAdditionalItems;
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/applicator/items.js
var require_items = __commonJS({
  "node_modules/ajv/dist/vocabularies/applicator/items.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    exports.validateTuple = void 0;
    var codegen_1 = require_codegen();
    var util_1 = require_util();
    var code_1 = require_code2();
    var def = {
      keyword: "items",
      type: "array",
      schemaType: ["object", "array", "boolean"],
      before: "uniqueItems",
      code(cxt) {
        const { schema, it: it2 } = cxt;
        if (Array.isArray(schema))
          return validateTuple(cxt, "additionalItems", schema);
        it2.items = true;
        if ((0, util_1.alwaysValidSchema)(it2, schema))
          return;
        cxt.ok((0, code_1.validateArray)(cxt));
      }
    };
    function validateTuple(cxt, extraItems, schArr = cxt.schema) {
      const { gen, parentSchema, data, keyword, it: it2 } = cxt;
      checkStrictTuple(parentSchema);
      if (it2.opts.unevaluated && schArr.length && it2.items !== true) {
        it2.items = util_1.mergeEvaluated.items(gen, schArr.length, it2.items);
      }
      const valid = gen.name("valid");
      const len = gen.const("len", (0, codegen_1._)`${data}.length`);
      schArr.forEach((sch, i2) => {
        if ((0, util_1.alwaysValidSchema)(it2, sch))
          return;
        gen.if((0, codegen_1._)`${len} > ${i2}`, () => cxt.subschema({
          keyword,
          schemaProp: i2,
          dataProp: i2
        }, valid));
        cxt.ok(valid);
      });
      function checkStrictTuple(sch) {
        const { opts, errSchemaPath } = it2;
        const l3 = schArr.length;
        const fullTuple = l3 === sch.minItems && (l3 === sch.maxItems || sch[extraItems] === false);
        if (opts.strictTuples && !fullTuple) {
          const msg = `"${keyword}" is ${l3}-tuple, but minItems or maxItems/${extraItems} are not specified or different at path "${errSchemaPath}"`;
          (0, util_1.checkStrictMode)(it2, msg, opts.strictTuples);
        }
      }
    }
    exports.validateTuple = validateTuple;
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/applicator/prefixItems.js
var require_prefixItems = __commonJS({
  "node_modules/ajv/dist/vocabularies/applicator/prefixItems.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var items_1 = require_items();
    var def = {
      keyword: "prefixItems",
      type: "array",
      schemaType: ["array"],
      before: "uniqueItems",
      code: (cxt) => (0, items_1.validateTuple)(cxt, "items")
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/applicator/items2020.js
var require_items2020 = __commonJS({
  "node_modules/ajv/dist/vocabularies/applicator/items2020.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var codegen_1 = require_codegen();
    var util_1 = require_util();
    var code_1 = require_code2();
    var additionalItems_1 = require_additionalItems();
    var error = {
      message: ({ params: { len } }) => (0, codegen_1.str)`must NOT have more than ${len} items`,
      params: ({ params: { len } }) => (0, codegen_1._)`{limit: ${len}}`
    };
    var def = {
      keyword: "items",
      type: "array",
      schemaType: ["object", "boolean"],
      before: "uniqueItems",
      error,
      code(cxt) {
        const { schema, parentSchema, it: it2 } = cxt;
        const { prefixItems } = parentSchema;
        it2.items = true;
        if ((0, util_1.alwaysValidSchema)(it2, schema))
          return;
        if (prefixItems)
          (0, additionalItems_1.validateAdditionalItems)(cxt, prefixItems);
        else
          cxt.ok((0, code_1.validateArray)(cxt));
      }
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/applicator/contains.js
var require_contains = __commonJS({
  "node_modules/ajv/dist/vocabularies/applicator/contains.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var codegen_1 = require_codegen();
    var util_1 = require_util();
    var error = {
      message: ({ params: { min, max } }) => max === void 0 ? (0, codegen_1.str)`must contain at least ${min} valid item(s)` : (0, codegen_1.str)`must contain at least ${min} and no more than ${max} valid item(s)`,
      params: ({ params: { min, max } }) => max === void 0 ? (0, codegen_1._)`{minContains: ${min}}` : (0, codegen_1._)`{minContains: ${min}, maxContains: ${max}}`
    };
    var def = {
      keyword: "contains",
      type: "array",
      schemaType: ["object", "boolean"],
      before: "uniqueItems",
      trackErrors: true,
      error,
      code(cxt) {
        const { gen, schema, parentSchema, data, it: it2 } = cxt;
        let min;
        let max;
        const { minContains, maxContains } = parentSchema;
        if (it2.opts.next) {
          min = minContains === void 0 ? 1 : minContains;
          max = maxContains;
        } else {
          min = 1;
        }
        const len = gen.const("len", (0, codegen_1._)`${data}.length`);
        cxt.setParams({ min, max });
        if (max === void 0 && min === 0) {
          (0, util_1.checkStrictMode)(it2, `"minContains" == 0 without "maxContains": "contains" keyword ignored`);
          return;
        }
        if (max !== void 0 && min > max) {
          (0, util_1.checkStrictMode)(it2, `"minContains" > "maxContains" is always invalid`);
          cxt.fail();
          return;
        }
        if ((0, util_1.alwaysValidSchema)(it2, schema)) {
          let cond = (0, codegen_1._)`${len} >= ${min}`;
          if (max !== void 0)
            cond = (0, codegen_1._)`${cond} && ${len} <= ${max}`;
          cxt.pass(cond);
          return;
        }
        it2.items = true;
        const valid = gen.name("valid");
        if (max === void 0 && min === 1) {
          validateItems(valid, () => gen.if(valid, () => gen.break()));
        } else if (min === 0) {
          gen.let(valid, true);
          if (max !== void 0)
            gen.if((0, codegen_1._)`${data}.length > 0`, validateItemsWithCount);
        } else {
          gen.let(valid, false);
          validateItemsWithCount();
        }
        cxt.result(valid, () => cxt.reset());
        function validateItemsWithCount() {
          const schValid = gen.name("_valid");
          const count = gen.let("count", 0);
          validateItems(schValid, () => gen.if(schValid, () => checkLimits(count)));
        }
        function validateItems(_valid, block) {
          gen.forRange("i", 0, len, (i2) => {
            cxt.subschema({
              keyword: "contains",
              dataProp: i2,
              dataPropType: util_1.Type.Num,
              compositeRule: true
            }, _valid);
            block();
          });
        }
        function checkLimits(count) {
          gen.code((0, codegen_1._)`${count}++`);
          if (max === void 0) {
            gen.if((0, codegen_1._)`${count} >= ${min}`, () => gen.assign(valid, true).break());
          } else {
            gen.if((0, codegen_1._)`${count} > ${max}`, () => gen.assign(valid, false).break());
            if (min === 1)
              gen.assign(valid, true);
            else
              gen.if((0, codegen_1._)`${count} >= ${min}`, () => gen.assign(valid, true));
          }
        }
      }
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/applicator/dependencies.js
var require_dependencies = __commonJS({
  "node_modules/ajv/dist/vocabularies/applicator/dependencies.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    exports.validateSchemaDeps = exports.validatePropertyDeps = exports.error = void 0;
    var codegen_1 = require_codegen();
    var util_1 = require_util();
    var code_1 = require_code2();
    exports.error = {
      message: ({ params: { property, depsCount, deps } }) => {
        const property_ies = depsCount === 1 ? "property" : "properties";
        return (0, codegen_1.str)`must have ${property_ies} ${deps} when property ${property} is present`;
      },
      params: ({ params: { property, depsCount, deps, missingProperty } }) => (0, codegen_1._)`{property: ${property},
    missingProperty: ${missingProperty},
    depsCount: ${depsCount},
    deps: ${deps}}`
      // TODO change to reference
    };
    var def = {
      keyword: "dependencies",
      type: "object",
      schemaType: "object",
      error: exports.error,
      code(cxt) {
        const [propDeps, schDeps] = splitDependencies(cxt);
        validatePropertyDeps(cxt, propDeps);
        validateSchemaDeps(cxt, schDeps);
      }
    };
    function splitDependencies({ schema }) {
      const propertyDeps = {};
      const schemaDeps = {};
      for (const key in schema) {
        if (key === "__proto__")
          continue;
        const deps = Array.isArray(schema[key]) ? propertyDeps : schemaDeps;
        deps[key] = schema[key];
      }
      return [propertyDeps, schemaDeps];
    }
    function validatePropertyDeps(cxt, propertyDeps = cxt.schema) {
      const { gen, data, it: it2 } = cxt;
      if (Object.keys(propertyDeps).length === 0)
        return;
      const missing = gen.let("missing");
      for (const prop in propertyDeps) {
        const deps = propertyDeps[prop];
        if (deps.length === 0)
          continue;
        const hasProperty = (0, code_1.propertyInData)(gen, data, prop, it2.opts.ownProperties);
        cxt.setParams({
          property: prop,
          depsCount: deps.length,
          deps: deps.join(", ")
        });
        if (it2.allErrors) {
          gen.if(hasProperty, () => {
            for (const depProp of deps) {
              (0, code_1.checkReportMissingProp)(cxt, depProp);
            }
          });
        } else {
          gen.if((0, codegen_1._)`${hasProperty} && (${(0, code_1.checkMissingProp)(cxt, deps, missing)})`);
          (0, code_1.reportMissingProp)(cxt, missing);
          gen.else();
        }
      }
    }
    exports.validatePropertyDeps = validatePropertyDeps;
    function validateSchemaDeps(cxt, schemaDeps = cxt.schema) {
      const { gen, data, keyword, it: it2 } = cxt;
      const valid = gen.name("valid");
      for (const prop in schemaDeps) {
        if ((0, util_1.alwaysValidSchema)(it2, schemaDeps[prop]))
          continue;
        gen.if(
          (0, code_1.propertyInData)(gen, data, prop, it2.opts.ownProperties),
          () => {
            const schCxt = cxt.subschema({ keyword, schemaProp: prop }, valid);
            cxt.mergeValidEvaluated(schCxt, valid);
          },
          () => gen.var(valid, true)
          // TODO var
        );
        cxt.ok(valid);
      }
    }
    exports.validateSchemaDeps = validateSchemaDeps;
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/applicator/propertyNames.js
var require_propertyNames = __commonJS({
  "node_modules/ajv/dist/vocabularies/applicator/propertyNames.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var codegen_1 = require_codegen();
    var util_1 = require_util();
    var error = {
      message: "property name must be valid",
      params: ({ params }) => (0, codegen_1._)`{propertyName: ${params.propertyName}}`
    };
    var def = {
      keyword: "propertyNames",
      type: "object",
      schemaType: ["object", "boolean"],
      error,
      code(cxt) {
        const { gen, schema, data, it: it2 } = cxt;
        if ((0, util_1.alwaysValidSchema)(it2, schema))
          return;
        const valid = gen.name("valid");
        gen.forIn("key", data, (key) => {
          cxt.setParams({ propertyName: key });
          cxt.subschema({
            keyword: "propertyNames",
            data: key,
            dataTypes: ["string"],
            propertyName: key,
            compositeRule: true
          }, valid);
          gen.if((0, codegen_1.not)(valid), () => {
            cxt.error(true);
            if (!it2.allErrors)
              gen.break();
          });
        });
        cxt.ok(valid);
      }
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/applicator/additionalProperties.js
var require_additionalProperties = __commonJS({
  "node_modules/ajv/dist/vocabularies/applicator/additionalProperties.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var code_1 = require_code2();
    var codegen_1 = require_codegen();
    var names_1 = require_names();
    var util_1 = require_util();
    var error = {
      message: "must NOT have additional properties",
      params: ({ params }) => (0, codegen_1._)`{additionalProperty: ${params.additionalProperty}}`
    };
    var def = {
      keyword: "additionalProperties",
      type: ["object"],
      schemaType: ["boolean", "object"],
      allowUndefined: true,
      trackErrors: true,
      error,
      code(cxt) {
        const { gen, schema, parentSchema, data, errsCount, it: it2 } = cxt;
        if (!errsCount)
          throw new Error("ajv implementation error");
        const { allErrors, opts } = it2;
        it2.props = true;
        if (opts.removeAdditional !== "all" && (0, util_1.alwaysValidSchema)(it2, schema))
          return;
        const props = (0, code_1.allSchemaProperties)(parentSchema.properties);
        const patProps = (0, code_1.allSchemaProperties)(parentSchema.patternProperties);
        checkAdditionalProperties();
        cxt.ok((0, codegen_1._)`${errsCount} === ${names_1.default.errors}`);
        function checkAdditionalProperties() {
          gen.forIn("key", data, (key) => {
            if (!props.length && !patProps.length)
              additionalPropertyCode(key);
            else
              gen.if(isAdditional(key), () => additionalPropertyCode(key));
          });
        }
        function isAdditional(key) {
          let definedProp;
          if (props.length > 8) {
            const propsSchema = (0, util_1.schemaRefOrVal)(it2, parentSchema.properties, "properties");
            definedProp = (0, code_1.isOwnProperty)(gen, propsSchema, key);
          } else if (props.length) {
            definedProp = (0, codegen_1.or)(...props.map((p3) => (0, codegen_1._)`${key} === ${p3}`));
          } else {
            definedProp = codegen_1.nil;
          }
          if (patProps.length) {
            definedProp = (0, codegen_1.or)(definedProp, ...patProps.map((p3) => (0, codegen_1._)`${(0, code_1.usePattern)(cxt, p3)}.test(${key})`));
          }
          return (0, codegen_1.not)(definedProp);
        }
        function deleteAdditional(key) {
          gen.code((0, codegen_1._)`delete ${data}[${key}]`);
        }
        function additionalPropertyCode(key) {
          if (opts.removeAdditional === "all" || opts.removeAdditional && schema === false) {
            deleteAdditional(key);
            return;
          }
          if (schema === false) {
            cxt.setParams({ additionalProperty: key });
            cxt.error();
            if (!allErrors)
              gen.break();
            return;
          }
          if (typeof schema == "object" && !(0, util_1.alwaysValidSchema)(it2, schema)) {
            const valid = gen.name("valid");
            if (opts.removeAdditional === "failing") {
              applyAdditionalSchema(key, valid, false);
              gen.if((0, codegen_1.not)(valid), () => {
                cxt.reset();
                deleteAdditional(key);
              });
            } else {
              applyAdditionalSchema(key, valid);
              if (!allErrors)
                gen.if((0, codegen_1.not)(valid), () => gen.break());
            }
          }
        }
        function applyAdditionalSchema(key, valid, errors) {
          const subschema = {
            keyword: "additionalProperties",
            dataProp: key,
            dataPropType: util_1.Type.Str
          };
          if (errors === false) {
            Object.assign(subschema, {
              compositeRule: true,
              createErrors: false,
              allErrors: false
            });
          }
          cxt.subschema(subschema, valid);
        }
      }
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/applicator/properties.js
var require_properties = __commonJS({
  "node_modules/ajv/dist/vocabularies/applicator/properties.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var validate_1 = require_validate();
    var code_1 = require_code2();
    var util_1 = require_util();
    var additionalProperties_1 = require_additionalProperties();
    var def = {
      keyword: "properties",
      type: "object",
      schemaType: "object",
      code(cxt) {
        const { gen, schema, parentSchema, data, it: it2 } = cxt;
        if (it2.opts.removeAdditional === "all" && parentSchema.additionalProperties === void 0) {
          additionalProperties_1.default.code(new validate_1.KeywordCxt(it2, additionalProperties_1.default, "additionalProperties"));
        }
        const allProps = (0, code_1.allSchemaProperties)(schema);
        for (const prop of allProps) {
          it2.definedProperties.add(prop);
        }
        if (it2.opts.unevaluated && allProps.length && it2.props !== true) {
          it2.props = util_1.mergeEvaluated.props(gen, (0, util_1.toHash)(allProps), it2.props);
        }
        const properties = allProps.filter((p3) => !(0, util_1.alwaysValidSchema)(it2, schema[p3]));
        if (properties.length === 0)
          return;
        const valid = gen.name("valid");
        for (const prop of properties) {
          if (hasDefault(prop)) {
            applyPropertySchema(prop);
          } else {
            gen.if((0, code_1.propertyInData)(gen, data, prop, it2.opts.ownProperties));
            applyPropertySchema(prop);
            if (!it2.allErrors)
              gen.else().var(valid, true);
            gen.endIf();
          }
          cxt.it.definedProperties.add(prop);
          cxt.ok(valid);
        }
        function hasDefault(prop) {
          return it2.opts.useDefaults && !it2.compositeRule && schema[prop].default !== void 0;
        }
        function applyPropertySchema(prop) {
          cxt.subschema({
            keyword: "properties",
            schemaProp: prop,
            dataProp: prop
          }, valid);
        }
      }
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/applicator/patternProperties.js
var require_patternProperties = __commonJS({
  "node_modules/ajv/dist/vocabularies/applicator/patternProperties.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var code_1 = require_code2();
    var codegen_1 = require_codegen();
    var util_1 = require_util();
    var util_2 = require_util();
    var def = {
      keyword: "patternProperties",
      type: "object",
      schemaType: "object",
      code(cxt) {
        const { gen, schema, data, parentSchema, it: it2 } = cxt;
        const { opts } = it2;
        const patterns = (0, code_1.allSchemaProperties)(schema);
        const alwaysValidPatterns = patterns.filter((p3) => (0, util_1.alwaysValidSchema)(it2, schema[p3]));
        if (patterns.length === 0 || alwaysValidPatterns.length === patterns.length && (!it2.opts.unevaluated || it2.props === true)) {
          return;
        }
        const checkProperties = opts.strictSchema && !opts.allowMatchingProperties && parentSchema.properties;
        const valid = gen.name("valid");
        if (it2.props !== true && !(it2.props instanceof codegen_1.Name)) {
          it2.props = (0, util_2.evaluatedPropsToName)(gen, it2.props);
        }
        const { props } = it2;
        validatePatternProperties();
        function validatePatternProperties() {
          for (const pat of patterns) {
            if (checkProperties)
              checkMatchingProperties(pat);
            if (it2.allErrors) {
              validateProperties(pat);
            } else {
              gen.var(valid, true);
              validateProperties(pat);
              gen.if(valid);
            }
          }
        }
        function checkMatchingProperties(pat) {
          for (const prop in checkProperties) {
            if (new RegExp(pat).test(prop)) {
              (0, util_1.checkStrictMode)(it2, `property ${prop} matches pattern ${pat} (use allowMatchingProperties)`);
            }
          }
        }
        function validateProperties(pat) {
          gen.forIn("key", data, (key) => {
            gen.if((0, codegen_1._)`${(0, code_1.usePattern)(cxt, pat)}.test(${key})`, () => {
              const alwaysValid = alwaysValidPatterns.includes(pat);
              if (!alwaysValid) {
                cxt.subschema({
                  keyword: "patternProperties",
                  schemaProp: pat,
                  dataProp: key,
                  dataPropType: util_2.Type.Str
                }, valid);
              }
              if (it2.opts.unevaluated && props !== true) {
                gen.assign((0, codegen_1._)`${props}[${key}]`, true);
              } else if (!alwaysValid && !it2.allErrors) {
                gen.if((0, codegen_1.not)(valid), () => gen.break());
              }
            });
          });
        }
      }
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/applicator/not.js
var require_not = __commonJS({
  "node_modules/ajv/dist/vocabularies/applicator/not.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var util_1 = require_util();
    var def = {
      keyword: "not",
      schemaType: ["object", "boolean"],
      trackErrors: true,
      code(cxt) {
        const { gen, schema, it: it2 } = cxt;
        if ((0, util_1.alwaysValidSchema)(it2, schema)) {
          cxt.fail();
          return;
        }
        const valid = gen.name("valid");
        cxt.subschema({
          keyword: "not",
          compositeRule: true,
          createErrors: false,
          allErrors: false
        }, valid);
        cxt.failResult(valid, () => cxt.reset(), () => cxt.error());
      },
      error: { message: "must NOT be valid" }
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/applicator/anyOf.js
var require_anyOf = __commonJS({
  "node_modules/ajv/dist/vocabularies/applicator/anyOf.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var code_1 = require_code2();
    var def = {
      keyword: "anyOf",
      schemaType: "array",
      trackErrors: true,
      code: code_1.validateUnion,
      error: { message: "must match a schema in anyOf" }
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/applicator/oneOf.js
var require_oneOf = __commonJS({
  "node_modules/ajv/dist/vocabularies/applicator/oneOf.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var codegen_1 = require_codegen();
    var util_1 = require_util();
    var error = {
      message: "must match exactly one schema in oneOf",
      params: ({ params }) => (0, codegen_1._)`{passingSchemas: ${params.passing}}`
    };
    var def = {
      keyword: "oneOf",
      schemaType: "array",
      trackErrors: true,
      error,
      code(cxt) {
        const { gen, schema, parentSchema, it: it2 } = cxt;
        if (!Array.isArray(schema))
          throw new Error("ajv implementation error");
        if (it2.opts.discriminator && parentSchema.discriminator)
          return;
        const schArr = schema;
        const valid = gen.let("valid", false);
        const passing = gen.let("passing", null);
        const schValid = gen.name("_valid");
        cxt.setParams({ passing });
        gen.block(validateOneOf);
        cxt.result(valid, () => cxt.reset(), () => cxt.error(true));
        function validateOneOf() {
          schArr.forEach((sch, i2) => {
            let schCxt;
            if ((0, util_1.alwaysValidSchema)(it2, sch)) {
              gen.var(schValid, true);
            } else {
              schCxt = cxt.subschema({
                keyword: "oneOf",
                schemaProp: i2,
                compositeRule: true
              }, schValid);
            }
            if (i2 > 0) {
              gen.if((0, codegen_1._)`${schValid} && ${valid}`).assign(valid, false).assign(passing, (0, codegen_1._)`[${passing}, ${i2}]`).else();
            }
            gen.if(schValid, () => {
              gen.assign(valid, true);
              gen.assign(passing, i2);
              if (schCxt)
                cxt.mergeEvaluated(schCxt, codegen_1.Name);
            });
          });
        }
      }
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/applicator/allOf.js
var require_allOf = __commonJS({
  "node_modules/ajv/dist/vocabularies/applicator/allOf.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var util_1 = require_util();
    var def = {
      keyword: "allOf",
      schemaType: "array",
      code(cxt) {
        const { gen, schema, it: it2 } = cxt;
        if (!Array.isArray(schema))
          throw new Error("ajv implementation error");
        const valid = gen.name("valid");
        schema.forEach((sch, i2) => {
          if ((0, util_1.alwaysValidSchema)(it2, sch))
            return;
          const schCxt = cxt.subschema({ keyword: "allOf", schemaProp: i2 }, valid);
          cxt.ok(valid);
          cxt.mergeEvaluated(schCxt);
        });
      }
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/applicator/if.js
var require_if = __commonJS({
  "node_modules/ajv/dist/vocabularies/applicator/if.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var codegen_1 = require_codegen();
    var util_1 = require_util();
    var error = {
      message: ({ params }) => (0, codegen_1.str)`must match "${params.ifClause}" schema`,
      params: ({ params }) => (0, codegen_1._)`{failingKeyword: ${params.ifClause}}`
    };
    var def = {
      keyword: "if",
      schemaType: ["object", "boolean"],
      trackErrors: true,
      error,
      code(cxt) {
        const { gen, parentSchema, it: it2 } = cxt;
        if (parentSchema.then === void 0 && parentSchema.else === void 0) {
          (0, util_1.checkStrictMode)(it2, '"if" without "then" and "else" is ignored');
        }
        const hasThen = hasSchema(it2, "then");
        const hasElse = hasSchema(it2, "else");
        if (!hasThen && !hasElse)
          return;
        const valid = gen.let("valid", true);
        const schValid = gen.name("_valid");
        validateIf();
        cxt.reset();
        if (hasThen && hasElse) {
          const ifClause = gen.let("ifClause");
          cxt.setParams({ ifClause });
          gen.if(schValid, validateClause("then", ifClause), validateClause("else", ifClause));
        } else if (hasThen) {
          gen.if(schValid, validateClause("then"));
        } else {
          gen.if((0, codegen_1.not)(schValid), validateClause("else"));
        }
        cxt.pass(valid, () => cxt.error(true));
        function validateIf() {
          const schCxt = cxt.subschema({
            keyword: "if",
            compositeRule: true,
            createErrors: false,
            allErrors: false
          }, schValid);
          cxt.mergeEvaluated(schCxt);
        }
        function validateClause(keyword, ifClause) {
          return () => {
            const schCxt = cxt.subschema({ keyword }, schValid);
            gen.assign(valid, schValid);
            cxt.mergeValidEvaluated(schCxt, valid);
            if (ifClause)
              gen.assign(ifClause, (0, codegen_1._)`${keyword}`);
            else
              cxt.setParams({ ifClause: keyword });
          };
        }
      }
    };
    function hasSchema(it2, keyword) {
      const schema = it2.schema[keyword];
      return schema !== void 0 && !(0, util_1.alwaysValidSchema)(it2, schema);
    }
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/applicator/thenElse.js
var require_thenElse = __commonJS({
  "node_modules/ajv/dist/vocabularies/applicator/thenElse.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var util_1 = require_util();
    var def = {
      keyword: ["then", "else"],
      schemaType: ["object", "boolean"],
      code({ keyword, parentSchema, it: it2 }) {
        if (parentSchema.if === void 0)
          (0, util_1.checkStrictMode)(it2, `"${keyword}" without "if" is ignored`);
      }
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/applicator/index.js
var require_applicator = __commonJS({
  "node_modules/ajv/dist/vocabularies/applicator/index.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var additionalItems_1 = require_additionalItems();
    var prefixItems_1 = require_prefixItems();
    var items_1 = require_items();
    var items2020_1 = require_items2020();
    var contains_1 = require_contains();
    var dependencies_1 = require_dependencies();
    var propertyNames_1 = require_propertyNames();
    var additionalProperties_1 = require_additionalProperties();
    var properties_1 = require_properties();
    var patternProperties_1 = require_patternProperties();
    var not_1 = require_not();
    var anyOf_1 = require_anyOf();
    var oneOf_1 = require_oneOf();
    var allOf_1 = require_allOf();
    var if_1 = require_if();
    var thenElse_1 = require_thenElse();
    function getApplicator(draft2020 = false) {
      const applicator = [
        // any
        not_1.default,
        anyOf_1.default,
        oneOf_1.default,
        allOf_1.default,
        if_1.default,
        thenElse_1.default,
        // object
        propertyNames_1.default,
        additionalProperties_1.default,
        dependencies_1.default,
        properties_1.default,
        patternProperties_1.default
      ];
      if (draft2020)
        applicator.push(prefixItems_1.default, items2020_1.default);
      else
        applicator.push(additionalItems_1.default, items_1.default);
      applicator.push(contains_1.default);
      return applicator;
    }
    exports.default = getApplicator;
  }
});

// node_modules/ajv/dist/vocabularies/dynamic/dynamicAnchor.js
var require_dynamicAnchor = __commonJS({
  "node_modules/ajv/dist/vocabularies/dynamic/dynamicAnchor.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    exports.dynamicAnchor = void 0;
    var codegen_1 = require_codegen();
    var names_1 = require_names();
    var compile_1 = require_compile();
    var ref_1 = require_ref();
    var def = {
      keyword: "$dynamicAnchor",
      schemaType: "string",
      code: (cxt) => dynamicAnchor(cxt, cxt.schema)
    };
    function dynamicAnchor(cxt, anchor) {
      const { gen, it: it2 } = cxt;
      it2.schemaEnv.root.dynamicAnchors[anchor] = true;
      const v3 = (0, codegen_1._)`${names_1.default.dynamicAnchors}${(0, codegen_1.getProperty)(anchor)}`;
      const validate = it2.errSchemaPath === "#" ? it2.validateName : _getValidate(cxt);
      gen.if((0, codegen_1._)`!${v3}`, () => gen.assign(v3, validate));
    }
    exports.dynamicAnchor = dynamicAnchor;
    function _getValidate(cxt) {
      const { schemaEnv, schema, self } = cxt.it;
      const { root, baseId, localRefs, meta } = schemaEnv.root;
      const { schemaId } = self.opts;
      const sch = new compile_1.SchemaEnv({ schema, schemaId, root, baseId, localRefs, meta });
      compile_1.compileSchema.call(self, sch);
      return (0, ref_1.getValidate)(cxt, sch);
    }
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/dynamic/dynamicRef.js
var require_dynamicRef = __commonJS({
  "node_modules/ajv/dist/vocabularies/dynamic/dynamicRef.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    exports.dynamicRef = void 0;
    var codegen_1 = require_codegen();
    var names_1 = require_names();
    var ref_1 = require_ref();
    var def = {
      keyword: "$dynamicRef",
      schemaType: "string",
      code: (cxt) => dynamicRef(cxt, cxt.schema)
    };
    function dynamicRef(cxt, ref) {
      const { gen, keyword, it: it2 } = cxt;
      if (ref[0] !== "#")
        throw new Error(`"${keyword}" only supports hash fragment reference`);
      const anchor = ref.slice(1);
      if (it2.allErrors) {
        _dynamicRef();
      } else {
        const valid = gen.let("valid", false);
        _dynamicRef(valid);
        cxt.ok(valid);
      }
      function _dynamicRef(valid) {
        if (it2.schemaEnv.root.dynamicAnchors[anchor]) {
          const v3 = gen.let("_v", (0, codegen_1._)`${names_1.default.dynamicAnchors}${(0, codegen_1.getProperty)(anchor)}`);
          gen.if(v3, _callRef(v3, valid), _callRef(it2.validateName, valid));
        } else {
          _callRef(it2.validateName, valid)();
        }
      }
      function _callRef(validate, valid) {
        return valid ? () => gen.block(() => {
          (0, ref_1.callRef)(cxt, validate);
          gen.let(valid, true);
        }) : () => (0, ref_1.callRef)(cxt, validate);
      }
    }
    exports.dynamicRef = dynamicRef;
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/dynamic/recursiveAnchor.js
var require_recursiveAnchor = __commonJS({
  "node_modules/ajv/dist/vocabularies/dynamic/recursiveAnchor.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var dynamicAnchor_1 = require_dynamicAnchor();
    var util_1 = require_util();
    var def = {
      keyword: "$recursiveAnchor",
      schemaType: "boolean",
      code(cxt) {
        if (cxt.schema)
          (0, dynamicAnchor_1.dynamicAnchor)(cxt, "");
        else
          (0, util_1.checkStrictMode)(cxt.it, "$recursiveAnchor: false is ignored");
      }
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/dynamic/recursiveRef.js
var require_recursiveRef = __commonJS({
  "node_modules/ajv/dist/vocabularies/dynamic/recursiveRef.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var dynamicRef_1 = require_dynamicRef();
    var def = {
      keyword: "$recursiveRef",
      schemaType: "string",
      code: (cxt) => (0, dynamicRef_1.dynamicRef)(cxt, cxt.schema)
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/dynamic/index.js
var require_dynamic = __commonJS({
  "node_modules/ajv/dist/vocabularies/dynamic/index.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var dynamicAnchor_1 = require_dynamicAnchor();
    var dynamicRef_1 = require_dynamicRef();
    var recursiveAnchor_1 = require_recursiveAnchor();
    var recursiveRef_1 = require_recursiveRef();
    var dynamic = [dynamicAnchor_1.default, dynamicRef_1.default, recursiveAnchor_1.default, recursiveRef_1.default];
    exports.default = dynamic;
  }
});

// node_modules/ajv/dist/vocabularies/validation/dependentRequired.js
var require_dependentRequired = __commonJS({
  "node_modules/ajv/dist/vocabularies/validation/dependentRequired.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var dependencies_1 = require_dependencies();
    var def = {
      keyword: "dependentRequired",
      type: "object",
      schemaType: "object",
      error: dependencies_1.error,
      code: (cxt) => (0, dependencies_1.validatePropertyDeps)(cxt)
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/applicator/dependentSchemas.js
var require_dependentSchemas = __commonJS({
  "node_modules/ajv/dist/vocabularies/applicator/dependentSchemas.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var dependencies_1 = require_dependencies();
    var def = {
      keyword: "dependentSchemas",
      type: "object",
      schemaType: "object",
      code: (cxt) => (0, dependencies_1.validateSchemaDeps)(cxt)
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/validation/limitContains.js
var require_limitContains = __commonJS({
  "node_modules/ajv/dist/vocabularies/validation/limitContains.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var util_1 = require_util();
    var def = {
      keyword: ["maxContains", "minContains"],
      type: "array",
      schemaType: "number",
      code({ keyword, parentSchema, it: it2 }) {
        if (parentSchema.contains === void 0) {
          (0, util_1.checkStrictMode)(it2, `"${keyword}" without "contains" is ignored`);
        }
      }
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/next.js
var require_next = __commonJS({
  "node_modules/ajv/dist/vocabularies/next.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var dependentRequired_1 = require_dependentRequired();
    var dependentSchemas_1 = require_dependentSchemas();
    var limitContains_1 = require_limitContains();
    var next = [dependentRequired_1.default, dependentSchemas_1.default, limitContains_1.default];
    exports.default = next;
  }
});

// node_modules/ajv/dist/vocabularies/unevaluated/unevaluatedProperties.js
var require_unevaluatedProperties = __commonJS({
  "node_modules/ajv/dist/vocabularies/unevaluated/unevaluatedProperties.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var codegen_1 = require_codegen();
    var util_1 = require_util();
    var names_1 = require_names();
    var error = {
      message: "must NOT have unevaluated properties",
      params: ({ params }) => (0, codegen_1._)`{unevaluatedProperty: ${params.unevaluatedProperty}}`
    };
    var def = {
      keyword: "unevaluatedProperties",
      type: "object",
      schemaType: ["boolean", "object"],
      trackErrors: true,
      error,
      code(cxt) {
        const { gen, schema, data, errsCount, it: it2 } = cxt;
        if (!errsCount)
          throw new Error("ajv implementation error");
        const { allErrors, props } = it2;
        if (props instanceof codegen_1.Name) {
          gen.if((0, codegen_1._)`${props} !== true`, () => gen.forIn("key", data, (key) => gen.if(unevaluatedDynamic(props, key), () => unevaluatedPropCode(key))));
        } else if (props !== true) {
          gen.forIn("key", data, (key) => props === void 0 ? unevaluatedPropCode(key) : gen.if(unevaluatedStatic(props, key), () => unevaluatedPropCode(key)));
        }
        it2.props = true;
        cxt.ok((0, codegen_1._)`${errsCount} === ${names_1.default.errors}`);
        function unevaluatedPropCode(key) {
          if (schema === false) {
            cxt.setParams({ unevaluatedProperty: key });
            cxt.error();
            if (!allErrors)
              gen.break();
            return;
          }
          if (!(0, util_1.alwaysValidSchema)(it2, schema)) {
            const valid = gen.name("valid");
            cxt.subschema({
              keyword: "unevaluatedProperties",
              dataProp: key,
              dataPropType: util_1.Type.Str
            }, valid);
            if (!allErrors)
              gen.if((0, codegen_1.not)(valid), () => gen.break());
          }
        }
        function unevaluatedDynamic(evaluatedProps, key) {
          return (0, codegen_1._)`!${evaluatedProps} || !${evaluatedProps}[${key}]`;
        }
        function unevaluatedStatic(evaluatedProps, key) {
          const ps = [];
          for (const p3 in evaluatedProps) {
            if (evaluatedProps[p3] === true)
              ps.push((0, codegen_1._)`${key} !== ${p3}`);
          }
          return (0, codegen_1.and)(...ps);
        }
      }
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/unevaluated/unevaluatedItems.js
var require_unevaluatedItems = __commonJS({
  "node_modules/ajv/dist/vocabularies/unevaluated/unevaluatedItems.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var codegen_1 = require_codegen();
    var util_1 = require_util();
    var error = {
      message: ({ params: { len } }) => (0, codegen_1.str)`must NOT have more than ${len} items`,
      params: ({ params: { len } }) => (0, codegen_1._)`{limit: ${len}}`
    };
    var def = {
      keyword: "unevaluatedItems",
      type: "array",
      schemaType: ["boolean", "object"],
      error,
      code(cxt) {
        const { gen, schema, data, it: it2 } = cxt;
        const items = it2.items || 0;
        if (items === true)
          return;
        const len = gen.const("len", (0, codegen_1._)`${data}.length`);
        if (schema === false) {
          cxt.setParams({ len: items });
          cxt.fail((0, codegen_1._)`${len} > ${items}`);
        } else if (typeof schema == "object" && !(0, util_1.alwaysValidSchema)(it2, schema)) {
          const valid = gen.var("valid", (0, codegen_1._)`${len} <= ${items}`);
          gen.if((0, codegen_1.not)(valid), () => validateItems(valid, items));
          cxt.ok(valid);
        }
        it2.items = true;
        function validateItems(valid, from) {
          gen.forRange("i", from, len, (i2) => {
            cxt.subschema({ keyword: "unevaluatedItems", dataProp: i2, dataPropType: util_1.Type.Num }, valid);
            if (!it2.allErrors)
              gen.if((0, codegen_1.not)(valid), () => gen.break());
          });
        }
      }
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/unevaluated/index.js
var require_unevaluated = __commonJS({
  "node_modules/ajv/dist/vocabularies/unevaluated/index.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var unevaluatedProperties_1 = require_unevaluatedProperties();
    var unevaluatedItems_1 = require_unevaluatedItems();
    var unevaluated = [unevaluatedProperties_1.default, unevaluatedItems_1.default];
    exports.default = unevaluated;
  }
});

// node_modules/ajv/dist/vocabularies/format/format.js
var require_format = __commonJS({
  "node_modules/ajv/dist/vocabularies/format/format.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var codegen_1 = require_codegen();
    var error = {
      message: ({ schemaCode }) => (0, codegen_1.str)`must match format "${schemaCode}"`,
      params: ({ schemaCode }) => (0, codegen_1._)`{format: ${schemaCode}}`
    };
    var def = {
      keyword: "format",
      type: ["number", "string"],
      schemaType: "string",
      $data: true,
      error,
      code(cxt, ruleType) {
        const { gen, data, $data, schema, schemaCode, it: it2 } = cxt;
        const { opts, errSchemaPath, schemaEnv, self } = it2;
        if (!opts.validateFormats)
          return;
        if ($data)
          validate$DataFormat();
        else
          validateFormat();
        function validate$DataFormat() {
          const fmts = gen.scopeValue("formats", {
            ref: self.formats,
            code: opts.code.formats
          });
          const fDef = gen.const("fDef", (0, codegen_1._)`${fmts}[${schemaCode}]`);
          const fType = gen.let("fType");
          const format = gen.let("format");
          gen.if((0, codegen_1._)`typeof ${fDef} == "object" && !(${fDef} instanceof RegExp)`, () => gen.assign(fType, (0, codegen_1._)`${fDef}.type || "string"`).assign(format, (0, codegen_1._)`${fDef}.validate`), () => gen.assign(fType, (0, codegen_1._)`"string"`).assign(format, fDef));
          cxt.fail$data((0, codegen_1.or)(unknownFmt(), invalidFmt()));
          function unknownFmt() {
            if (opts.strictSchema === false)
              return codegen_1.nil;
            return (0, codegen_1._)`${schemaCode} && !${format}`;
          }
          function invalidFmt() {
            const callFormat = schemaEnv.$async ? (0, codegen_1._)`(${fDef}.async ? await ${format}(${data}) : ${format}(${data}))` : (0, codegen_1._)`${format}(${data})`;
            const validData = (0, codegen_1._)`(typeof ${format} == "function" ? ${callFormat} : ${format}.test(${data}))`;
            return (0, codegen_1._)`${format} && ${format} !== true && ${fType} === ${ruleType} && !${validData}`;
          }
        }
        function validateFormat() {
          const formatDef = self.formats[schema];
          if (!formatDef) {
            unknownFormat();
            return;
          }
          if (formatDef === true)
            return;
          const [fmtType, format, fmtRef] = getFormat(formatDef);
          if (fmtType === ruleType)
            cxt.pass(validCondition());
          function unknownFormat() {
            if (opts.strictSchema === false) {
              self.logger.warn(unknownMsg());
              return;
            }
            throw new Error(unknownMsg());
            function unknownMsg() {
              return `unknown format "${schema}" ignored in schema at path "${errSchemaPath}"`;
            }
          }
          function getFormat(fmtDef) {
            const code = fmtDef instanceof RegExp ? (0, codegen_1.regexpCode)(fmtDef) : opts.code.formats ? (0, codegen_1._)`${opts.code.formats}${(0, codegen_1.getProperty)(schema)}` : void 0;
            const fmt = gen.scopeValue("formats", { key: schema, ref: fmtDef, code });
            if (typeof fmtDef == "object" && !(fmtDef instanceof RegExp)) {
              return [fmtDef.type || "string", fmtDef.validate, (0, codegen_1._)`${fmt}.validate`];
            }
            return ["string", fmtDef, fmt];
          }
          function validCondition() {
            if (typeof formatDef == "object" && !(formatDef instanceof RegExp) && formatDef.async) {
              if (!schemaEnv.$async)
                throw new Error("async format in sync schema");
              return (0, codegen_1._)`await ${fmtRef}(${data})`;
            }
            return typeof format == "function" ? (0, codegen_1._)`${fmtRef}(${data})` : (0, codegen_1._)`${fmtRef}.test(${data})`;
          }
        }
      }
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/vocabularies/format/index.js
var require_format2 = __commonJS({
  "node_modules/ajv/dist/vocabularies/format/index.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var format_1 = require_format();
    var format = [format_1.default];
    exports.default = format;
  }
});

// node_modules/ajv/dist/vocabularies/metadata.js
var require_metadata = __commonJS({
  "node_modules/ajv/dist/vocabularies/metadata.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    exports.contentVocabulary = exports.metadataVocabulary = void 0;
    exports.metadataVocabulary = [
      "title",
      "description",
      "default",
      "deprecated",
      "readOnly",
      "writeOnly",
      "examples"
    ];
    exports.contentVocabulary = [
      "contentMediaType",
      "contentEncoding",
      "contentSchema"
    ];
  }
});

// node_modules/ajv/dist/vocabularies/draft2020.js
var require_draft2020 = __commonJS({
  "node_modules/ajv/dist/vocabularies/draft2020.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var core_1 = require_core2();
    var validation_1 = require_validation();
    var applicator_1 = require_applicator();
    var dynamic_1 = require_dynamic();
    var next_1 = require_next();
    var unevaluated_1 = require_unevaluated();
    var format_1 = require_format2();
    var metadata_1 = require_metadata();
    var draft2020Vocabularies = [
      dynamic_1.default,
      core_1.default,
      validation_1.default,
      (0, applicator_1.default)(true),
      format_1.default,
      metadata_1.metadataVocabulary,
      metadata_1.contentVocabulary,
      next_1.default,
      unevaluated_1.default
    ];
    exports.default = draft2020Vocabularies;
  }
});

// node_modules/ajv/dist/vocabularies/discriminator/types.js
var require_types = __commonJS({
  "node_modules/ajv/dist/vocabularies/discriminator/types.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    exports.DiscrError = void 0;
    var DiscrError;
    (function(DiscrError2) {
      DiscrError2["Tag"] = "tag";
      DiscrError2["Mapping"] = "mapping";
    })(DiscrError || (exports.DiscrError = DiscrError = {}));
  }
});

// node_modules/ajv/dist/vocabularies/discriminator/index.js
var require_discriminator = __commonJS({
  "node_modules/ajv/dist/vocabularies/discriminator/index.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var codegen_1 = require_codegen();
    var types_1 = require_types();
    var compile_1 = require_compile();
    var ref_error_1 = require_ref_error();
    var util_1 = require_util();
    var error = {
      message: ({ params: { discrError, tagName } }) => discrError === types_1.DiscrError.Tag ? `tag "${tagName}" must be string` : `value of tag "${tagName}" must be in oneOf`,
      params: ({ params: { discrError, tag, tagName } }) => (0, codegen_1._)`{error: ${discrError}, tag: ${tagName}, tagValue: ${tag}}`
    };
    var def = {
      keyword: "discriminator",
      type: "object",
      schemaType: "object",
      error,
      code(cxt) {
        const { gen, data, schema, parentSchema, it: it2 } = cxt;
        const { oneOf } = parentSchema;
        if (!it2.opts.discriminator) {
          throw new Error("discriminator: requires discriminator option");
        }
        const tagName = schema.propertyName;
        if (typeof tagName != "string")
          throw new Error("discriminator: requires propertyName");
        if (schema.mapping)
          throw new Error("discriminator: mapping is not supported");
        if (!oneOf)
          throw new Error("discriminator: requires oneOf keyword");
        const valid = gen.let("valid", false);
        const tag = gen.const("tag", (0, codegen_1._)`${data}${(0, codegen_1.getProperty)(tagName)}`);
        gen.if((0, codegen_1._)`typeof ${tag} == "string"`, () => validateMapping(), () => cxt.error(false, { discrError: types_1.DiscrError.Tag, tag, tagName }));
        cxt.ok(valid);
        function validateMapping() {
          const mapping = getMapping();
          gen.if(false);
          for (const tagValue in mapping) {
            gen.elseIf((0, codegen_1._)`${tag} === ${tagValue}`);
            gen.assign(valid, applyTagSchema(mapping[tagValue]));
          }
          gen.else();
          cxt.error(false, { discrError: types_1.DiscrError.Mapping, tag, tagName });
          gen.endIf();
        }
        function applyTagSchema(schemaProp) {
          const _valid = gen.name("valid");
          const schCxt = cxt.subschema({ keyword: "oneOf", schemaProp }, _valid);
          cxt.mergeEvaluated(schCxt, codegen_1.Name);
          return _valid;
        }
        function getMapping() {
          var _a;
          const oneOfMapping = {};
          const topRequired = hasRequired(parentSchema);
          let tagRequired = true;
          for (let i2 = 0; i2 < oneOf.length; i2++) {
            let sch = oneOf[i2];
            if ((sch === null || sch === void 0 ? void 0 : sch.$ref) && !(0, util_1.schemaHasRulesButRef)(sch, it2.self.RULES)) {
              const ref = sch.$ref;
              sch = compile_1.resolveRef.call(it2.self, it2.schemaEnv.root, it2.baseId, ref);
              if (sch instanceof compile_1.SchemaEnv)
                sch = sch.schema;
              if (sch === void 0)
                throw new ref_error_1.default(it2.opts.uriResolver, it2.baseId, ref);
            }
            const propSch = (_a = sch === null || sch === void 0 ? void 0 : sch.properties) === null || _a === void 0 ? void 0 : _a[tagName];
            if (typeof propSch != "object") {
              throw new Error(`discriminator: oneOf subschemas (or referenced schemas) must have "properties/${tagName}"`);
            }
            tagRequired = tagRequired && (topRequired || hasRequired(sch));
            addMappings(propSch, i2);
          }
          if (!tagRequired)
            throw new Error(`discriminator: "${tagName}" must be required`);
          return oneOfMapping;
          function hasRequired({ required }) {
            return Array.isArray(required) && required.includes(tagName);
          }
          function addMappings(sch, i2) {
            if (sch.const) {
              addMapping(sch.const, i2);
            } else if (sch.enum) {
              for (const tagValue of sch.enum) {
                addMapping(tagValue, i2);
              }
            } else {
              throw new Error(`discriminator: "properties/${tagName}" must have "const" or "enum"`);
            }
          }
          function addMapping(tagValue, i2) {
            if (typeof tagValue != "string" || tagValue in oneOfMapping) {
              throw new Error(`discriminator: "${tagName}" values must be unique strings`);
            }
            oneOfMapping[tagValue] = i2;
          }
        }
      }
    };
    exports.default = def;
  }
});

// node_modules/ajv/dist/refs/json-schema-2020-12/schema.json
var require_schema = __commonJS({
  "node_modules/ajv/dist/refs/json-schema-2020-12/schema.json"(exports, module) {
    module.exports = {
      $schema: "https://json-schema.org/draft/2020-12/schema",
      $id: "https://json-schema.org/draft/2020-12/schema",
      $vocabulary: {
        "https://json-schema.org/draft/2020-12/vocab/core": true,
        "https://json-schema.org/draft/2020-12/vocab/applicator": true,
        "https://json-schema.org/draft/2020-12/vocab/unevaluated": true,
        "https://json-schema.org/draft/2020-12/vocab/validation": true,
        "https://json-schema.org/draft/2020-12/vocab/meta-data": true,
        "https://json-schema.org/draft/2020-12/vocab/format-annotation": true,
        "https://json-schema.org/draft/2020-12/vocab/content": true
      },
      $dynamicAnchor: "meta",
      title: "Core and Validation specifications meta-schema",
      allOf: [
        { $ref: "meta/core" },
        { $ref: "meta/applicator" },
        { $ref: "meta/unevaluated" },
        { $ref: "meta/validation" },
        { $ref: "meta/meta-data" },
        { $ref: "meta/format-annotation" },
        { $ref: "meta/content" }
      ],
      type: ["object", "boolean"],
      $comment: "This meta-schema also defines keywords that have appeared in previous drafts in order to prevent incompatible extensions as they remain in common use.",
      properties: {
        definitions: {
          $comment: '"definitions" has been replaced by "$defs".',
          type: "object",
          additionalProperties: { $dynamicRef: "#meta" },
          deprecated: true,
          default: {}
        },
        dependencies: {
          $comment: '"dependencies" has been split and replaced by "dependentSchemas" and "dependentRequired" in order to serve their differing semantics.',
          type: "object",
          additionalProperties: {
            anyOf: [{ $dynamicRef: "#meta" }, { $ref: "meta/validation#/$defs/stringArray" }]
          },
          deprecated: true,
          default: {}
        },
        $recursiveAnchor: {
          $comment: '"$recursiveAnchor" has been replaced by "$dynamicAnchor".',
          $ref: "meta/core#/$defs/anchorString",
          deprecated: true
        },
        $recursiveRef: {
          $comment: '"$recursiveRef" has been replaced by "$dynamicRef".',
          $ref: "meta/core#/$defs/uriReferenceString",
          deprecated: true
        }
      }
    };
  }
});

// node_modules/ajv/dist/refs/json-schema-2020-12/meta/applicator.json
var require_applicator2 = __commonJS({
  "node_modules/ajv/dist/refs/json-schema-2020-12/meta/applicator.json"(exports, module) {
    module.exports = {
      $schema: "https://json-schema.org/draft/2020-12/schema",
      $id: "https://json-schema.org/draft/2020-12/meta/applicator",
      $vocabulary: {
        "https://json-schema.org/draft/2020-12/vocab/applicator": true
      },
      $dynamicAnchor: "meta",
      title: "Applicator vocabulary meta-schema",
      type: ["object", "boolean"],
      properties: {
        prefixItems: { $ref: "#/$defs/schemaArray" },
        items: { $dynamicRef: "#meta" },
        contains: { $dynamicRef: "#meta" },
        additionalProperties: { $dynamicRef: "#meta" },
        properties: {
          type: "object",
          additionalProperties: { $dynamicRef: "#meta" },
          default: {}
        },
        patternProperties: {
          type: "object",
          additionalProperties: { $dynamicRef: "#meta" },
          propertyNames: { format: "regex" },
          default: {}
        },
        dependentSchemas: {
          type: "object",
          additionalProperties: { $dynamicRef: "#meta" },
          default: {}
        },
        propertyNames: { $dynamicRef: "#meta" },
        if: { $dynamicRef: "#meta" },
        then: { $dynamicRef: "#meta" },
        else: { $dynamicRef: "#meta" },
        allOf: { $ref: "#/$defs/schemaArray" },
        anyOf: { $ref: "#/$defs/schemaArray" },
        oneOf: { $ref: "#/$defs/schemaArray" },
        not: { $dynamicRef: "#meta" }
      },
      $defs: {
        schemaArray: {
          type: "array",
          minItems: 1,
          items: { $dynamicRef: "#meta" }
        }
      }
    };
  }
});

// node_modules/ajv/dist/refs/json-schema-2020-12/meta/unevaluated.json
var require_unevaluated2 = __commonJS({
  "node_modules/ajv/dist/refs/json-schema-2020-12/meta/unevaluated.json"(exports, module) {
    module.exports = {
      $schema: "https://json-schema.org/draft/2020-12/schema",
      $id: "https://json-schema.org/draft/2020-12/meta/unevaluated",
      $vocabulary: {
        "https://json-schema.org/draft/2020-12/vocab/unevaluated": true
      },
      $dynamicAnchor: "meta",
      title: "Unevaluated applicator vocabulary meta-schema",
      type: ["object", "boolean"],
      properties: {
        unevaluatedItems: { $dynamicRef: "#meta" },
        unevaluatedProperties: { $dynamicRef: "#meta" }
      }
    };
  }
});

// node_modules/ajv/dist/refs/json-schema-2020-12/meta/content.json
var require_content = __commonJS({
  "node_modules/ajv/dist/refs/json-schema-2020-12/meta/content.json"(exports, module) {
    module.exports = {
      $schema: "https://json-schema.org/draft/2020-12/schema",
      $id: "https://json-schema.org/draft/2020-12/meta/content",
      $vocabulary: {
        "https://json-schema.org/draft/2020-12/vocab/content": true
      },
      $dynamicAnchor: "meta",
      title: "Content vocabulary meta-schema",
      type: ["object", "boolean"],
      properties: {
        contentEncoding: { type: "string" },
        contentMediaType: { type: "string" },
        contentSchema: { $dynamicRef: "#meta" }
      }
    };
  }
});

// node_modules/ajv/dist/refs/json-schema-2020-12/meta/core.json
var require_core3 = __commonJS({
  "node_modules/ajv/dist/refs/json-schema-2020-12/meta/core.json"(exports, module) {
    module.exports = {
      $schema: "https://json-schema.org/draft/2020-12/schema",
      $id: "https://json-schema.org/draft/2020-12/meta/core",
      $vocabulary: {
        "https://json-schema.org/draft/2020-12/vocab/core": true
      },
      $dynamicAnchor: "meta",
      title: "Core vocabulary meta-schema",
      type: ["object", "boolean"],
      properties: {
        $id: {
          $ref: "#/$defs/uriReferenceString",
          $comment: "Non-empty fragments not allowed.",
          pattern: "^[^#]*#?$"
        },
        $schema: { $ref: "#/$defs/uriString" },
        $ref: { $ref: "#/$defs/uriReferenceString" },
        $anchor: { $ref: "#/$defs/anchorString" },
        $dynamicRef: { $ref: "#/$defs/uriReferenceString" },
        $dynamicAnchor: { $ref: "#/$defs/anchorString" },
        $vocabulary: {
          type: "object",
          propertyNames: { $ref: "#/$defs/uriString" },
          additionalProperties: {
            type: "boolean"
          }
        },
        $comment: {
          type: "string"
        },
        $defs: {
          type: "object",
          additionalProperties: { $dynamicRef: "#meta" }
        }
      },
      $defs: {
        anchorString: {
          type: "string",
          pattern: "^[A-Za-z_][-A-Za-z0-9._]*$"
        },
        uriString: {
          type: "string",
          format: "uri"
        },
        uriReferenceString: {
          type: "string",
          format: "uri-reference"
        }
      }
    };
  }
});

// node_modules/ajv/dist/refs/json-schema-2020-12/meta/format-annotation.json
var require_format_annotation = __commonJS({
  "node_modules/ajv/dist/refs/json-schema-2020-12/meta/format-annotation.json"(exports, module) {
    module.exports = {
      $schema: "https://json-schema.org/draft/2020-12/schema",
      $id: "https://json-schema.org/draft/2020-12/meta/format-annotation",
      $vocabulary: {
        "https://json-schema.org/draft/2020-12/vocab/format-annotation": true
      },
      $dynamicAnchor: "meta",
      title: "Format vocabulary meta-schema for annotation results",
      type: ["object", "boolean"],
      properties: {
        format: { type: "string" }
      }
    };
  }
});

// node_modules/ajv/dist/refs/json-schema-2020-12/meta/meta-data.json
var require_meta_data = __commonJS({
  "node_modules/ajv/dist/refs/json-schema-2020-12/meta/meta-data.json"(exports, module) {
    module.exports = {
      $schema: "https://json-schema.org/draft/2020-12/schema",
      $id: "https://json-schema.org/draft/2020-12/meta/meta-data",
      $vocabulary: {
        "https://json-schema.org/draft/2020-12/vocab/meta-data": true
      },
      $dynamicAnchor: "meta",
      title: "Meta-data vocabulary meta-schema",
      type: ["object", "boolean"],
      properties: {
        title: {
          type: "string"
        },
        description: {
          type: "string"
        },
        default: true,
        deprecated: {
          type: "boolean",
          default: false
        },
        readOnly: {
          type: "boolean",
          default: false
        },
        writeOnly: {
          type: "boolean",
          default: false
        },
        examples: {
          type: "array",
          items: true
        }
      }
    };
  }
});

// node_modules/ajv/dist/refs/json-schema-2020-12/meta/validation.json
var require_validation2 = __commonJS({
  "node_modules/ajv/dist/refs/json-schema-2020-12/meta/validation.json"(exports, module) {
    module.exports = {
      $schema: "https://json-schema.org/draft/2020-12/schema",
      $id: "https://json-schema.org/draft/2020-12/meta/validation",
      $vocabulary: {
        "https://json-schema.org/draft/2020-12/vocab/validation": true
      },
      $dynamicAnchor: "meta",
      title: "Validation vocabulary meta-schema",
      type: ["object", "boolean"],
      properties: {
        type: {
          anyOf: [
            { $ref: "#/$defs/simpleTypes" },
            {
              type: "array",
              items: { $ref: "#/$defs/simpleTypes" },
              minItems: 1,
              uniqueItems: true
            }
          ]
        },
        const: true,
        enum: {
          type: "array",
          items: true
        },
        multipleOf: {
          type: "number",
          exclusiveMinimum: 0
        },
        maximum: {
          type: "number"
        },
        exclusiveMaximum: {
          type: "number"
        },
        minimum: {
          type: "number"
        },
        exclusiveMinimum: {
          type: "number"
        },
        maxLength: { $ref: "#/$defs/nonNegativeInteger" },
        minLength: { $ref: "#/$defs/nonNegativeIntegerDefault0" },
        pattern: {
          type: "string",
          format: "regex"
        },
        maxItems: { $ref: "#/$defs/nonNegativeInteger" },
        minItems: { $ref: "#/$defs/nonNegativeIntegerDefault0" },
        uniqueItems: {
          type: "boolean",
          default: false
        },
        maxContains: { $ref: "#/$defs/nonNegativeInteger" },
        minContains: {
          $ref: "#/$defs/nonNegativeInteger",
          default: 1
        },
        maxProperties: { $ref: "#/$defs/nonNegativeInteger" },
        minProperties: { $ref: "#/$defs/nonNegativeIntegerDefault0" },
        required: { $ref: "#/$defs/stringArray" },
        dependentRequired: {
          type: "object",
          additionalProperties: {
            $ref: "#/$defs/stringArray"
          }
        }
      },
      $defs: {
        nonNegativeInteger: {
          type: "integer",
          minimum: 0
        },
        nonNegativeIntegerDefault0: {
          $ref: "#/$defs/nonNegativeInteger",
          default: 0
        },
        simpleTypes: {
          enum: ["array", "boolean", "integer", "null", "number", "object", "string"]
        },
        stringArray: {
          type: "array",
          items: { type: "string" },
          uniqueItems: true,
          default: []
        }
      }
    };
  }
});

// node_modules/ajv/dist/refs/json-schema-2020-12/index.js
var require_json_schema_2020_12 = __commonJS({
  "node_modules/ajv/dist/refs/json-schema-2020-12/index.js"(exports) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    var metaSchema = require_schema();
    var applicator = require_applicator2();
    var unevaluated = require_unevaluated2();
    var content = require_content();
    var core = require_core3();
    var format = require_format_annotation();
    var metadata = require_meta_data();
    var validation = require_validation2();
    var META_SUPPORT_DATA = ["/properties"];
    function addMetaSchema2020($data) {
      ;
      [
        metaSchema,
        applicator,
        unevaluated,
        content,
        core,
        with$data(this, format),
        metadata,
        with$data(this, validation)
      ].forEach((sch) => this.addMetaSchema(sch, void 0, false));
      return this;
      function with$data(ajv, sch) {
        return $data ? ajv.$dataMetaSchema(sch, META_SUPPORT_DATA) : sch;
      }
    }
    exports.default = addMetaSchema2020;
  }
});

// node_modules/ajv/dist/2020.js
var require__ = __commonJS({
  "node_modules/ajv/dist/2020.js"(exports, module) {
    "use strict";
    Object.defineProperty(exports, "__esModule", { value: true });
    exports.MissingRefError = exports.ValidationError = exports.CodeGen = exports.Name = exports.nil = exports.stringify = exports.str = exports._ = exports.KeywordCxt = exports.Ajv2020 = void 0;
    var core_1 = require_core();
    var draft2020_1 = require_draft2020();
    var discriminator_1 = require_discriminator();
    var json_schema_2020_12_1 = require_json_schema_2020_12();
    var META_SCHEMA_ID = "https://json-schema.org/draft/2020-12/schema";
    var Ajv2020 = class extends core_1.default {
      constructor(opts = {}) {
        super({
          ...opts,
          dynamicRef: true,
          next: true,
          unevaluated: true
        });
      }
      _addVocabularies() {
        super._addVocabularies();
        draft2020_1.default.forEach((v3) => this.addVocabulary(v3));
        if (this.opts.discriminator)
          this.addKeyword(discriminator_1.default);
      }
      _addDefaultMetaSchema() {
        super._addDefaultMetaSchema();
        const { $data, meta } = this.opts;
        if (!meta)
          return;
        json_schema_2020_12_1.default.call(this, $data);
        this.refs["http://json-schema.org/schema"] = META_SCHEMA_ID;
      }
      defaultMeta() {
        return this.opts.defaultMeta = super.defaultMeta() || (this.getSchema(META_SCHEMA_ID) ? META_SCHEMA_ID : void 0);
      }
    };
    exports.Ajv2020 = Ajv2020;
    module.exports = exports = Ajv2020;
    module.exports.Ajv2020 = Ajv2020;
    Object.defineProperty(exports, "__esModule", { value: true });
    exports.default = Ajv2020;
    var validate_1 = require_validate();
    Object.defineProperty(exports, "KeywordCxt", { enumerable: true, get: function() {
      return validate_1.KeywordCxt;
    } });
    var codegen_1 = require_codegen();
    Object.defineProperty(exports, "_", { enumerable: true, get: function() {
      return codegen_1._;
    } });
    Object.defineProperty(exports, "str", { enumerable: true, get: function() {
      return codegen_1.str;
    } });
    Object.defineProperty(exports, "stringify", { enumerable: true, get: function() {
      return codegen_1.stringify;
    } });
    Object.defineProperty(exports, "nil", { enumerable: true, get: function() {
      return codegen_1.nil;
    } });
    Object.defineProperty(exports, "Name", { enumerable: true, get: function() {
      return codegen_1.Name;
    } });
    Object.defineProperty(exports, "CodeGen", { enumerable: true, get: function() {
      return codegen_1.CodeGen;
    } });
    var validation_error_1 = require_validation_error();
    Object.defineProperty(exports, "ValidationError", { enumerable: true, get: function() {
      return validation_error_1.default;
    } });
    var ref_error_1 = require_ref_error();
    Object.defineProperty(exports, "MissingRefError", { enumerable: true, get: function() {
      return ref_error_1.default;
    } });
  }
});

// node_modules/@bible-strong/avatar-core/dist/surfaces.js
var n = (e, t) => Math.sign(e) * Math.abs(e) ** t;
var r = (e, t, r2, i2, a2, o3, s3) => {
  let c3 = n(Math.cos(t), o3);
  return [
    r2 / 2 * c3 * n(Math.sin(e), s3),
    i2 / 2 * n(Math.sin(t), o3),
    a2 / 2 * c3 * n(Math.cos(e), s3)
  ];
};
var i = (e, t, n2) => {
  let r2 = e.width / 2, i2 = e.depth / 2, a2 = Math.min(r2, e.height / 2), o3 = Math.max(0, (e.height - a2 * 2) / 2), s3 = o3 * 2 + Math.PI * a2, c3 = (n2 + Math.PI / 2) / Math.PI * s3, l3 = r2, u3 = 0;
  if (c3 < Math.PI * a2 / 2) {
    let e2 = -Math.PI / 2 + c3 / a2;
    l3 = r2 * Math.cos(e2), u3 = -o3 + a2 * Math.sin(e2);
  } else if (c3 <= Math.PI * a2 / 2 + o3 * 2) u3 = -o3 + c3 - Math.PI * a2 / 2;
  else {
    let e2 = (c3 - Math.PI * a2 / 2 - o3 * 2) / a2;
    l3 = r2 * Math.cos(e2), u3 = o3 + a2 * Math.sin(e2);
  }
  let d3 = r2 ? i2 / r2 : 1;
  return [
    l3 * Math.sin(t),
    u3,
    l3 * d3 * Math.cos(t)
  ];
};
var a = (e) => Math.max(0, Math.min(2, e ?? 0));
var o = (e) => 1 + a(e.roundness) / 2;
var s = 0.04;
var c = (e) => e.roundness <= 0 ? Infinity : 2 / (s + a(e.roundness) / 2 * 0.96);
var l = (e, t, n2, r2) => {
  let i2 = Math.cos(n2) * Math.sin(t), a2 = Math.sin(n2), o3 = Math.cos(n2) * Math.cos(t), s3 = Number.isFinite(r2) ? (Math.abs(i2) ** r2 + Math.abs(a2) ** r2 + Math.abs(o3) ** r2) ** (1 / r2) || 1 : Math.max(Math.abs(i2), Math.abs(a2), Math.abs(o3)) || 1;
  return [
    e.width / 2 * (i2 / s3),
    e.height / 2 * (a2 / s3),
    e.depth / 2 * (o3 / s3)
  ];
};
var u = (e, t, n2) => l(e, t, n2, o(e));
var d = (e, t, n2) => l(e, t, n2, c(e));
var f = 0.24;
var p = 0.2;
var m = 0.22;
var h = (e) => a(e.morphRoundness) / 2;
var g = (e, t, n2) => {
  let r2 = h(e), i2 = Math.max(0, Math.min(1, t)), a2 = Math.sin(i2 * Math.PI), o3 = (1 - Math.cos(i2 * Math.PI)) / 2;
  return {
    radiusScale: n2.radiusScale + (a2 - n2.radiusScale) * r2,
    verticalProgress: n2.verticalProgress + (o3 - n2.verticalProgress) * r2
  };
};
var _ = (e, t, n2, r2, i2) => {
  let a2 = 1 - i2;
  return a2 ** 3 * e + 3 * a2 * a2 * i2 * t + 3 * a2 * i2 * i2 * n2 + i2 ** 3 * r2;
};
var v = (e) => ({
  tipFraction: (e.tipRoundness ?? 0) * f,
  baseFraction: (e.baseRoundness ?? 0) * p
});
var y = (e, t) => {
  let n2 = Math.max(0, Math.min(1, t)), r2 = e.roundness * m;
  if (r2 <= 0) return {
    radiusScale: 1,
    verticalProgress: (Math.sin((n2 - 0.5) * Math.PI) + 1) / 2
  };
  if (n2 < r2) {
    let e2 = -Math.PI / 2 + n2 / r2 * (Math.PI / 2);
    return {
      radiusScale: 1 - r2 + r2 * Math.cos(e2),
      verticalProgress: (r2 + r2 * Math.sin(e2)) / 2
    };
  }
  if (n2 > 1 - r2) {
    let e2 = (n2 - (1 - r2)) / r2 * (Math.PI / 2);
    return {
      radiusScale: 1 - r2 + r2 * Math.cos(e2),
      verticalProgress: 1 - r2 / 2 + r2 * Math.sin(e2) / 2
    };
  }
  let i2 = (n2 - r2) / (1 - r2 * 2);
  return {
    radiusScale: 1,
    verticalProgress: r2 / 2 + i2 * (1 - r2)
  };
};
var b = (e, t) => g(e, t, y(e, t));
var x = (e, t, n2) => {
  let r2 = Math.max(0, Math.min(1, t)), i2 = 0, a2 = 1;
  for (let t2 = 0; t2 < 14; t2 += 1) {
    let t3 = (i2 + a2) / 2;
    n2(e, t3).verticalProgress < r2 ? i2 = t3 : a2 = t3;
  }
  return n2(e, (i2 + a2) / 2).radiusScale;
};
var S = (e, t) => {
  let n2 = Math.max(0, Math.min(1, t)), { tipFraction: r2, baseFraction: i2 } = v(e);
  if (i2 > 0 && n2 < i2) {
    let e2 = n2 / i2;
    return {
      radiusScale: _(1 - i2, 1, 1 - i2 / 2, 1 - i2, e2),
      verticalProgress: _(0, 0, i2 / 2, i2, e2)
    };
  }
  if (r2 > 0 && n2 > 1 - r2) {
    let e2 = (n2 - (1 - r2)) / r2;
    return {
      radiusScale: _(r2, r2 / 2, r2 / 4, 0, e2),
      verticalProgress: _(1 - r2, 1 - r2 / 2, 1, 1, e2)
    };
  }
  return {
    radiusScale: 1 - n2,
    verticalProgress: n2
  };
};
var C = (e, t) => g(e, t, S(e, t));
var w = (e, t, n2) => e + (t - e) * n2;
var T = (e) => w(0.01, 0.84, Math.max(0, Math.min(5, e.roundness)) / 5);
var E = (e, t) => {
  let n2 = Math.max(0, Math.min(1, (t + 1) / 2));
  return {
    widthTaper: w(Math.max(0.05, Math.min(1.5, e.topScale ?? 0.82)), Math.max(0.05, Math.min(1.5, e.bottomScale ?? 1.08)), n2),
    depthTaper: w(0.92, 1.04, n2)
  };
};
var D = (e, t, r2) => {
  let i2 = T(e), a2 = e.roundness <= 0, o3 = a2 ? Math.sin(r2) : n(Math.sin(r2), i2), { widthTaper: s3, depthTaper: c3 } = E(e, o3), l3 = a2 ? 1 : Math.max(Math.cos(r2), 0) ** i2;
  return [
    e.width / 2 * s3 * l3 * n(Math.sin(t), i2),
    e.height / 2 * o3,
    e.depth / 2 * c3 * l3 * n(Math.cos(t), i2)
  ];
};
var O = (e) => {
  let t = e.height * 0.36, n2 = e.height - t;
  return {
    coneApexY: -e.height / 2,
    coneBaseY: -e.height / 2 + t,
    bodyHeight: n2,
    bodyCenterY: e.height / 2 - n2 / 2,
    bodyWidth: e.width * 0.54,
    bodyDepth: e.depth * 0.62
  };
};
var k = (e, t, n2) => {
  let { width: a2, height: o3, depth: s3 } = e;
  switch (e.type) {
    case "sphere":
    case "mickey":
      return r(t, n2, a2, o3, s3, 1, 1);
    case "cube":
      return d(e, t, n2);
    case "cylinder": {
      let r2 = b(e, (n2 + Math.PI / 2) / Math.PI);
      return [
        a2 / 2 * r2.radiusScale * Math.sin(t),
        -o3 / 2 + o3 * r2.verticalProgress,
        s3 / 2 * r2.radiusScale * Math.cos(t)
      ];
    }
    case "cursor": {
      let r2 = O(e), i2 = (n2 + Math.PI / 2) / Math.PI, a3 = y({
        ...e,
        width: r2.bodyWidth,
        height: r2.bodyHeight,
        depth: r2.bodyDepth
      }, i2);
      return [
        r2.bodyWidth / 2 * a3.radiusScale * Math.sin(t),
        r2.bodyCenterY - r2.bodyHeight / 2 + r2.bodyHeight * a3.verticalProgress,
        r2.bodyDepth / 2 * a3.radiusScale * Math.cos(t)
      ];
    }
    case "diamond":
      return u(e, t, n2);
    case "trapezoid":
      return D(e, t, n2);
    case "capsule":
      return i(e, t, n2);
    case "cone": {
      let r2 = C(e, (n2 + Math.PI / 2) / Math.PI);
      return [
        a2 / 2 * r2.radiusScale * Math.sin(t),
        o3 / 2 - o3 * r2.verticalProgress,
        s3 / 2 * r2.radiusScale * Math.cos(t)
      ];
    }
  }
};
var A = (e, t) => [
  e[0] - t[0],
  e[1] - t[1],
  e[2] - t[2]
];
var j = ([e, t, n2]) => {
  let r2 = Math.hypot(e, t, n2) || 1;
  return [
    e / r2,
    t / r2,
    n2 / r2
  ];
};
var M = (e, t, n2) => {
  let r2 = e.type === "cone" ? -1 : 1;
  return j([
    r2 * (t[1] * n2[2] - t[2] * n2[1]),
    r2 * (t[2] * n2[0] - t[0] * n2[2]),
    r2 * (t[0] * n2[1] - t[1] * n2[0])
  ]);
};
var N = (e, t, n2) => {
  let r2 = 5e-4;
  if (e.type === "cone" && n2 >= Math.PI / 2 - r2) return [
    0,
    -1,
    0
  ];
  let i2 = k(e, t - r2, n2), a2 = k(e, t + r2, n2), o3 = k(e, t, Math.max(-Math.PI / 2, n2 - r2)), s3 = k(e, t, Math.min(Math.PI / 2, n2 + r2));
  return M(e, A(a2, i2), A(s3, o3));
};
var P = (e, t) => Math.sign(e) * Math.abs(e) ** t;
var F = (e, t, n2) => {
  let r2 = e.width / 2 || 1, i2 = e.height / 2 || 1, a2 = e.depth / 2 || 1;
  return j([
    P(t[0] / r2, n2 - 1) / r2,
    P(t[1] / i2, n2 - 1) / i2,
    P(t[2] / a2, n2 - 1) / a2
  ]);
};
var I = (e, t) => F(e, t, o(e));
var L = (e, t) => {
  let n2 = c(e);
  if (Number.isFinite(n2)) return F(e, t, n2);
  let r2 = [
    t[0] / (e.width / 2 || 1),
    t[1] / (e.height / 2 || 1),
    t[2] / (e.depth / 2 || 1)
  ], i2 = r2.reduce((e2, t2, n3) => Math.abs(t2) > Math.abs(r2[e2]) ? n3 : e2, 0);
  return [
    i2 === 0 ? Math.sign(r2[0]) : 0,
    i2 === 1 ? Math.sign(r2[1]) : 0,
    i2 === 2 ? Math.sign(r2[2]) : 0
  ];
};
var R = (e, t, n2, r2, i2) => {
  let a2 = e.width / 2 || 1, o3 = e.height / 2 || 1, s3 = e.depth / 2 || 1;
  if (!Number.isFinite(r2)) {
    let r3 = [
      Math.max(-a2, Math.min(a2, t)),
      Math.max(-o3, Math.min(o3, n2)),
      s3
    ];
    return {
      point: r3,
      normal: i2(e, r3)
    };
  }
  let c3 = Math.max(-1, Math.min(1, n2 / o3)), l3 = Math.max(0, 1 - Math.abs(c3) ** r2) ** (1 / r2), u3 = Math.max(-a2 * l3, Math.min(a2 * l3, t)), d3 = u3 / a2, f3 = Math.max(0, 1 - Math.abs(d3) ** r2 - Math.abs(c3) ** r2) ** (1 / r2), p3 = [
    u3,
    c3 * o3,
    s3 * f3
  ];
  return {
    point: p3,
    normal: i2(e, p3)
  };
};
var z = (e, t, n2, r2, i2, a2 = 0) => {
  let o3 = t - a2, s3 = Math.max(0, 1 - (e / (n2 || 1)) ** 2 - (o3 / (r2 || 1)) ** 2), c3 = i2 * Math.sqrt(s3);
  return {
    point: [
      e,
      t,
      c3
    ],
    normal: j([
      e / (n2 * n2 || 1),
      o3 / (r2 * r2 || 1),
      c3 / (i2 * i2 || 1)
    ])
  };
};
var B = (e, t, n2, r2, i2) => {
  let a2 = e.width / 2 || 1, o3 = e.depth / 2 || 1, s3 = Math.max(0, Math.min(1, 0.5 + i2 * (n2 / e.height))), c3 = x(e, s3, r2), l3 = a2 * c3, u3 = o3 * c3, d3 = Math.max(-l3, Math.min(l3, t)), f3 = l3 > 0 ? Math.max(0, 1 - (d3 / l3) ** 2) : 0, p3 = u3 * Math.sqrt(f3), m3 = 1e-4, h3 = Math.max(0, s3 - m3), g3 = Math.min(1, s3 + m3), _2 = x(e, h3, r2), v3 = (x(e, g3, r2) - _2) / (g3 - h3 || 1), y3 = Math.max(Math.sqrt(f3), 1e-4), b3 = -(o3 / a2) * d3 / (l3 * y3 || 1), S4 = i2 * o3 * v3 / (e.height * y3 || 1);
  return {
    point: [
      d3,
      n2,
      p3
    ],
    normal: j([
      -b3,
      -S4,
      1
    ])
  };
};
var V = (e, t, r2) => {
  let i2 = e.width / 2 || 1, a2 = e.height / 2 || 1, o3 = e.depth / 2 || 1, s3 = (t2, r3) => {
    let s4 = Math.max(-0.995, Math.min(0.995, r3 / a2)), c4 = T(e), l4 = e.roundness <= 0, u4 = l4 ? s4 : n(s4, 1 / c4), d4 = l4 ? 1 : Math.max(Math.sqrt(1 - u4 * u4), 0) ** c4, { widthTaper: f4, depthTaper: p4 } = E(e, s4), m4 = i2 * f4 * d4, h4 = Math.max(-m4, Math.min(m4, t2)), g4 = n(Math.max(-0.995, Math.min(0.995, h4 / Math.max(m4, 1e-3))), 1 / c4), _2 = Math.max(Math.sqrt(1 - g4 * g4), 0) ** c4;
    return [
      h4,
      s4 * a2,
      o3 * p4 * d4 * _2
    ];
  }, c3 = s3(t, r2), l3 = Math.max(0.02, e.width * 5e-4), u3 = Math.max(0.02, e.height * 5e-4), d3 = s3(t - l3, r2), f3 = s3(t + l3, r2), p3 = s3(t, r2 - u3), m3 = s3(t, r2 + u3), h3 = f3[0] - d3[0] || l3 * 2, g3 = m3[1] - p3[1] || u3 * 2;
  return {
    point: c3,
    normal: j([
      -(f3[2] - d3[2]) / h3,
      -(m3[2] - p3[2]) / g3,
      1
    ])
  };
};
var H = (e, t, n2) => {
  let r2 = e.width / 2 || 1, i2 = e.height / 2 || 1, a2 = e.depth / 2 || 1;
  switch (e.type) {
    case "sphere":
    case "mickey":
      return z(t, n2, r2, i2, a2);
    case "cube":
      return R(e, t, n2, c(e), L);
    case "capsule": {
      let e2 = Math.min(r2, i2), o3 = Math.max(0, i2 - e2);
      return z(t, n2, r2, e2, a2, n2 < -o3 ? -o3 : n2 > o3 ? o3 : n2);
    }
    case "cylinder":
      return B(e, t, n2, b, 1);
    case "cursor": {
      let r3 = O(e), i3 = B({
        ...e,
        width: r3.bodyWidth,
        height: r3.bodyHeight,
        depth: r3.bodyDepth
      }, t, n2 - r3.bodyCenterY, y, 1);
      return {
        point: [
          i3.point[0],
          i3.point[1] + r3.bodyCenterY,
          i3.point[2]
        ],
        normal: i3.normal
      };
    }
    case "cone":
      return B(e, t, n2, C, -1);
    case "diamond":
      return R(e, t, n2, o(e), I);
    case "trapezoid":
      return V(e, t, n2);
  }
};
var W = (e, t, n2) => {
  let r2 = k(e, t, n2);
  if (e.type === "sphere" || e.type === "mickey") {
    let t2 = e.width / 2 || 1, n3 = e.height / 2 || 1, i2 = e.depth / 2 || 1;
    return {
      point: r2,
      normal: j([
        r2[0] / (t2 * t2),
        r2[1] / (n3 * n3),
        r2[2] / (i2 * i2)
      ])
    };
  }
  return e.type === "cylinder" && e.roundness <= 0 && (e.morphRoundness ?? 0) <= 0 ? {
    point: r2,
    normal: j([
      Math.sin(t) / (e.width / 2 || 1),
      0,
      Math.cos(t) / (e.depth / 2 || 1)
    ])
  } : e.type === "diamond" ? {
    point: r2,
    normal: I(e, r2)
  } : e.type === "cube" ? {
    point: r2,
    normal: L(e, r2)
  } : {
    point: r2,
    normal: N(e, t, n2)
  };
};
var G = (e, t, n2, r2) => {
  let i2 = Math.max(e, t, n2);
  return i2 <= 0 ? 0 : Number.isFinite(r2) ? i2 * ((e / i2) ** r2 + (t / i2) ** r2 + (n2 / i2) ** r2) ** (1 / r2) : i2;
};
var K = 48;
var q = 64;
var J = /* @__PURE__ */ new Map();
var Y = 2;
var X = (e, t) => {
  let n2 = [
    e.type,
    e.width,
    e.height,
    e.depth,
    e.roundness,
    e.morphRoundness,
    e.tipRoundness,
    e.baseRoundness
  ].join(":"), r2 = J.get(n2);
  if (!r2) {
    r2 = /* @__PURE__ */ new Float64Array(49);
    for (let n3 = 0; n3 <= K; n3 += 1) r2[n3] = x(e, n3 / K, t);
    J.size >= q && J.clear(), J.set(n2, r2);
  }
  return r2;
};
var Z = (e, t, n2, r2) => {
  let i2 = e.width / 2 || 1, a2 = e.depth / 2 || 1, o3 = e.height || 1;
  return (e2, s3, c3) => {
    let l3 = 0.5 + n2 * (s3 - t) / o3, u3 = l3 < 0 ? -l3 : l3 > 1 ? l3 - 1 : 0, d3 = r2(l3 < 0 ? 0 : l3 > 1 ? 1 : l3) - Y * u3, f3 = e2 / i2, p3 = c3 / a2, m3 = Math.sqrt(f3 * f3 + p3 * p3) - d3;
    return Math.max(m3, Y * Math.max(-l3, l3 - 1));
  };
};
var Q = (e) => (t) => {
  let n2 = t * K, r2 = Math.min(47, Math.floor(n2));
  return e[r2] + (e[r2 + 1] - e[r2]) * (n2 - r2);
};
var $ = (e) => {
  let t = e.width / 2 || 1, n2 = e.height / 2 || 1, r2 = e.depth / 2 || 1;
  switch (e.type) {
    case "sphere":
    case "mickey":
      return (e2, i2, a2) => {
        let o3 = e2 / t, s3 = i2 / n2, c3 = a2 / r2;
        return Math.sqrt(o3 * o3 + s3 * s3 + c3 * c3) - 1;
      };
    case "cube":
    case "diamond": {
      let i2 = e.type === "cube" ? c(e) : o(e);
      return (e2, a2, o3) => G(Math.abs(e2) / t, Math.abs(a2) / n2, Math.abs(o3) / r2, i2) - 1;
    }
    case "capsule": {
      let e2 = Math.min(t, n2), i2 = Math.max(0, n2 - e2);
      return (n3, a2, o3) => {
        let s3 = n3 / t, c3 = Math.max(0, Math.abs(a2) - i2) / (e2 || 1), l3 = o3 / r2;
        return Math.sqrt(s3 * s3 + c3 * c3 + l3 * l3) - 1;
      };
    }
    case "cylinder":
      return e.roundness <= 0 && (e.morphRoundness ?? 0) <= 0 ? Z(e, 0, 1, () => 1) : Z(e, 0, 1, Q(X(e, b)));
    case "cursor": {
      let t2 = O(e), n3 = {
        ...e,
        width: t2.bodyWidth,
        height: t2.bodyHeight,
        depth: t2.bodyDepth
      };
      return Z(n3, t2.bodyCenterY, 1, n3.roundness <= 0 ? () => 1 : Q(X(n3, y)));
    }
    case "cone":
      return Z(e, 0, -1, (e.morphRoundness ?? 0) <= 0 && (e.tipRoundness ?? 0) <= 0 && (e.baseRoundness ?? 0) <= 0 ? (e2) => 1 - e2 : Q(X(e, C)));
    case "trapezoid": {
      let i2 = e.roundness <= 0 ? Infinity : 2 / T(e);
      return (a2, o3, s3) => {
        let c3 = o3 / n2, { widthTaper: l3, depthTaper: u3 } = E(e, c3);
        return G(Math.abs(a2) / (t * l3), Math.abs(c3), Math.abs(s3) / (r2 * u3), i2) - 1;
      };
    }
  }
};
var ee = (e, t, n2) => {
  let r2 = Math.cos(n2);
  if (e.type === "sphere" || e.type === "mickey") return [
    e.width / 2 * r2 * Math.sin(t),
    e.height / 2 * Math.sin(n2),
    e.depth / 2 * r2 * Math.cos(t)
  ];
  if (e.type !== "trapezoid") return k(e, t, n2);
  let i2 = r2 * Math.sin(t), a2 = Math.sin(n2), o3 = r2 * Math.cos(t), s3 = e.roundness <= 0 ? Infinity : 2 / T(e), c3 = G(Math.abs(i2), Math.abs(a2), Math.abs(o3), s3) || 1, l3 = a2 / c3, { widthTaper: u3, depthTaper: d3 } = E(e, l3);
  return [
    e.width / 2 * u3 * (i2 / c3),
    e.height / 2 * l3,
    e.depth / 2 * d3 * (o3 / c3)
  ];
};

// node_modules/@bible-strong/avatar-core/dist/geometry.js
var s2 = 620;
var c2 = 14;
var l2 = (e, t, n2) => Math.max(t, Math.min(n2, e));
var u2 = (e) => e * Math.PI / 180;
var d2 = ([e, t, n2, r2]) => {
  let i2 = Math.hypot(e, t, n2, r2) || 1;
  return [
    e / i2,
    t / i2,
    n2 / i2,
    r2 / i2
  ];
};
var f2 = ([e, t, n2, r2], [i2, a2, o3, s3]) => d2([
  e * i2 - t * a2 - n2 * o3 - r2 * s3,
  e * a2 + t * i2 + n2 * s3 - r2 * o3,
  e * o3 - t * s3 + n2 * i2 + r2 * a2,
  e * s3 + t * o3 - n2 * a2 + r2 * i2
]);
var p2 = ([e, t, n2], r2) => {
  let i2 = r2 / 2, a2 = Math.sin(i2);
  return d2([
    Math.cos(i2),
    e * a2,
    t * a2,
    n2 * a2
  ]);
};
var m2 = (e, t, n2) => {
  let r2 = p2([
    1,
    0,
    0
  ], e), i2 = p2([
    0,
    1,
    0
  ], t);
  return f2(f2(p2([
    0,
    0,
    1
  ], n2), r2), i2);
};
var y2 = (e, t, n2) => {
  let r2 = t, i2 = e.reduce((e2, t2, n3) => e2 + t2 * r2[n3], 0);
  if (i2 < 0 && (r2 = r2.map((e2) => -e2), i2 = -i2), i2 > 0.9995) return d2(e.map((e2, t2) => e2 + (r2[t2] - e2) * n2));
  let a2 = Math.acos(l2(i2, -1, 1)), o3 = Math.sin(a2), s3 = Math.sin((1 - n2) * a2) / o3, c3 = Math.sin(n2 * a2) / o3;
  return d2(e.map((e2, t2) => e2 * s3 + r2[t2] * c3));
};
var b2 = ([e, t, n2, r2], [i2, a2, o3]) => {
  let s3 = 2 * (n2 * o3 - r2 * a2), c3 = 2 * (r2 * i2 - t * o3), l3 = 2 * (t * a2 - n2 * i2);
  return [
    i2 + e * s3 + (n2 * l3 - r2 * c3),
    a2 + e * c3 + (r2 * s3 - t * l3),
    o3 + e * l3 + (t * c3 - n2 * s3)
  ];
};
var x2 = (e, t, n2 = 1) => {
  let r2 = e / 2, i2 = t / 2, a2 = Math.min(i2, r2) * l2(n2, 0, 1), o3 = [], s3 = (e2, t2) => {
    let n3 = Math.max(2, Math.ceil(Math.hypot(t2[0] - e2[0], t2[1] - e2[1]) / 1.5));
    for (let r3 = 0; r3 < n3; r3 += 1) {
      let i3 = r3 / n3;
      o3.push([e2[0] + (t2[0] - e2[0]) * i3, e2[1] + (t2[1] - e2[1]) * i3]);
    }
  }, u3 = (e2, t2, n3) => {
    for (let r3 = 0; r3 < c2; r3 += 1) {
      let i3 = n3 + r3 / c2 * (Math.PI / 2);
      o3.push([e2 + Math.cos(i3) * a2, t2 + Math.sin(i3) * a2]);
    }
  };
  return s3([-r2 + a2, -i2], [r2 - a2, -i2]), u3(r2 - a2, -i2 + a2, -Math.PI / 2), s3([r2, -i2 + a2], [r2, i2 - a2]), u3(r2 - a2, i2 - a2, 0), s3([r2 - a2, i2], [-r2 + a2, i2]), u3(-r2 + a2, i2 - a2, Math.PI / 2), s3([-r2, i2 - a2], [-r2, -i2 + a2]), u3(-r2 + a2, -i2 + a2, Math.PI), o3;
};
var S2 = (e, t) => {
  let n2 = s2 - e[2] * t, r2 = Math.abs(n2) < 1e-4 ? s2 / 1e-4 : s2 / n2;
  return [
    e[0] * r2,
    e[1] * r2,
    e[2]
  ];
};
var C2 = (e, t) => {
  let n2 = b2(e.orientation, t);
  return [
    n2[0] + e.expression.positionX,
    n2[1] + e.expression.positionY,
    n2[2] + e.expression.positionZ
  ];
};
var w2 = (e, t) => S2(C2(e, t), e.expression.perspective);
var N2 = [
  1,
  0,
  0,
  0
];
var P2 = (e, t) => t.followsHead === false ? {
  expression: e.expression,
  orientation: N2
} : e;
var F2 = (e, t = true) => e.length ? `M${e[0][0].toFixed(2)} ${e[0][1].toFixed(2)}${e.slice(1).map((e2) => `L${e2[0].toFixed(2)} ${e2[1].toFixed(2)}`).join("")}${t ? "Z" : ""}` : "";
var ne = 24;
var re = 25;
var ie = 73;
var L2 = 144;
var ae = 33;
var oe = 73;
var R2 = /* @__PURE__ */ new Map();
var se = /* @__PURE__ */ new Map();
var ce = /* @__PURE__ */ new Map();
var z2 = (e) => JSON.stringify([
  e.type,
  e.width,
  e.height,
  e.depth,
  e.roundness,
  e.morphRoundness,
  e.tipRoundness,
  e.baseRoundness,
  e.topScale,
  e.bottomScale
]);
var B2 = (e, t, n2) => (e.size >= ne && e.delete(e.keys().next().value), e.set(t, n2), n2);
var V2 = (e, t, n2) => W(e, t, n2);
var H2 = (e, t) => ({
  point: w2(e, t.point),
  normal: b2(e.orientation, t.normal)
});
var le = (e, t) => {
  let n2 = e / 120, r2 = t / 120;
  return [120 * Math.cos(r2) * Math.sin(n2), 120 * Math.sin(r2)];
};
var ue = (e, t, r2, i2) => {
  let [a2, o3] = le(r2, i2);
  return H2(e, H(t, a2, o3));
};
var de = (e, t, n2, r2, i2 = {
  x: 0,
  y: 0
}) => {
  let a2 = e.expression, o3 = n2 < 0 ? "Left" : "Right", s3 = a2[`width${o3}`], c3 = 5 + (a2[`height${o3}`] - 5) * r2, l3 = n2 * a2.spacing / 2 + a2[`positionX${o3}`] + i2.x, d3 = a2[`positionY${o3}`] + i2.y, f3 = u2(n2 < 0 ? a2.leftAngle : a2.rightAngle);
  return ((a2.eyeShape ?? "rounded") === "ellipse" ? Array.from({ length: 56 }, (e2, t2) => {
    let n3 = t2 / 56 * Math.PI * 2;
    return [Math.cos(n3) * s3 * 0.5, Math.sin(n3) * c3 * 0.5];
  }) : x2(s3, c3, a2.eyeRoundness / 100)).map(([n3, r3]) => {
    let i3 = n3 * Math.cos(f3) - r3 * Math.sin(f3), a3 = n3 * Math.sin(f3) + r3 * Math.cos(f3);
    return ue(e, t, l3 + i3, d3 + a3);
  });
};
var fe = (e, t = 14) => e.flatMap((n2, r2) => {
  let i2 = e[(r2 + 1) % e.length];
  return Array.from({ length: t }, (e2, r3) => {
    let a2 = r3 / t;
    return [n2[0] + (i2[0] - n2[0]) * a2, n2[1] + (i2[1] - n2[1]) * a2];
  });
});
var pe = (e, t, n2, r2, i2, a2) => {
  let o3 = u2(i2);
  return a2.map(([i3, a3]) => {
    let s3 = i3 * Math.cos(o3) - a3 * Math.sin(o3), c3 = i3 * Math.sin(o3) + a3 * Math.cos(o3);
    return ue(e, t, n2 + s3, r2 + c3);
  });
};
var me = (e, t) => Array.from({ length: 56 }, (n2, r2) => {
  let i2 = r2 / 56 * Math.PI * 2;
  return [Math.cos(i2) * e * 0.5, Math.sin(i2) * t * 0.5];
});
var he = (e, t, n2 = false) => {
  let r2 = n2 ? -1 : 1;
  return fe([
    [0, -t / 2 * r2],
    [e / 2, t / 2 * r2],
    [-e / 2, t / 2 * r2]
  ]);
};
var ge = (e, t, n2, r2 = false) => {
  let i2 = r2 ? -1 : 1, a2 = [
    [0, -t / 2 * i2],
    [e / 2, t / 2 * i2],
    [-e / 2, t / 2 * i2]
  ], o3 = l2(n2 / 100, 0, 1) * 0.5;
  return o3 === 0 ? fe(a2) : a2.flatMap((e2, t2) => {
    let n3 = a2[(t2 + a2.length - 1) % a2.length], r3 = a2[(t2 + 1) % a2.length], i3 = [e2[0] + (n3[0] - e2[0]) * o3, e2[1] + (n3[1] - e2[1]) * o3], s3 = [e2[0] + (r3[0] - e2[0]) * o3, e2[1] + (r3[1] - e2[1]) * o3];
    return Array.from({ length: 14 }, (t3, n4) => {
      let r4 = n4 / 13, a3 = 1 - r4;
      return [a3 * a3 * i3[0] + 2 * a3 * r4 * e2[0] + r4 * r4 * s3[0], a3 * a3 * i3[1] + 2 * a3 * r4 * e2[1] + r4 * r4 * s3[1]];
    });
  });
};
var _e = (e, t) => {
  let n2 = e.expression;
  if (!n2.noseEnabled) return [];
  let r2 = n2.noseShape === "ellipse" ? me(n2.noseWidth, n2.noseHeight) : n2.noseShape === "rounded" ? x2(n2.noseWidth, n2.noseHeight, 1) : ge(n2.noseWidth, n2.noseHeight, n2.noseRoundness, true);
  return pe(e, t, n2.noseX, n2.noseY, n2.noseAngle, r2);
};
var ve = (e, t) => {
  let n2 = e.expression;
  if (!n2.mouthEnabled) return [];
  let r2;
  if (n2.mouthShape === "ellipse") r2 = me(n2.mouthWidth, n2.mouthHeight);
  else if (n2.mouthShape === "rounded-triangle") r2 = he(n2.mouthWidth, n2.mouthHeight);
  else if (n2.mouthShape === "rounded") r2 = x2(n2.mouthWidth, n2.mouthHeight, 1);
  else {
    let e2 = Math.max(1, n2.mouthWidth / 2), t2 = Math.max(0.5, n2.mouthHeight / 2), i2 = Math.max(-1, Math.min(1, n2.mouthCurve / 100)) * n2.mouthWidth * 0.28, a2 = Array.from({ length: 29 }, (t3, r3) => {
      let a3 = r3 / 28, o4 = -e2 + n2.mouthWidth * a3, s4 = o4 / e2, c4 = i2 * (1 - s4 ** 2), l4 = -2 * i2 * o4 / e2 ** 2, u4 = Math.hypot(1, l4);
      return {
        center: [o4, c4],
        normal: [-l4 / u4, 1 / u4],
        tangent: [1 / u4, l4 / u4]
      };
    }), o3 = a2.map(({ center: e3, normal: n3 }) => [e3[0] - n3[0] * t2, e3[1] - n3[1] * t2]), s3 = a2.at(-1), c3 = Array.from({ length: 33 }, (e3, n3) => {
      let r3 = -Math.PI / 2 + n3 / 32 * Math.PI;
      return [s3.center[0] + (Math.cos(r3) * s3.tangent[0] + Math.sin(r3) * s3.normal[0]) * t2, s3.center[1] + (Math.cos(r3) * s3.tangent[1] + Math.sin(r3) * s3.normal[1]) * t2];
    }), l3 = [...a2].reverse().map(({ center: e3, normal: n3 }) => [e3[0] + n3[0] * t2, e3[1] + n3[1] * t2]), u3 = a2[0], d3 = Array.from({ length: 33 }, (e3, n3) => {
      let r3 = Math.PI / 2 + n3 / 32 * Math.PI;
      return [u3.center[0] + (Math.cos(r3) * u3.tangent[0] + Math.sin(r3) * u3.normal[0]) * t2, u3.center[1] + (Math.cos(r3) * u3.tangent[1] + Math.sin(r3) * u3.normal[1]) * t2];
    });
    r2 = [
      ...o3,
      ...c3.slice(1),
      ...l3.slice(1),
      ...d3.slice(1)
    ];
  }
  return pe(e, t, n2.mouthX, n2.mouthY, n2.mouthAngle, r2);
};
var ye = (e) => {
  let t = [], n2 = [];
  return e.forEach(({ point: e2, normal: r2 }) => {
    r2[2] > 0 ? n2.push(e2) : n2.length && (t.push(n2), n2 = []);
  }), n2.length && t.push(n2), t.filter((e2) => e2.length > 1).map((e2) => F2(e2, false)).join("");
};
var be = (e, t) => {
  let n2 = z2(t), r2 = ce.get(n2);
  if (!r2) {
    let e2 = [
      -60,
      -30,
      0,
      30,
      60
    ].map((e3) => Array.from({ length: 73 }, (n3, r3) => V2(t, u2(-180 + r3 * 5), u2(e3)))), i2 = Array.from({ length: 12 }, (e3, t2) => -150 + t2 * 30).map((e3) => Array.from({ length: 37 }, (n3, r3) => V2(t, u2(e3), u2(-90 + r3 * 5))));
    r2 = B2(ce, n2, [...e2, ...i2]);
  }
  return r2.map((t2) => ye(t2.map((t3) => H2(e, t3))));
};
var U = (e) => {
  let t = [...e].sort((e2, t2) => e2[0] - t2[0] || e2[1] - t2[1]), n2 = (e2, t2, n3) => (t2[0] - e2[0]) * (n3[1] - e2[1]) - (t2[1] - e2[1]) * (n3[0] - e2[0]), r2 = (e2) => {
    let t2 = [];
    return e2.forEach((e3) => {
      for (; t2.length >= 2 && n2(t2.at(-2), t2.at(-1), e3) <= 0; ) t2.pop();
      t2.push(e3);
    }), t2;
  };
  return [...r2(t).slice(0, -1), ...r2(t.reverse()).slice(0, -1)];
};
var W2 = (e) => {
  if (e.length < 3) return F2(e);
  let t = (t2) => e[(t2 + e.length) % e.length];
  return `M${e[0][0].toFixed(2)} ${e[0][1].toFixed(2)}${e.map((e2, n2) => {
    let r2 = t(n2 - 1), i2 = t(n2 + 1), a2 = t(n2 + 2), o3 = [
      e2[0] + (i2[0] - r2[0]) / 6,
      e2[1] + (i2[1] - r2[1]) / 6,
      e2[2]
    ], s3 = [
      i2[0] - (a2[0] - e2[0]) / 6,
      i2[1] - (a2[1] - e2[1]) / 6,
      i2[2]
    ];
    return `C${o3[0].toFixed(2)} ${o3[1].toFixed(2)} ${s3[0].toFixed(2)} ${s3[1].toFixed(2)} ${i2[0].toFixed(2)} ${i2[1].toFixed(2)}`;
  }).join("")}Z`;
};
var G2 = (e, t = 7) => e.flatMap((n2, r2) => {
  let i2 = e[(r2 + 1) % e.length], a2 = Math.max(1, Math.ceil(Math.hypot(i2[0] - n2[0], i2[1] - n2[1]) / t));
  return Array.from({ length: a2 }, (e2, t2) => {
    let r3 = t2 / a2;
    return [
      n2[0] + (i2[0] - n2[0]) * r3,
      n2[1] + (i2[1] - n2[1]) * r3,
      n2[2] + (i2[2] - n2[2]) * r3
    ];
  });
});
var xe = (e) => e.length ? e.length === 1 ? `${e[0][0].toFixed(2)} ${e[0][1].toFixed(2)}` : e.slice(0, -1).map((t, n2) => {
  let r2 = e[Math.max(0, n2 - 1)], i2 = e[n2 + 1], a2 = e[Math.min(e.length - 1, n2 + 2)], o3 = t[0] + (i2[0] - r2[0]) / 6, s3 = t[1] + (i2[1] - r2[1]) / 6, c3 = i2[0] - (a2[0] - t[0]) / 6, l3 = i2[1] - (a2[1] - t[1]) / 6;
  return `C${o3.toFixed(2)} ${s3.toFixed(2)} ${c3.toFixed(2)} ${l3.toFixed(2)} ${i2[0].toFixed(2)} ${i2[1].toFixed(2)}`;
}).join("") : "";
var K2 = (e, t) => w2(e, t);
var q2 = (e, t, n2) => Array.from({ length: 145 }, (r2, i2) => {
  let a2 = i2 / L2 * Math.PI * 2;
  return [
    e / 2 * Math.sin(a2),
    n2,
    t / 2 * Math.cos(a2)
  ];
});
var J2 = (e, t) => {
  let n2 = z2(t), i2 = R2.get(n2);
  return i2 || (i2 = Array.from({ length: ae }, (e2, n3) => {
    let i3 = -Math.PI / 2 + n3 / 32 * Math.PI;
    return Array.from({ length: oe }, (e3, n4) => {
      let a2 = -Math.PI + n4 / 72 * Math.PI * 2;
      return k(t, a2, i3);
    });
  }).flat(), B2(R2, n2, i2)), W2(G2(U(i2.map((t2) => K2(e, t2)))));
};
var Se = (e, t) => {
  if (t.roundness > 0 || (t.morphRoundness ?? 0) > 0) return J2(e, t);
  let n2 = t.height / 2;
  return W2(G2(U([...q2(t.width, t.depth, -n2), ...q2(t.width, t.depth, n2)].map((t2) => K2(e, t2)))));
};
var Ce = (t, n2) => {
  let r2 = O(n2), i2 = r2.bodyHeight / 2;
  return W2(G2(U([...q2(r2.bodyWidth, r2.bodyDepth, r2.bodyCenterY - i2), ...q2(r2.bodyWidth, r2.bodyDepth, r2.bodyCenterY + i2)].map((e) => K2(t, e)))));
};
var we = (t, n2) => {
  let r2 = O(n2), i2 = K2(t, [
    0,
    r2.coneApexY,
    0
  ]);
  return W2(G2(U([...q2(n2.width, n2.depth, r2.coneBaseY).map((e) => K2(t, e)), i2])));
};
var Te = (e, t) => {
  if ((t.morphRoundness ?? 0) > 0 || (t.tipRoundness ?? 0) > 0 || (t.baseRoundness ?? 0) > 0) return J2(e, t);
  let n2 = K2(e, [
    0,
    -t.height / 2,
    0
  ]), r2 = U([...q2(t.width, t.depth, t.height / 2).map((t2) => K2(e, t2)), n2]), i2 = r2.findIndex((e2) => Math.hypot(e2[0] - n2[0], e2[1] - n2[1]) < 0.01);
  if (i2 < 0) return W2(r2);
  let a2 = [...r2.slice(i2), ...r2.slice(0, i2)].slice(1);
  return a2.length < 2 ? F2(r2) : `M${n2[0].toFixed(2)} ${n2[1].toFixed(2)}L${a2[0][0].toFixed(2)} ${a2[0][1].toFixed(2)}${xe(a2)}L${n2[0].toFixed(2)} ${n2[1].toFixed(2)}Z`;
};
var Ee = (e, t) => {
  if (t.roundness > 0) return J2(e, t);
  let n2 = t.width / 2, r2 = t.height / 2, i2 = t.depth / 2;
  return F2(U([-1, 1].flatMap((e2) => [-1, 1].flatMap((t2) => [-1, 1].map((a2) => [
    e2 * n2,
    t2 * r2,
    a2 * i2
  ]))).map((t2) => K2(e, t2))));
};
var De = (e, t) => {
  if (t.roundness > 0) return J2(e, t);
  let n2 = t.width / 2, r2 = t.height / 2, i2 = t.depth / 2;
  return F2(U([
    [
      -n2,
      0,
      0
    ],
    [
      n2,
      0,
      0
    ],
    [
      0,
      -r2,
      0
    ],
    [
      0,
      r2,
      0
    ],
    [
      0,
      0,
      -i2
    ],
    [
      0,
      0,
      i2
    ]
  ].map((t2) => K2(e, t2))));
};
var Oe = (e, t, n2, r2, i2) => {
  let a2 = n2 + i2, o3 = Math.hypot(n2 - i2, r2 * 2), s3 = (a2 + o3) / 2, c3 = (a2 - o3) / 2;
  return s3 <= 0 || c3 <= 0 ? null : {
    centerX: e,
    centerY: t,
    majorRadius: Math.sqrt(s3),
    minorRadius: Math.sqrt(c3),
    rotation: Math.atan2(r2 * 2, n2 - i2) / 2
  };
};
var Y2 = ({ centerX: e, centerY: t, majorRadius: n2, minorRadius: r2, rotation: i2 }) => {
  let a2 = i2 * 180 / Math.PI, o3 = Math.cos(i2) * n2, s3 = Math.sin(i2) * n2, c3 = e + o3, l3 = t + s3, u3 = e - o3, d3 = t - s3;
  return `M${c3.toFixed(2)} ${l3.toFixed(2)}A${n2.toFixed(2)} ${r2.toFixed(2)} ${a2.toFixed(2)} 0 1 ${u3.toFixed(2)} ${d3.toFixed(2)}A${n2.toFixed(2)} ${r2.toFixed(2)} ${a2.toFixed(2)} 0 1 ${c3.toFixed(2)} ${l3.toFixed(2)}Z`;
};
var X2 = (e, t, n2 = [
  0,
  0,
  0
]) => {
  let r2 = [
    b2(e.orientation, [
      1,
      0,
      0
    ]),
    b2(e.orientation, [
      0,
      1,
      0
    ]),
    b2(e.orientation, [
      0,
      0,
      1
    ])
  ], i2 = C2(e, n2);
  if (Math.abs(e.expression.perspective) < 1e-4) {
    let e2 = r2.reduce((e3, n4, r3) => e3 + n4[0] * n4[0] * t[r3] * t[r3], 0), n3 = r2.reduce((e3, n4, r3) => e3 + n4[0] * n4[1] * t[r3] * t[r3], 0), a3 = r2.reduce((e3, n4, r3) => e3 + n4[1] * n4[1] * t[r3] * t[r3], 0);
    return Oe(i2[0], i2[1], e2, n3, a3);
  }
  let a2 = t.map((e2) => 1 / (e2 * e2)), o3 = Array.from({ length: 3 }, (e2, t2) => Array.from({ length: 3 }, (e3, n3) => r2.reduce((e4, r3, i3) => e4 + r3[t2] * a2[i3] * r3[n3], 0))), c3 = s2 / e.expression.perspective, l3 = [
    -i2[0],
    -i2[1],
    c3 - i2[2]
  ], u3 = [
    o3[0][0] * l3[0] + o3[0][1] * l3[1] + o3[0][2] * l3[2],
    o3[1][0] * l3[0] + o3[1][1] * l3[1] + o3[1][2] * l3[2],
    o3[2][0] * l3[0] + o3[2][1] * l3[1] + o3[2][2] * l3[2]
  ], d3 = l3[0] * u3[0] + l3[1] * u3[1] + l3[2] * u3[2] - 1, f3 = [
    u3[0],
    u3[1],
    -c3 * u3[2]
  ], p3 = [
    [
      o3[0][0],
      o3[0][1],
      -c3 * o3[0][2]
    ],
    [
      o3[1][0],
      o3[1][1],
      -c3 * o3[1][2]
    ],
    [
      -c3 * o3[2][0],
      -c3 * o3[2][1],
      c3 * c3 * o3[2][2]
    ]
  ], m3 = Array.from({ length: 3 }, (e2, t2) => Array.from({ length: 3 }, (e3, n3) => f3[t2] * f3[n3] - d3 * p3[t2][n3])), h3 = m3[0][0] * m3[1][1] - m3[0][1] * m3[0][1];
  if (Math.abs(h3) < 1e-12) return null;
  let g3 = -(m3[1][1] * m3[0][2] - m3[0][1] * m3[1][2]) / h3, _2 = (m3[0][1] * m3[0][2] - m3[0][0] * m3[1][2]) / h3, v3 = -(m3[2][2] + m3[0][2] * g3 + m3[1][2] * _2);
  if (Math.abs(v3) < 1e-12) return null;
  let y3 = m3[0][0] / v3, x4 = m3[0][1] / v3, S4 = m3[1][1] / v3, w5 = y3 * S4 - x4 * x4;
  return w5 <= 0 ? null : Oe(g3, _2, S4 / w5, -x4 / w5, y3 / w5);
};
var ke = (e, t) => {
  let n2 = X2(e, [
    t.width / 2,
    t.height / 2,
    t.depth / 2
  ]), r2 = t.width === t.height && t.height === t.depth;
  if (n2 && r2) {
    let e2 = (n2.majorRadius + n2.minorRadius) / 2;
    return Y2({
      centerX: Math.abs(n2.centerX) < 1e-4 ? 0 : n2.centerX,
      centerY: Math.abs(n2.centerY) < 1e-4 ? 0 : n2.centerY,
      majorRadius: e2,
      minorRadius: e2,
      rotation: 0
    });
  }
  return n2 ? Y2(n2) : null;
};
var Ae = (e, t) => {
  if (t.type !== "mickey") return [];
  let n2 = Math.min(t.width, t.height) * 0.23, r2 = Math.min(n2, t.depth * 0.29), i2 = t.width * 0.37, a2 = -t.height * 0.39, o3 = -t.depth * 0.12, s3 = [
    n2,
    n2,
    r2
  ];
  return [-1, 1].map((t2) => X2(e, s3, [
    t2 * i2,
    a2,
    o3
  ])).filter((e2) => e2 !== null).map(Y2);
};
var je = (e, t) => t.type === "mickey" ? Ae(e, t) : t.type === "cursor" ? [we(e, t)] : [];
var Me = (e) => Array.from({ length: L2 }, (t, n2) => {
  let r2 = n2 / L2 * Math.PI * 2, i2 = Math.cos(r2) * e.majorRadius, a2 = Math.sin(r2) * e.minorRadius;
  return [
    e.centerX + i2 * Math.cos(e.rotation) - a2 * Math.sin(e.rotation),
    e.centerY + i2 * Math.sin(e.rotation) + a2 * Math.cos(e.rotation),
    0
  ];
});
var Ne = (e) => {
  if (e.length < 3) return F2(e);
  let t = e.map((t2, n3) => {
    let r3 = e[(n3 + 1) % e.length];
    return Math.hypot(r3[0] - t2[0], r3[1] - t2[1]);
  }), n2 = [...t].sort((e2, t2) => e2 - t2), r2 = n2[Math.floor(n2.length / 2)] || 1, i2 = Math.max(8, r2 * 3.5), a2 = t.map((e2) => e2 > i2);
  return `M${e[0][0].toFixed(2)} ${e[0][1].toFixed(2)}${e.map((t2, n3) => {
    let r3 = (n3 + 1) % e.length, i3 = e[r3];
    if (a2[n3]) return `L${i3[0].toFixed(2)} ${i3[1].toFixed(2)}`;
    let o3 = a2[(n3 - 1 + e.length) % e.length] ? t2 : e[(n3 - 1 + e.length) % e.length], s3 = a2[r3] ? i3 : e[(n3 + 2) % e.length], c3 = t2[0] + (i3[0] - o3[0]) / 6, l3 = t2[1] + (i3[1] - o3[1]) / 6, u3 = i3[0] - (s3[0] - t2[0]) / 6, d3 = i3[1] - (s3[1] - t2[1]) / 6;
    return `C${c3.toFixed(2)} ${l3.toFixed(2)} ${u3.toFixed(2)} ${d3.toFixed(2)} ${i3[0].toFixed(2)} ${i3[1].toFixed(2)}`;
  }).join("")}Z`;
};
var Pe = (e, t) => {
  let n2 = t.width / 2, r2 = Math.min(n2, t.height / 2), i2 = t.depth / 2, a2 = Math.max(0, (t.height - r2 * 2) / 2), o3 = [
    n2,
    r2,
    i2
  ], s3 = X2(e, o3, [
    0,
    a2,
    0
  ]), c3 = X2(e, o3, [
    0,
    -a2,
    0
  ]);
  return !s3 || !c3 ? null : Ne(U([...Me(s3), ...Me(c3)]));
};
var Fe = (e, t) => {
  if (t.type === "sphere" || t.type === "mickey") {
    let n3 = ke(e, t);
    if (n3) return n3;
  }
  if (t.type === "capsule") {
    let n3 = Pe(e, t);
    if (n3) return n3;
  }
  if (t.type === "cylinder") return Se(e, t);
  if (t.type === "cursor") return Ce(e, t);
  if (t.type === "cone") return Te(e, t);
  if (t.type === "cube") return Ee(e, t);
  if (t.type === "diamond") return De(e, t);
  let n2 = z2(t), i2 = R2.get(n2);
  i2 || (i2 = Array.from({ length: re }, (e2, n3) => {
    let i3 = -Math.PI / 2 + n3 / 24 * Math.PI;
    return Array.from({ length: ie }, (e3, n4) => {
      let a3 = -Math.PI + n4 / 72 * Math.PI * 2;
      return k(t, a3, i3);
    });
  }).flat(), B2(R2, n2, i2));
  let a2 = U(i2.map((t2) => w2(e, t2)));
  return t.type === "trapezoid" && t.roundness <= 0 ? F2(a2) : t.type === "trapezoid" ? W2(G2(a2)) : F2(a2);
};
var Ie = (e, t) => {
  let n2 = P2(e, t), r2 = C2(n2, t.position);
  return {
    orientation: f2(n2.orientation, m2(u2(t.rotation[0]), u2(t.rotation[1]), u2(t.rotation[2]))),
    expression: {
      ...n2.expression,
      positionX: r2[0],
      positionY: r2[1],
      positionZ: r2[2]
    }
  };
};
var Le = (e, t) => t.surface.type === "trapezoid" ? Re(e, t) : Fe(Ie(e, t), t.surface);
var Re = (e, t) => {
  let n2 = P2(e, t), i2 = z2(t.surface), a2 = se.get(i2);
  a2 || (a2 = Array.from({ length: 17 }, (e2, n3) => {
    let i3 = -Math.PI / 2 + n3 / 16 * Math.PI;
    return Array.from({ length: 49 }, (e3, n4) => {
      let a3 = -Math.PI + n4 / 48 * Math.PI * 2;
      return k(t.surface, a3, i3);
    });
  }).flat(), B2(se, i2, a2));
  let o3 = m2(u2(t.rotation[0]), u2(t.rotation[1]), u2(t.rotation[2])), s3 = U(a2.map((e2) => {
    let r2 = b2(o3, e2), i3 = [
      r2[0] + t.position[0],
      r2[1] + t.position[1],
      r2[2] + t.position[2]
    ];
    return w2(n2, i3);
  }));
  return (t.surface.type === "cube" || t.surface.type === "diamond" || t.surface.type === "trapezoid") && t.surface.roundness <= 0 ? F2(s3) : W2(G2(s3));
};
var ze = 0.1;
var Be = (e, t) => {
  let n2 = P2(e, t), r2 = m2(u2(t.rotation[0]), u2(t.rotation[1]), u2(t.rotation[2])), i2 = [
    [
      1,
      0,
      0
    ],
    [
      0,
      1,
      0
    ],
    [
      0,
      0,
      1
    ]
  ].map((e2) => b2(n2.orientation, b2(r2, e2))[2]);
  return Math.hypot(i2[0] * (t.surface.width / 2), i2[1] * (t.surface.height / 2), i2[2] * (t.surface.depth / 2));
};
var Ve = (e, t) => {
  let n2 = t.map((t2) => {
    let n3 = b2(P2(e, t2).orientation, t2.position)[2];
    return {
      id: t2.id,
      path: Le(e, t2),
      depth: n3,
      front: n3 > Be(e, t2) * ze
    };
  }).sort((e2, t2) => e2.depth - t2.depth);
  return {
    backPaths: n2.filter((e2) => !e2.front).map((e2) => e2.path),
    frontPaths: n2.filter((e2) => e2.front).map((e2) => e2.path),
    backNodeIds: n2.filter((e2) => !e2.front).map((e2) => e2.id),
    frontNodeIds: n2.filter((e2) => e2.front).map((e2) => e2.id),
    frontClipPaths: n2.filter((e2) => e2.front).map(() => "")
  };
};
var Z2 = 14;
var Q2 = 28;
var He = 12;
var Ue = 3;
var We = 0.25;
var Ge = 0.77;
var Ke = (e) => [
  b2(e, [
    1,
    0,
    0
  ]),
  b2(e, [
    0,
    1,
    0
  ]),
  b2(e, [
    0,
    0,
    1
  ])
];
var qe = (e, n2, r2) => {
  let i2 = e.expression.perspective, o3 = Math.abs(i2) < 1e-4, c3 = o3 ? 0 : s2 / i2, l3 = Ke(e.orientation), u3 = C2(e, [
    0,
    0,
    0
  ]), d3 = $(n2), f3 = Ie(e, r2), p3 = Ke(f3.orientation), m3 = [
    f3.expression.positionX,
    f3.expression.positionY,
    f3.expression.positionZ
  ], h3 = $(r2.surface), g3 = (e2) => -Math.PI / 2 + e2 / Z2 * Math.PI, _2 = (e2) => -Math.PI + e2 / Q2 * Math.PI * 2, v3 = 0, y3 = 0, b3 = 0, x4 = "rim", S4 = (e2, t) => {
    let n3 = e2 < 0 ? 0 : e2 > Z2 ? Z2 : e2, i3 = e2 < 0 ? -e2 : e2 > Z2 ? e2 - Z2 : 0, s3 = ee(r2.surface, t, g3(n3)), f4 = s3[0] * (1 - i3), _3 = s3[1], S5 = s3[2] * (1 - i3);
    v3 = m3[0] + p3[0][0] * f4 + p3[1][0] * _3 + p3[2][0] * S5, y3 = m3[1] + p3[0][1] * f4 + p3[1][1] * _3 + p3[2][1] * S5, b3 = m3[2] + p3[0][2] * f4 + p3[1][2] * _3 + p3[2][2] * S5;
    let C5 = o3 ? 0 : -v3, w6 = o3 ? 0 : -y3, T6 = o3 ? 1 : c3 - b3, E6 = We / (Math.sqrt(C5 * C5 + w6 * w6 + T6 * T6) || 1);
    if (C5 *= E6, w6 *= E6, T6 *= E6, h3(f4 + p3[0][0] * C5 + p3[0][1] * w6 + p3[0][2] * T6, _3 + p3[1][0] * C5 + p3[1][1] * w6 + p3[1][2] * T6, S5 + p3[2][0] * C5 + p3[2][1] * w6 + p3[2][2] * T6) <= h3(f4, _3, S5)) return x4 = "rim", false;
    let D6 = v3 - u3[0], O5 = y3 - u3[1], k6 = b3 - u3[2], A5 = l3[0][0] * D6 + l3[0][1] * O5 + l3[0][2] * k6, j5 = l3[1][0] * D6 + l3[1][1] * O5 + l3[1][2] * k6, M5 = l3[2][0] * D6 + l3[2][1] * O5 + l3[2][2] * k6, N5 = d3(A5, j5, M5);
    return N5 <= 0 ? (x4 = "cut", false) : d3(A5 + l3[0][0] * C5 + l3[0][1] * w6 + l3[0][2] * T6, j5 + l3[1][0] * C5 + l3[1][1] * w6 + l3[1][2] * T6, M5 + l3[2][0] * C5 + l3[2][1] * w6 + l3[2][2] * T6) < N5 ? (x4 = "behind", false) : true;
  }, w5 = (e2, t) => (e2 + 1) * Q2 + t, T5 = /* @__PURE__ */ new Uint8Array(476), E5 = 0, D5 = 0;
  for (let e2 = -1; e2 <= 15; e2 += 1) for (let t = 0; t < Q2; t += 1) S4(e2, _2(t)) ? (T5[w5(e2, t)] = 1, E5 += 1, D5 += 1) : x4 !== "rim" && (D5 += 1);
  if (E5 === 0) return { kind: "none" };
  if (E5 === D5) return { kind: "whole" };
  let O4 = (e2, t, n3) => {
    if (o3) return [e2, t];
    let r3 = s2 - n3 * i2, a2 = Math.abs(r3) < 1e-4 ? s2 / 1e-4 : s2 / r3;
    return [e2 * a2, t * a2];
  }, k5 = O4(m3[0], m3[1], m3[2]), A4 = (e2) => {
    let t, n3, r3, i3;
    if (e2 < 476) t = Math.floor(e2 / Q2) - 1, n3 = e2 % Q2, r3 = t, i3 = n3 + 1;
    else {
      let a3 = e2 - 476;
      t = Math.floor(a3 / Q2) - 1, n3 = a3 % Q2, r3 = t + 1, i3 = n3;
    }
    let a2 = t, o4 = _2(n3), s3 = r3, c4 = _2(i3);
    T5[w5(t, n3)] || ([a2, s3] = [s3, a2], [o4, c4] = [c4, o4]), S4(s3, c4);
    let l4 = x4;
    for (let e3 = 0; e3 < He; e3 += 1) {
      let e4 = (a2 + s3) / 2, t2 = (o4 + c4) / 2;
      S4(e4, t2) ? (a2 = e4, o4 = t2) : (s3 = e4, c4 = t2, l4 = x4);
    }
    S4(a2, o4);
    let u4 = O4(v3, y3, b3);
    if (l4 === "rim") {
      let e3 = u4[0] - k5[0], t2 = u4[1] - k5[1], n4 = Math.hypot(e3, t2) || 1;
      u4[0] += e3 / n4 * Ue, u4[1] += t2 / n4 * Ue;
    }
    return {
      point: u4,
      edge: l4
    };
  }, j4 = /* @__PURE__ */ new Map();
  for (let e2 = -1; e2 <= Z2; e2 += 1) for (let t = 0; t < Q2; t += 1) {
    let n3 = (t + 1) % Q2, r3 = T5[w5(e2, t)], i3 = T5[w5(e2, n3)], a2 = T5[w5(e2 + 1, t)], o4 = T5[w5(e2 + 1, n3)], s3 = r3 | i3 << 1 | o4 << 2 | a2 << 3;
    if (s3 === 0 || s3 === 15) continue;
    let c4 = w5(e2, t), l4 = w5(e2 + 1, t), u4 = 476 + w5(e2, t), d4 = 476 + w5(e2, n3), f4 = (e3, t2) => j4.set(e3, t2);
    switch (s3) {
      case 1:
        f4(c4, u4);
        break;
      case 2:
        f4(d4, c4);
        break;
      case 3:
        f4(d4, u4);
        break;
      case 4:
        f4(l4, d4);
        break;
      case 5:
        f4(c4, u4), f4(l4, d4);
        break;
      case 6:
        f4(l4, c4);
        break;
      case 7:
        f4(l4, u4);
        break;
      case 8:
        f4(u4, l4);
        break;
      case 9:
        f4(c4, l4);
        break;
      case 10:
        f4(d4, c4), f4(u4, l4);
        break;
      case 11:
        f4(d4, l4);
        break;
      case 12:
        f4(u4, d4);
        break;
      case 13:
        f4(c4, d4);
        break;
      default:
        f4(u4, c4);
    }
  }
  let M4 = (e2) => e2.toFixed(2), N4 = "";
  for (; j4.size > 0; ) {
    let e2 = j4.keys().next().value, t = [], n3 = e2;
    for (; n3 !== void 0 && j4.has(n3); ) {
      t.push(A4(n3));
      let e3 = j4.get(n3);
      j4.delete(n3), n3 = e3;
    }
    if (t.length < 3) continue;
    let r3 = (e3) => t[(e3 + t.length) % t.length], i3 = (e3) => {
      let t2 = r3(e3 - 1), n4 = r3(e3), i4 = r3(e3 + 1);
      if (t2.edge !== "cut" || n4.edge !== "cut" || i4.edge !== "cut") return false;
      let a2 = n4.point[0] - t2.point[0], o4 = n4.point[1] - t2.point[1], s3 = i4.point[0] - n4.point[0], c4 = i4.point[1] - n4.point[1];
      return a2 * s3 + o4 * c4 > Ge * Math.hypot(a2, o4) * Math.hypot(s3, c4);
    };
    N4 += `M${M4(t[0].point[0])} ${M4(t[0].point[1])}`;
    for (let e3 = 0; e3 < t.length; e3 += 1) {
      let t2 = r3(e3), n4 = r3(e3 + 1);
      if (t2.edge !== "cut" || n4.edge !== "cut") {
        N4 += `L${M4(n4.point[0])} ${M4(n4.point[1])}`;
        continue;
      }
      let a2 = i3(e3) ? r3(e3 - 1) : t2, o4 = i3(e3 + 1) ? r3(e3 + 2) : n4;
      N4 += `C${M4(t2.point[0] + (n4.point[0] - a2.point[0]) / 6)} ${M4(t2.point[1] + (n4.point[1] - a2.point[1]) / 6)} ${M4(n4.point[0] - (o4.point[0] - t2.point[0]) / 6)} ${M4(n4.point[1] - (o4.point[1] - t2.point[1]) / 6)} ${M4(n4.point[0])} ${M4(n4.point[1])}`;
    }
    N4 += "Z";
  }
  return N4 ? {
    kind: "clip",
    path: N4
  } : { kind: "none" };
};
var Je = (e, t, n2, r2) => {
  let i2 = n2.map((n3) => {
    let i3 = b2(P2(e, n3).orientation, n3.position)[2], a3 = Le(e, n3);
    if (n3.color === void 0 || n3.color === r2) {
      let t2 = i3 > Be(e, n3) * ze;
      return {
        id: n3.id,
        path: a3,
        depth: i3,
        back: !t2,
        front: t2,
        clip: ""
      };
    }
    let o4 = qe(e, t, n3);
    return o4.kind === "whole" ? {
      id: n3.id,
      path: a3,
      depth: i3,
      back: false,
      front: true,
      clip: ""
    } : {
      id: n3.id,
      path: a3,
      depth: i3,
      back: true,
      front: o4.kind === "clip",
      clip: o4.kind === "clip" ? o4.path : ""
    };
  }).sort((e2, t2) => e2.depth - t2.depth), a2 = i2.filter((e2) => e2.back), o3 = i2.filter((e2) => e2.front);
  return {
    backPaths: a2.map((e2) => e2.path),
    frontPaths: o3.map((e2) => e2.path),
    backNodeIds: a2.map((e2) => e2.id),
    frontNodeIds: o3.map((e2) => e2.id),
    frontClipPaths: o3.map((e2) => e2.clip)
  };
};
var $2 = (e) => e.reduce((e2, t) => e2 + t.normal[2], 0) > 0;
var Ye = (e, t, r2 = 1, i2 = {}) => {
  let a2 = i2.eyeOutlines, o3 = ([r3, i3]) => H2(e, H(t, r3, i3)), s3 = (e2) => "shapes" in e2 ? e2.shapes.map((e3) => e3.map(o3)) : [e2.map(o3)], c3 = a2 ? s3(a2.left) : null, l3 = a2 ? s3(a2.right) : null, u3 = c3 ? c3.flat() : de(e, t, -1, r2, i2.eyeOffset), d3 = l3 ? l3.flat() : de(e, t, 1, r2, i2.eyeOffset), f3 = u3.map((e2) => e2.point), p3 = d3.map((e2) => e2.point), m3 = (e2, t2) => "shapes" in e2 ? t2.map((e3) => e3.map((e4) => e4.point)).filter((e3) => e3.length >= 3).map((t3) => e2.smooth ? W2(t3) : F2(t3)).join("") : W2(t2[0].map((e3) => e3.point)), h3 = _e(e, t), g3 = ve(e, t), _2 = i2.nodeOcclusion === "mask" ? Je(e, t, i2.bodyNodes ?? [], i2.bodyColor) : Ve(e, i2.bodyNodes ?? []), v3 = je(e, t);
  return {
    backPaths: [...v3, ..._2.backPaths],
    frontPaths: _2.frontPaths,
    backNodeIds: [...v3.map(() => null), ..._2.backNodeIds],
    frontNodeIds: _2.frontNodeIds,
    frontClipPaths: _2.frontClipPaths,
    headPath: Fe(e, t),
    leftPath: a2 ? m3(a2.left, c3) : F2(f3),
    rightPath: a2 ? m3(a2.right, l3) : F2(p3),
    nosePath: $2(h3) ? F2(h3.map((e2) => e2.point)) : "",
    mouthPath: $2(g3) ? F2(g3.map((e2) => e2.point), true) : "",
    mouthStrokeWidth: 0,
    leftVisible: $2(u3),
    rightVisible: $2(d3),
    wirePaths: i2.includeWire === false ? [] : be(e, t)
  };
};

// node_modules/@bible-strong/avatar-core/dist/index.js
var import__ = __toESM(require__(), 1);
var _e2 = {
  $schema: "https://json-schema.org/draft/2020-12/schema",
  $id: "https://avatars.bible-strong.app/schemas/avatar-definition-v1.json",
  title: "Bible Strong Avatar Definition v1",
  type: "object",
  additionalProperties: false,
  required: [
    "schema",
    "schemaVersion",
    "body",
    "colors",
    "expressions",
    "expressionOrder",
    "animations",
    "animationOrder"
  ],
  properties: {
    schema: { const: "bible-strong/avatar-definition" },
    schemaVersion: { const: 1 },
    name: {
      type: "string",
      maxLength: 120
    },
    body: { $ref: "#/$defs/body" },
    colors: { $ref: "#/$defs/colors" },
    style: { $ref: "#/$defs/style" },
    expressions: {
      type: "object",
      minProperties: 1,
      maxProperties: 128,
      required: ["neutral"],
      propertyNames: { $ref: "#/$defs/semanticKey" },
      properties: { neutral: { $ref: "#/$defs/expression" } },
      additionalProperties: { $ref: "#/$defs/expression" }
    },
    expressionOrder: {
      type: "array",
      minItems: 1,
      maxItems: 128,
      uniqueItems: true,
      items: { $ref: "#/$defs/semanticKey" }
    },
    animations: {
      type: "object",
      maxProperties: 64,
      propertyNames: { $ref: "#/$defs/semanticKey" },
      additionalProperties: { $ref: "#/$defs/animation" }
    },
    animationOrder: {
      type: "array",
      maxItems: 64,
      uniqueItems: true,
      items: { $ref: "#/$defs/semanticKey" }
    },
    standardAnimationSet: {
      const: 1,
      deprecated: true
    }
  },
  $defs: {
    semanticKey: {
      type: "string",
      maxLength: 64,
      pattern: "^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$"
    },
    hexColor: {
      type: "string",
      pattern: "^#[0-9a-f]{6}$"
    },
    boundedNumber: {
      type: "number",
      minimum: -1e4,
      maximum: 1e4
    },
    dimension: {
      type: "number",
      minimum: 1e-3,
      maximum: 1e4
    },
    roundness: {
      type: "number",
      minimum: 0,
      maximum: 2
    },
    surfaceRoundness: {
      type: "number",
      minimum: 0,
      maximum: 5
    },
    surface: {
      type: "object",
      additionalProperties: false,
      required: [
        "type",
        "width",
        "height",
        "depth",
        "roundness"
      ],
      properties: {
        type: { enum: [
          "sphere",
          "mickey",
          "cursor",
          "cube",
          "capsule",
          "cylinder",
          "cone",
          "diamond",
          "trapezoid"
        ] },
        width: { $ref: "#/$defs/dimension" },
        height: { $ref: "#/$defs/dimension" },
        depth: { $ref: "#/$defs/dimension" },
        roundness: { $ref: "#/$defs/surfaceRoundness" },
        morphRoundness: { $ref: "#/$defs/roundness" },
        tipRoundness: { $ref: "#/$defs/roundness" },
        baseRoundness: { $ref: "#/$defs/roundness" },
        topScale: {
          type: "number",
          minimum: 0.05,
          maximum: 1.5
        },
        bottomScale: {
          type: "number",
          minimum: 0.05,
          maximum: 1.5
        }
      }
    },
    nodeSurface: { allOf: [{ $ref: "#/$defs/surface" }, {
      type: "object",
      properties: { type: { enum: [
        "sphere",
        "cube",
        "capsule",
        "cylinder",
        "cone",
        "diamond",
        "trapezoid"
      ] } }
    }] },
    position: {
      type: "array",
      minItems: 3,
      maxItems: 3,
      prefixItems: [
        { $ref: "#/$defs/boundedNumber" },
        { $ref: "#/$defs/boundedNumber" },
        { $ref: "#/$defs/boundedNumber" }
      ]
    },
    rotation: {
      type: "array",
      minItems: 3,
      maxItems: 3,
      prefixItems: [
        {
          type: "number",
          minimum: -360,
          maximum: 360
        },
        {
          type: "number",
          minimum: -360,
          maximum: 360
        },
        {
          type: "number",
          minimum: -360,
          maximum: 360
        }
      ]
    },
    body: {
      type: "object",
      additionalProperties: false,
      required: ["primary", "nodes"],
      properties: {
        primary: { $ref: "#/$defs/surface" },
        nodes: {
          type: "array",
          maxItems: 16,
          items: {
            type: "object",
            additionalProperties: false,
            required: [
              "surface",
              "position",
              "rotation"
            ],
            properties: {
              color: { $ref: "#/$defs/hexColor" },
              followsHead: { type: "boolean" },
              surface: { $ref: "#/$defs/nodeSurface" },
              position: { $ref: "#/$defs/position" },
              rotation: { $ref: "#/$defs/rotation" }
            }
          }
        }
      }
    },
    colors: {
      type: "object",
      additionalProperties: false,
      required: ["body", "eyes"],
      properties: {
        body: { $ref: "#/$defs/hexColor" },
        eyes: { $ref: "#/$defs/hexColor" }
      }
    },
    style: {
      type: "object",
      additionalProperties: false,
      properties: { outline: {
        type: "object",
        additionalProperties: false,
        required: [
          "enabled",
          "color",
          "width",
          "opacity"
        ],
        properties: {
          enabled: { type: "boolean" },
          color: { $ref: "#/$defs/hexColor" },
          width: {
            type: "number",
            minimum: 0,
            maximum: 24
          },
          opacity: {
            type: "number",
            minimum: 0,
            maximum: 1
          }
        }
      } }
    },
    eye: {
      type: "object",
      additionalProperties: false,
      required: [
        "width",
        "height",
        "x",
        "y",
        "angle"
      ],
      properties: {
        width: { $ref: "#/$defs/boundedNumber" },
        height: { $ref: "#/$defs/boundedNumber" },
        x: { $ref: "#/$defs/boundedNumber" },
        y: { $ref: "#/$defs/boundedNumber" },
        angle: { $ref: "#/$defs/boundedNumber" }
      }
    },
    nose: {
      type: "object",
      additionalProperties: false,
      required: [
        "enabled",
        "shape",
        "width",
        "height",
        "x",
        "y",
        "angle"
      ],
      properties: {
        enabled: { type: "boolean" },
        shape: { enum: [
          "ellipse",
          "inverted-triangle",
          "rounded"
        ] },
        roundness: { $ref: "#/$defs/boundedNumber" },
        width: { $ref: "#/$defs/boundedNumber" },
        height: { $ref: "#/$defs/boundedNumber" },
        x: { $ref: "#/$defs/boundedNumber" },
        y: { $ref: "#/$defs/boundedNumber" },
        angle: { $ref: "#/$defs/boundedNumber" }
      }
    },
    mouth: {
      type: "object",
      additionalProperties: false,
      required: [
        "enabled",
        "shape",
        "curve",
        "width",
        "height",
        "x",
        "y",
        "angle"
      ],
      properties: {
        enabled: { type: "boolean" },
        shape: { enum: [
          "curve",
          "ellipse",
          "rounded",
          "rounded-triangle"
        ] },
        curve: { $ref: "#/$defs/boundedNumber" },
        width: { $ref: "#/$defs/boundedNumber" },
        height: { $ref: "#/$defs/boundedNumber" },
        x: { $ref: "#/$defs/boundedNumber" },
        y: { $ref: "#/$defs/boundedNumber" },
        angle: { $ref: "#/$defs/boundedNumber" }
      }
    },
    expression: {
      type: "object",
      additionalProperties: false,
      required: [
        "head",
        "eyes",
        "perspective",
        "motion"
      ],
      properties: {
        head: {
          type: "object",
          additionalProperties: false,
          required: [
            "x",
            "y",
            "z"
          ],
          properties: {
            x: { $ref: "#/$defs/boundedNumber" },
            y: { $ref: "#/$defs/boundedNumber" },
            z: { $ref: "#/$defs/boundedNumber" }
          }
        },
        position: {
          type: "object",
          additionalProperties: false,
          required: [
            "x",
            "y",
            "z"
          ],
          properties: {
            x: { $ref: "#/$defs/boundedNumber" },
            y: { $ref: "#/$defs/boundedNumber" },
            z: { $ref: "#/$defs/boundedNumber" }
          }
        },
        eyes: {
          type: "object",
          additionalProperties: false,
          required: [
            "left",
            "right",
            "spacing"
          ],
          properties: {
            left: { $ref: "#/$defs/eye" },
            right: { $ref: "#/$defs/eye" },
            spacing: { $ref: "#/$defs/boundedNumber" },
            shape: { enum: ["rounded", "ellipse"] },
            roundness: {
              type: "number",
              minimum: 0,
              maximum: 100
            }
          }
        },
        nose: { $ref: "#/$defs/nose" },
        mouth: { $ref: "#/$defs/mouth" },
        perspective: {
          type: "number",
          minimum: 0.1,
          maximum: 10
        },
        blinking: { type: "boolean" },
        motion: {
          type: "object",
          additionalProperties: false,
          required: ["eyes", "body"],
          properties: {
            eyes: { enum: [
              "none",
              "microSaccades",
              "shake"
            ] },
            body: { enum: [
              "none",
              "slowDrift",
              "shake"
            ] }
          }
        },
        colors: {
          type: "object",
          additionalProperties: false,
          minProperties: 1,
          properties: {
            body: { $ref: "#/$defs/hexColor" },
            eyes: { $ref: "#/$defs/hexColor" }
          }
        }
      }
    },
    blink: {
      type: "object",
      additionalProperties: false,
      required: [
        "enabled",
        "initialDelayMs",
        "minIntervalMs",
        "maxIntervalMs",
        "durationMs"
      ],
      properties: {
        enabled: { type: "boolean" },
        initialDelayMs: {
          type: "number",
          minimum: 0,
          maximum: 6e4
        },
        minIntervalMs: {
          type: "number",
          minimum: 250,
          maximum: 12e4
        },
        maxIntervalMs: {
          type: "number",
          minimum: 250,
          maximum: 12e4
        },
        durationMs: {
          type: "number",
          minimum: 50,
          maximum: 2e3
        }
      }
    },
    animation: {
      type: "object",
      additionalProperties: false,
      required: [
        "playbackMode",
        "steps",
        "blink"
      ],
      properties: {
        playbackMode: { enum: [
          "loop",
          "once",
          "pingPong"
        ] },
        steps: {
          type: "array",
          minItems: 1,
          maxItems: 128,
          items: {
            type: "object",
            additionalProperties: false,
            required: [
              "expression",
              "holdMs",
              "transitionMs",
              "transition"
            ],
            properties: {
              expression: { $ref: "#/$defs/semanticKey" },
              holdMs: {
                type: "number",
                minimum: 100,
                maximum: 6e4
              },
              transitionMs: {
                type: "number",
                minimum: 0,
                maximum: 5e3
              },
              transition: { enum: [
                "spring",
                "smooth",
                "snappy"
              ] }
            }
          }
        },
        blink: { $ref: "#/$defs/blink" },
        metadata: {
          type: "object",
          additionalProperties: false,
          minProperties: 1,
          properties: {
            label: {
              type: "string",
              maxLength: 120
            },
            description: {
              type: "string",
              maxLength: 512
            },
            group: {
              type: "string",
              maxLength: 64
            }
          }
        }
      }
    }
  }
};
var ve2;
var ye2 = () => ve2 ?? (ve2 = new import__.Ajv2020({
  allErrors: true,
  strict: true
}).compile(_e2));
var be2 = (e) => e.replaceAll("~", "~0").replaceAll("/", "~1");
var C3 = (e, t) => `${e}/${be2(String(t))}`;
var xe2 = (e) => {
  let t = e.propertyName;
  return t === void 0 ? e.keyword === "required" ? C3(e.instancePath, String(e.params.missingProperty)) : e.keyword === "additionalProperties" ? C3(e.instancePath, String(e.params.additionalProperty)) : e.keyword === "propertyNames" ? C3(e.instancePath, String(e.params.propertyName)) : e.instancePath : C3(e.instancePath, t);
};
var Se2 = (e) => e.instancePath === "/schemaVersion" && e.keyword === "const" ? "unsupported_version" : e.keyword;
var Ce2 = (e) => (e ?? []).map((e2) => ({
  path: xe2(e2),
  code: Se2(e2),
  message: e2.message ?? "Invalid avatar definition"
}));
var we2 = (e) => {
  let t = [], n2 = /* @__PURE__ */ new WeakSet(), r2 = (e2, i2) => {
    if (typeof e2 == "number" && !Number.isFinite(e2)) {
      t.push({
        path: i2,
        code: "non_finite_number",
        message: "Number must be finite"
      });
      return;
    }
    if (!(typeof e2 != "object" || !e2)) {
      if (n2.has(e2)) {
        t.push({
          path: i2,
          code: "cyclic_value",
          message: "Avatar definition must not be cyclic"
        });
        return;
      }
      if (n2.add(e2), !Array.isArray(e2)) {
        let r3 = Object.getPrototypeOf(e2);
        if (r3 !== Object.prototype && r3 !== null) {
          t.push({
            path: i2,
            code: "non_plain_object",
            message: "Expected a plain object"
          }), n2.delete(e2);
          return;
        }
      }
      Object.entries(e2).forEach(([e3, t2]) => r2(t2, C3(i2, e3))), n2.delete(e2);
    }
  };
  return r2(e, ""), t;
};
var Te2 = (e) => {
  let t = [], n2 = Object.keys(e.expressions), r2 = Object.keys(e.animations), i2 = (e2, n3, r3) => {
    let i3 = new Set(e2), a2 = new Set(n3);
    n3.forEach((e3) => {
      i3.has(e3) || t.push({
        path: r3,
        code: "incomplete_order",
        message: `Order is missing key '${e3}'`
      });
    }), e2.forEach((e3, n4) => {
      a2.has(e3) || t.push({
        path: C3(r3, n4),
        code: "unknown_order_key",
        message: `Unknown key '${e3}'`
      });
    });
  };
  return i2(e.expressionOrder, n2, "/expressionOrder"), i2(e.animationOrder, r2, "/animationOrder"), e.expressionOrder[0] !== "neutral" && t.push({
    path: "/expressionOrder/0",
    code: "neutral_not_first",
    message: "'neutral' must be the first expression-order entry"
  }), Object.entries(e.animations).forEach(([n3, r3]) => {
    r3.blink.minIntervalMs > r3.blink.maxIntervalMs && t.push({
      path: `/animations/${be2(n3)}/blink/minIntervalMs`,
      code: "invalid_interval_range",
      message: "minIntervalMs must be less than or equal to maxIntervalMs"
    }), r3.steps.forEach((r4, i3) => {
      r4.expression in e.expressions || t.push({
        path: `/animations/${be2(n3)}/steps/${i3}/expression`,
        code: "unknown_expression",
        message: `Unknown expression '${r4.expression}'`
      });
    });
  }), t;
};
var Ee2 = (e) => {
  if (typeof e != "object" || !e) return e;
  let t = Array.isArray(e) ? e.map((e2) => Ee2(e2)) : Object.fromEntries(Object.entries(e).map(([e2, t2]) => [e2, Ee2(t2)]));
  return Object.freeze(t);
};
var De2 = (e) => {
  let t = we2(e);
  if (t.length) return {
    ok: false,
    errors: t
  };
  let n2 = ye2();
  if (!n2(e)) return {
    ok: false,
    errors: Ce2(n2.errors)
  };
  let r2 = Te2(e);
  return r2.length ? {
    ok: false,
    errors: r2
  } : {
    ok: true,
    value: Ee2(e)
  };
};
var Oe2 = (e, t) => ({
  id: e,
  semanticKey: e,
  headX: t.head.x,
  headY: t.head.y,
  headZ: t.head.z,
  positionX: t.position?.x ?? 0,
  positionY: t.position?.y ?? 0,
  positionZ: t.position?.z ?? 0,
  widthLeft: t.eyes.left.width,
  widthRight: t.eyes.right.width,
  heightLeft: t.eyes.left.height,
  heightRight: t.eyes.right.height,
  spacing: t.eyes.spacing,
  positionXLeft: t.eyes.left.x,
  positionXRight: t.eyes.right.x,
  positionYLeft: t.eyes.left.y,
  positionYRight: t.eyes.right.y,
  leftAngle: t.eyes.left.angle,
  rightAngle: t.eyes.right.angle,
  eyeShape: t.eyes.shape ?? "rounded",
  eyeRoundness: t.eyes.roundness ?? 100,
  mouthEnabled: t.mouth?.enabled ?? false,
  mouthShape: t.mouth?.shape ?? "curve",
  mouthCurve: t.mouth?.curve ?? 45,
  mouthWidth: t.mouth?.width ?? 20,
  mouthHeight: t.mouth?.height ?? 6,
  mouthX: t.mouth?.x ?? 0,
  mouthY: t.mouth?.y ?? 35,
  mouthAngle: t.mouth?.angle ?? 0,
  noseEnabled: t.nose?.enabled ?? false,
  noseShape: t.nose?.shape ?? "inverted-triangle",
  noseRoundness: t.nose?.roundness ?? 50,
  noseWidth: t.nose?.width ?? 14,
  noseHeight: t.nose?.height ?? 11,
  noseX: t.nose?.x ?? 0,
  noseY: t.nose?.y ?? 22,
  noseAngle: t.nose?.angle ?? 0,
  perspective: t.perspective,
  blinking: t.blinking ?? false,
  eyeMotion: t.motion.eyes,
  bodyMotion: t.motion.body,
  ...t.colors?.body ? { bodyColor: t.colors.body } : {},
  ...t.colors?.eyes ? { eyeColor: t.colors.eyes } : {}
});
var ke2 = (e) => ({
  primary: { ...e.primary },
  nodes: e.nodes.map((e2, t) => ({
    id: `runtime-node-${t}`,
    name: `Runtime node ${t + 1}`,
    ...e2.color ? { color: e2.color } : {},
    ...e2.followsHead === false ? { followsHead: false } : {},
    surface: { ...e2.surface },
    position: [...e2.position],
    rotation: [...e2.rotation]
  }))
});
var Ae2 = [
  0,
  0,
  1,
  1
];
var je2 = 8;
var Me2 = 1e-6;
var w3 = (e, t, n2) => {
  let r2 = 1 - n2;
  return 3 * r2 * r2 * n2 * e + 3 * r2 * n2 * n2 * t + n2 ** 3;
};
var Ne2 = (e, t, n2) => {
  let r2 = 1 - n2;
  return 3 * r2 * r2 * e + 6 * r2 * n2 * (t - e) + 3 * n2 * n2 * (1 - t);
};
var T3 = (e, t) => {
  if (t <= 0) return 0;
  if (t >= 1) return 1;
  let [n2, r2, i2, a2] = e;
  if (n2 === r2 && i2 === a2) return t;
  let o3 = t;
  for (let e2 = 0; e2 < je2; e2 += 1) {
    let e3 = w3(n2, i2, o3) - t;
    if (Math.abs(e3) < Me2) return w3(r2, a2, o3);
    let s4 = Ne2(n2, i2, o3);
    if (Math.abs(s4) < 1e-6) break;
    o3 -= e3 / s4;
  }
  let s3 = 0, c3 = 1;
  o3 = t;
  for (let e2 = 0; e2 < 24; e2 += 1) {
    let e3 = w3(n2, i2, o3);
    if (Math.abs(e3 - t) < Me2) break;
    e3 < t ? s3 = o3 : c3 = o3, o3 = (s3 + c3) / 2;
  }
  return w3(r2, a2, o3);
};
var E3 = (e, t) => {
  let n2 = e[0];
  if (t <= n2.t) return [...n2.v];
  let r2 = e[e.length - 1];
  if (t >= r2.t) return [...r2.v];
  let i2 = 0;
  for (; e[i2 + 1].t <= t; ) i2 += 1;
  let a2 = e[i2], o3 = e[i2 + 1], s3 = o3.t - a2.t, c3 = s3 > 0 ? T3(a2.ease ?? Ae2, (t - a2.t) / s3) : 1;
  return a2.v.map((e2, t2) => e2 + (o3.v[t2] - e2) * c3);
};
var Fe2 = {
  neutral: {
    blinks: true,
    eyes: [{
      off: [0, 0],
      wid: 0.13,
      oval: [0, 0],
      path: [
        0,
        -0.155,
        0,
        0,
        0,
        0.05167,
        0,
        0,
        0,
        -0.05167,
        0,
        0.05167,
        0,
        0.155,
        0,
        -0.05167,
        0,
        0
      ]
    }, {
      off: [0, 0],
      wid: 0.13,
      oval: [0, 0],
      path: [
        0,
        -0.155,
        0,
        0,
        0,
        0.05167,
        0,
        0,
        0,
        -0.05167,
        0,
        0.05167,
        0,
        0.155,
        0,
        -0.05167,
        0,
        0
      ]
    }]
  },
  happy: {
    blinks: false,
    eyes: [{
      off: [0.03, 0.03],
      wid: 0.1305,
      oval: [0, 0],
      path: [
        0.16,
        -0.04,
        0,
        0,
        0,
        0.08837,
        0,
        0.12,
        0.08837,
        0,
        -0.08837,
        0,
        -0.16,
        -0.04,
        0,
        0.08837,
        0,
        0
      ]
    }, {
      off: [0.03, 0.03],
      wid: 0.1305,
      oval: [0, 0],
      path: [
        0.16,
        -0.04,
        0,
        0,
        0,
        0.08837,
        0,
        0.12,
        0.08837,
        0,
        -0.08837,
        0,
        -0.16,
        -0.04,
        0,
        0.08837,
        0,
        0
      ]
    }]
  },
  surprised: {
    blinks: true,
    eyes: [{
      off: [0.03, 0],
      wid: 0.21,
      oval: [0, 0],
      path: [
        0,
        -0.22,
        0,
        0,
        0,
        0.07333,
        0,
        0,
        0,
        -0.07333,
        0,
        0.07333,
        0,
        0.22,
        0,
        -0.07333,
        0,
        0
      ]
    }, {
      off: [0.03, 0],
      wid: 0.21,
      oval: [0, 0],
      path: [
        0,
        -0.22,
        0,
        0,
        0,
        0.07333,
        0,
        0,
        0,
        -0.07333,
        0,
        0.07333,
        0,
        0.22,
        0,
        -0.07333,
        0,
        0
      ]
    }]
  },
  sad: {
    blinks: false,
    eyes: [{
      off: [-0.05, 0],
      wid: 0.13,
      oval: [0, 0],
      path: [
        0.05634,
        -0.10595,
        0,
        0,
        -0.01878,
        0.03532,
        0,
        0,
        0.01878,
        -0.03532,
        -0.01878,
        0.03532,
        -0.05634,
        0.10595,
        0.01878,
        -0.03532,
        0,
        0
      ]
    }, {
      off: [-0.05, 0],
      wid: 0.13,
      oval: [0, 0],
      path: [
        0.05634,
        -0.10595,
        0,
        0,
        -0.01878,
        0.03532,
        0,
        0,
        0.01878,
        -0.03532,
        -0.01878,
        0.03532,
        -0.05634,
        0.10595,
        0.01878,
        -0.03532,
        0,
        0
      ]
    }]
  },
  sleepy: {
    blinks: false,
    eyes: [{
      off: [0.01, 0],
      wid: 0.13,
      oval: [0, 0],
      path: [
        -0.11,
        0.025,
        0,
        0,
        0.03667,
        -0.025,
        0,
        -0.0125,
        -0.03667,
        0,
        0.03667,
        0,
        0.11,
        0.025,
        -0.03667,
        -0.025,
        0,
        0
      ]
    }, {
      off: [0.01, 0],
      wid: 0.13,
      oval: [0, 0],
      path: [
        -0.11,
        0.025,
        0,
        0,
        0.03667,
        -0.025,
        0,
        -0.0125,
        -0.03667,
        0,
        0.03667,
        0,
        0.11,
        0.025,
        -0.03667,
        -0.025,
        0,
        0
      ]
    }]
  },
  squinted: {
    blinks: false,
    eyes: [{
      off: [0.01, 0],
      wid: 0.13,
      oval: [0, 0],
      path: [
        -0.12,
        0,
        0,
        0,
        0.04,
        0,
        0,
        0,
        -0.04,
        0,
        0.04,
        0,
        0.12,
        0,
        -0.04,
        0,
        0,
        0
      ]
    }, {
      off: [0.01, 0],
      wid: 0.13,
      oval: [0, 0],
      path: [
        -0.12,
        0,
        0,
        0,
        0.04,
        0,
        0,
        0,
        -0.04,
        0,
        0.04,
        0,
        0.12,
        0,
        -0.04,
        0,
        0,
        0
      ]
    }]
  },
  calm: {
    blinks: false,
    eyes: [{
      off: [0.05, 0],
      wid: 0.247,
      oval: [0.296, 0.247],
      path: [
        -0.296,
        0,
        0,
        0,
        0.09867,
        0,
        0,
        0,
        -0.09867,
        0,
        0.09867,
        0,
        0.296,
        0,
        -0.09867,
        0,
        0,
        0
      ]
    }, {
      off: [0.05, 0],
      wid: 0.247,
      oval: [0.296, 0.247],
      path: [
        -0.296,
        0,
        0,
        0,
        0.09867,
        0,
        0,
        0,
        -0.09867,
        0,
        0.09867,
        0,
        0.296,
        0,
        -0.09867,
        0,
        0,
        0
      ]
    }]
  },
  inspecting: {
    blinks: true,
    eyes: [{
      off: [0.04, 0],
      wid: 0.27,
      oval: [0, 0],
      path: [
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0
      ]
    }, {
      off: [0.04, 0],
      wid: 0.18,
      oval: [0, 0],
      path: [
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0
      ]
    }]
  },
  confused: {
    blinks: false,
    eyes: [{
      off: [-0.1, 0],
      wid: 0.1305,
      oval: [0, 0],
      path: [
        0.01,
        0.16,
        0,
        0,
        -0.06,
        -0.05333,
        -0.08,
        0,
        0,
        0.05333,
        0,
        -0.05333,
        0.01,
        -0.16,
        -0.06,
        0.05333,
        0,
        0
      ]
    }, {
      off: [-0.1, 0],
      wid: 0.1305,
      oval: [0, 0],
      path: [
        0.01,
        0.16,
        0,
        0,
        -0.06,
        -0.05333,
        -0.08,
        0,
        0,
        0.05333,
        0,
        -0.05333,
        0.01,
        -0.16,
        -0.06,
        0.05333,
        0,
        0
      ]
    }]
  }
};
var Ie2 = [
  "neutral",
  "happy",
  "surprised",
  "sad",
  "sleepy",
  "squinted",
  "calm",
  "inspecting",
  "confused"
];
var Le2 = (e) => ({
  off: [e.off[0], e.off[1]],
  tilt: 0,
  wid: e.wid,
  lidY: 1,
  oval: [e.oval[0], e.oval[1]],
  path: [...e.path]
});
var D3 = Object.fromEntries(Object.entries(Fe2).map(([e, t]) => [e, {
  blinks: t.blinks,
  eyes: [Le2(t.eyes[0]), Le2(t.eyes[1])]
}]));
var Re2 = {
  neutral: 0,
  happy: 1,
  surprised: 0,
  sad: -1,
  sleepy: 0.15,
  squinted: -0.1,
  calm: 0.4,
  inspecting: 0,
  confused: -0.35
};
var ze2 = {
  thinking: "sad",
  strange: "inspecting",
  angry: "neutral",
  inspect: "inspecting",
  squint: "squinted",
  idle: "neutral",
  smile: "happy",
  sleep: "sleepy"
};
var Be2 = (e) => {
  let t = e.trim().toLowerCase();
  return t in D3 ? t : ze2[t] ?? "neutral";
};
var O2 = (e, t, n2) => e + (t - e) * n2;
var Ve2 = (e, t, n2) => {
  let r2 = {
    off: [O2(e.off[0], t.off[0], n2), O2(e.off[1], t.off[1], n2)],
    tilt: O2(e.tilt, t.tilt, n2),
    wid: O2(e.wid, t.wid, n2),
    lidY: O2(e.lidY, t.lidY, n2),
    oval: [O2(e.oval[0], t.oval[0], n2), O2(e.oval[1], t.oval[1], n2)],
    path: e.path.map((e2, r3) => O2(e2, t.path[r3], n2))
  };
  return (e.ovalMix !== void 0 || t.ovalMix !== void 0) && (r2.ovalMix = O2(A3(e), A3(t), n2)), r2;
};
var k3 = (e) => e.oval[0] > 1e-4 && e.oval[1] > 1e-4;
var A3 = (e) => e.ovalMix ?? ot(Math.min(e.oval[0], e.oval[1]) / at);
var He2 = (e) => {
  if (k3(e)) return false;
  let t = rt(e.path, 1), [n2, r2] = t[0], [i2, a2] = t[t.length - 1], o3 = i2 - n2, s3 = a2 - r2, c3 = o3 * o3 + s3 * s3;
  if (c3 < 1e-8) return false;
  let l3 = 0;
  for (let [e2, i3] of t) {
    let t2 = ((e2 - n2) * o3 + (i3 - r2) * s3) / c3;
    l3 = Math.max(l3, Math.hypot(e2 - (n2 + t2 * o3), i3 - (r2 + t2 * s3)));
  }
  return l3 > Math.max(0.012, e.wid * 0.2);
};
var Ue2 = (e, t) => e.some(He2) || t.some(He2) ? "numbers" : e.some(k3) || t.some(k3) ? "oval" : "capsule";
var j3 = (e) => {
  let t = Math.cos(e.tilt), n2 = Math.sin(e.tilt);
  if (k3(e)) {
    let [t2, n3] = e.oval;
    return {
      center: [e.off[0], e.off[1]],
      angle: e.tilt + (t2 >= n3 ? Math.PI / 2 : 0),
      halfLength: Math.max(t2, n3),
      halfWidth: Math.min(t2, n3)
    };
  }
  let [r2, i2] = [e.path[0], e.path[1]], [a2, o3] = [e.path[12], e.path[13]], s3 = (r2 + a2) / 2, c3 = (i2 + o3) / 2, l3 = Math.hypot(a2 - r2, o3 - i2) / 2;
  return {
    center: [e.off[0] + s3 * t + c3 * n2, e.off[1] - s3 * n2 + c3 * t],
    angle: l3 < 1e-9 ? e.tilt : Math.atan2(a2 - r2, o3 - i2) + e.tilt,
    halfLength: l3 + e.wid,
    halfWidth: e.wid
  };
};
var We2 = (e, t, n2) => {
  let r2 = Math.max(0, e.halfLength - e.halfWidth), i2 = r2 / 3, a2 = {
    off: e.center,
    tilt: e.angle,
    wid: e.halfWidth,
    lidY: t,
    oval: n2 > 1e-4 ? [e.halfWidth, e.halfLength] : [0, 0],
    path: [
      0,
      -r2,
      0,
      0,
      0,
      i2,
      0,
      0,
      0,
      -i2,
      0,
      i2,
      0,
      r2,
      0,
      -i2,
      0,
      0
    ]
  };
  return n2 > 1e-4 && (a2.ovalMix = n2), a2;
};
var Ge2 = (e, t) => {
  let n2 = t - e;
  for (; n2 > Math.PI / 2; ) n2 -= Math.PI;
  for (; n2 < -Math.PI / 2; ) n2 += Math.PI;
  return n2;
};
var Ke2 = (e, t, n2) => ({
  center: [O2(e.center[0], t.center[0], n2), O2(e.center[1], t.center[1], n2)],
  angle: e.angle + Ge2(e.angle, t.angle) * n2,
  halfLength: Math.max(O2(e.halfLength, t.halfLength, n2), 1e-4),
  halfWidth: Math.max(O2(e.halfWidth, t.halfWidth, n2), 1e-4)
});
var qe2 = (e, t, n2) => {
  if (n2 <= 1e-4) return e;
  if (n2 >= 0.995) return t;
  let r2 = A3(e), i2 = k3(t), a2 = i2 ? 1 - (1 - n2) ** 3 : n2 ** 3, o3 = r2 + (+!!i2 - r2) * a2;
  return We2(Ke2(j3(e), j3(t), n2), O2(e.lidY, t.lidY, n2), o3);
};
var Je2 = (e, t, n2) => {
  if (n2 >= 0.9999) return t;
  let r2 = j3(e), i2 = j3(t), a2 = Math.max(1e-4, O2(r2.halfWidth, i2.halfWidth, n2)), o3 = O2(Math.max(0, r2.halfLength - r2.halfWidth), Math.max(0, i2.halfLength - i2.halfWidth), n2);
  return We2({
    ...Ke2(r2, i2, n2),
    halfLength: o3 + a2,
    halfWidth: a2
  }, O2(e.lidY, t.lidY, n2), 0);
};
var Ye2 = (e, t, n2) => {
  if (n2 >= 1) return [t[0], t[1]];
  let r2 = Ue2(e, t), i2 = (i3) => r2 === "oval" ? qe2(e[i3], t[i3], n2) : r2 === "capsule" ? Je2(e[i3], t[i3], n2) : Ve2(e[i3], t[i3], n2);
  return [i2(0), i2(1)];
};
var Xe = 20;
var Ze = (e, t) => {
  if (e <= 0) return [1, 1];
  let n2 = D3.inspecting.eyes[1].wid / D3.inspecting.eyes[0].wid, r2 = (1 + Math.max(-1, Math.min(1, t))) / 2;
  return [1 + (n2 ** r2 - 1) * e, 1 + ((1 / n2) ** r2 - 1) * e];
};
var Qe = (e) => Math.max(-1, Math.min(1, e / Xe));
var $e = 10;
var et = 8;
var tt = 0.42;
var nt = (e, t, n2, r2, i2) => {
  let a2 = 1 - i2;
  return a2 ** 3 * e + 3 * a2 * a2 * i2 * t + 3 * a2 * i2 * i2 * n2 + i2 ** 3 * r2;
};
var rt = (e, t) => {
  let n2 = [];
  for (let r2 = 0; r2 < 2; r2 += 1) {
    let i2 = r2 * 6, a2 = i2 + 6;
    for (let o3 = r2 === 0 ? 0 : 1; o3 <= $e; o3 += 1) {
      let r3 = o3 / $e;
      n2.push([t * nt(e[i2], e[i2] + e[i2 + 4], e[a2] + e[a2 + 2], e[a2], r3), t * nt(e[i2 + 1], e[i2 + 1] + e[i2 + 5], e[a2 + 1] + e[a2 + 3], e[a2 + 1], r3)]);
    }
  }
  return n2;
};
var it = (e, t) => {
  let n2 = 0;
  for (let t2 = 1; t2 < e.length; t2 += 1) n2 += Math.hypot(e[t2][0] - e[t2 - 1][0], e[t2][1] - e[t2 - 1][1]);
  if (n2 < 1e-6) return Array.from({ length: 32 }, (n3, r3) => {
    let i3 = r3 / 32 * Math.PI * 2;
    return [e[0][0] + Math.cos(i3) * t, e[0][1] + Math.sin(i3) * t];
  });
  let r2 = e.length - 1, i2 = (t2) => {
    let n3 = e[Math.max(0, t2 - 1)], i3 = e[Math.min(r2, t2 + 1)], a3 = i3[0] - n3[0], o4 = i3[1] - n3[1], s4 = Math.hypot(a3, o4) || 1;
    return [a3 / s4, o4 / s4];
  }, a2 = [];
  for (let n3 = 0; n3 <= r2; n3 += 1) {
    let [r3, o4] = i2(n3);
    a2.push([e[n3][0] - o4 * t, e[n3][1] + r3 * t]);
  }
  let o3 = (n3, r3) => {
    for (let i3 = 1; i3 < et; i3 += 1) {
      let o4 = r3 + Math.PI / 2 - i3 / et * Math.PI;
      a2.push([e[n3][0] + Math.cos(o4) * t, e[n3][1] + Math.sin(o4) * t]);
    }
  }, [s3, c3] = i2(r2);
  o3(r2, Math.atan2(c3, s3));
  for (let n3 = r2; n3 >= 0; --n3) {
    let [r3, o4] = i2(n3);
    a2.push([e[n3][0] + o4 * t, e[n3][1] - r3 * t]);
  }
  let [l3, u3] = i2(0);
  return o3(0, Math.atan2(-u3, -l3)), a2;
};
var at = 0.08;
var ot = (e) => {
  let t = Math.max(0, Math.min(1, e));
  return t * t * (3 - 2 * t);
};
var st = (e, t = 1, n2 = 0) => {
  let r2 = it(rt(e.path, t), e.wid * t), i2 = A3(e);
  if (i2 > 0) {
    let n3 = Math.max(e.oval[0] * t, 1e-6), a3 = Math.max(e.oval[1] * t, 1e-6);
    r2 = r2.map(([e2, t2]) => {
      let r3 = Math.hypot(e2, t2) || 1e-6, o4 = 1 / Math.hypot(e2 / r3 / n3, t2 / r3 / a3);
      return [O2(e2, e2 / r3 * o4, i2), O2(t2, t2 / r3 * o4, i2)];
    });
  }
  if (n2 > 1e-4) {
    let e2 = Infinity, t2 = -Infinity, i3 = Infinity, a3 = -Infinity;
    for (let [n3, o5] of r2) e2 = Math.min(e2, n3), t2 = Math.max(t2, n3), i3 = Math.min(i3, o5), a3 = Math.max(a3, o5);
    let o4 = t2 - e2, s3 = a3 - i3, c3 = s3 + (tt * o4 - s3) * Math.min(1, n2), l3 = (e2 + t2) / 2, u3 = (i3 + a3) / 2, d3 = Math.min(o4, c3) / 2, f3 = Math.max(o4, c3) / 2 - d3, p3 = c3 >= o4 ? [[l3, u3 - f3], [l3, u3 + f3]] : [[l3 - f3, u3], [l3 + f3, u3]];
    r2 = it(f3 < 1e-6 ? [p3[0], p3[0]] : p3, d3);
  }
  let a2 = Math.cos(e.tilt), o3 = Math.sin(e.tilt);
  return r2.map(([t2, n3]) => {
    let r3 = n3 * e.lidY;
    return [t2 * a2 + r3 * o3 + e.off[0], -t2 * o3 + r3 * a2 + e.off[1]];
  });
};
var ct = 18.38 * Math.PI / 180;
var lt = (e = 1) => ct * e;
var ut = (e, t, n2, r2 = 1) => {
  let i2 = ct * r2, a2 = e * Math.sin(i2), o3 = Math.cos(i2), s3 = Math.hypot(t, n2);
  if (s3 < 1e-9) return [a2, 0];
  let c3 = Math.sin(s3) / s3;
  return [Math.cos(s3) * a2 + c3 * t * e * o3, -(c3 * n2)];
};
var dt = 2.5;
var ft = 64;
var pt = (e) => /[MmLlHhVvCcSsQqTtAaZz]/.test(e);
var mt = (e) => {
  let t = [], n2 = 0, r2 = -1, i2 = /^[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?/;
  for (; n2 < e.length; ) {
    let a2 = e[n2];
    if (/[\s,]/.test(a2)) {
      n2 += 1;
      continue;
    }
    if (pt(a2)) {
      t.push(a2), r2 = a2 === "A" || a2 === "a" ? 0 : -1, n2 += 1;
      continue;
    }
    if (r2 >= 0 && (r2 % 7 == 3 || r2 % 7 == 4)) {
      if (a2 !== "0" && a2 !== "1") throw Error(`bad arc flag at ${n2}`);
      t.push(Number(a2)), r2 += 1, n2 += 1;
      continue;
    }
    let o3 = i2.exec(e.slice(n2));
    if (!o3) throw Error(`unexpected "${a2}" at ${n2}`);
    t.push(Number(o3[0])), r2 >= 0 && (r2 += 1), n2 += o3[0].length;
  }
  return t;
};
var ht = (e, t) => Math.max(2, Math.min(ft, Math.ceil(e / t)));
var M3 = (e, t) => Math.hypot(t[0] - e[0], t[1] - e[1]);
var gt = (e, t, n2, r2, i2, a2, o3) => {
  let [s3, c3] = [Math.abs(t[0]), Math.abs(t[1])];
  if (s3 < 1e-9 || c3 < 1e-9 || M3(e, a2) < 1e-9) return [a2];
  let l3 = n2 * Math.PI / 180, u3 = Math.cos(l3), d3 = Math.sin(l3), f3 = (e[0] - a2[0]) / 2, p3 = (e[1] - a2[1]) / 2, m3 = u3 * f3 + d3 * p3, h3 = -d3 * f3 + u3 * p3, g3 = m3 * m3 / (s3 * s3) + h3 * h3 / (c3 * c3);
  g3 > 1 && (s3 *= Math.sqrt(g3), c3 *= Math.sqrt(g3));
  let ee3 = s3 * s3 * c3 * c3 - s3 * s3 * h3 * h3 - c3 * c3 * m3 * m3, te3 = s3 * s3 * h3 * h3 + c3 * c3 * m3 * m3, ne3 = Math.sqrt(Math.max(0, ee3 / te3)) * (r2 === i2 ? -1 : 1), _2 = ne3 * s3 * h3 / c3, v3 = -ne3 * c3 * m3 / s3, re3 = u3 * _2 - d3 * v3 + (e[0] + a2[0]) / 2, y3 = d3 * _2 + u3 * v3 + (e[1] + a2[1]) / 2, ie3 = (e2, t2, n3, r3) => Math.atan2(e2 * r3 - t2 * n3, e2 * n3 + t2 * r3), ae3 = ie3(1, 0, (m3 - _2) / s3, (h3 - v3) / c3), b3 = ie3((m3 - _2) / s3, (h3 - v3) / c3, (-m3 - _2) / s3, (-h3 - v3) / c3);
  !i2 && b3 > 0 && (b3 -= Math.PI * 2), i2 && b3 < 0 && (b3 += Math.PI * 2);
  let x4 = ht(Math.abs(b3) * (s3 + c3) / 2, o3), S4 = [];
  for (let e2 = 1; e2 <= x4; e2 += 1) {
    let t2 = ae3 + b3 * e2 / x4, n3 = s3 * Math.cos(t2), r3 = c3 * Math.sin(t2);
    S4.push(e2 === x4 ? a2 : [u3 * n3 - d3 * r3 + re3, d3 * n3 + u3 * r3 + y3]);
  }
  return S4;
};
var _t = (e, t, n2, r2, i2) => {
  let a2 = ht(M3(e, t) + M3(t, n2) + M3(n2, r2), i2), o3 = [];
  for (let i3 = 1; i3 <= a2; i3 += 1) {
    let s3 = i3 / a2, c3 = 1 - s3, l3 = c3 * c3 * c3, u3 = 3 * c3 * c3 * s3, d3 = 3 * c3 * s3 * s3, f3 = s3 * s3 * s3;
    o3.push([l3 * e[0] + u3 * t[0] + d3 * n2[0] + f3 * r2[0], l3 * e[1] + u3 * t[1] + d3 * n2[1] + f3 * r2[1]]);
  }
  return o3;
};
var vt = (e, t, n2, r2) => _t(e, [e[0] + (t[0] - e[0]) * 2 / 3, e[1] + (t[1] - e[1]) * 2 / 3], [n2[0] + (t[0] - n2[0]) * 2 / 3, n2[1] + (t[1] - n2[1]) * 2 / 3], n2, r2);
var yt = (e, t = dt) => {
  let n2 = mt(e), r2 = [], i2 = null, a2 = [0, 0], o3 = [0, 0], s3 = null, c3 = "", l3 = 0, u3 = "", d3 = () => {
    let e2 = n2[l3];
    if (typeof e2 != "number") throw Error(`"${u3}" is missing a number`);
    return l3 += 1, e2;
  }, f3 = () => typeof n2[l3] == "number", p3 = (e2) => {
    i2 || (i2 = {
      points: [a2],
      closed: false
    }, r2.push(i2)), i2.points.push(e2), a2 = e2;
  };
  for (; l3 < n2.length; ) {
    let e2 = n2[l3];
    if (typeof e2 == "string") u3 = e2, l3 += 1;
    else if (u3) u3 === "M" ? u3 = "L" : u3 === "m" && (u3 = "l");
    else throw Error("path data must start with a command");
    let m3 = u3 === u3.toLowerCase(), h3 = (e3, t2) => m3 ? [a2[0] + e3, a2[1] + t2] : [e3, t2], g3 = u3.toUpperCase();
    switch (g3) {
      case "M": {
        let e3 = h3(d3(), d3());
        a2 = e3, o3 = e3, i2 = {
          points: [e3],
          closed: false
        }, r2.push(i2), s3 = null;
        break;
      }
      case "L":
        p3(h3(d3(), d3())), s3 = null;
        break;
      case "H": {
        let e3 = d3();
        p3([m3 ? a2[0] + e3 : e3, a2[1]]), s3 = null;
        break;
      }
      case "V": {
        let e3 = d3();
        p3([a2[0], m3 ? a2[1] + e3 : e3]), s3 = null;
        break;
      }
      case "C": {
        let e3 = h3(d3(), d3()), n3 = h3(d3(), d3()), r3 = h3(d3(), d3()), i3 = a2;
        for (let a3 of _t(i3, e3, n3, r3, t)) p3(a3);
        s3 = n3;
        break;
      }
      case "S": {
        let e3 = h3(d3(), d3()), n3 = h3(d3(), d3()), r3 = a2, i3 = s3 && /[CcSs]/.test(c3) ? [2 * r3[0] - s3[0], 2 * r3[1] - s3[1]] : r3;
        for (let a3 of _t(r3, i3, e3, n3, t)) p3(a3);
        s3 = e3;
        break;
      }
      case "Q": {
        let e3 = h3(d3(), d3()), n3 = h3(d3(), d3()), r3 = a2;
        for (let i3 of vt(r3, e3, n3, t)) p3(i3);
        s3 = e3;
        break;
      }
      case "T": {
        let e3 = h3(d3(), d3()), n3 = a2, r3 = s3 && /[QqTt]/.test(c3) ? [2 * n3[0] - s3[0], 2 * n3[1] - s3[1]] : n3;
        for (let i3 of vt(n3, r3, e3, t)) p3(i3);
        s3 = r3;
        break;
      }
      case "A": {
        let e3 = [d3(), d3()], n3 = d3(), r3 = d3() === 1, i3 = d3() === 1, o4 = h3(d3(), d3());
        for (let s4 of gt(a2, e3, n3, r3, i3, o4, t)) p3(s4);
        s3 = null;
        break;
      }
      case "Z": {
        let e3 = i2;
        e3 && (e3.closed = true), a2 = o3, i2 = null, s3 = null;
        break;
      }
      default:
        throw Error(`unknown command "${u3}"`);
    }
    if (c3 = u3, g3 === "Z" && f3()) throw Error('"Z" takes no numbers');
  }
  return r2.map((e2) => ({
    closed: e2.closed,
    points: e2.points.filter((t2, n3) => n3 === 0 || M3(t2, e2.points[n3 - 1]) > 1e-9)
  })).filter((e2) => e2.points.length > 0);
};
var bt = (e, t) => {
  if (e.length <= 2 || t <= 0) return e.map((e2) => [e2[0], e2[1]]);
  let n2 = Array(e.length).fill(false);
  n2[0] = true, n2[e.length - 1] = true;
  let r2 = [[0, e.length - 1]];
  for (; r2.length; ) {
    let [i2, a2] = r2.pop(), [o3, s3] = e[i2], [c3, l3] = e[a2], u3 = Math.hypot(c3 - o3, l3 - s3), d3 = -1, f3 = -1;
    for (let t2 = i2 + 1; t2 < a2; t2 += 1) {
      let [n3, r3] = e[t2], i3 = u3 < 1e-12 ? Math.hypot(n3 - o3, r3 - s3) : Math.abs((c3 - o3) * (s3 - r3) - (o3 - n3) * (l3 - s3)) / u3;
      i3 > d3 && (d3 = i3, f3 = t2);
    }
    d3 > t && f3 > 0 && (n2[f3] = true, r2.push([i2, f3], [f3, a2]));
  }
  return e.filter((e2, t2) => n2[t2]).map((e2) => [e2[0], e2[1]]);
};
var N3 = (e) => {
  let t = 0;
  for (let n2 = 0; n2 < e.length; n2 += 1) {
    let [r2, i2] = e[n2], [a2, o3] = e[(n2 + 1) % e.length];
    t += r2 * o3 - a2 * i2;
  }
  return t;
};
var xt = 0.6;
var P3 = xt / 100;
var wt = 0.45;
var Tt = 8;
var Et = 20;
var Dt = 4;
var F3 = (e, t) => [e[0] - t[0], e[1] - t[1]];
var Ot = ([e, t]) => Math.hypot(e, t);
var I3 = (e) => {
  let t = Ot(e) || 1;
  return [e[0] / t, e[1] / t];
};
var L3 = ([e, t]) => [-t, e];
var R3 = (e) => N3(e) < 0 ? e.reverse() : e;
var kt = (e, t, n2 = Et) => Array.from({ length: n2 }, (r2, i2) => {
  let a2 = i2 / n2 * Math.PI * 2;
  return [e[0] + Math.cos(a2) * t, e[1] + Math.sin(a2) * t];
});
var At = (e, t, n2, r2) => {
  let i2 = L3(t);
  if (r2 === "round") {
    let t2 = [], r3 = Math.atan2(-i2[1], -i2[0]);
    for (let i3 = 1; i3 < Tt; i3 += 1) {
      let a2 = r3 + i3 / Tt * Math.PI;
      t2.push([e[0] + Math.cos(a2) * n2, e[1] + Math.sin(a2) * n2]);
    }
    return t2;
  }
  if (r2 === "square") {
    let r3 = [e[0] + t[0] * n2, e[1] + t[1] * n2];
    return [[r3[0] - i2[0] * n2, r3[1] - i2[1] * n2], [r3[0] + i2[0] * n2, r3[1] + i2[1] * n2]];
  }
  return [];
};
var jt = (e, t, n2, r2) => {
  let i2 = e.length - 1, a2 = e.slice(1).map((t2, n3) => I3(F3(t2, e[n3]))), o3 = (e2) => {
    let t2 = a2[Math.max(0, e2 - 1)], n3 = a2[Math.min(a2.length - 1, e2)], r3 = I3([t2[0] + n3[0], t2[1] + n3[1]]), i3 = Math.max(0.3, r3[0] * n3[0] + r3[1] * n3[1]), o4 = L3(r3);
    return [o4[0] / i3, o4[1] / i3];
  }, s3 = t * 0.02, c3 = e.map((e2) => [e2[0], e2[1]]);
  if (n2 === "butt" && (c3[0] = [c3[0][0] - a2[0][0] * s3, c3[0][1] - a2[0][1] * s3]), r2 === "butt") {
    let e2 = a2[a2.length - 1];
    c3[i2] = [c3[i2][0] + e2[0] * s3, c3[i2][1] + e2[1] * s3];
  }
  let l3 = [];
  for (let e2 = 0; e2 <= i2; e2 += 1) {
    let n3 = o3(e2);
    l3.push([c3[e2][0] + n3[0] * t, c3[e2][1] + n3[1] * t]);
  }
  l3.push(...At(c3[i2], a2[a2.length - 1], t, r2).reverse());
  for (let e2 = i2; e2 >= 0; --e2) {
    let n3 = o3(e2);
    l3.push([c3[e2][0] - n3[0] * t, c3[e2][1] - n3[1] * t]);
  }
  let u3 = a2[0];
  return l3.push(...At(c3[0], [-u3[0], -u3[1]], t, n2).reverse()), R3(l3);
};
var Mt = (e, t, n2, r2, i2) => {
  if (i2 === "round") return kt(e, r2);
  let a2 = t[0] * n2[1] - t[1] * n2[0] > 0 ? -1 : 1, o3 = [e[0] + L3(t)[0] * r2 * a2, e[1] + L3(t)[1] * r2 * a2], s3 = [e[0] + L3(n2)[0] * r2 * a2, e[1] + L3(n2)[1] * r2 * a2];
  if (i2 === "miter") {
    let i3 = I3([o3[0] + s3[0] - 2 * e[0], o3[1] + s3[1] - 2 * e[1]]), a3 = Math.acos(Math.max(-1, Math.min(1, t[0] * n2[0] + t[1] * n2[1]))) / 2, c3 = r2 / Math.max(Math.cos(a3), 1e-6);
    if (c3 / r2 <= Dt) return R3([
      e,
      o3,
      [e[0] + i3[0] * c3, e[1] + i3[1] * c3],
      s3
    ]);
  }
  return R3([
    e,
    o3,
    s3
  ]);
};
var Nt = (e, t, n2, r2) => {
  let i2 = e.points;
  if (t <= 0 || !i2.length) return [];
  if (i2.length === 1) {
    if (n2 === "round") return [kt(i2[0], t)];
    if (n2 === "square") {
      let [e2, n3] = i2[0];
      return [[
        [e2 - t, n3 - t],
        [e2 + t, n3 - t],
        [e2 + t, n3 + t],
        [e2 - t, n3 + t]
      ]];
    }
    return [];
  }
  let a2 = e.closed && i2.length > 2, o3 = i2.length, s3 = (e2) => i2[(e2 % o3 + o3) % o3], c3 = (e2) => I3(F3(s3(e2), s3(e2 - 1))), l3 = (e2) => I3(F3(s3(e2 + 1), s3(e2))), u3 = [];
  for (let e2 = +!a2; e2 < (a2 ? o3 : o3 - 1); e2 += 1) {
    let n3 = c3(e2), i3 = l3(e2), a3 = Math.acos(Math.max(-1, Math.min(1, n3[0] * i3[0] + n3[1] * i3[1]))), o4 = Math.min(Ot(F3(s3(e2), s3(e2 - 1))), Ot(F3(s3(e2 + 1), s3(e2))));
    a3 > wt ? u3.push({
      index: e2,
      join: r2
    }) : a3 > 1e-3 && o4 / a3 < t && u3.push({
      index: e2,
      join: "round"
    });
  }
  let d3 = [], f3 = (e2, t2) => {
    let n3 = [];
    for (let r3 = e2; r3 <= t2; r3 += 1) n3.push(s3(r3));
    return n3;
  };
  if (a2) {
    let e2 = u3.length ? u3.map((e3) => e3.index) : [0, Math.floor(o3 / 2)];
    for (let n3 = 0; n3 < e2.length; n3 += 1) {
      let r3 = e2[n3], i3 = n3 + 1 < e2.length ? e2[n3 + 1] : e2[0] + o3;
      d3.push(jt(f3(r3, i3), t, "butt", "butt"));
    }
    if (!u3.length) for (let n3 of e2) d3.push(kt(s3(n3), t));
  } else {
    let e2 = [
      0,
      ...u3.map((e3) => e3.index),
      o3 - 1
    ];
    for (let r3 = 0; r3 + 1 < e2.length; r3 += 1) {
      let i3 = e2[r3], a3 = e2[r3 + 1];
      d3.push(jt(f3(i3, a3), t, i3 === 0 ? n2 : "butt", a3 === o3 - 1 ? n2 : "butt"));
    }
  }
  for (let e2 of u3) {
    let n3 = Mt(s3(e2.index), c3(e2.index), l3(e2.index), t, e2.join);
    n3 && d3.push(n3);
  }
  return d3;
};
var Pt = (e, t) => {
  let n2 = false;
  for (let r2 = 0, i2 = t.length - 1; r2 < t.length; i2 = r2++) {
    let [a2, o3] = t[r2], [s3, c3] = t[i2];
    o3 > e[1] != c3 > e[1] && e[0] < (s3 - a2) * (e[1] - o3) / (c3 - o3) + a2 && (n2 = !n2);
  }
  return n2;
};
var Ft = (e, t) => {
  let n2 = e.filter((e2) => e2.length >= 3 && Math.abs(N3(e2)) > 1e-12);
  if (!n2.length) return [];
  if (t === "evenodd") return n2.map((e2) => {
    let t2 = n2.filter((t3) => t3 !== e2 && Pt(e2[0], t3)).length, r3 = R3(e2.map((e3) => [e3[0], e3[1]]));
    return t2 % 2 == 1 ? r3.reverse() : r3;
  });
  let r2 = N3(n2.reduce((e2, t2) => Math.abs(N3(t2)) > Math.abs(N3(e2)) ? t2 : e2)) < 0;
  return n2.map((e2) => r2 ? [...e2].reverse() : e2);
};
var It = (e) => e.reduce((e2, t) => e2 + t.length, 0);
var Lt = (e, t, n2, r2) => {
  let i2 = ([e2, n3]) => [t * (e2 - 50) * P3, -(n3 - 50) * P3], a2 = (t2) => {
    let a3 = [];
    return e.forEach((e2, o4) => {
      let s4;
      try {
        s4 = yt(e2.d);
      } catch (e3) {
        n2.push(`${r2} mark ${o4 + 1}: ${e3.message}`);
        return;
      }
      let c3 = s4.map((e3) => {
        let n3 = e3.points.map(i2), r3 = e3.closed ? bt([...n3, n3[0]], t2).slice(0, -1) : bt(n3, t2);
        return {
          points: r3.length ? r3 : n3.slice(0, 1),
          closed: e3.closed
        };
      });
      if (e2.fill !== false && a3.push(...Ft(c3.map((e3) => e3.points.map((e4) => [...e4])), e2.fillRule ?? "nonzero")), e2.stroke && e2.stroke.width > 0) {
        let t3 = e2.stroke.width / 2 * P3;
        for (let n3 of c3) a3.push(...Nt(n3, t3, e2.stroke.cap ?? "butt", e2.stroke.join ?? "miter"));
      }
    }), a3;
  }, o3 = 0.15 * P3, s3 = a2(o3);
  for (; It(s3) > 600 && o3 < 4 * P3; ) o3 *= 1.6, s3 = a2(o3);
  return It(s3) > 600 && n2.push(`${r2} has ${It(s3)} points, more than 600: simplify it`), !s3.length && e.length && n2.push(`${r2} draws nothing`), s3;
};
var Rt = [
  "neutral",
  "happy",
  "surprised",
  "sad",
  "sleepy",
  "squinted",
  "calm",
  "inspecting",
  "confused",
  "blink",
  "thinking",
  "strange",
  "angry",
  "inspect",
  "squint",
  "idle",
  "smile",
  "sleep"
];
var zt = (e) => typeof e != "string" || !e.trim() ? "a face needs a name" : e === e.trim() ? Rt.includes(e.toLowerCase()) ? `"${e}" is the name of a built-in face` : null : "a face name has no spaces at its ends";
var Bt = (e) => {
  if (!e || typeof e != "object") return false;
  let t = e;
  if (typeof t.d != "string" || t.fill !== void 0 && typeof t.fill != "boolean" || t.fillRule !== void 0 && t.fillRule !== "nonzero" && t.fillRule !== "evenodd") return false;
  if (t.stroke !== void 0) {
    let e2 = t.stroke;
    if (!e2 || typeof e2 != "object" || typeof e2.width != "number" || !(e2.width >= 0) || e2.cap !== void 0 && ![
      "round",
      "butt",
      "square"
    ].includes(e2.cap) || e2.join !== void 0 && ![
      "round",
      "miter",
      "bevel"
    ].includes(e2.join)) return false;
  }
  return true;
};
var Vt = (e) => {
  if (!e || typeof e != "object") return "a face is an object";
  let t = e, n2 = zt(t.name);
  if (n2) return n2;
  if (t.blinks !== void 0 && typeof t.blinks != "boolean") return '"blinks" is true or false';
  if (t.smile !== void 0 && (typeof t.smile != "number" || t.smile < -1 || t.smile > 1)) return '"smile" is a number from -1 to 1';
  let r2 = t.eyes;
  if (!r2 || typeof r2 != "object") return 'a face has "eyes", with "left" and maybe "right"';
  for (let e2 of ["left", "right"]) {
    let t2 = r2[e2];
    if (e2 === "right" && t2 === void 0) continue;
    if (!Array.isArray(t2) || !t2.length) return `"eyes.${e2}" is a list of marks`;
    let n3 = t2.findIndex((e3) => !Bt(e3));
    if (n3 >= 0) return `"eyes.${e2}" mark ${n3 + 1} needs "d", and "fill", "fillRule" and "stroke" as the guide says`;
  }
  return null;
};
var Ht = (e) => {
  let t = Vt(e);
  if (t) throw Error(t);
  let n2 = [], r2 = Lt(e.eyes.left, -1, n2, "left eye"), i2 = e.eyes.right ? Lt(e.eyes.right, 1, n2, "right eye") : r2;
  return {
    face: {
      name: e.name,
      blinks: e.blinks ?? true,
      smile: e.smile ?? 0,
      eyes: [{
        kind: "drawn",
        shapes: r2
      }, {
        kind: "drawn",
        shapes: i2
      }]
    },
    problems: n2
  };
};
var Ut = 0.4;
var Wt = 0.42;
var Gt = (e, t = 1, n2 = 0) => {
  let r2 = Math.max(0, Math.min(1, e.shut ?? 0)), i2 = Math.max(0, Math.min(1, n2)), a2 = e.shapes.map((e2) => e2.map(([e3, n3]) => [e3 * t, n3 * t]));
  if (i2 <= 1e-4 && r2 <= 1e-4) return a2;
  let o3 = Infinity, s3 = -Infinity, c3 = Infinity, l3 = -Infinity;
  for (let e2 of a2) for (let [t2, n3] of e2) o3 = Math.min(o3, t2), s3 = Math.max(s3, t2), c3 = Math.min(c3, n3), l3 = Math.max(l3, n3);
  let u3 = l3 - c3;
  if (!(u3 > 0)) return a2;
  let d3 = (1 + (Math.min(1, Wt * (s3 - o3) / u3) - 1) * i2) * (1 + -0.97 * r2), f3 = c3 + Ut * u3;
  return a2 = a2.map((e2) => e2.map(([e3, t2]) => [e3, f3 + (t2 - f3) * d3])), a2;
};
var z3 = [
  1,
  0,
  0,
  1,
  0,
  0
];
var B3 = (e, t) => [
  e[0] * t[0] + e[2] * t[1],
  e[1] * t[0] + e[3] * t[1],
  e[0] * t[2] + e[2] * t[3],
  e[1] * t[2] + e[3] * t[3],
  e[0] * t[4] + e[2] * t[5] + e[4],
  e[1] * t[4] + e[3] * t[5] + e[5]
];
var Kt = (e, [t, n2]) => [e[0] * t + e[2] * n2 + e[4], e[1] * t + e[3] * n2 + e[5]];
var qt = (e) => (e.match(/[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?/g) ?? []).map(Number);
var Jt = (e) => {
  if (!e) return z3;
  let t = z3;
  for (let [, n2, r2] of e.matchAll(/(\w+)\s*\(([^)]*)\)/g)) {
    let e2 = qt(r2), i2 = z3;
    if (n2 === "matrix" && e2.length === 6) i2 = e2;
    else if (n2 === "translate") i2 = [
      1,
      0,
      0,
      1,
      e2[0] ?? 0,
      e2[1] ?? 0
    ];
    else if (n2 === "scale") i2 = [
      e2[0] ?? 1,
      0,
      0,
      e2[1] ?? e2[0] ?? 1,
      0,
      0
    ];
    else if (n2 === "rotate") {
      let t2 = (e2[0] ?? 0) * Math.PI / 180, [n3, r3] = [e2[1] ?? 0, e2[2] ?? 0], a2 = Math.cos(t2), o3 = Math.sin(t2);
      i2 = B3(B3([
        1,
        0,
        0,
        1,
        n3,
        r3
      ], [
        a2,
        o3,
        -o3,
        a2,
        0,
        0
      ]), [
        1,
        0,
        0,
        1,
        -n3,
        -r3
      ]);
    } else n2 === "skewX" ? i2 = [
      1,
      0,
      Math.tan((e2[0] ?? 0) * Math.PI / 180),
      1,
      0,
      0
    ] : n2 === "skewY" && (i2 = [
      1,
      Math.tan((e2[0] ?? 0) * Math.PI / 180),
      0,
      1,
      0,
      0
    ]);
    t = B3(t, i2);
  }
  return t;
};
var Yt = /* @__PURE__ */ new Set([
  "defs",
  "clippath",
  "mask",
  "symbol",
  "pattern",
  "filter",
  "lineargradient",
  "radialgradient",
  "style",
  "script",
  "text",
  "foreignobject",
  "switch",
  "marker"
]);
var Xt = /* @__PURE__ */ new Set([
  "title",
  "desc",
  "metadata"
]);
var Zt = /* @__PURE__ */ new Set([
  "path",
  "line",
  "polyline",
  "polygon",
  "circle",
  "ellipse",
  "rect"
]);
var Qt = (e, t) => {
  let n2 = (e2, n3 = 0) => {
    let r2 = parseFloat(t[e2] ?? "");
    return Number.isFinite(r2) ? r2 : n3;
  };
  switch (e) {
    case "path":
      return t.d ?? null;
    case "line":
      return `M${n2("x1")} ${n2("y1")}L${n2("x2")} ${n2("y2")}`;
    case "polyline":
    case "polygon": {
      let n3 = qt(t.points ?? "");
      if (n3.length < 4) return null;
      let r2 = `M${n3[0]} ${n3[1]}`;
      for (let e2 = 2; e2 + 1 < n3.length; e2 += 2) r2 += `L${n3[e2]} ${n3[e2 + 1]}`;
      return e === "polygon" ? `${r2}Z` : r2;
    }
    case "circle":
    case "ellipse": {
      let [t2, r2] = [n2("cx"), n2("cy")], i2 = n2(e === "circle" ? "r" : "rx"), a2 = n2(e === "circle" ? "r" : "ry");
      return i2 > 0 && a2 > 0 ? `M${t2 - i2} ${r2}A${i2} ${a2} 0 1 0 ${t2 + i2} ${r2}A${i2} ${a2} 0 1 0 ${t2 - i2} ${r2}Z` : null;
    }
    case "rect": {
      let [e2, r2, i2, a2] = [
        n2("x"),
        n2("y"),
        n2("width"),
        n2("height")
      ];
      if (!(i2 > 0 && a2 > 0)) return null;
      let o3 = t.rx === void 0 ? t.ry === void 0 ? 0 : n2("ry") : n2("rx"), s3 = t.ry === void 0 ? o3 : n2("ry");
      return o3 = Math.min(o3, i2 / 2), s3 = Math.min(s3, a2 / 2), o3 > 0 && s3 > 0 ? `M${e2 + o3} ${r2}H${e2 + i2 - o3}A${o3} ${s3} 0 0 1 ${e2 + i2} ${r2 + s3}V${r2 + a2 - s3}A${o3} ${s3} 0 0 1 ${e2 + i2 - o3} ${r2 + a2}H${e2 + o3}A${o3} ${s3} 0 0 1 ${e2} ${r2 + a2 - s3}V${r2 + s3}A${o3} ${s3} 0 0 1 ${e2 + o3} ${r2}Z` : `M${e2} ${r2}H${e2 + i2}V${r2 + a2}H${e2}Z`;
    }
  }
  return null;
};
var $t = (e) => {
  let t = {};
  for (let [, n2, , r2, i2] of e.matchAll(/([\w:.-]+)\s*=\s*("([^"]*)"|'([^']*)')/g)) t[n2.toLowerCase()] = r2 ?? i2 ?? "";
  for (let e2 of (t.style ?? "").split(";")) {
    let n2 = e2.indexOf(":");
    n2 > 0 && (t[e2.slice(0, n2).trim().toLowerCase()] = e2.slice(n2 + 1).trim());
  }
  return t;
};
var en = (e, t) => {
  let n2 = { ...e }, r2 = (e2) => e2?.trim().toLowerCase() === "none";
  if (t.fill !== void 0 && (n2.fill = !r2(t.fill)), t["fill-opacity"] !== void 0 && parseFloat(t["fill-opacity"]) === 0 && (n2.fill = false), (t["fill-rule"] === "evenodd" || t["fill-rule"] === "nonzero") && (n2.fillRule = t["fill-rule"]), t.stroke !== void 0 && (n2.stroke = !r2(t.stroke)), t["stroke-opacity"] !== void 0 && parseFloat(t["stroke-opacity"]) === 0 && (n2.stroke = false), t["stroke-width"] !== void 0) {
    let e2 = parseFloat(t["stroke-width"]);
    Number.isFinite(e2) && (n2.strokeWidth = e2);
  }
  let i2 = t["stroke-linecap"];
  (i2 === "round" || i2 === "butt" || i2 === "square") && (n2.cap = i2);
  let a2 = t["stroke-linejoin"];
  return a2 === "round" || a2 === "bevel" ? n2.join = a2 : (a2 === "miter" || a2 === "miter-clip" || a2 === "arcs") && (n2.join = "miter"), n2;
};
var tn = (e) => {
  let t = /* @__PURE__ */ new Map(), n2 = (e2) => t.set(e2, (t.get(e2) ?? 0) + 1), r2 = e.replace(/<!--[\s\S]*?-->/g, "").replace(/<\?[\s\S]*?\?>/g, "").replace(/<!DOCTYPE[\s\S]*?>/gi, "").replace(/<!\[CDATA\[[\s\S]*?\]\]>/g, ""), i2 = [{
    tag: "",
    matrix: z3,
    style: {
      fill: true,
      fillRule: "nonzero",
      stroke: false,
      strokeWidth: 1,
      cap: "butt",
      join: "miter"
    },
    eye: "left",
    skip: false
  }], a2 = [], o3 = null, s3 = false;
  for (let [, e2, t2, c4, l4] of r2.matchAll(/<(\/?)([a-zA-Z][\w:.-]*)((?:[^>"']|"[^"]*"|'[^']*')*?)(\/?)>/g)) {
    let r3 = t2.toLowerCase().replace(/^svg:/, "");
    if (e2) {
      for (; i2.length > 1 && i2.pop().tag !== r3; ) ;
      continue;
    }
    let u4 = i2[i2.length - 1], d4 = $t(c4);
    if (r3 === "svg" && !s3) {
      s3 = true;
      let e3 = qt(d4.viewbox ?? "");
      if (e3.length === 4 && e3[2] > 0 && e3[3] > 0) o3 = [
        e3[0],
        e3[1],
        e3[2],
        e3[3]
      ];
      else {
        let [e4, t3] = [parseFloat(d4.width ?? ""), parseFloat(d4.height ?? "")];
        e4 > 0 && t3 > 0 && (o3 = [
          0,
          0,
          e4,
          t3
        ]);
      }
    }
    let f4 = u4.skip || Yt.has(r3);
    !u4.skip && Yt.has(r3) && n2(`<${r3}>`);
    let p4 = (d4.id ?? "").toLowerCase(), m4 = /(^|[-_\s])right($|[-_\s])/.test(p4) || p4 === "right" ? "right" : u4.eye, h4 = {
      tag: r3,
      matrix: B3(u4.matrix, Jt(d4.transform)),
      style: en(u4.style, d4),
      eye: m4,
      skip: f4
    };
    if (!f4) {
      if (Zt.has(r3)) {
        let e4 = Qt(r3, d4);
        if (e4) try {
          let t3 = yt(e4, 0.8).map((e5) => ({
            closed: e5.closed,
            points: e5.points.map((e6) => Kt(h4.matrix, e6))
          })), n3 = h4.matrix;
          a2.push({
            eye: m4,
            lines: t3,
            style: h4.style,
            scale: Math.sqrt(Math.abs(n3[0] * n3[3] - n3[1] * n3[2]))
          });
        } catch (e5) {
          n2(`<${r3}> with path data that does not read (${e5.message})`);
        }
      } else (r3 === "use" || r3 === "image" || ![
        "svg",
        "g",
        "a"
      ].includes(r3) && !Xt.has(r3)) && n2(`<${r3}>`);
      (d4.filter || d4.mask || d4["clip-path"]) && n2("filters, masks and clip paths");
      let e3 = d4.fill?.trim() ?? "";
      (/^url\(/.test(e3) || /^url\(/.test(d4.stroke ?? "")) && n2("gradients and patterns");
    }
    l4 || i2.push(h4);
  }
  if (!o3) {
    let [e2, t2, n3, r3] = [
      Infinity,
      Infinity,
      -Infinity,
      -Infinity
    ];
    for (let i3 of a2) for (let a3 of i3.lines) for (let [i4, o4] of a3.points) e2 = Math.min(e2, i4), t2 = Math.min(t2, o4), n3 = Math.max(n3, i4), r3 = Math.max(r3, o4);
    if (Number.isFinite(e2)) {
      let i3 = Math.max(n3 - e2, r3 - t2) * 0.05;
      o3 = [
        e2 - i3,
        t2 - i3,
        n3 - e2 + 2 * i3,
        r3 - t2 + 2 * i3
      ];
    } else o3 = [
      0,
      0,
      100,
      100
    ];
  }
  let [c3, l3, u3, d3] = o3, f3 = 100 / Math.max(u3, d3), p3 = ([e2, t2]) => [50 + (e2 - (c3 + u3 / 2)) * f3, 50 + (t2 - (l3 + d3 / 2)) * f3], m3 = (e2) => Math.round(e2 * 100) / 100, h3 = (e2) => {
    let t2 = e2.lines.map((e3) => `M${e3.points.map(p3).map(([e4, t3]) => `${m3(e4)} ${m3(t3)}`).join("L")}${e3.closed ? "Z" : ""}`).join("");
    if (!t2 || !e2.style.fill && !e2.style.stroke) return null;
    let n3 = { d: t2 };
    if (e2.style.fill || (n3.fill = false), e2.style.fillRule === "evenodd" && (n3.fillRule = "evenodd"), e2.style.stroke && e2.style.strokeWidth > 0) n3.stroke = {
      width: m3(e2.style.strokeWidth * e2.scale * f3),
      cap: e2.style.cap,
      join: e2.style.join
    };
    else if (!e2.style.fill) return null;
    return n3;
  }, g3 = a2.filter((e2) => e2.eye === "left").map(h3).filter((e2) => !!e2), ee3 = a2.filter((e2) => e2.eye === "right").map(h3).filter((e2) => !!e2);
  return s3 || n2("no <svg> element: read as loose shapes"), {
    eyes: ee3.length ? {
      left: g3,
      right: ee3
    } : { left: g3 },
    ignored: [...t].map(([e2, t2]) => t2 > 1 ? `${e2} \xD7 ${t2}` : e2)
  };
};
var nn = (e) => {
  let { svg: t, ...n2 } = e, { eyes: r2, ignored: i2 } = tn(t);
  return {
    face: {
      ...n2,
      eyes: r2
    },
    ignored: i2
  };
};
var rn = (e) => {
  let t = [], n2 = {}, r2 = {}, i2 = {};
  for (let r3 of e?.clips ?? []) !r3 || typeof r3.name != "string" || !r3.name ? t.push("a clip has no name") : r3.name in n2 ? t.push(`clip "${r3.name}" is given twice`) : n2[r3.name] = r3;
  for (let n3 of e?.states ?? []) if (!n3 || typeof n3.name != "string" || !n3.name) t.push("a state has no name");
  else if (n3.name in r2) t.push(`state "${n3.name}" is given twice`);
  else {
    let { name: e2, ...t2 } = n3;
    r2[e2] = t2;
  }
  for (let n3 of e?.faces ?? []) {
    let e2 = typeof n3?.name == "string" ? `face "${n3.name}"` : "a face", r3 = zt(n3?.name);
    if (r3) {
      t.push(`${e2}: ${r3}`);
      continue;
    }
    if (n3.name in i2) {
      t.push(`${e2} is given twice`);
      continue;
    }
    try {
      let r4;
      if ("svg" in n3 && typeof n3.svg == "string") {
        let i3 = nn(n3);
        r4 = i3.face;
        for (let n4 of i3.ignored) t.push(`${e2}: ignored ${n4}`);
      } else r4 = n3;
      let a2 = Ht(r4);
      for (let n4 of a2.problems) t.push(`${e2}: ${n4}`);
      i2[n3.name] = a2.face;
    } catch (n4) {
      t.push(`${e2}: ${n4.message}`);
    }
  }
  return {
    library: {
      clips: n2,
      states: r2,
      faces: i2
    },
    problems: t
  };
};
var V3 = 0.6;
var an = 0.25;
var on = 2.5;
var sn = 0.2;
var ln = 0.35;
var un = [
  0.4,
  0,
  0.2,
  1
];
var H3 = 0.28;
var dn = [
  0.4,
  0.06,
  0.18,
  1
];
var fn = 0.3;
var pn = 0.45;
var mn = [
  0.42,
  0,
  0.58,
  1
];
var hn = 0.26;
var gn = 0.45;
var _n = [
  0.42,
  0,
  0.58,
  1
];
var vn = 0.1;
var yn = 1e-4;
var bn = /* @__PURE__ */ new WeakMap();
var U2 = (e) => {
  let t = bn.get(e);
  if (t) return t;
  let n2 = [...e.tracks.lids ?? []], r2 = [];
  for (let t2 of e.tracks.expression ?? []) t2.v === "blink" ? n2.push({
    t: t2.t,
    v: [0],
    ease: _n
  }, {
    t: t2.t + hn * gn,
    v: [1],
    ease: _n
  }, {
    t: t2.t + hn,
    v: [0],
    ease: _n
  }) : r2.push({
    t: t2.t,
    face: t2.v
  });
  n2.sort((e2, t2) => e2.t - t2.t), r2.sort((e2, t2) => e2.t - t2.t);
  let i2 = {
    lids: n2,
    events: r2,
    restTime: e.workArea?.start ?? 0
  };
  return bn.set(e, i2), i2;
};
var W3 = (e, t, n2) => Math.max(t, Math.min(n2, e));
var G3 = (e, t, n2) => {
  let { position: r2, rotation: i2, squash: a2, scale: o3, opacity: s3, eyeSize: c3 } = e.tracks, { lids: l3 } = U2(e);
  return {
    position: r2?.length ? E3(r2, t) : [0, 0],
    rotation: i2?.length ? E3(i2, t) : [
      0,
      0,
      0
    ],
    squash: a2?.length ? E3(a2, t) : [1, 1],
    zoom: o3?.length ? W3(E3(o3, t)[0], an, on) : n2,
    lids: l3.length ? W3(E3(l3, t)[0], 0, 1) : 0,
    opacity: s3?.length ? W3(E3(s3, t)[0], 0, 1) : 1,
    eyeSize: c3?.length ? W3(E3(c3, t)[0], sn, 3) : 1
  };
};
var xn = (e) => G3(e, U2(e).restTime, V3);
var Sn = (e, t) => {
  let n2 = "neutral";
  for (let r2 of U2(e).events) {
    if (r2.t > t) break;
    n2 = r2.face;
  }
  return n2;
};
var Cn = (e) => {
  let { events: t, restTime: n2 } = U2(e);
  return t.length ? t[0].t > n2 ? t[0].face : Sn(e, n2) : "neutral";
};
var wn = () => ({
  position: [0, 0],
  rotation: [
    0,
    0,
    0
  ],
  squash: [1, 1],
  zoom: V3,
  lids: 0,
  opacity: 1,
  eyeSize: 1
});
var Tn = () => ({
  clip: null,
  time: 0,
  playing: false,
  loopCount: 0,
  pose: wn(),
  squashAnchor: 0,
  join: null,
  faces: {},
  clipFace: "neutral",
  faceOverride: null,
  heldFace: null,
  face: "neutral",
  faceFrom: [D3.neutral.eyes[0], D3.neutral.eyes[1]],
  faceWay: "morph",
  inspectFrom: 0,
  smileFrom: 0,
  faceTime: H3,
  lidsBlocked: false
});
var En = (e, t) => Object.prototype.hasOwnProperty.call(e, t);
var Dn = (e, t) => En(e.faces, t) ? t : Be2(t);
var On = (e, t) => En(e.faces, t) ? e.faces[t] : null;
var kn = (e, t) => {
  let n2 = On(e, t);
  if (n2) return [n2.eyes[0], n2.eyes[1]];
  let r2 = (D3[t] ?? D3.neutral).eyes;
  return [r2[0], r2[1]];
};
var An = (e, t) => On(e, t)?.blinks ?? (D3[t] ?? D3.neutral).blinks;
var jn = (e, t) => On(e, t)?.smile ?? Re2[t] ?? 0;
var Mn = (e) => "kind" in e && e.kind === "drawn";
var K3 = (e) => e.faceWay === "blink" ? fn : H3;
var Nn = (e) => T3(dn, Math.min(1, e.faceTime / K3(e)));
var Pn = (e) => Mn(e) ? e : {
  kind: "drawn",
  shapes: [st(e)],
  smooth: true
};
var Fn = (e) => {
  let [t, n2, r2, i2] = [
    Infinity,
    -Infinity,
    Infinity,
    -Infinity
  ];
  for (let a2 of e.shapes) for (let [e2, o3] of a2) t = Math.min(t, e2), n2 = Math.max(n2, e2), r2 = Math.min(r2, o3), i2 = Math.max(i2, o3);
  return Number.isFinite(t) ? {
    center: [(t + n2) / 2, (r2 + i2) / 2],
    width: n2 - t
  } : {
    center: [0, 0],
    width: 0
  };
};
var In = (e, t, n2, r2) => {
  if (r2 <= 0 || !(t.width > 1e-6)) return e;
  let i2 = 1 + (n2.width / t.width - 1) * r2, a2 = t.center[0] + (n2.center[0] - t.center[0]) * r2, o3 = t.center[1] + (n2.center[1] - t.center[1]) * r2;
  return {
    ...e,
    shapes: e.shapes.map((e2) => e2.map(([e3, n3]) => [a2 + (e3 - t.center[0]) * i2, n3 - t.center[1] + o3]))
  };
};
var Ln = (e, t) => {
  let n2 = Math.min(1, e.faceTime / fn), r2 = (r3) => {
    let i2 = Pn(e.faceFrom[r3]), a2 = Pn(t[r3]), o3 = Fn(i2), s3 = Fn(a2), c3 = {
      center: [(o3.center[0] + s3.center[0]) / 2, (o3.center[1] + s3.center[1]) / 2],
      width: (o3.width + s3.width) / 2
    };
    if (n2 < pn) {
      let e2 = T3(mn, n2 / pn), t2 = i2.shut ?? 0;
      return {
        ...In(i2, o3, c3, e2),
        shut: t2 + (1 - t2) * e2
      };
    }
    let l3 = T3(mn, (n2 - pn) / 0.55);
    return {
      ...In(a2, s3, c3, 1 - l3),
      shut: 1 - l3
    };
  };
  return [r2(0), r2(1)];
};
var Rn = (e) => {
  let t = kn(e, e.face);
  return e.faceTime >= K3(e) ? t : e.faceWay === "blink" ? Ln(e, t) : Ye2(e.faceFrom, t, Nn(e));
};
var zn = (e) => {
  let t = +(e.face === "inspecting");
  return e.faceTime >= K3(e) ? t : e.inspectFrom + (t - e.inspectFrom) * Nn(e);
};
var Bn = (e) => {
  let t = jn(e, e.face);
  return e.faceTime >= K3(e) ? t : e.smileFrom + (t - e.smileFrom) * Nn(e);
};
var Vn = (e) => e.faceTime >= K3(e);
var Hn = (e, t) => {
  e.faces = t;
};
var Wn = (e) => e.lidsBlocked ? 0 : e.pose.lids;
var Gn = (e, t, n2) => {
  let r2 = xn(t), i2 = (e2, t2) => e2 + 360 * Math.round((t2 - e2) / 360);
  e.join = {
    from: {
      position: [...e.pose.position],
      rotation: [...e.pose.rotation],
      squash: [...e.pose.squash],
      zoom: e.pose.zoom,
      lids: e.pose.lids,
      opacity: e.pose.opacity,
      eyeSize: e.pose.eyeSize
    },
    to: {
      ...r2,
      rotation: [
        i2(r2.rotation[0], e.pose.rotation[0]),
        i2(r2.rotation[1], e.pose.rotation[1]),
        i2(r2.rotation[2], e.pose.rotation[2])
      ]
    },
    time: 0,
    target: t,
    phase: n2
  }, e.clip = t, e.clipFace = Cn(t), e.playing = true;
};
var Kn = (e, t, n2) => {
  e.clip = t, e.join = null, e.time = W3(n2, 0, 1) * t.duration, e.squashAnchor = t.squashAnchor ?? 0, e.clipFace = Sn(t, e.time), e.pose = G3(t, e.time, e.pose.zoom), e.playing = true;
};
var qn = (e, t, n2 = {}) => {
  let r2 = n2.phase ?? 0;
  n2.transition !== "cut" && e.clip !== null && (e.join !== null || e.clip.name !== t.name) ? Gn(e, t, r2) : Kn(e, t, r2);
};
var Xn = (e) => {
  e.playing = false;
};
var Zn = (e) => {
  e.clip && (e.playing = true);
};
var Qn = (e, t) => {
  e.faceOverride = t;
};
var $n = (e, t) => {
  e.heldFace = t;
};
var er = (e, t) => {
  let n2 = ((e - t) % 360 + 360) % 360;
  return Math.min(n2, 360 - n2);
};
var tr = (e, t) => er(e.rotation[0], t.rotation[0]) < 4 && er(e.rotation[1], t.rotation[1]) < 4 && er(e.rotation[2], t.rotation[2]) < 4 && Math.abs(e.position[0] - t.position[0]) < 0.015 && Math.abs(e.position[1] - t.position[1]) < 0.015 && Math.abs(e.squash[0] - t.squash[0]) < 0.02 && Math.abs(e.squash[1] - t.squash[1]) < 0.02 && Math.abs(e.zoom - t.zoom) < 0.02 && Math.abs(e.lids - t.lids) < 0.05 && Math.abs(e.opacity - t.opacity) < 0.02 && Math.abs(e.eyeSize - t.eyeSize) < 0.02;
var nr = (e, t, n2, r2) => {
  for (let i2 of U2(t).events) {
    if (i2.t > r2) break;
    i2.t > n2 && (e.clipFace = i2.face);
  }
};
var rr = (e, t) => {
  let n2 = e.clip;
  if (!n2) return;
  let r2 = e.join;
  if (r2) {
    if (r2.time += t, r2.time >= 0.35) {
      Kn(e, r2.target, r2.phase);
      return;
    }
    let n3 = T3(un, r2.time / ln), i3 = (e2, t2) => e2 + (t2 - e2) * n3;
    e.pose = {
      position: [i3(r2.from.position[0], r2.to.position[0]), i3(r2.from.position[1], r2.to.position[1])],
      rotation: [
        i3(r2.from.rotation[0], r2.to.rotation[0]),
        i3(r2.from.rotation[1], r2.to.rotation[1]),
        i3(r2.from.rotation[2], r2.to.rotation[2])
      ],
      squash: [i3(r2.from.squash[0], r2.to.squash[0]), i3(r2.from.squash[1], r2.to.squash[1])],
      zoom: i3(r2.from.zoom, r2.to.zoom),
      lids: i3(r2.from.lids, r2.to.lids),
      opacity: i3(r2.from.opacity, r2.to.opacity),
      eyeSize: i3(r2.from.eyeSize, r2.to.eyeSize)
    };
    return;
  }
  let i2 = e.time + t;
  if (i2 < n2.duration) {
    nr(e, n2, e.time, i2), e.time = i2, e.pose = G3(n2, i2, e.pose.zoom);
    return;
  }
  if (nr(e, n2, e.time, n2.duration), e.loopCount += 1, e.pose = G3(n2, n2.duration, e.pose.zoom), !tr(e.pose, xn(n2))) {
    Gn(e, n2, 0);
    return;
  }
  let a2 = i2 - n2.duration;
  e.time = a2 >= n2.duration ? 0 : a2, nr(e, n2, -1e-9, e.time), e.pose = G3(n2, e.time, e.pose.zoom);
};
var ir = (e, t, n2 = 1) => {
  let r2 = W3(t, 0, vn);
  e.playing && rr(e, r2 * n2), e.faceTime = Math.min(K3(e), e.faceTime + r2);
  let i2 = e.faceTime < K3(e);
  !An(e, e.face) || i2 ? e.lidsBlocked = true : e.pose.lids <= yn && (e.lidsBlocked = false);
  let a2 = Dn(e, e.faceOverride ?? e.heldFace ?? e.clipFace);
  if (a2 !== e.face && Wn(e) <= yn) {
    let t2 = Rn(e), n3 = kn(e, a2);
    e.faceFrom = t2, e.faceWay = Mn(t2[0]) || Mn(n3[0]) ? "blink" : "morph", e.inspectFrom = zn(e), e.smileFrom = Bn(e), e.face = a2, e.faceTime = 0, e.lidsBlocked = true;
  }
};
var ar = (e) => {
  let t = e.clip?.inspect, n2 = t && !t.follow ? t.bias : Qe(e.pose.rotation[1]);
  return {
    position: [e.pose.position[0], e.pose.position[1]],
    rotation: [
      e.pose.rotation[0],
      e.pose.rotation[1],
      e.pose.rotation[2]
    ],
    squash: [e.pose.squash[0], e.pose.squash[1]],
    zoom: e.pose.zoom,
    lids: Wn(e),
    opacity: e.pose.opacity,
    eyeSize: e.pose.eyeSize,
    squashAnchor: e.squashAnchor,
    face: e.face,
    eyes: Rn(e),
    eyeScales: Ze(zn(e), n2),
    inspectWeight: zn(e),
    smile: Bn(e)
  };
};
var or = /* @__PURE__ */ JSON.parse('[{"name":"Blocked_A","duration":2.12,"body":"sphere","squashAnchor":0,"workArea":{"start":0,"end":2.1},"inspect":{"bias":-1,"follow":true},"tracks":{"position":[{"t":0,"v":[0,0],"ease":[0.7969,0.0234,0.2581,0.9399]},{"t":0.3864,"v":[0.0204,0.0322],"ease":[0.7969,0.0234,0.2581,0.9399]},{"t":0.7461,"v":[-0.132,0.0493],"ease":[0.1621,0.6574,0.4777,0.9891]},{"t":0.8661,"v":[-0.0027,0.0508],"ease":[0.3472,-0.0088,0.2695,1.0252]},{"t":1.0494,"v":[-0.1204,0.0424],"ease":[0.2774,0.2928,0.3534,1.0738]},{"t":1.2987,"v":[-0.0027,0.0508],"ease":[0.3472,-0.0088,0.2695,1.0252]},{"t":1.7569,"v":[0,0],"ease":[0.42,0,0.58,1]}],"rotation":[{"t":0,"v":[0,0,0],"ease":[0.82,-0.1753,0.3549,0.9588]},{"t":0.3864,"v":[6.5964,26.2666,6.1226],"ease":[0.82,-0.1753,0.3549,0.9588]},{"t":0.7461,"v":[4.0307,-14.0708,-8.0885],"ease":[0.1621,0.6574,0.4777,0.9891]},{"t":0.8661,"v":[10.3063,13.969,7.5248],"ease":[0.3472,-0.0088,0.2695,1.0252]},{"t":1.0494,"v":[8.0069,-9.2708,-8.5053],"ease":[0.2774,0.2928,0.3534,1.0738]},{"t":1.2987,"v":[10.3063,13.969,7.5248],"ease":[0.3472,-0.0088,0.2695,1.0252]},{"t":1.7569,"v":[0,0,0],"ease":[0.42,0,0.58,1]}],"scale":[{"t":0,"v":[0.6],"ease":[0.42,0,0.0694,0.968]},{"t":0.3864,"v":[0.6],"ease":[0.42,0,0.0694,0.968]},{"t":1.1495,"v":[0.5],"ease":[0.791,-0.0266,0.1973,1]},{"t":1.9003,"v":[0.6],"ease":[0.42,0,0.0694,0.968]}],"expression":[{"t":0.4693,"v":"confused"},{"t":1.606,"v":"neutral"}]}},{"name":"Blocked_B","duration":3,"body":"sphere","squashAnchor":0,"workArea":{"start":0,"end":3},"inspect":{"bias":-1,"follow":true},"tracks":{"position":[{"t":1.2594,"v":[0.0043,-0.2232],"ease":[0.42,0,0.58,1]}],"rotation":[{"t":1.2594,"v":[22.3804,-0.1137,-1.3255],"ease":[0.42,0,0.58,1]}],"expression":[{"t":0,"v":"sad"}]}},{"name":"Blocked_C","duration":1.4,"body":"sphere","squashAnchor":0,"workArea":{"start":0,"end":1.3929879324776784},"inspect":{"bias":-1,"follow":true},"tracks":{"position":[{"t":0,"v":[-0.1016,0.0006],"ease":[0.42,0,0.58,1]},{"t":0.6816,"v":[0.0683,0.0006],"ease":[0.42,0,0.58,1]},{"t":1.393,"v":[-0.1016,0.0006],"ease":[0.42,0,0.58,1]}],"rotation":[{"t":0,"v":[22.1006,-15.6576,-4.6814],"ease":[0.42,0,0.58,1]},{"t":0.6816,"v":[21.9191,11.3887,0.7382],"ease":[0.42,0,0.58,1]},{"t":1.393,"v":[22.1006,-15.6576,-4.6814],"ease":[0.42,0,0.58,1]}],"expression":[{"t":0,"v":"sleepy"}]}},{"name":"Bodymoves_A","duration":5,"body":"clover","squashAnchor":0,"workArea":null,"inspect":{"bias":-1,"follow":true},"tracks":{"position":[{"t":0,"v":[0,0],"ease":[0.42,0,0.58,1]},{"t":0.3317,"v":[-0.1,0],"ease":[0.42,0,0.58,1]},{"t":0.6673,"v":[-0.1,0],"ease":[0.42,0,0.58,1]},{"t":1,"v":[0.1,0],"ease":[0.42,0,0.58,1]},{"t":1.3357,"v":[0.1,0],"ease":[0.42,0,0.58,1]},{"t":1.6543,"v":[0,0.1],"ease":[0.42,0,0.58,1]},{"t":2,"v":[0,0.1],"ease":[0.42,0,0.58,1]},{"t":2.3295,"v":[0,-0.1],"ease":[0.42,0,0.58,1]},{"t":2.6676,"v":[0,-0.1],"ease":[0.42,0,0.58,1]},{"t":2.9986,"v":[0,0],"ease":[0.42,0,0.58,1]}],"rotation":[{"t":0,"v":[0,0,0],"ease":[0.42,0,0.58,1]},{"t":0.3317,"v":[0,-20,0],"ease":[0.42,0,0.58,1]},{"t":0.6673,"v":[0,-20,0],"ease":[0.42,0,0.58,1]},{"t":1,"v":[0,20,0],"ease":[0.42,0,0.58,1]},{"t":1.3357,"v":[0,20,0],"ease":[0.42,0,0.58,1]},{"t":1.6543,"v":[-20,0,0],"ease":[0.42,0,0.58,1]},{"t":2,"v":[-20,0,0],"ease":[0.42,0,0.58,1]},{"t":2.3295,"v":[20,0,0],"ease":[0.42,0,0.58,1]},{"t":2.6676,"v":[20,0,0],"ease":[0.42,0,0.58,1]},{"t":2.9986,"v":[0,0,0],"ease":[0.7341,0,0.0246,1]},{"t":4.5462,"v":[0,360,0],"ease":[0.42,0,0.58,1]}]}},{"name":"Done_A","duration":3.7,"body":"sphere","squashAnchor":-1,"workArea":{"start":0.07228455190755256,"end":2.4415076840284984},"inspect":{"bias":-1,"follow":true},"tracks":{"expression":[{"t":0.5404,"v":"happy"},{"t":1.101,"v":"neutral"}],"squash":[{"t":0.0262,"v":[1,1],"ease":[0.42,0,0.58,1]},{"t":0.1712,"v":[1.095,0.95],"ease":[0.42,0,0.58,1]},{"t":0.2519,"v":[1,1.1],"ease":[0.42,0,0.58,1]},{"t":0.5891,"v":[1,1],"ease":[0.42,0,0.58,1]},{"t":0.7128,"v":[1,1],"ease":[0.42,0,0.58,1]},{"t":0.767,"v":[1.095,0.95],"ease":[0.42,0,0.58,1]},{"t":0.9898,"v":[1,1.05],"ease":[0.42,0,0.8951,0.3408]},{"t":1.2018,"v":[1,1],"ease":[0.3116,0.3887,0.58,1]},{"t":1.2443,"v":[1.02,0.95],"ease":[0.42,0,0,0.9636]},{"t":1.3708,"v":[1,1.05],"ease":[0.42,-0.0621,0.58,1]},{"t":1.566,"v":[1,1.05],"ease":[0.42,-0.0621,0.58,1]},{"t":1.7225,"v":[1,1],"ease":[0.42,0,0.58,1]}],"rotation":[{"t":0.0789,"v":[0,0,0],"ease":[0.42,0,0.58,1]},{"t":0.5891,"v":[-30.1147,-0.3482,14.221],"ease":[0.73,-0.1241,0.3366,0.8018]},{"t":1.1422,"v":[-22.5779,6.4129,-21.6556],"ease":[0.5833,-0.3376,0.3205,1.0964]},{"t":1.9673,"v":[-2.0781,2.7701,-1.1097],"ease":[0.42,0,0.58,1]},{"t":2.2651,"v":[0,0,0],"ease":[0.42,0,0.58,1]}],"position":[{"t":0.2152,"v":[0,0],"ease":[0.2622,0.6947,0.1948,0.9039]},{"t":0.4114,"v":[0.0,0.2659],"ease":[0.6175,-0.1286,0.9558,1.4558]},{"t":0.7734,"v":[0,0.0028],"ease":[0.0954,0.5879,0.0799,0.9425]},{"t":0.9898,"v":[0.0,0.2725],"ease":[0.8364,-0.0623,0.9983,1.5]},{"t":1.2463,"v":[0,0.0041],"ease":[0.0028,0.7476,0.2903,1.0759]},{"t":1.4278,"v":[0.0,0.2093],"ease":[0.6418,0.0692,0.9991,1.0052]},{"t":1.6155,"v":[0,-0.0013],"ease":[0.1439,0.5569,0.4068,0.8987]},{"t":1.692,"v":[0.0,0.1283],"ease":[0.7357,-0.2361,0.999,1.0242]},{"t":1.8389,"v":[0,-0.0041],"ease":[0.1678,0.5983,0.2605,0.8845]},{"t":1.8667,"v":[0.0,0.079],"ease":[0.4685,-0.4295,0.9203,0.8525]},{"t":1.9473,"v":[0,-0.0062],"ease":[0.0028,1.5,0.4887,0.9551]}]}},{"name":"Done_B","duration":1.8,"body":"sphere","squashAnchor":-1,"workArea":null,"inspect":{"bias":-1,"follow":false},"tracks":{"expression":[{"t":0.1,"v":"happy"}],"squash":[{"t":0,"v":[1,1],"ease":[0.42,0,0.58,1]},{"t":0.24,"v":[1.12,0.88],"ease":[0.42,0,0.58,1]},{"t":0.46,"v":[0.93,1.09],"ease":[0.42,0,0.58,1]},{"t":0.68,"v":[1.04,0.97],"ease":[0.42,0,0.58,1]},{"t":0.92,"v":[1,1],"ease":[0.42,0,0.58,1]}]}},{"name":"Done_C","duration":2,"body":"sphere","squashAnchor":-1,"workArea":null,"inspect":{"bias":-1,"follow":true},"tracks":{"expression":[{"t":0,"v":"happy"},{"t":1.1902,"v":"neutral"}],"position":[{"t":0,"v":[0,0],"ease":[0.42,0,0.4073,1.0182]},{"t":0.3798,"v":[-0.1055,0.1248],"ease":[0.6446,0.0136,0.2627,1.0464]},{"t":0.9427,"v":[0.1062,0.1551],"ease":[0.8993,0.0623,0.6897,1.0607]},{"t":1.3823,"v":[0.0111,-0.1725],"ease":[0.537,0.0964,0.4243,0.8656]},{"t":1.5768,"v":[0.0097,0.0242],"ease":[0.1029,0.443,0.58,1]},{"t":1.7546,"v":[0.0056,-0.0865],"ease":[0.1139,0.2084,0.58,1]},{"t":1.9558,"v":[0,0],"ease":[0.42,0,0.58,1]}],"rotation":[{"t":0,"v":[0,0,0],"ease":[0.7522,0,0.2968,1.2284]},{"t":0.3798,"v":[-31.2537,-5.5335,13.7468],"ease":[0.6651,0.0819,0.0274,1.1754]},{"t":0.9427,"v":[-30.6162,14.1446,-12.7397],"ease":[0.8993,0.0623,0.6897,1.0607]},{"t":1.3973,"v":[19.3565,0.123,-1.6698],"ease":[0.537,0.0964,0.4243,0.8656]},{"t":1.5873,"v":[-4.9652,-1.4108,-0.0856],"ease":[0.1029,0.443,0.58,1]},{"t":1.7575,"v":[12.9452,-0.9549,-1.3542],"ease":[0.1139,0.2084,0.58,1]},{"t":1.9558,"v":[0,0,0],"ease":[0.7522,0,0.2968,1.2284]}]}},{"name":"Idle_A","duration":6,"body":"sphere","squashAnchor":0,"workArea":null,"inspect":{"bias":-1,"follow":true},"tracks":{"position":[{"t":0.4874,"v":[0,0],"ease":[0.3992,-0.1381,0.1595,1]},{"t":1.3832,"v":[-0.1465,0.0273],"ease":[0.5825,0.3102,0.0462,1.3611]},{"t":1.7797,"v":[-0.1465,0.0273],"ease":[0.2201,0.3102,0.0462,0.9652]},{"t":2.75,"v":[-0.0746,-0.166],"ease":[0.7924,0.082,0.2026,0.5709]},{"t":2.9261,"v":[-0.0746,-0.166],"ease":[0.9024,0.0953,0.3119,0.9286]},{"t":4.0796,"v":[0,0],"ease":[0.8773,0.094,0,0.9378]},{"t":5.7542,"v":[0,0],"ease":[0.42,0,0.58,1]}],"rotation":[{"t":0.4874,"v":[0,0,0],"ease":[0.3992,-0.1381,0.1595,1]},{"t":1.3832,"v":[-16.0836,-32.6932,-11.0386],"ease":[0.5825,0.3102,0.0462,1.3611]},{"t":1.7797,"v":[-13.4713,-31.664,-11.623],"ease":[0.2201,0.3102,0.0462,0.9652]},{"t":2.75,"v":[10.3738,13.5834,10.6662],"ease":[0.7924,0.082,0.2026,0.5709]},{"t":2.9261,"v":[22.8198,5.2923,5.163],"ease":[1,-0.5,0.4052,0.8872]},{"t":4.0796,"v":[-24.8752,31.8128,15.0744],"ease":[0.8773,0.094,0,0.9378]},{"t":5.7542,"v":[0,360,0],"ease":[0.9123,0.0386,0.4252,0.8172]}],"expression":[{"t":1.1629,"v":"blink"},{"t":4.0044,"v":"blink"},{"t":5.6433,"v":"neutral"}]}},{"name":"Idle_B","duration":4,"body":"sphere","squashAnchor":0,"workArea":null,"inspect":{"bias":-1,"follow":true},"tracks":{"position":[{"t":1.6055,"v":[0,0],"ease":[0.42,0,0.58,1]}],"rotation":[{"t":0.901,"v":[0,0,0],"ease":[0.42,0,0.2893,0.9624]},{"t":1.6164,"v":[0.1203,-8.6585,-2.5426],"ease":[0.8748,-0.0363,0.2547,0.898]},{"t":2.4902,"v":[0.966,5.6589,1.7129],"ease":[0.6027,-0.2308,0.2902,0.9815]},{"t":3.457,"v":[0,0,0],"ease":[0.42,0,0.58,1]}],"scale":[{"t":0,"v":[0.6],"ease":[0.618,0.0012,0.1839,0.9359]},{"t":1.6055,"v":[0.64],"ease":[0.8659,-0.08,0.2998,1.0195]},{"t":3.8419,"v":[0.6],"ease":[0.618,0.0012,0.1839,0.9406]}],"expression":[{"t":1.4811,"v":"blink"},{"t":3.457,"v":"blink"}]}},{"name":"Idle_D","duration":6,"body":"sphere","squashAnchor":0,"workArea":null,"inspect":{"bias":-1,"follow":true},"tracks":{"rotation":[{"t":0,"v":[-15.8963,33.2932,25.3848],"ease":[0.6511,0,0.3268,1]},{"t":0.5867,"v":[-34.3234,16.862,15.1374],"ease":[0.5997,0,0.2467,1]},{"t":1.0783,"v":[-34.3234,16.862,15.1374],"ease":[0.5997,0,0.1066,1]},{"t":1.9626,"v":[-6.1683,3.0989,14.3494],"ease":[0.42,0,0.58,1]},{"t":2.6717,"v":[-6.1683,3.0989,14.3494],"ease":[0.42,0,0.2029,1]},{"t":3.9144,"v":[7.5729,40.3869,25.4739],"ease":[0.42,0,0.58,1]},{"t":4.7857,"v":[7.5729,40.3869,25.4739],"ease":[0.6316,0,0.2164,1]},{"t":5.6327,"v":[-15.8963,33.2932,25.3848],"ease":[0.6511,0,0.3268,1]}],"expression":[{"t":0.5929,"v":"blink"},{"t":2.0691,"v":"blink"},{"t":2.3723,"v":"blink"},{"t":4.2475,"v":"blink"}]}},{"name":"Logo_A","duration":4,"body":"sphere","squashAnchor":0,"workArea":{"start":0,"end":2.0002578769692425},"inspect":{"bias":-1,"follow":true},"tracks":{"rotation":[{"t":0,"v":[-15.8963,33.2932,25.3848],"ease":[0.9403,0,0.8322,0.4284]},{"t":0.9325,"v":[-15.8963,290.3613,25.3848],"ease":[0.0837,0.7822,0.1762,1]},{"t":1.9568,"v":[-15.8963,393.2932,25.3848],"ease":[0.42,0,0.58,1]}]}},{"name":"Logo_B","duration":4,"body":"sphere","squashAnchor":0,"workArea":{"start":0,"end":3.1220695798949736},"inspect":{"bias":-1,"follow":true},"tracks":{"rotation":[{"t":0,"v":[-15.8963,33.2932,25.3848],"ease":[0.7732,0,0.1982,0.9477]},{"t":0.7185,"v":[-11.2878,-33.0023,-21.0624],"ease":[0.2718,-0.2637,0.6005,0.0235]},{"t":1.1415,"v":[-11.3994,-31.3966,-19.9375],"ease":[0.9138,0.0402,0.8322,0.4284]},{"t":2.0741,"v":[-15.8963,290.3613,25.3848],"ease":[0.0837,0.7822,0.1762,1]},{"t":3.0983,"v":[-15.8963,393.2932,25.3848],"ease":[0.42,0,0.58,1]}]}},{"name":"Marketing_A","duration":4,"body":"sphere","squashAnchor":0,"workArea":null,"inspect":{"bias":-1,"follow":true},"tracks":{"position":[{"t":0.6167,"v":[0,0],"ease":[0.5771,0,0.4165,1]},{"t":1.4191,"v":[-0.1639,0],"ease":[0.42,0,0.58,1]},{"t":2.2684,"v":[-0.1639,0.059],"ease":[0.5807,0,0,1]},{"t":3.161,"v":[0,0],"ease":[0.5771,0,0.4165,1]}],"rotation":[{"t":0,"v":[-15.8963,33.2932,25.3848],"ease":[0.42,0,0.58,1]},{"t":0.6167,"v":[-15.8963,33.2932,25.3848],"ease":[0.8626,-0.0416,0.2595,1.0498]},{"t":1.4191,"v":[-2.9759,-26.2345,-3.2544],"ease":[0.7818,0.1535,0.3269,1.1174]},{"t":2.2684,"v":[-31.5848,-3.7108,24.0714],"ease":[0.3623,-0.1742,0.2876,1.2453]},{"t":2.7962,"v":[-27.8741,0.7392,5.0071],"ease":[0.42,0.0449,0.58,1]},{"t":3.2726,"v":[-19.2556,-17.4141,-7.0231],"ease":[0.4942,-0.031,0.2908,1]},{"t":3.8436,"v":[-19.3539,20.0304,19.0133],"ease":[0.42,0,0.58,1]},{"t":3.9806,"v":[-15.8963,33.2932,25.3848],"ease":[0.42,0,0.58,1]}],"expression":[{"t":0.0596,"v":"neutral"},{"t":2.2434,"v":"surprised"}]}},{"name":"Marketing_B","duration":4,"body":"sphere","squashAnchor":0,"workArea":null,"inspect":{"bias":-1,"follow":true},"tracks":{"rotation":[{"t":0,"v":[-15.8963,33.2932,25.3848],"ease":[0.42,0,0.58,1]},{"t":0.6167,"v":[-15.8963,33.2932,25.3848],"ease":[0.8626,-0.0416,0.2595,1.0498]},{"t":1.4191,"v":[-2.9759,-26.2345,-3.2544],"ease":[0.7818,0.1535,0.3269,1.1174]},{"t":2.2684,"v":[20.1657,-20.6444,22.4727],"ease":[0.3623,-0.1742,0.2876,1.2453]},{"t":3.2726,"v":[-20.9887,-21.2485,-6.2057],"ease":[0.4942,-0.031,0.2908,1]},{"t":4,"v":[-23.758,24.8363,18.8208],"ease":[0.42,0,0.58,1]}],"expression":[{"t":0,"v":"neutral"},{"t":1.4472,"v":"calm"}]}},{"name":"Marketing_C","duration":4,"body":"sphere","squashAnchor":0,"workArea":null,"inspect":{"bias":-1,"follow":true},"tracks":{"rotation":[{"t":0,"v":[-15.8963,33.2932,25.3848],"ease":[0.42,0,0.58,1]},{"t":0.6167,"v":[-15.8963,33.2932,25.3848],"ease":[0.8626,-0.0416,0.2595,1.0498]},{"t":1.4191,"v":[-2.9759,-26.2345,-3.2544],"ease":[0.7818,0.1535,0.3269,1.1174]},{"t":2.2684,"v":[20.1657,-20.6444,22.4727],"ease":[0.3623,-0.1742,0.2876,1.2453]},{"t":3.2726,"v":[-20.9887,-21.2485,-6.2057],"ease":[0.4942,-0.031,0.2908,1]},{"t":4,"v":[-23.758,24.8363,18.8208],"ease":[0.42,0,0.58,1]}],"expression":[{"t":0,"v":"neutral"},{"t":1.4472,"v":"calm"}]}},{"name":"Marketing_D","duration":4,"body":"sphere","squashAnchor":-1,"workArea":null,"inspect":{"bias":-1,"follow":true},"tracks":{"expression":[{"t":0.055,"v":"neutral"},{"t":0.7522,"v":"happy"},{"t":3.1884,"v":"neutral"}],"squash":[{"t":0.68,"v":[1,1],"ease":[0.42,0,0.58,1]},{"t":0.92,"v":[1.12,0.88],"ease":[0.42,0,0.58,1]},{"t":1.14,"v":[0.93,1.09],"ease":[0.42,0,0.58,1]},{"t":1.36,"v":[1.04,0.97],"ease":[0.42,0,0.58,1]},{"t":1.6,"v":[1,1],"ease":[0.42,0,0.58,1]}],"rotation":[{"t":0,"v":[-6.3455,19.7263,7.2259],"ease":[0.42,0,0.58,1]},{"t":0.68,"v":[-6.3455,19.7263,7.2259],"ease":[0.6288,0,0.1653,1]},{"t":1.8089,"v":[7.9463,-27.3724,-13.6116],"ease":[0.5888,0,0,1]},{"t":3.4064,"v":[0,0,0],"ease":[0.42,0,0.58,1]},{"t":3.8874,"v":[-6.3455,19.7263,7.2259],"ease":[0.42,0,0.58,1]}]}},{"name":"Rotation_A","duration":6,"body":"cloud","squashAnchor":0,"workArea":null,"inspect":{"bias":-1,"follow":true},"tracks":{"rotation":[{"t":0,"v":[2.3121,-34.6981,6.2872],"ease":[0.001,0.001,0.999,0.999]},{"t":3.0421,"v":[-15.8963,393.2932,25.3848],"ease":[0.001,0.001,0.999,0.999]},{"t":5.6855,"v":[-26.2,719.4,25.3848],"ease":[0.42,0,0.58,1]}]}},{"name":"Rotation_B","duration":10,"body":"cloud","squashAnchor":0,"workArea":null,"inspect":{"bias":-1,"follow":true},"tracks":{"rotation":[{"t":0,"v":[-5.8617,-66.4858,11.0139],"ease":[0.001,0.001,0.999,0.999]},{"t":10,"v":[-5.8617,293.5142,11.0139],"ease":[0.42,0,0.58,1]}]}},{"name":"Rotation_C","duration":4,"body":"cloud","squashAnchor":0,"workArea":null,"inspect":{"bias":-1,"follow":true},"tracks":{"position":[{"t":0,"v":[0,0],"ease":[0.42,0,0.58,1]}],"rotation":[{"t":0,"v":[-35,-28.5,8.9],"ease":[0.001,0.001,0.999,0.999]},{"t":3.9549,"v":[30.3,-25.0303,25.8386],"ease":[0.42,0,0.58,1]}],"expression":[{"t":2.0214,"v":"blink"}]}},{"name":"Streaming_A","duration":2.6,"body":"sphere","squashAnchor":0,"workArea":{"start":0,"end":2.593141413751879},"inspect":{"bias":-1,"follow":true},"tracks":{"rotation":[{"t":0,"v":[-17.3309,2.2633,15.4436],"ease":[0.73,-0.1241,0.4059,1.005]},{"t":0.3458,"v":[9.6386,2.0259,-1.2528],"ease":[0.4225,0.0023,0.58,0.9927]},{"t":0.5814,"v":[-15.366,-2.6198,-2.1655],"ease":[0.7322,-0.0117,0,0.9141]},{"t":0.8344,"v":[4.338,0.4935,-3.7087],"ease":[0.158,-0.0761,0.3205,1.0964]},{"t":1.2184,"v":[-0.2793,0,0],"ease":[0.7203,0,0.4146,0.9498]},{"t":1.6186,"v":[-5.3991,14.5305,3.1286],"ease":[0.6037,-0.0305,0.2701,0.9305]},{"t":2.0602,"v":[-2.0883,-10.8142,-20.0094],"ease":[0.4837,-0.0954,0.2655,1]},{"t":2.5931,"v":[-17.3309,2.2633,15.4436],"ease":[0.73,-0.1241,0.4059,1.005]}],"position":[{"t":0.0081,"v":[0,0],"ease":[0.42,0,0.58,1]},{"t":0.348,"v":[0,-0.0989],"ease":[0.42,0,0.58,1]},{"t":0.5874,"v":[0,0.0465],"ease":[0.42,0,0.58,1]},{"t":0.8344,"v":[0,0.0047],"ease":[0.42,0,0.58,1]},{"t":1.2184,"v":[0,0],"ease":[0.42,0,0.2774,0.9368]},{"t":1.6186,"v":[0.1266,0],"ease":[0.6037,-0.0305,0.2701,0.9283]},{"t":2.0602,"v":[-0.1362,0],"ease":[0.4837,-0.0954,0.2655,1]},{"t":2.5931,"v":[0,0],"ease":[0.42,0,0.58,1]}]}},{"name":"Streaming_B","duration":2.6,"body":"sphere","squashAnchor":0,"workArea":{"start":0,"end":2.593141413751879},"inspect":{"bias":-1,"follow":true},"tracks":{"expression":[{"t":0.8344,"v":"surprised","cut":true},{"t":2.1679,"v":"neutral","cut":true}],"rotation":[{"t":0,"v":[-15.8963,33.2932,25.3848],"ease":[0.73,-0.1241,0.4059,1.005]},{"t":0.3458,"v":[9.6386,2.0259,-1.2528],"ease":[0.4225,0.0023,0.58,0.9927]},{"t":0.8344,"v":[-13.1587,-16.908,-2.9144],"ease":[0.158,-0.0761,0.3205,1.0964]},{"t":1.2184,"v":[3.3337,21.5432,4.4617],"ease":[0.7203,0,0.4146,0.9498]},{"t":1.6186,"v":[-5.3991,14.5305,3.1286],"ease":[0.6037,-0.0305,0.2701,0.9305]},{"t":2.0602,"v":[-2.0883,-10.8142,-20.0094],"ease":[0.4837,-0.0954,0.2655,1]},{"t":2.5931,"v":[-15.8963,33.2932,25.3848],"ease":[0.73,-0.1241,0.4059,1.005]}],"position":[{"t":0.0081,"v":[0,0],"ease":[0.42,0,0.58,1]},{"t":0.348,"v":[0,-0.0989],"ease":[0.42,0,0.58,1]},{"t":0.8344,"v":[0,0.0047],"ease":[0.42,0,0.58,1]},{"t":1.3657,"v":[0.1266,0],"ease":[0.6037,-0.0305,0.2701,0.9283]},{"t":2.0602,"v":[-0.1362,0],"ease":[0.4837,-0.0954,0.2655,1]},{"t":2.5931,"v":[0,0],"ease":[0.42,0,0.58,1]}]}},{"name":"Streaming_C","duration":2.4,"body":"sphere","squashAnchor":0,"workArea":null,"inspect":{"bias":-1,"follow":true},"tracks":{"expression":[{"t":0.093,"v":"squinted"}],"rotation":[{"t":0.0075,"v":[-30.1147,-0.3482,10.6577],"ease":[0.807,0.0607,0.2218,1.053]},{"t":0.6967,"v":[-25.9839,7.7676,-17.9788],"ease":[0.6337,0.0392,0.2406,0.9552]},{"t":1.3,"v":[-27.3163,-1.3907,11.3016],"ease":[0.807,0.0607,0.0597,0.9976]},{"t":2.3831,"v":[-30.1147,359.6518,10.6577],"ease":[0.5459,-0.1649,0.58,1]}],"position":[{"t":0.0075,"v":[0,0],"ease":[0.807,0.0607,0.2218,1.053]},{"t":0.6967,"v":[0.163,0.1061],"ease":[0.6337,0.0392,0.2406,0.9552]},{"t":1.3,"v":[-0.1611,0.1113],"ease":[0.807,0.0607,0.0597,0.9976]},{"t":2.3831,"v":[0,0],"ease":[0.7623,-0.3927,0.2218,1.053]}]}},{"name":"Working_A","duration":8,"body":"sphere","squashAnchor":0,"workArea":null,"inspect":{"bias":-1,"follow":true},"tracks":{"position":[{"t":0.4874,"v":[0,0],"ease":[0.3992,-0.1381,0.1595,1]},{"t":1.3832,"v":[-0.1465,0.0273],"ease":[0.5825,0.3102,0.0462,1.3611]},{"t":1.7797,"v":[-0.1465,0.0273],"ease":[0.2201,0.3102,0.0462,0.9652]},{"t":2.5961,"v":[0.0621,0.0364],"ease":[0.6823,0.0398,0.58,0.7463]},{"t":3.0664,"v":[-0.0165,0.0804],"ease":[0.8034,-0.0828,0.651,0.8128]},{"t":3.4261,"v":[-0.0089,-0.2136],"ease":[0.1744,-0.5,0.8866,-0.2214]},{"t":4.0044,"v":[-0.0052,-0.1252],"ease":[0.0238,0.3134,0.0449,1.0658]},{"t":5.005,"v":[0,0],"ease":[0.42,0,0.58,1]},{"t":6.2988,"v":[0.0381,-0.0193],"ease":[0.5769,0.0078,0.1261,0.9599]},{"t":6.9524,"v":[-0.25,-0.0041],"ease":[0.8326,-0.0639,0.3654,1.0353]},{"t":7.901,"v":[0,0],"ease":[0.3992,-0.1381,0.1595,1]}],"rotation":[{"t":0.4874,"v":[0,0,0],"ease":[0.3992,-0.1381,0.1595,1]},{"t":1.3832,"v":[-11.0132,-20.0598,-12.8968],"ease":[0.5825,0.3102,0.0462,1.3611]},{"t":1.7797,"v":[-17.4898,-18.704,-12.6782],"ease":[0.2201,0.3102,0.0462,0.9652]},{"t":2.5961,"v":[-14.5549,17.1648,9.3765],"ease":[0.6823,0.0398,0.58,0.924]},{"t":3.1796,"v":[-24.5863,0.1413,-0.7477],"ease":[0.8034,-0.0828,0.9143,0.4851]},{"t":3.4679,"v":[-1.0943,-1.1346,-0.7117],"ease":[0.1204,-0.1887,0.9482,-0.2092]},{"t":4.0019,"v":[-147.1107,-0.6758,-0.4239],"ease":[0.0313,0.8645,0.0449,1.0658]},{"t":5.005,"v":[-360,0,0],"ease":[0.7971,-0.5,0.2412,0.7362]},{"t":6.2988,"v":[-364.8932,18.6262,-0.2598],"ease":[0.5769,0.0078,0.1261,0.9743]},{"t":6.9524,"v":[-366.8042,-23.3653,-3.3392],"ease":[0.8326,-0.0639,0.3654,1.0353]},{"t":7.901,"v":[-360,0,0],"ease":[0.42,0,0.58,1]}],"expression":[{"t":1.1672,"v":"blink"},{"t":1.7797,"v":"surprised"},{"t":5.6433,"v":"neutral"},{"t":6.2988,"v":"strange"},{"t":7.3115,"v":"neutral"}]}},{"name":"Working_B","duration":4.8,"body":"sphere","squashAnchor":0,"workArea":{"start":0,"end":4.8},"inspect":{"bias":-1,"follow":true},"tracks":{"position":[{"t":0.1775,"v":[0,0],"ease":[0.8071,0.0267,0.054,1.052]},{"t":1.4141,"v":[-0.1,-0.0],"ease":[0.7055,0.1529,0,0.9011]},{"t":2.75,"v":[0.1,-0.002],"ease":[0.824,-0.2479,0.2994,1]},{"t":4.7824,"v":[0,0],"ease":[0.42,0,0.0707,1.3032]}],"rotation":[{"t":0.1775,"v":[0,0,0],"ease":[0.8071,0.0267,0.054,1.052]},{"t":1.4141,"v":[1.4315,-16.1403,-36.0518],"ease":[0.7055,0.1529,0,0.9508]},{"t":2.75,"v":[-3.7937,16.145,23.1116],"ease":[0.8145,0.0587,0.7187,0.8221]},{"t":3.3004,"v":[-0.6585,32.0945,23.0028],"ease":[0.9529,-0.0341,0.7143,0.5254]},{"t":3.8963,"v":[-0.0302,-273.029,5.7576],"ease":[0.1127,0.669,0.2317,0.9738]},{"t":4.7824,"v":[-0.0273,-360,0],"ease":[0.42,0,0.58,1]}],"scale":[{"t":0.1778,"v":[0.6],"ease":[0.8071,0.0267,0.054,0.901]},{"t":1.4141,"v":[0.4216],"ease":[0.7585,-0.0898,0.3075,0.9071]},{"t":2.25,"v":[0.5282],"ease":[1,0.1253,0.3852,0.8426]},{"t":2.9883,"v":[0.6153],"ease":[0.6186,-0.2688,0.3417,1]},{"t":4.6082,"v":[0.6],"ease":[0.8071,0.0267,0.054,1.052]}],"expression":[{"t":0.7466,"v":"inspect"},{"t":2.5561,"v":"surprised"},{"t":3.7592,"v":"neutral"}]}},{"name":"Working_C","duration":5,"body":"sphere","squashAnchor":0,"workArea":null,"inspect":{"bias":-1,"follow":true},"tracks":{"position":[{"t":0.1749,"v":[-0.0684,-0.0],"ease":[0.4805,0.0614,0.999,1.5]},{"t":1.5108,"v":[0.0321,-0.002],"ease":[0.001,0.2409,0.58,1]},{"t":1.7972,"v":[-0.0684,-0.0],"ease":[0.4805,0.0614,0.999,1.5]},{"t":3.133,"v":[0.0321,-0.002],"ease":[0.001,0.2409,0.58,1]},{"t":3.4083,"v":[-0.0684,-0.0],"ease":[0.4805,0.0614,0.999,1.5]},{"t":4.7774,"v":[0.0321,-0.002],"ease":[0.001,0.2409,0.58,1]},{"t":5,"v":[-0.0684,-0.0],"ease":[0.4805,0.0614,0.999,1.5]}],"rotation":[{"t":0.1749,"v":[22.8083,-5.4744,-34.8547],"ease":[0.4805,0.0614,0.9994,1.5]},{"t":1.5108,"v":[25.8224,8.1635,36.3493],"ease":[0,0.2409,0.58,1]},{"t":1.7972,"v":[22.8083,-5.4744,-34.8547],"ease":[0.4805,0.0614,0.9994,1.5]},{"t":3.133,"v":[25.8224,8.1635,36.3493],"ease":[0,0.2409,0.58,1]},{"t":3.4083,"v":[22.8083,-5.4744,-34.8547],"ease":[0.4805,0.0614,0.9994,1.5]},{"t":4.7774,"v":[25.8224,8.1635,36.3493],"ease":[0,0.2409,0.58,1]},{"t":5,"v":[22.8083,-5.4744,-34.8547],"ease":[0.4805,0.0614,0.9994,1.5]}],"expression":[{"t":0,"v":"surprised"}]}},{"name":"Working_D","duration":5,"body":"sphere","squashAnchor":0,"workArea":{"start":0,"end":5},"inspect":{"bias":-1,"follow":true},"tracks":{"position":[{"t":1.5264,"v":[0,0],"ease":[0.8184,0,0.4206,0.8916]},{"t":2.2538,"v":[0.133,0.086],"ease":[0.7165,-0.0706,0.1586,1]},{"t":2.637,"v":[0,0],"ease":[0.42,0,0.58,1]}],"rotation":[{"t":0,"v":[-2.9759,-26.2345,-3.2544],"ease":[0.7818,0.1535,0.3269,1.1174]},{"t":0.0038,"v":[2.4616,-24.921,2.7905],"ease":[0.42,0,0.58,1]},{"t":0.5222,"v":[20.1657,-20.6444,22.4727],"ease":[0.3623,-0.1742,0.2876,1.2453]},{"t":1.5264,"v":[-20.9887,-21.2485,-6.2057],"ease":[0.4942,-0.031,0.2908,1]},{"t":2.2538,"v":[-23.758,24.8363,18.8208],"ease":[0.42,0,0.58,1]},{"t":2.637,"v":[8.3161,-27.3907,-9.5317],"ease":[0.1225,-0.0026,0.7043,0.5773]},{"t":3.4945,"v":[6.3335,-0.1763,0.6566],"ease":[0.42,0.5038,0.58,1]},{"t":4.2538,"v":[8.1704,24.7297,10.3951],"ease":[0.42,0,0.58,1]},{"t":4.9711,"v":[2.4616,-24.921,2.7905],"ease":[0.42,0,0.58,1]}],"expression":[{"t":0.0038,"v":"calm"}]}},{"name":"Working_E","duration":4,"body":"sphere","squashAnchor":0,"workArea":null,"inspect":{"bias":-1,"follow":true},"tracks":{"position":[{"t":0.6167,"v":[0,0],"ease":[0.5771,0,0.4165,1]},{"t":1.4191,"v":[-0.1639,0],"ease":[0.42,0,0.58,1]},{"t":2.2684,"v":[-0.1639,0.059],"ease":[0.5807,0,0,1]},{"t":3.161,"v":[0,0],"ease":[0.5771,0,0.4165,1]}],"rotation":[{"t":0,"v":[-15.8963,33.2932,25.3848],"ease":[0.42,0,0.58,1]},{"t":0.6167,"v":[-15.8963,33.2932,25.3848],"ease":[0.8626,-0.0416,0.2595,1.0498]},{"t":1.4191,"v":[-2.9759,-26.2345,-3.2544],"ease":[0.7818,0.1535,0.3269,1.1174]},{"t":2.2684,"v":[-31.5848,-3.7108,24.0714],"ease":[0.3623,-0.1742,0.2876,1.2453]},{"t":2.7962,"v":[-27.8741,0.7392,5.0071],"ease":[0.42,0.0449,0.58,1]},{"t":3.2726,"v":[-19.2556,-17.4141,-7.0231],"ease":[0.4942,-0.031,0.2908,1]},{"t":3.8436,"v":[-10.0644,12.9828,19.1923],"ease":[0.42,0,0.58,1]},{"t":3.9806,"v":[-15.8963,33.2932,25.3848],"ease":[0.42,0,0.58,1]}],"expression":[{"t":0.0596,"v":"neutral"},{"t":2.2434,"v":"surprised"}]}},{"name":"Working_F","duration":5,"body":"sphere","squashAnchor":0,"workArea":null,"inspect":{"bias":-1,"follow":true},"tracks":{"position":[{"t":0.4874,"v":[0,0],"ease":[0.6778,-0.2244,0.1595,1]},{"t":1.3832,"v":[-0.1465,0.0273],"ease":[0.5825,0.3102,0.0462,1.3611]},{"t":1.7797,"v":[-0.1465,0.0273],"ease":[0.2201,0.3102,0.0462,0.9652]},{"t":2.5961,"v":[0.0621,0.0364],"ease":[0.6823,0.0398,0.58,0.7463]},{"t":3.0664,"v":[-0.0165,0.0804],"ease":[0.8034,-0.0828,0.651,0.8128]},{"t":3.4261,"v":[-0.0089,-0.2136],"ease":[0.1744,-0.5,0.8866,-0.2214]},{"t":4.0044,"v":[-0.0052,-0.1252],"ease":[0.0238,0.3134,0.0449,1.0658]},{"t":4.8939,"v":[0,0],"ease":[0.42,0,0.58,1]}],"rotation":[{"t":0.4874,"v":[0,0,0],"ease":[0.6778,-0.2244,0.1595,1]},{"t":1.3832,"v":[-11.0132,-20.0598,-12.8968],"ease":[0.5825,0.3102,0.0462,1.3611]},{"t":1.7797,"v":[-17.4898,-18.704,-12.6782],"ease":[0.2201,0.3102,0.0462,0.9652]},{"t":2.5961,"v":[-14.5549,17.1648,9.3765],"ease":[0.6823,0.0398,0.58,0.924]},{"t":3.1796,"v":[-24.5863,0.1413,-0.7477],"ease":[0.8034,-0.0828,0.9143,0.4851]},{"t":3.4679,"v":[-1.0943,-1.1346,-0.7117],"ease":[0.1204,-0.1887,0.9482,-0.2092]},{"t":4.0019,"v":[-147.1107,-0.6758,-0.4239],"ease":[0.0313,0.8645,0.0449,1.0658]},{"t":4.8939,"v":[-360,0,0],"ease":[0.7971,-0.5,0.2412,0.7362]}],"expression":[{"t":1.8508,"v":"surprised"},{"t":4.8939,"v":"neutral","cut":true}],"lids":[{"t":1.1672,"v":[0],"ease":[0.42,0,0.58,1]},{"t":1.2797,"v":[1],"ease":[0.42,0,0.58,1]},{"t":1.4172,"v":[0],"ease":[0.42,0,0.58,1]}]}}]');
var sr = {
  states: {
    idle: {
      clips: [
        "Idle_B",
        "Idle_B",
        "Idle_D",
        "Idle_B",
        "Idle_A"
      ],
      compactClips: ["Idle_B"]
    },
    listening: {
      clips: ["Idle_D"],
      face: "calm"
    },
    thinking: {
      clips: ["Idle_B"],
      morph: "thinking"
    },
    streaming: { clips: [
      "Streaming_A",
      "Streaming_B",
      "Streaming_C"
    ] },
    searching: {
      clips: ["Idle_B"],
      morph: "radar"
    },
    reading: { clips: [
      "Working_A",
      "Working_B",
      "Working_C",
      "Working_D",
      "Working_E",
      "Working_F"
    ] },
    working: { clips: [
      "Working_A",
      "Working_B",
      "Working_C",
      "Working_D",
      "Working_E",
      "Working_F"
    ] },
    coding: { clips: [
      "Working_A",
      "Working_B",
      "Working_C",
      "Working_D",
      "Working_E",
      "Working_F"
    ] },
    running: { clips: [
      "Working_A",
      "Working_B",
      "Working_C",
      "Working_D",
      "Working_E",
      "Working_F"
    ] },
    computing: { clips: [
      "Working_A",
      "Working_B",
      "Working_C",
      "Working_D",
      "Working_E",
      "Working_F"
    ] },
    controlling: { clips: [
      "Working_A",
      "Working_B",
      "Working_C",
      "Working_D",
      "Working_E",
      "Working_F"
    ] },
    waiting: {
      clips: ["Idle_B"],
      morph: "orbit"
    },
    blocked: {
      clips: ["Blocked_A"],
      next: "drowsy",
      holdSeconds: 120
    },
    finished: {
      clips: ["Done_B", "Done_A"],
      face: "happy",
      next: "idle"
    },
    failed: {
      clips: ["Blocked_B"],
      next: "idle"
    },
    sleeping: {
      clips: ["Idle_B"],
      face: "sleepy"
    },
    waking: {
      clips: ["Idle_B"],
      face: "surprised",
      next: "idle",
      holdSeconds: 1.6
    },
    happy: { clips: ["Done_A"] },
    excited: { clips: ["Done_C"] },
    laughing: { clips: ["Done_B"] },
    proud: { clips: ["Marketing_B"] },
    curious: {
      clips: ["Working_B"],
      face: "inspecting"
    },
    playful: { clips: ["Bodymoves_A"] },
    shy: {
      clips: ["Idle_D"],
      face: "calm"
    },
    surprised: {
      clips: ["Idle_B"],
      face: "surprised"
    },
    suspicious: {
      clips: ["Idle_D"],
      face: "squinted"
    },
    angry: {
      clips: ["Blocked_A"],
      face: "squinted"
    },
    confused: { clips: ["Blocked_A"] },
    sad: { clips: ["Blocked_B"] },
    drowsy: { clips: ["Blocked_C"] },
    bored: {
      clips: ["Idle_B"],
      face: "sleepy"
    },
    scared: {
      clips: ["Idle_D"],
      face: "surprised"
    },
    celebrate: {
      clips: ["Rotation_A"],
      face: "happy"
    },
    approving: {
      clips: ["Rotation_C"],
      next: "idle"
    },
    progress: {
      clips: ["Idle_B"],
      morph: "progress"
    },
    spawning: {
      clips: ["Idle_B"],
      morph: "spawning"
    },
    dictating: {
      clips: ["Idle_B"],
      morph: "dictating"
    },
    sending: {
      clips: ["Idle_B"],
      morph: "sending"
    },
    receiving: {
      clips: ["Idle_B"],
      morph: "receiving"
    },
    uploading: {
      clips: ["Idle_B"],
      morph: "uploading"
    },
    writing: {
      clips: ["Idle_B"],
      morph: "writing"
    },
    alerting: {
      clips: ["Idle_B"],
      morph: "alerting"
    },
    bouncing: {
      clips: ["Idle_B"],
      morph: "bouncing"
    },
    "powering-down": {
      clips: ["Idle_B"],
      morph: "powering-down"
    },
    humming: {
      clips: ["Idle_B"],
      face: "calm"
    },
    notifying: {
      clips: ["Done_B"],
      face: "surprised"
    },
    dragging: {
      clips: ["Idle_B"],
      face: "surprised"
    },
    logo: { clips: ["Logo_A", "Logo_B"] },
    showcase: { clips: [
      "Marketing_A",
      "Marketing_B",
      "Marketing_C",
      "Marketing_D"
    ] },
    turntable: { clips: ["Rotation_B"] }
  },
  groups: [
    {
      label: "Lifecycle",
      states: [
        "idle",
        "listening",
        "thinking",
        "streaming",
        "searching",
        "reading",
        "working",
        "coding",
        "running",
        "computing",
        "controlling",
        "waiting",
        "blocked",
        "finished",
        "failed",
        "sleeping",
        "waking"
      ]
    },
    {
      label: "Reactions",
      states: [
        "happy",
        "excited",
        "laughing",
        "proud",
        "curious",
        "playful",
        "shy",
        "surprised",
        "suspicious",
        "angry",
        "confused",
        "sad",
        "drowsy",
        "bored",
        "scared",
        "celebrate",
        "approving"
      ]
    },
    {
      label: "Spinners",
      states: [
        "progress",
        "spawning",
        "dictating",
        "sending",
        "receiving",
        "uploading",
        "writing",
        "alerting",
        "bouncing",
        "powering-down"
      ]
    },
    {
      label: "Product",
      states: [
        "humming",
        "notifying",
        "dragging"
      ]
    },
    {
      label: "Showcase",
      states: [
        "logo",
        "showcase",
        "turntable"
      ]
    }
  ]
};
var cr = Object.fromEntries(or.map((e) => [e.name, e]));
var lr = Object.keys(cr);
var ur = sr;
var dr = ur.states;
var fr = ur.groups;
var pr = Object.keys(dr);
var mr = {
  dots: "thinking",
  radar: "searching",
  orbit: "waiting",
  loading: "progress"
};
var hr = (e) => mr[e] ?? e;
var gr = Math.PI / 180;
var _r = (e) => f2(p2([
  0,
  0,
  1
], -e[2] * gr), f2(p2([
  0,
  1,
  0
], e[1] * gr), p2([
  1,
  0,
  0
], -e[0] * gr)));
var vr = (e) => e.orientation ? f2(_r(e.rotation), e.orientation) : _r(e.rotation);
var yr = 0.02;
var br = (e) => Math.min(e.body.primary.width, e.body.primary.height) / 2;
var xr = (e) => (e.body.primary.width + e.body.primary.height) / 4;
var Sr = (e) => {
  let t = e.expressions.neutral, n2 = Math.min(e.body.primary.width, e.body.primary.height) / 2, { left: r2, right: i2 } = t.eyes;
  return {
    ...e.name ? { name: e.name } : {},
    body: e.body,
    colors: e.colors,
    ...e.style ? { style: e.style } : {},
    face: {
      eyes: {
        width: 1,
        height: 1,
        gap: 1,
        shiftY: (r2.y + i2.y) / 2 / n2
      },
      ...t.nose ? { nose: t.nose } : {},
      ...t.mouth ? { mouth: t.mouth } : {},
      perspective: t.perspective
    }
  };
};
var q3 = (e) => e.toFixed(2);
var Cr = (e, t, n2) => `M${q3(e - n2)} ${q3(t)}A${q3(n2)} ${q3(n2)} 0 1 0 ${q3(e + n2)} ${q3(t)}A${q3(n2)} ${q3(n2)} 0 1 0 ${q3(e - n2)} ${q3(t)}Z`;
var wr = 0.77;
var Tr = (e) => {
  let t = e * wr, n2 = Math.acos(t / e), r2 = t * Math.sin(n2), i2 = t * Math.cos(n2);
  return `M0 ${q3(e)}L${q3(r2)} ${q3(i2)}A${q3(t)} ${q3(t)} 0 1 0 ${q3(-r2)} ${q3(i2)}Z`;
};
var Er = 10;
var Dr = (e, t) => {
  if (e.kind === "disc") return {
    d: Cr(e.x * t, e.y * t, e.radius * t),
    opacity: e.opacity
  };
  if (e.kind === "ring") {
    let n3 = e.radius * t, r3 = {
      opacity: e.opacity,
      strokeWidth: e.width * t
    };
    if (e.share === void 0 || e.share >= 0.999) return {
      d: Cr(e.x * t, e.y * t, n3),
      ...r3
    };
    if (e.share <= 1e-3) return null;
    let i3 = e.share * Math.PI * 2;
    return {
      d: `M${q3(e.x * t)} ${q3(e.y * t - n3)}A${q3(n3)} ${q3(n3)} 0 ${+(e.share > 0.5)} 1 ${q3(e.x * t + n3 * Math.sin(i3))} ${q3(e.y * t - n3 * Math.cos(i3))}`,
      ...r3
    };
  }
  if (e.kind === "line") return {
    d: e.points.map(([e2, n3], r3) => `${r3 ? "L" : "M"}${q3(e2 * t)} ${q3(n3 * t)}`).join(""),
    opacity: e.opacity,
    strokeWidth: e.width * t
  };
  let n2 = e.top / 2, r2 = e.bottom / 2, i2 = e.height / 2, a2 = [];
  for (let e2 = 0; e2 <= Er; e2 += 1) {
    let t2 = Math.PI + e2 / Er * Math.PI;
    a2.push([n2 * Math.cos(t2), -i2 + n2 + n2 * Math.sin(t2)]);
  }
  for (let e2 = 0; e2 <= Er; e2 += 1) {
    let t2 = e2 / Er * Math.PI;
    a2.push([r2 * Math.cos(t2), i2 - r2 + r2 * Math.sin(t2)]);
  }
  let o3 = e.turn * Math.PI / 180, s3 = Math.cos(o3), c3 = Math.sin(o3);
  return {
    d: a2.map(([n3, r3], i3) => {
      let a3 = e.x + n3 * e.scale - e.about[0], o4 = e.y + r3 * e.scale - e.about[1], l3 = e.about[0] + a3 * s3 - o4 * c3, u3 = e.about[1] + a3 * c3 + o4 * s3;
      return `${i3 ? "L" : "M"}${q3(l3 * t)} ${q3(u3 * t)}`;
    }).join("") + "Z",
    opacity: e.opacity
  };
};
var Or = (e, t, n2) => {
  let r2 = xr(e);
  return {
    marks: t.marks.flatMap((e2) => {
      let t2 = Dr(e2, r2);
      return t2 ? [{
        ...t2,
        opacity: t2.opacity * n2
      }] : [];
    }),
    round: t.round,
    disc: t.core.drop ? Tr(r2) : Cr(0, 0, r2),
    opacity: t.core.opacity
  };
};
var kr = (e, t) => {
  let n2 = xr(e), r2 = t.spinner;
  if (r2) {
    let e2 = 1 - r2.amount, i3 = t.zoom / V3 * e2 + r2.core.radius * r2.amount, a3 = r2.core.turn * Math.PI / 180, o3 = t.zoom / V3;
    return [
      i3 * t.squash[0] * Math.cos(a3),
      i3 * t.squash[0] * Math.sin(a3),
      -i3 * t.squash[1] * Math.sin(a3),
      i3 * t.squash[1] * Math.cos(a3),
      (o3 * t.position[0] + r2.core.x) * n2 || 0,
      (-o3 * t.position[1] + r2.core.y) * n2 || 0
    ];
  }
  let i2 = t.zoom / V3, a2 = -t.squashAnchor * (1 - t.squash[1]) * (e.body.primary.height / 2);
  return [
    i2 * t.squash[0],
    0,
    0,
    i2 * t.squash[1],
    i2 * t.position[0] * n2 || 0,
    i2 * (-t.position[1] * n2 + a2) || 0
  ];
};
var Ar = (e, t, n2) => {
  let r2 = e.face.eyes, i2 = br(e), a2 = n2 === 0 ? -1 : 1, o3 = t.eyes[n2], s3 = t.eyeScales[n2] * t.eyeSize, c3 = "kind" in o3 && o3.kind === "drawn", l3 = c3 ? Gt(o3, s3, t.lids) : [st(o3, s3, t.lids)], u3 = Infinity;
  for (let e2 of l3) for (let t2 of e2) u3 = Math.min(u3, t2[0] * r2.width);
  let d3 = Math.max(0, yr - (lt(r2.gap) + u3)), f3 = (e2) => e2.map(([e3, t2]) => {
    let [n3, o4] = ut(a2, e3 * r2.width + d3, t2 * r2.height, r2.gap);
    return [n3 * i2, (o4 + r2.shiftY) * i2];
  });
  return c3 ? {
    shapes: l3.map(f3),
    smooth: o3.smooth ?? false
  } : f3(l3[0]);
};
var jr = 85;
var Mr = -70;
var Nr = (e, t) => {
  if (e.shape !== "curve" || t === 0) return e;
  let n2 = t > 0 ? jr : Mr;
  return {
    ...e,
    curve: e.curve + (n2 - e.curve) * Math.abs(t)
  };
};
var Pr = (e, t) => {
  let n2 = "spinner" in t ? t.spinner : null, r2 = n2 !== null && n2.amount >= 0.5, i2 = ke2(e.body), a2 = "orientation" in t ? t.orientation : void 0, o3 = {
    expression: Oe2("frame", {
      head: {
        x: 0,
        y: 0,
        z: 0
      },
      eyes: {
        left: {
          width: 0,
          height: 0,
          x: 0,
          y: 0,
          angle: 0
        },
        right: {
          width: 0,
          height: 0,
          x: 0,
          y: 0,
          angle: 0
        },
        spacing: 0
      },
      ...e.face.nose ? { nose: e.face.nose } : {},
      ...e.face.mouth ? { mouth: Nr(e.face.mouth, t.smile) } : {},
      perspective: e.face.perspective,
      motion: {
        eyes: "none",
        body: "none"
      }
    }),
    orientation: vr({
      rotation: t.rotation,
      orientation: a2
    })
  }, s3 = e.colors.body, c3 = Ye(o3, i2.primary, 1, {
    bodyNodes: i2.nodes,
    includeWire: false,
    nodeOcclusion: "mask",
    bodyColor: s3,
    eyeOutlines: {
      left: Ar(e, t, 0),
      right: Ar(e, t, 1)
    }
  }), l3 = new Map(i2.nodes.map((e2) => [e2.id, e2.color ?? s3]));
  return r2 && (c3.leftVisible = false, c3.rightVisible = false, c3.nosePath = "", c3.mouthPath = ""), {
    geometry: c3,
    colors: {
      body: s3,
      eyes: e.colors.eyes
    },
    bodyColors: {
      back: c3.backNodeIds.map((e2) => e2 ? l3.get(e2) ?? s3 : s3),
      front: c3.frontNodeIds.map((e2) => e2 ? l3.get(e2) ?? s3 : s3)
    },
    transform: kr(e, t),
    spinner: n2 ? Or(e, n2, t.opacity) : null,
    opacity: t.opacity * (n2?.core.opacity ?? 1)
  };
};
var Fr = "bible-strong/avatar-definition";
var Ir = {
  $schema: "https://json-schema.org/draft/2020-12/schema",
  $id: "https://avatars.bible-strong.app/schema/avatar-character.json",
  title: "Bible Strong avatar character",
  type: "object",
  additionalProperties: false,
  required: [
    "body",
    "colors",
    "face"
  ],
  properties: {
    name: {
      type: "string",
      maxLength: 120
    },
    body: { $ref: "#/$defs/body" },
    colors: { $ref: "#/$defs/colors" },
    style: { $ref: "#/$defs/style" },
    face: {
      type: "object",
      additionalProperties: false,
      required: ["eyes", "perspective"],
      properties: {
        eyes: {
          type: "object",
          additionalProperties: false,
          required: [
            "width",
            "height",
            "gap",
            "shiftY"
          ],
          properties: {
            width: {
              type: "number",
              minimum: 0.1,
              maximum: 4
            },
            height: {
              type: "number",
              minimum: 0.1,
              maximum: 4
            },
            gap: {
              type: "number",
              minimum: 0,
              maximum: 4
            },
            shiftY: {
              type: "number",
              minimum: -1,
              maximum: 1
            }
          }
        },
        nose: { $ref: "#/$defs/nose" },
        mouth: { $ref: "#/$defs/mouth" },
        perspective: {
          type: "number",
          minimum: 0,
          maximum: 10
        }
      }
    }
  },
  $defs: _e2.$defs
};
var Lr;
var Rr = () => Lr ?? (Lr = new import__.Ajv2020({
  allErrors: true,
  strict: true
}).compile(Ir));
var zr = (e, t) => `${e}/${String(t).replaceAll("~", "~0").replaceAll("/", "~1")}`;
var Br = (e) => typeof e == "object" && !!e && !Array.isArray(e);
var Vr = (e) => {
  let t = Rr();
  return t(e) ? {
    ok: true,
    value: JSON.parse(JSON.stringify(e))
  } : {
    ok: false,
    errors: (t.errors ?? []).map((e2) => ({
      path: e2.keyword === "required" ? zr(e2.instancePath, e2.params.missingProperty) : e2.keyword === "additionalProperties" ? zr(e2.instancePath, e2.params.additionalProperty) : e2.instancePath,
      code: e2.keyword,
      message: e2.message ?? "Invalid avatar character"
    }))
  };
};
var Hr = (e) => {
  if (Br(e) && e.schema === Fr) {
    let t = De2(e);
    return t.ok ? {
      ok: true,
      value: Sr(t.value)
    } : t;
  }
  return Vr(e);
};
var Ur = (e) => {
  let t = Hr(e);
  if (t.ok) return t.value;
  let n2 = t.errors[0];
  throw Error(n2 ? `Invalid avatar character${n2.path ? ` at ${n2.path}` : ""}: ${n2.message}` : "Invalid avatar character.");
};
var Gr = {
  thinking: "dots",
  orbit: "orbit",
  radar: "radar",
  progress: "progress",
  spawning: "gather",
  dictating: "wave",
  sending: "send",
  receiving: "receive",
  uploading: "dock",
  bouncing: "ball",
  writing: "pencil",
  alerting: "bang",
  "powering-down": "standby"
};
var Kr = {
  progress: 2.5,
  gather: 2
};
var Jr = 114.2705;
var J3 = (e) => e / Jr;
var Y3 = (e, t = 0, n2 = 1) => Math.max(t, Math.min(n2, e));
var X3 = (e) => 1 - (1 - e) ** 3;
var Yr = (e) => 1 + 2.70158 * (e - 1) ** 3 + 1.70158 * (e - 1) ** 2;
var Z3 = (e) => e - Math.floor(e);
var Xr = (e) => {
  let t = Y3(e);
  return t * t * (3 - 2 * t);
};
var Zr = (e) => e < 0.5 ? 4 * e ** 3 : 1 - (-2 * e + 2) ** 3 / 2;
var Qr = {
  dots: 22,
  orbit: 19,
  radar: 19,
  progress: 19,
  gather: 19,
  wave: 16,
  send: 20,
  receive: 20,
  dock: 20,
  ball: 18,
  pencil: 17,
  bang: 13,
  standby: 13
};
var $r = (e) => {
  let t = e + 1831565813 | 0, n2 = Math.imul(t ^ t >>> 15, t | 1);
  return n2 ^= n2 + Math.imul(n2 ^ n2 >>> 7, n2 | 61), ((n2 ^ n2 >>> 14) >>> 0) / 4294967296;
};
var ei = 2.5;
var Q3 = 0.68;
var ti = 48;
var ni = (e) => {
  let t = 3.2 * Math.sin(24 * e) * Y3(e / 0.08) * Y3((1 - e) / 0.08);
  return [
    -54 + 118 * Xr(e),
    26,
    t
  ];
};
var ri = (e, t, n2, r2) => {
  let i2 = {
    radius: J3(Qr[e]),
    x: 0,
    y: 0,
    turn: 0,
    opacity: 1,
    drop: false
  }, a2 = [], o3 = X3(t), s3 = (e2, t2, n3, r3) => {
    r3 > 4e-3 && n3 > 0 && a2.push({
      kind: "disc",
      x: J3(e2),
      y: J3(t2),
      radius: J3(n3),
      opacity: r3
    });
  }, c3 = (e2, t2, n3, r3) => {
    n3 > 4e-3 && t2 > 0 && a2.push({
      kind: "ring",
      x: 0,
      y: 0,
      radius: J3(e2),
      width: J3(t2),
      opacity: n3,
      ...r3 === void 0 ? {} : { share: r3 }
    });
  };
  switch (e) {
    case "dots": {
      let e2 = Z3(n2 / 1.4 + 0.119), r3 = (t2) => {
        let n3 = Math.abs(e2 - t2 / 3);
        return Math.exp(-(Math.min(n3, 1 - n3) ** 2) / 0.045);
      }, a3 = [[
        -1,
        0,
        t
      ], [
        1,
        2,
        Y3((t - 0.12) / 0.88)
      ]];
      for (let [e3, n3, i3] of a3) {
        let a4 = r3(n3);
        s3(e3 * 62 * Yr(i3), -9 * a4 * t, 22 * X3(i3) * (0.84 + 0.22 * a4) * 1.02, X3(i3) * (0.5 + 0.5 * a4));
      }
      let o4 = r3(1);
      i2.radius *= 1 + (0.84 + 0.22 * o4 - 1) * t, i2.y = J3(-9 * o4 * t) * t, i2.opacity = 1 + (0.5 + 0.5 * o4 - 1) * t;
      break;
    }
    case "orbit": {
      let e2 = 52 * Yr(t);
      for (let t2 = 0; t2 < 5; t2 += 1) {
        let r3 = 1.7 * n2 + t2 * Math.PI * 2 / 5, i3 = Math.cos(r3);
        s3(e2 * Math.sin(r3), -0.42 * e2 * i3, Math.max(12 * (0.5 + 0.5 * Y3(i3)) * o3, 0.3), Y3((i3 + 0.4) / 0.6, 0.18, 1) * o3);
      }
      break;
    }
    case "radar":
      for (let e2 = 0; e2 < 3; e2 += 1) {
        let t2 = Z3(n2 / 1.3 + e2 / 3);
        c3(19 + 85 * t2, 3.4 * (1 - 0.55 * t2), o3 * (1 - t2) * 0.9);
      }
      break;
    case "progress": {
      let e2 = 62 * Yr(t);
      c3(e2, 5, 0.16 * o3), c3(e2, 5, o3, Y3(r2 / 2.5 / 0.85));
      break;
    }
    case "gather":
      for (let e2 = 0; e2 < 5; e2 += 1) {
        let t2 = Y3((r2 / 2 - e2 * 0.09) / 0.62);
        if (t2 >= 1) continue;
        let n3 = X3(t2), i3 = 2.4 * e2 + 2.2 * t2, a3 = 96 * (1 - n3);
        s3(a3 * Math.cos(i3), 0.8 * a3 * Math.sin(i3), 9 * (0.5 + 0.5 * n3) * o3, o3 * Y3(5 * t2) * (1 - 0.25 * n3));
      }
      break;
    case "wave": {
      let e2 = 1e3 * n2;
      for (let n3 of [
        -2,
        -1,
        1,
        2
      ]) {
        let r3 = Math.abs(n3), i3 = Y3((t - 0.1 * r3) / (1 - 0.1 * r3)), a3 = (0.42 + 0.29 * Math.sin(21e-4 * e2) * Math.sin(34e-4 * e2) + 0.29 * Math.sin(13e-4 * e2 + 1.7)) * (0.55 + 0.45 * Math.sin(0.012 * e2 - 1.05 * r3));
        s3(44 * n3 * Yr(i3), -6 * Y3(a3) * i3, (7 + 9 * Y3(a3, 0.08, 1)) * X3(i3), i3);
      }
      break;
    }
    case "send": {
      let e2 = Z3(n2 / 1.5), r3 = [0.74, -0.62], a3 = (t2) => {
        let n3 = Y3((e2 - 0.18 - t2) / 0.55);
        return n3 * n3 * (0.4 + 0.6 * n3);
      }, l3 = a3(0);
      s3(r3[0] * 108 * l3, r3[1] * 108 * l3, 10 * (1 - 0.55 * l3) * o3, o3 * (1 - l3 * l3));
      let u3 = a3(0.26);
      e2 > 0.44 && s3(r3[0] * 108 * u3, r3[1] * 108 * u3, 5 * (1 - 0.6 * u3), 0.3 * o3 * (1 - u3));
      let d3 = Y3((e2 - 0.18) / 0.3);
      e2 > 0.18 && c3(20 + 34 * X3(d3), 2.8 * (1 - d3), 0.8 * o3 * (1 - d3)), e2 < 0.18 ? i2.radius *= 1 - 0.06 * Math.sin(Math.PI * e2 / 0.18) * t : e2 < 0.42 && (i2.radius *= 1 + 0.05 * Math.sin(Math.PI * (e2 - 0.18) / 0.24) * t);
      break;
    }
    case "receive": {
      let e2 = n2 / 1.7, r3 = Z3(e2), a3 = -1.25 * Math.PI + $r(Math.floor(e2)) * 1.5 * Math.PI, l3 = Y3(r3 / 0.6), u3 = X3(l3), d3 = 108 * (1 - u3), f3 = 18 * Math.sin(Math.PI * l3) * (1 - 0.7 * u3);
      s3(Math.cos(a3) * d3 - Math.sin(a3) * f3, Math.sin(a3) * d3 + Math.cos(a3) * f3, 3.5 + 6.5 * u3, o3 * Y3(3.5 * l3) * (0.3 + 0.7 * u3));
      let p3 = Y3((r3 - 0.58) / 0.32);
      r3 > 0.58 && c3(20 + 26 * X3(p3), 2.8 * (1 - p3), 0.8 * o3 * (1 - p3)), i2.radius *= 1 + 0.11 * Math.sin(Math.PI * Y3((r3 - 0.58) / 0.34)) * t;
      break;
    }
    case "dock":
      for (let e2 = 0; e2 < 2; e2 += 1) {
        let t2 = Y3((n2 - (0.2 + 1.3 * e2)) / 0.9), r3 = X3(t2), i3 = -120 + 30 * e2, a3 = 42 * Math.sin(1.1 * n2 + e2 * Math.PI), c4 = 21 * Math.cos(1.1 * n2 + e2 * Math.PI) + 2 * Math.sin(3 * n2 + e2);
        s3(i3 + (a3 - i3) * r3, 95 + (c4 - 95) * r3, (7 + 3 * r3) * o3, o3 * Y3(4 * t2));
      }
      break;
    case "ball": {
      let e2 = 0.2719;
      i2.y = J3(n2 < e2 ? 541.1 * n2 * n2 : 40 - 208 * Z3((n2 - e2) / 0.62) * (1 - Z3((n2 - e2) / 0.62))) * t;
      break;
    }
    case "pencil": {
      let e2 = Z3(n2 / ei), r3 = Math.sin(0.6 * n2), s4, c4, l3 = 0, u3, d3 = 0, f3;
      if (e2 < Q3) {
        let t2 = e2 / Q3;
        [s4, c4, l3] = ni(t2), u3 = 17 + r3, f3 = t2;
      } else {
        let t2 = Zr((e2 - Q3) / 0.31999999999999995);
        s4 = 64 - 118 * t2, c4 = 26 - 20 * Math.sin(Math.PI * t2), u3 = 17 - 2 * Math.sin(Math.PI * t2) + r3, f3 = 1, d3 = Y3((e2 - Q3) * ei * 120 / 64);
      }
      i2.drop = true, i2.x = J3(s4) * t, i2.y = J3(c4 + 0.5 * l3) * t, i2.turn = u3 * t;
      let p3 = [];
      for (let e3 = 0; e3 <= ti; e3 += 1) {
        let [t2, n3, r4] = ni(d3 + (f3 - d3) * e3 / ti);
        p3.push([J3(t2), J3(n3 + r4 + 19)]);
      }
      let m3 = Y3(1.2 * t);
      f3 > d3 && m3 > 4e-3 && a2.push({
        kind: "line",
        points: p3,
        width: J3(6),
        opacity: m3
      });
      let h3 = (u3 - 90) * Math.PI / 180, g3 = Y3(1.6 * t - 0.3);
      g3 > 4e-3 && a2.push({
        kind: "bar",
        x: i2.x + J3(68 * Math.cos(h3)) * t,
        y: i2.y + J3(68 * Math.sin(h3)) * t,
        top: J3(30),
        bottom: J3(30),
        height: J3(88),
        turn: u3 * t,
        about: [i2.x + J3(68 * Math.cos(h3)) * t, i2.y + J3(68 * Math.sin(h3)) * t],
        scale: o3,
        opacity: g3
      });
      break;
    }
    case "bang": {
      let e2 = n2 % 2.2, r3 = Math.exp(-5.5 * e2);
      i2.y = J3(58) * t, i2.radius *= 1 + 0.04 * r3 * t;
      let o4 = Y3(1.5 * t - 0.2);
      o4 > 4e-3 && a2.push({
        kind: "bar",
        x: 0,
        y: -J3(22 + 70 * (1 - X3(Y3(1.1 * t)))),
        top: J3(30),
        bottom: J3(17),
        height: J3(96),
        turn: 2.2 * Math.sin(42 * n2) * r3,
        about: [0, -J3(74)],
        scale: Y3(1.2 * t),
        opacity: o4
      });
      break;
    }
    case "standby": {
      let e2 = 0.5 + 0.5 * Math.sin(1.6 * n2);
      s3(0, 0, 26 + 7 * e2, o3 * (0.06 + 0.1 * e2)), i2.opacity = 1 - (0.28 + 0.2 * Math.sin(1.6 * n2)) * t;
      break;
    }
  }
  return {
    core: i2,
    marks: a2
  };
};
var ii = (e) => {
  e.seed = e.seed + 1831565813 | 0;
  let t = Math.imul(e.seed ^ e.seed >>> 15, e.seed | 1);
  return t ^= t + Math.imul(t ^ t >>> 7, t | 61), ((t ^ t >>> 14) >>> 0) / 4294967296;
};
var ai = (e) => {
  let t = 2166136261;
  for (let n2 = 0; n2 < e.length; n2 += 1) t = Math.imul(t ^ e.charCodeAt(n2), 16777619);
  return t >>> 0;
};
var oi = [
  "nod",
  "bounce",
  "spin"
];
var si = 1 / 120;
var ci = (e, t, n2, r2) => {
  let i2 = Math.max(1, Math.ceil(r2 / si)), a2 = r2 / i2;
  for (let r3 = 0; r3 < i2; r3 += 1) e.speed += (-2 * n2 * e.speed - n2 * n2 * (e.at - t)) * a2, e.at += e.speed * a2;
};
var li = (e = {}) => ({
  player: {
    ...Tn(),
    faces: e.faces ?? {}
  },
  library: {
    clips: e.clips ?? {},
    states: e.states ?? {},
    faces: e.faces ?? {}
  },
  random: { seed: e.seed ?? 1 },
  state: null,
  bags: {},
  lastClip: null,
  index: 0,
  stateTime: 0,
  loopsSeen: 0,
  started: false,
  compact: e.compact ?? false,
  emphasis: false,
  morph: null,
  morphing: {
    current: null,
    leaving: null,
    amount: {
      at: 0,
      speed: 0
    },
    swap: {
      at: 1,
      speed: 0
    },
    spin: {
      at: 0,
      speed: 0
    },
    spinTarget: 0,
    spinWay: 1,
    showing: false,
    random: { seed: -1640531527 },
    rest: [
      0,
      0,
      0
    ]
  },
  gestures: [],
  gaze: {
    target: null,
    at: [0, 0],
    hold: 0,
    overClip: 0,
    weight: 0
  },
  pose: null,
  handover: true,
  release: null
});
var ui = (e, t) => Object.prototype.hasOwnProperty.call(e, t);
var $3 = (e, t) => ui(e.library.states, t) ? e.library.states[t] : dr[t];
var di = (e, t) => ui(e.library.clips, t) ? e.library.clips[t] : cr[t];
var fi = (e, t) => {
  e.library = {
    clips: t.clips ?? {},
    states: t.states ?? {},
    faces: t.faces ?? {}
  }, Hn(e.player, e.library.faces);
};
var pi = (e, t) => e.compact && t.compactClips ? t.compactClips : t.clips;
var mi = (e) => e.next !== void 0 && e.holdSeconds === void 0;
var hi = (e, t) => {
  let n2 = t.join("|"), r2 = e.bags[n2];
  if (!r2 || r2.length === 0) {
    r2 = [...t];
    for (let t2 = r2.length - 1; t2 > 0; --t2) {
      let n3 = Math.floor(ii(e.random) * (t2 + 1)), i3 = r2[t2];
      r2[t2] = r2[n3], r2[n3] = i3;
    }
    let i2 = r2.findIndex((t2) => t2 !== e.lastClip);
    if (i2 > 0) {
      let e2 = r2[0];
      r2[0] = r2[i2], r2[i2] = e2;
    }
    e.bags[n2] = r2;
  }
  return r2.shift();
};
var gi = (e) => {
  let t = e.state === null ? void 0 : $3(e, e.state);
  if (!t) return;
  let n2 = pi(e, t), r2 = mi(t), i2 = r2 ? n2[Math.min(e.index, n2.length - 1)] : hi(e, n2);
  e.lastClip = i2;
  let a2 = e.started || r2 ? 0 : ii(e.random);
  if (e.started = true, e.loopsSeen = e.player.loopCount, e.player.clip?.name === i2 && e.player.playing) return;
  let o3 = di(e, i2);
  o3 && qn(e.player, o3, { phase: a2 }), e.loopsSeen = e.player.loopCount;
};
var _i = (e, t) => {
  e.morph = t;
  let n2 = t === null ? void 0 : Gr[t], r2 = e.morphing;
  if (!n2 || r2.current?.pattern === n2) {
    r2.current && (r2.current.shot = 0);
    return;
  }
  r2.current && r2.amount.at > 0.02 ? (r2.leaving = r2.current, r2.swap = {
    at: 0,
    speed: 0
  }) : (r2.leaving = null, r2.swap = {
    at: 1,
    speed: 0
  }), r2.current = {
    pattern: n2,
    time: 0,
    shot: 0
  };
};
var vi = (e, t) => {
  let n2 = ui(e.library.states, t) ? t : hr(t), r2 = $3(e, n2);
  r2 && (e.state = n2, _i(e, r2.morph ?? null), $n(e.player, r2.face ?? (e.emphasis ? "surprised" : null)), e.index = 0, e.stateTime = 0, gi(e));
};
var yi = (e, t, n2 = {}) => {
  e.state = null, _i(e, null), $n(e.player, null), e.started = true, qn(e.player, t, n2), e.loopsSeen = e.player.loopCount;
};
var Si = (e, t) => Qn(e.player, t);
var Ti = (e, t) => {
  e.emphasis = t;
  let n2 = e.state === null ? void 0 : $3(e, e.state);
  n2 && !n2.face && $n(e.player, t ? "surprised" : null);
};
var Oi = (e) => Xn(e.player);
var ki = (e) => Zn(e.player);
var Ai = (e, t, n2 = 1) => {
  e.gestures.push({
    name: t,
    time: 0,
    turns: Math.max(1, Math.round(n2))
  });
};
var ji = (e, t) => {
  let n2 = e.gaze;
  if (t === null) {
    n2.target = null;
    return;
  }
  let r2 = [Math.max(-1, Math.min(1, t[0])), Math.max(-1, Math.min(1, t[1]))];
  n2.hold === 0 && (n2.at = [r2[0], r2[1]]), n2.target = r2;
};
var Mi = (e, t) => {
  e.gaze.overClip = t ? Li : 0;
};
var Ni = (e, t) => {
  t && (e.gaze.overClip = Ri), ji(e, t);
};
var Pi = (e) => {
  let t = e.gaze, n2 = +!!t.target, r2 = !t.target || Math.abs(t.target[0] - t.at[0]) < 5e-3 && Math.abs(t.target[1] - t.at[1]) < 5e-3;
  return Vn(e.player) && e.gestures.length === 0 && e.release === null && t.hold === n2 && r2 && Math.abs(t.overClip - t.weight) < 5e-3;
};
var Fi = (e) => e.name === "spin" ? 0.9 + 0.4 * (e.turns - 1) : e.name === "nod" ? 0.5 : 0.62;
var Ii = 0.1;
var Li = 0.55;
var Ri = 0.85;
var zi = (e, t) => {
  let n2 = e.state === null ? void 0 : $3(e, e.state);
  if (n2) {
    if (e.stateTime += t, n2.next !== void 0 && n2.holdSeconds !== void 0 && e.stateTime >= n2.holdSeconds) {
      vi(e, e.handover ? n2.next : e.state);
      return;
    }
    if (e.player.loopCount !== e.loopsSeen) {
      if (e.loopsSeen = e.player.loopCount, mi(n2) && (e.index += 1, e.index >= pi(e, n2).length)) {
        vi(e, e.handover ? n2.next : e.state);
        return;
      }
      gi(e);
    }
  }
};
var Bi = (e) => Math.max(0, Math.min(1, e.morphing.amount.at));
var Vi = (e, t) => {
  let n2 = e.morphing, r2 = n2.current, i2 = false;
  if (r2 && e.morph !== null && Gr[e.morph] === r2.pattern) {
    r2.shot += t;
    let e2 = Kr[r2.pattern];
    i2 = true, e2 !== void 0 && r2.shot >= e2 && (i2 = false, r2.shot >= e2 + 1.5 && (r2.shot = 0, i2 = true));
  }
  if (r2 && (r2.time += t), n2.leaving && (n2.leaving.time += t), i2 !== n2.showing) {
    if (n2.showing = i2, i2) {
      n2.spinWay = ii(n2.random) < 0.5 ? 1 : -1;
      let t2 = e.player.pose.rotation;
      n2.rest = [
        Math.round(t2[0] / 360) * 360,
        Math.round(t2[1] / 360) * 360,
        Math.round(t2[2] / 360) * 360
      ];
    }
    n2.spinTarget += Math.PI * n2.spinWay;
  }
  ci(n2.amount, +!!i2, 14, t), ci(n2.swap, 1, 11, t), ci(n2.spin, n2.spinTarget, 14, t), n2.leaving && n2.swap.at > 0.996 && (n2.leaving = null), !i2 && e.morph === null && n2.amount.at < 1e-3 && n2.current && (n2.current = null, n2.leaving = null, n2.amount = {
    at: 0,
    speed: 0
  });
};
var Hi = (e, t) => {
  let n2 = Math.max(0, Math.min(Ii, t));
  zi(e, n2), Vi(e, n2), ir(e.player, n2, 1 - Bi(e)), e.release && (e.release.time += n2, e.release.time >= 0.35 && (e.release = null));
  for (let t2 of e.gestures) t2.time += n2;
  e.gestures.some((e2) => e2.time >= Fi(e2)) && (e.gestures = e.gestures.filter((e2) => e2.time < Fi(e2)));
  let r2 = e.gaze, i2 = 1 - 0.86 ** (n2 * 60), a2 = +!!r2.target;
  r2.hold += (a2 - r2.hold) * i2, Math.abs(a2 - r2.hold) < 1e-3 && (r2.hold = a2), r2.weight += (r2.overClip - r2.weight) * i2, Math.abs(r2.overClip - r2.weight) < 1e-3 && (r2.weight = r2.overClip), r2.target && (r2.at[0] += (r2.target[0] - r2.at[0]) * i2, r2.at[1] += (r2.target[1] - r2.at[1]) * i2);
};
var Ui = (e, t, n2) => e > t && e < n2 ? Math.sin(Math.PI * (e - t) / (n2 - t)) ** 2 : 0;
var Wi = 0.62;
var Gi = (e) => {
  let t = e.morphing, n2 = Bi(e);
  if (!t.current || n2 <= 5e-4) return null;
  let r2 = Math.max(0, Math.min(1, t.swap.at)), i2 = ri(t.current.pattern, n2 * (t.leaving ? r2 : 1), t.current.time, t.current.shot), a2 = i2.core, o3 = i2.marks;
  if (t.leaving) {
    let e2 = ri(t.leaving.pattern, n2 * (1 - r2), t.leaving.time, t.leaving.shot), s4 = (e3, t2) => e3 + (t2 - e3) * r2;
    a2 = {
      radius: s4(e2.core.radius, i2.core.radius),
      x: e2.core.x + i2.core.x,
      y: e2.core.y + i2.core.y,
      turn: e2.core.turn + i2.core.turn,
      opacity: s4(e2.core.opacity, i2.core.opacity),
      drop: r2 > 0.5 ? i2.core.drop : e2.core.drop
    }, o3 = [...e2.marks, ...o3];
  }
  let s3 = Math.max(0, Math.min(1, n2 / Wi));
  return {
    amount: n2,
    round: s3 < 0.5 ? 4 * s3 ** 3 : 1 - (-2 * s3 + 2) ** 3 / 2,
    core: a2,
    marks: o3
  };
};
var Ki = (e) => {
  let t = {
    ...ar(e.player),
    spinner: Gi(e)
  };
  if (t.spinner) {
    let n3 = 1 - t.spinner.amount, r3 = e.morphing.rest;
    t.rotation[0] = r3[0] + (t.rotation[0] - r3[0]) * n3, t.rotation[1] = r3[1] + (t.rotation[1] - r3[1]) * n3, t.rotation[2] = r3[2] + (t.rotation[2] - r3[2]) * n3, t.position[0] *= n3, t.position[1] *= n3, t.squash[0] = 1 + (t.squash[0] - 1) * n3, t.squash[1] = 1 + (t.squash[1] - 1) * n3;
  }
  let n2 = e.pose;
  n2 && (n2.rotation && (t.rotation = [
    n2.rotation[0],
    n2.rotation[1],
    n2.rotation[2]
  ]), n2.position && (t.position = [n2.position[0], n2.position[1]]), n2.zoom !== void 0 && (t.zoom = n2.zoom), n2.orientation && (t.orientation = n2.orientation, t.rotation = [
    0,
    0,
    0
  ]));
  let r2 = e.release;
  if (r2 && !n2) {
    let e2 = T3(un, Math.min(1, r2.time / ln)), { from: n3 } = r2;
    t.orientation = y2(n3.orientation, vr(t), e2), t.rotation = [
      0,
      0,
      0
    ], t.position = [n3.position[0] + (t.position[0] - n3.position[0]) * e2, n3.position[1] + (t.position[1] - n3.position[1]) * e2], t.zoom = n3.zoom + (t.zoom - n3.zoom) * e2;
  }
  let i2 = e.gaze;
  if (i2.hold > 0) {
    let n3 = -14 * i2.at[1], r3 = 18 * i2.at[0], a3 = 0.03 * i2.at[0], o4 = 0.024 * i2.at[1];
    if (e.player.playing) {
      if (i2.weight > 0) {
        let e2 = i2.weight * i2.hold;
        t.rotation[0] += n3 * e2, t.rotation[1] += r3 * e2, t.position[0] += a3 * e2, t.position[1] += o4 * e2;
      }
    } else t.rotation[0] += (n3 - t.rotation[0]) * i2.hold, t.rotation[1] += (r3 - t.rotation[1]) * i2.hold, t.rotation[2] *= 1 - i2.hold, t.position[0] += (a3 - t.position[0]) * i2.hold, t.position[1] += (o4 - t.position[1]) * i2.hold;
  }
  for (let n3 of e.gestures) {
    let e2 = Math.min(1, n3.time / Fi(n3));
    if (n3.name === "spin") t.rotation[1] += 180 * n3.turns * (1 - Math.cos(Math.PI * e2));
    else if (n3.name === "nod") t.rotation[0] += 16 * Math.sin(Math.PI * e2) ** 2;
    else {
      let n4 = Ui(e2, 0, 0.18) + Ui(e2, 0.82, 1), r3 = Ui(e2, 0.18, 0.82), i3 = Math.max(0, Math.min(1, (e2 - 0.14) / 0.72));
      t.position[1] += 0.3 * Math.sin(Math.PI * i3), t.squash[0] *= 1 + 0.08 * n4 - 0.04 * r3, t.squash[1] *= 1 - 0.1 * n4 + 0.06 * r3;
    }
  }
  let a2 = e.player.clip?.inspect;
  t.inspectWeight > 0 && (!a2 || a2.follow) && (t.eyeScales = Ze(t.inspectWeight, Qe(t.rotation[1])));
  let o3 = e.morphing.spin.at % (Math.PI * 2);
  return Math.abs(o3) > 1e-6 && (t.rotation[1] += o3 * 180 / Math.PI), t;
};

// node_modules/@bible-strong/avatar-web/dist/index.js
var x3 = "http://www.w3.org/2000/svg";
var S3 = 12;
var C4 = 48;
var w4 = 60;
var T4 = 0.1;
var E4 = 0.05;
var te2 = 0;
var ne2 = (e) => typeof e == "number" ? `${e}px` : e;
var re2 = (e) => {
  let t = typeof e == "string" ? document.querySelector(e) : e;
  if (!t) throw Error(`Avatar target '${String(e)}' was not found.`);
  return t;
};
var D4 = (e, t = {}) => {
  let n2 = document.createElementNS(x3, e);
  for (let [e2, r2] of Object.entries(t)) n2.setAttribute(e2, r2);
  return n2;
};
var O3;
var ie2 = () => (O3 === void 0 && (O3 = typeof window.matchMedia == "function" ? window.matchMedia("(prefers-reduced-motion: reduce)") : null), O3?.matches ?? false);
var ae2 = (e, t) => {
  let n2 = e.body.nodes.length + 2, r2 = D4("svg", {
    viewBox: "-150 -150 300 300",
    "aria-hidden": "true"
  });
  r2.style.display = "block", r2.style.width = "100%", r2.style.height = "100%", r2.style.overflow = "visible";
  let i2 = D4("defs"), a2 = D4("path"), o3 = D4("clipPath", { id: `${t}-head` });
  o3.append(a2), i2.append(o3);
  let s3 = Array.from({ length: n2 }, (e2, n3) => {
    let r3 = D4("path"), a3 = D4("clipPath", { id: `${t}-front-${n3}` });
    return a3.append(r3), i2.append(a3), r3;
  }), c3 = e.style?.outline?.enabled ? e.style.outline : null, l3 = c3 ? D4("g", {
    fill: "none",
    stroke: c3.color,
    "stroke-width": String(c3.width * 2),
    "stroke-linejoin": "round"
  }) : null, ee3 = c3?.opacity ?? 1, u3 = Array.from({ length: c3 ? n2 : 0 }, () => D4("path")), d3 = D4("path"), f3 = Array.from({ length: c3 ? n2 : 0 }, () => D4("path"));
  l3?.append(...u3, d3, ...f3);
  let p3 = Array.from({ length: S3 }, () => D4("path", {
    "stroke-linecap": "round",
    "stroke-linejoin": "round"
  })), m3 = D4("g"), h3 = D4("g"), g3 = Array.from({ length: n2 }, () => D4("path"));
  h3.append(...g3);
  let _2 = D4("path"), v3 = D4("g", { "clip-path": `url(#${t}-head)` }), y3 = D4("path"), b3 = D4("path"), x4 = D4("path"), C5 = D4("path");
  v3.append(y3, b3, x4, C5);
  let w5 = D4("g"), T5 = Array.from({ length: n2 }, () => D4("path"));
  w5.append(...T5);
  let E5 = D4("path");
  return l3 && m3.append(l3), m3.append(h3, _2, v3, w5, E5), r2.append(i2, ...p3, m3), {
    svg: r2,
    slots: n2,
    headClip: a2,
    frontClips: s3,
    marks: p3,
    body: m3,
    outlineGroup: l3,
    outlineOpacity: ee3,
    outlineBack: u3,
    outlineHead: d3,
    outlineFront: f3,
    backGroup: h3,
    back: g3,
    head: _2,
    face: v3,
    left: y3,
    right: b3,
    nose: x4,
    mouth: C5,
    frontGroup: w5,
    front: T5,
    disc: E5
  };
};
var oe2 = (e, t, n2) => {
  let { geometry: r2, colors: i2, bodyColors: a2, transform: o3, spinner: s3 } = t, c3 = s3?.round ?? 0, l3 = String(1 - c3);
  e.body.setAttribute("transform", `matrix(${o3.join(" ")})`), e.body.setAttribute("opacity", String(t.opacity)), e.head.setAttribute("d", r2.headPath), e.head.setAttribute("fill", i2.body), e.head.setAttribute("visibility", c3 >= 0.999 ? "hidden" : "visible"), e.headClip.setAttribute("d", r2.headPath), e.left.setAttribute("d", r2.leftVisible ? r2.leftPath : ""), e.right.setAttribute("d", r2.rightVisible ? r2.rightPath : ""), e.nose.setAttribute("d", r2.nosePath), e.mouth.setAttribute("d", r2.mouthPath), e.face.setAttribute("fill", i2.eyes), e.face.setAttribute("opacity", l3), e.backGroup.setAttribute("opacity", l3), e.frontGroup.setAttribute("opacity", l3), e.outlineGroup && (e.outlineGroup.setAttribute("opacity", String(e.outlineOpacity * (1 - c3))), e.outlineHead.setAttribute("d", c3 >= 0.999 ? "" : r2.headPath), e.outlineBack.forEach((e2, t2) => e2.setAttribute("d", r2.backPaths[t2] ?? "")), e.outlineFront.forEach((e2, t2) => e2.setAttribute("d", r2.frontPaths[t2] ?? "")));
  for (let t2 = 0; t2 < e.slots; t2 += 1) {
    let o4 = e.back[t2];
    o4.setAttribute("d", r2.backPaths[t2] ?? ""), o4.setAttribute("fill", a2.back[t2] ?? i2.body);
    let s4 = e.front[t2], c4 = r2.frontClipPaths[t2] ?? "";
    s4.setAttribute("d", r2.frontPaths[t2] ?? ""), s4.setAttribute("fill", a2.front[t2] ?? i2.body), e.frontClips[t2].setAttribute("d", c4), c4 ? s4.setAttribute("clip-path", `url(#${n2}-front-${t2})`) : s4.removeAttribute("clip-path");
  }
  e.disc.setAttribute("d", s3 && c3 > 0 ? s3.disc : ""), e.disc.setAttribute("fill", i2.body), e.disc.setAttribute("opacity", String(c3));
  for (let t2 = 0; t2 < S3; t2 += 1) {
    let n3 = s3?.marks[t2], r3 = e.marks[t2];
    r3.setAttribute("d", n3?.d ?? ""), n3 && (r3.setAttribute("opacity", String(n3.opacity)), n3.strokeWidth === void 0 ? (r3.setAttribute("fill", i2.body), r3.setAttribute("stroke", "none")) : (r3.setAttribute("fill", "none"), r3.setAttribute("stroke", i2.body), r3.setAttribute("stroke-width", String(n3.strokeWidth))));
  }
};
function k4(x4, { character: S4, state: D5, clip: O4, face: k5, emphasis: se2 = false, paused: ce2 = false, lookAt: A4 = null, followPointer: le2 = false, muted: ue2 = false, settleAfterMs: de2 = 0, seed: fe2, size: j4 = 240, ariaLabel: pe2 = "Avatar", className: me2, onStateChange: he2, library: ge3 }) {
  let M4 = Ur(S4), _e3 = re2(x4), ve3 = `bs-avatar-web-${++te2}`, N4 = document.createElement("span");
  N4.className = ["bs-avatar", me2 ?? ""].filter(Boolean).join(" "), N4.style.display = "inline-block", N4.style.width = ne2(j4), N4.style.height = ne2(j4), N4.setAttribute("role", "img"), N4.setAttribute("aria-label", pe2);
  let P4 = ae2(M4, ve3);
  P4.svg.style.transition = "filter 300ms ease-out";
  let F4 = (e) => {
    P4.svg.style.filter = e ? "grayscale(1)" : "";
  };
  F4(ue2), N4.append(P4.svg), _e3.append(N4);
  let I4 = (e) => {
    let t = rn(e);
    return t.problems.length && console.warn(`@bible-strong/avatar-web: library
${t.problems.join("\n")}`), t.library;
  }, L4 = li({
    seed: fe2 ?? ai(M4.name ?? "avatar"),
    compact: typeof j4 == "number" && j4 < C4,
    ...I4(ge3)
  });
  Ti(L4, se2);
  let ye3 = O4 === void 0 ? void 0 : di(L4, O4);
  D5 === void 0 && ye3 ? yi(L4, ye3) : vi(L4, D5 ?? "idle"), k5 !== void 0 && Si(L4, k5), ce2 && Oi(L4);
  let R4 = false, z4 = ce2, B4 = true, V4 = null, H4, be3 = L4.state, U3 = de2, W4, G4 = (e = Ki(L4)) => oe2(P4, Pr(M4, e), ve3), K4 = () => {
    L4.state !== be3 && (be3 = L4.state, he2?.(L4.state));
  }, xe3 = (t) => {
    if (V4 = null, R4) return;
    Hi(L4, H4 === void 0 ? 0 : (t - H4) / 1e3), H4 = t, W4 ?? (W4 = t);
    let n2 = Ki(L4);
    G4(n2), K4(), U3 > 0 && t - W4 >= U3 && n2.lids < E4 && Pi(L4) ? H4 = void 0 : B4 && (V4 = requestAnimationFrame(xe3));
  }, q4 = () => {
    V4 !== null && cancelAnimationFrame(V4), V4 = null, H4 = void 0;
  }, J4 = () => {
    if (!(R4 || z4)) {
      if (ie2()) {
        q4();
        for (let t = 0; t < w4; t += 1) Hi(L4, T4);
        G4(), K4();
        return;
      }
      V4 === null && B4 && (V4 = requestAnimationFrame(xe3));
    }
  }, Y4 = () => {
    W4 = void 0, J4();
  }, Se3 = typeof IntersectionObserver > "u" ? null : new IntersectionObserver((e) => {
    let t = e[e.length - 1]?.isIntersecting ?? true;
    t !== B4 && (B4 = t, B4 ? J4() : q4());
  });
  Se3?.observe(N4);
  let X4 = A4 ? [A4[0], A4[1]] : null, Z4 = le2, Q4 = null, $4 = () => {
    if (Q4 && window.removeEventListener("pointermove", Q4), Q4 = null, X4) {
      Ni(L4, X4);
      return;
    }
    Mi(L4, Z4), ji(L4, null), !(!Z4 || R4) && (Q4 = (e) => {
      let t = P4.svg.getBoundingClientRect();
      t.width !== 0 && (ji(L4, [(e.clientX - (t.left + t.width / 2)) / (t.width * 2), -(e.clientY - (t.top + t.height / 2)) / (t.width * 2)]), Y4());
    }, window.addEventListener("pointermove", Q4));
  };
  return (X4 || Z4) && $4(), G4(), J4(), {
    setState(e) {
      return !$3(L4, e) && !$3(L4, hr(e)) ? false : (vi(L4, e), Y4(), true);
    },
    setLibrary(e) {
      fi(L4, I4(e)), Y4();
    },
    playClip(e) {
      let t = di(L4, e);
      return t ? (yi(L4, t), Y4(), true) : false;
    },
    setFace(e) {
      Si(L4, e), Y4();
    },
    setEmphasis(e) {
      Ti(L4, e), Y4();
    },
    poke(e, t) {
      Ai(L4, e, t), Y4();
    },
    pause() {
      z4 = true, Oi(L4), q4();
    },
    resume() {
      z4 = false, ki(L4), Y4();
    },
    setLookAt(e) {
      X4 = e ? [e[0], e[1]] : null, $4(), Y4();
    },
    setFollowPointer(e) {
      Z4 = e, $4(), Y4();
    },
    setMuted: F4,
    setSettleAfterMs(e) {
      U3 = e, Y4();
    },
    getState() {
      return {
        state: L4.state,
        clip: L4.player.clip?.name ?? null,
        paused: z4
      };
    },
    destroy() {
      R4 || (R4 = true, q4(), Se3?.disconnect(), $4(), N4.remove());
    }
  };
}
export {
  Ur as characterOf,
  k4 as createAvatar,
  Ie2 as faceNames,
  oi as gestureNames,
  Hr as readCharacter,
  hr as resolveStateName,
  pr as stateNames
};
