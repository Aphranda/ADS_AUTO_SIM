"""文档门禁：元数据 / 命名 / 索引 / 契约锚点。

只读、快速、可解释。退出码 0 表示受治文档全过，1 表示有 FAIL。

受治范围（默认）
    docs/README.md, docs/DOCS_REGISTRY.md, docs/via/**

其余历史文档（docs/flow、docs/opt 等）只统计为 INFO，不影响提交——
它们先于本标准落地，迁移另开批次（见 docs/arch/ARCH_DOCS_INTERNAL_STRUCTURE_PLAN.md）。

检查项
  D1 元数据：标题后 12 行内 5 个字段齐全（Status/Domain/Canonical/Related/Last updated）
  D2 Canonical 必须是文档自身路径
  D3 Last updated 合法日期；Status 在枚举内
  D4 命名：README.md 或 <DOMAIN>_..._<TYPE>.md，TYPE 在白名单
  D5 索引闭包：每份受治文档都出现在 docs/README.md
  D6 契约锚点：登记表引用的正文文件必须存在

用法
  python tools/docs/check_docs_gate.py            # 受治范围
  python tools/docs/check_docs_gate.py --all      # 全量（历史文档记为 INFO）
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import date
from pathlib import Path

FIELDS = ("Status", "Domain", "Canonical", "Related", "Last updated")
STATUS = {"Draft", "Active", "Frozen", "Deprecated"}
TYPES = {
    "ARCHITECTURE", "DESIGN", "PLAN", "TODO", "TASK_PROGRESS", "CHECKLIST",
    "PLAYBOOK", "CONSTRAINTS", "ANALYSIS", "REGISTRY",
}
NAME_RE = re.compile(r"^([A-Z][A-Z0-9]*)_([A-Z0-9_]+)\.md$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
PATH_IN_BACKTICK = re.compile(r"`([^`]+\.md)`")


class Gate:
    def __init__(self, root: Path, full: bool = False) -> None:
        self.root = root
        self.full = full
        self.failures: list[str] = []
        self.info: list[str] = []
        self.checks = 0

    # -- output ----------------------------------------------------------
    def check(self, ok: bool, cid: str, detail: str) -> bool:
        self.checks += 1
        print(f"[{'ok  ' if ok else 'FAIL'}] {cid:<48} {detail}")
        if not ok:
            self.failures.append(f"{cid}: {detail}")
        return ok

    def skip(self, cid: str, detail: str) -> None:
        self.info.append(f"{cid}: {detail}")

    # -- helpers ---------------------------------------------------------
    def rel(self, p: Path) -> str:
        return p.relative_to(self.root).as_posix()

    @staticmethod
    def metadata(text: str) -> dict[str, str]:
        lines = [ln.strip() for ln in text.splitlines()]
        try:
            start = next(i for i, ln in enumerate(lines) if ln.startswith("# "))
        except StopIteration:
            return {}
        found: dict[str, str] = {}
        for ln in lines[start + 1:start + 13]:
            for key in FIELDS:
                if ln.startswith(f"{key}:") and key not in found:
                    found[key] = ln.split(":", 1)[1].strip()
        return found

    @staticmethod
    def name_ok(path: Path) -> bool:
        if path.name == "README.md":
            return True
        m = NAME_RE.match(path.name)
        if not m:
            return False
        subject = m.group(2)
        return any(subject.endswith("_" + t) or subject == t for t in TYPES)

    def governed(self) -> list[Path]:
        docs = self.root / "docs"
        out = [docs / "README.md", docs / "DOCS_REGISTRY.md"]
        out += sorted((docs / "via").rglob("*.md")) if (docs / "via").is_dir() else []
        return [p for p in out if p.is_file()]

    # -- run -------------------------------------------------------------
    def run(self) -> int:
        docs = self.root / "docs"
        if not docs.is_dir():
            self.check(False, "D0_docs_dir", f"{docs} 不存在")
            return self.summary()

        governed = self.governed()
        self.check(bool(governed), "D0_scope", f"{len(governed)} 份受治文档")

        index_text = (docs / "README.md").read_text(encoding="utf-8")

        for path in governed:
            rel = self.rel(path)
            meta = self.metadata(path.read_text(encoding="utf-8"))

            missing = [f for f in FIELDS if f not in meta]
            self.check(not missing, f"D1_metadata {rel}",
                       "5 字段齐全" if not missing else f"缺少 {missing}")

            if "Canonical" in meta:
                canon = meta["Canonical"].strip("`").strip()
                self.check(canon == rel, f"D2_canonical {rel}",
                           "自指正确" if canon == rel else f"指向 {canon}")

            if "Last updated" in meta:
                raw = meta["Last updated"]
                ok_date = bool(DATE_RE.match(raw))
                if ok_date:
                    try:
                        date.fromisoformat(raw)
                    except ValueError:
                        ok_date = False
                self.check(ok_date, f"D3_date {rel}", raw)
            if "Status" in meta:
                self.check(meta["Status"] in STATUS, f"D3_status {rel}", meta["Status"])

            self.check(self.name_ok(path), f"D4_naming {rel}",
                       "命名合规" if self.name_ok(path) else "需要 <DOMAIN>_..._<TYPE>.md")

            rel_docs = rel[len("docs/"):] if rel.startswith("docs/") else rel
            listed = (f"`{rel}`" in index_text) or (f"`{rel_docs}`" in index_text)
            self.check(listed, f"D5_index {rel}",
                       "已登记" if listed else "未出现在 docs/README.md")

        registry = docs / "DOCS_REGISTRY.md"
        rows = []
        if registry.is_file():
            # 只取“契约登记”表本身：从表头行开始，到第一个非表格行为止
            lines = registry.read_text(encoding="utf-8").splitlines()
            start = next((i for i, ln in enumerate(lines) if ln.startswith("| ID |")), None)
            rows = []
            if start is not None:
                for ln in lines[start + 1:]:
                    if not ln.startswith("|"):
                        break
                    if re.match(r"^\|\s*[A-Z]+-[A-Z]+-\d+\s*\|", ln):
                        rows.append(ln)
        self.check(bool(rows), "D6_registry_rows", f"{len(rows)} 条契约登记")
        for row in rows:
            cols = [c.strip() for c in row.strip("|").split("|")]
            cid = cols[0]
            loc_cell = cols[4] if len(cols) > 4 else ""
            hits = PATH_IN_BACKTICK.findall(loc_cell)
            ok = bool(hits) and all((self.root / h).is_file() for h in hits)
            self.check(ok, f"D6_anchor {cid}", hits[0] if hits else "缺少正文位置")

        # 全量模式：历史文档只记 INFO，不判 FAIL
        if self.full:
            for path in sorted(docs.rglob("*.md")):
                if path in governed or "legacy" in path.parts or "archive" in path.parts:
                    continue
                if not self.name_ok(path):
                    self.skip("INFO_naming", self.rel(path))
                elif len(self.metadata(path.read_text(encoding="utf-8"))) < len(FIELDS):
                    self.skip("INFO_metadata", self.rel(path))

        return self.summary()

    def summary(self) -> int:
        n = len(self.failures)
        print(f"\n--- {'PASS' if n == 0 else 'FAIL'}: {n} failures / {self.checks} checks ---")
        for f in self.failures:
            print(f"  - {f}")
        if self.info:
            print(f"  INFO: {len(self.info)} 份历史文档待迁移（不影响提交）")
        return 0 if n == 0 else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])
    ap.add_argument("--all", action="store_true", help="同时扫描历史文档（只报 INFO）")
    args = ap.parse_args()
    return Gate(args.repo_root.resolve(), full=args.all).run()


if __name__ == "__main__":
    raise SystemExit(main())
