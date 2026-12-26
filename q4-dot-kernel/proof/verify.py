"""Independent Python integer oracle. Mutant must fail; raw receipts never represent LLM quality."""
import json,sys
rows=0
for line in open(sys.argv[1]):
 r=json.loads(line); w=r["w"]; x=r["x"]
 # Decode stored layout independently then compare exact integer dot.
 d=[v%16-8 for v in w]+[v//16-8 for v in w]
 expected=sum(a*b for a,b in zip(d,x,strict=True))
 assert r["y"], "no implementations"
 for name,value in r["y"].items():
  if expected!=value:
   sys.exit(f"FAIL vector {rows}, {name}: got {value}, expected {expected}")
 rows+=1
assert rows==300
print(f"PASS 300 vectors; exact Python oracle")
