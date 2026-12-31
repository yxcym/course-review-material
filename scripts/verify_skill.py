#!/usr/bin/env python3
"""verify_skill.py —— 技能包交付前自检（不依赖 skill-creator 副本）

用法：
    python verify_skill.py <技能目录>

检查：
  SKILL.md 存在；frontmatter 有 name / display_name / description，且无多余字段
  目录名 = frontmatter name = 英文字母小写连字符
  display_name 为 4～10 个汉字，且在四处完全一致：frontmatter、一级标题、agents/doubao.yaml、agents/openai.yaml
  agents/ 两份配置存在，interface 里带 display_name
  不含 README、CHANGELOG、示例模板等多余文件

全部通过时退出码为 0，否则为 1。
"""

import re
import sys
from pathlib import Path

ALLOWED_KEYS = {"name", "display_name", "description", "license", "allowed-tools", "metadata"}
JUNK = {"README.md", "CHANGELOG.md", "INSTALLING.md", "INSTALLATION_GUIDE.md",
        "QUICK_REFERENCE.md", "example.py", "api_reference.md", "example_asset.txt"}


def frontmatter(text):
    m = re.match(r"^---\n(.*?)\n---", text, re.DOTALL)
    if not m:
        return None
    data = {}
    for line in m.group(1).splitlines():
        if not line.strip() or line.startswith((" ", "\t", "-")):
            continue
        if ":" in line:
            k, v = line.split(":", 1)
            data[k.strip()] = v.strip().strip('"').strip("'")
    return data


def display_name_from_agents(path):
    if not path.exists():
        return ""
    text = path.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"display_name:\s*\"?([^\"\n]+)\"?", text)
    return m.group(1).strip() if m else ""


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)

    root = Path(sys.argv[1])
    fails, passes = [], []

    def ok(msg):
        passes.append(msg)

    def bad(msg):
        fails.append(msg)

    skill_md = root / "SKILL.md"
    if not skill_md.exists():
        print("SKILL.md 缺失")
        sys.exit(1)
    text = skill_md.read_text(encoding="utf-8", errors="replace")
    fm = frontmatter(text)
    if not fm:
        bad("frontmatter 缺失或格式不对")
        fm = {}

    extra = set(fm) - ALLOWED_KEYS
    if extra:
        bad(f"frontmatter 有多余字段：{sorted(extra)}")
    else:
        ok("frontmatter 字段合规")

    for key in ("name", "display_name", "description"):
        if not fm.get(key):
            bad(f"frontmatter 缺 {key}")
    if fm.get("name"):
        name = fm["name"]
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name):
            bad(f"name 不是 hyphen-case：{name}")
        if name != root.name:
            bad(f"目录名 {root.name} 与 name {name} 不一致")
        else:
            ok("目录名与 name 一致")
    if fm.get("description") and len(fm["description"]) > 1024:
        bad("description 超过 1024 字符")
    else:
        ok("description 长度合规")

    dn = fm.get("display_name", "")
    if dn:
        if not (4 <= len(dn) <= 10):
            bad(f"display_name 长度 {len(dn)} 字，应为 4～10 个汉字")
        else:
            ok(f"display_name 长度合规：{dn}")
        if re.search(r"[A-Za-z0-9]", dn):
            bad("display_name 含英文或数字，应为纯中文")

    h1 = ""
    for line in text.splitlines():
        if line.startswith("# "):
            h1 = line[2:].strip()
            break
    agents_doubao = display_name_from_agents(root / "agents" / "doubao.yaml")
    agents_openai = display_name_from_agents(root / "agents" / "openai.yaml")

    places = {"frontmatter": dn, "一级标题": h1, "agents/doubao.yaml": agents_doubao,
              "agents/openai.yaml": agents_openai}
    if len({v for v in places.values() if v}) == 1 and all(places.values()):
        ok(f"中文名四处一致：{dn}")
    else:
        bad("中文名不一致：" + "，".join(f"{k}={v or '空'}" for k, v in places.items()))

    junk = [p.name for p in root.rglob("*") if p.is_file() and p.name in JUNK]
    if junk:
        bad(f"有多余文件：{sorted(set(junk))}")
    else:
        ok("无多余模板文件")

    for label, items in (("通过", passes), ("未通过", fails)):
        if items:
            print(f"== {label} ==")
            for it in items:
                print(f"  {it}")
    print(f"\n结果：{len(passes)} 项通过，{len(fails)} 项未通过")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
