import re
import sys
from collections import Counter
from pathlib import Path

here = Path(__file__).parent
old = {m.group(1) for p in Path(sys.argv[1]).glob("*.md") if (m := re.match(r"(\d{4})-", p.name)) and m.group(1) != "0000"}
readme = (here / "README.md").read_text()
rows = re.findall(r"^\| (\d{4}) \| [^|]+ \| ([^|]+) \|", readme.split("## Coverage", 1)[1], re.M)
pending = readme.split("## Pending", 1)[1].split("\n## ", 1)[0]

seen = Counter(number for number, _ in rows)
broken = []
for number, target in rows:
    target = target.strip()
    if link := re.fullmatch(r"\[[^\]]+\]\(([^)]+)\)", target):
        if not (here / link.group(1)).is_file():
            broken.append(number)
    elif ticket := re.fullmatch(r"Pending: (.+)", target):
        if f"**{ticket.group(1)}**" not in pending or f"old {number}" not in pending:
            broken.append(number)
    elif target != "Dropped":
        broken.append(number)

missing = sorted(old - set(seen))
duplicate = sorted(k for k, v in seen.items() if v > 1)
unknown = sorted(set(seen) - old)
print(f"old ADRs: {len(old)}, covered: {len(seen)}")
print(f"missing: {missing}\nduplicate: {duplicate}\nunknown: {unknown}\nbroken target: {sorted(broken)}")
sys.exit(1 if missing or duplicate or unknown or broken else 0)
