from pathlib import Path
import base64, hashlib, json, subprocess, sys
src=Path(sys.argv[1])
dst=Path(sys.argv[2])
parts=sorted(src.glob("part-*.txt"))
assert len(parts)==19
lines=[]
for p in parts:
    lines.extend(p.read_text(encoding="ascii").splitlines())
assert len(lines)==18303
items=json.loads((src/"map.json").read_text())
assert len(items)==64 and len({x["path"] for x in items})==64
for x in items:
    p=Path(x["path"])
    assert not p.is_absolute() and ".." not in p.parts and ".git" not in p.parts
    s="".join(lines[x["start"]-1:x["start"]-1+x["lines"]])
    assert len(s)==x["length"]
    data=base64.b64decode(s,validate=True)
    sha=hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()
    assert sha==x["sha"],(p,sha,x["sha"])
    out=dst/p
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_bytes(data)
    print("VERIFIED",sha,p)
subprocess.run(["git","-C",str(dst),"add","-A"],check=True)
tree=subprocess.check_output(["git","-C",str(dst),"write-tree"],text=True).strip()
assert tree=="43145345f9bbb7c05e3a2e1e441de49da2db98f6",tree
print("RESTORED_TREE",tree)
