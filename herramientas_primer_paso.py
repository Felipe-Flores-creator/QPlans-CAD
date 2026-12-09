"""Genera data/primer_paso.json: primer mensaje (y opciones) que pide cada comando."""
import ast, os, sys, json
root = sys.argv[1]
GET = {'GetPoint','GetCorner','GetDist','GetAngle','GetNumber','GetString','GetKeyword','SelectRaw','GetEntity'}
out = {}
for f in sorted(os.listdir(os.path.join(root, 'commands'))):
    if not f.endswith('.py'): continue
    tree = ast.parse(open(os.path.join(root, 'commands', f), encoding='utf-8').read())
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef): continue
        names = [d.args[0].value for d in node.decorator_list
                 if isinstance(d, ast.Call) and getattr(d.func, 'id', '') == 'command' and d.args and isinstance(d.args[0], ast.Constant)]
        if not names: continue
        calls = []
        for n in ast.walk(node):
            if not isinstance(n, ast.Call): continue
            fn = n.func
            nm = fn.id if isinstance(fn, ast.Name) else fn.attr if isinstance(fn, ast.Attribute) else ''
            if nm in GET or nm in ('select', 'entity'):
                if not n.args:
                    if nm != 'select': continue
                    txt = 'Designe objetos'
                else:
                    try: txt = ast.literal_eval(n.args[0])
                    except Exception: continue
                if not isinstance(txt, str): continue
                opts = []
                for k in n.keywords:
                    if k.arg == 'options':
                        try: opts = [o for o in ast.literal_eval(k.value) if isinstance(o, str)]
                        except Exception: pass
                calls.append((n.lineno, n.col_offset, txt, opts))
        if calls:
            calls.sort()
            for nm in names:
                out[nm] = [calls[0][2], calls[0][3]]
os.makedirs(os.path.join(root, 'data'), exist_ok=True)
json.dump(out, open(os.path.join(root, 'data', 'primer_paso.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0, sort_keys=True)
print(len(out))
