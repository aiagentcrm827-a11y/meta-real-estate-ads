#!/usr/bin/env python3
"""فحص تسريب بيانات المشروعات: يمنع رجوع الأسعار وأرقام التواصل وبيانات المشروعات الحقيقية.

بيتشاف تلقائيًا في CI على كل push على main وكل pull request، وينفع تشغّله محليًا قبل الكوميت.

    python scripts/check_sensitive.py                    # كل الملفات المتتبعة في git
    python scripts/check_sensitive.py params projects    # مسارات محددة
    python scripts/check_sensitive.py --patterns-file .leak-patterns.local

كود الخروج: 0 لو نضيف، 1 لو فيه أي مخالفة.
"""
import argparse
import re
import subprocess
import sys

# ملفات البيانات: المفروض مفيش فيها غير placeholders. أي رقم كبير أو رقم تواصل حقيقي هنا = تسريب.
DATA_PREFIXES = ("params/", "projects/", "engine/templates/")

SKIP_DIRS = {".git", "__pycache__", "out", "node_modules", ".venv"}

# ملفات المثال والـfixtures فيها أرقام توضيحية مقصودة (زي "قسط 8,000") — مش بيانات مشروع حقيقي.
EXEMPT_PREFIXES = ("projects/example/", "engine/tests/")

# (id, وصف, regex)
RULES = [
    ("phone-real",
     "رقم موبايل مصري حقيقي (مش placeholder كله أصفار)",
     re.compile(r"(?<![0-9])(?:\+?20|0020)?0?1[0125][0-9]{8}(?![0-9])")),
    ("phone-intl",
     "رقم دولي بصيغة +20 أو 0020",
     re.compile(r"(?:\+20|0020)[0-9]{7,}")),
]

DATA_RULES = [
    ("data-long-number",
     "رقم من 7 خانات أو أكتر في ملف بيانات (سعر/مقدم/قسط/رقم تواصل حقيقي؟)",
     re.compile(r"(?<![0-9.,])[0-9]{7,}(?![0-9.])")),
    ("data-big-amount",
     "مبلغ بالملايين متكتب بفواصل داخل ملف بيانات",
     re.compile(r"(?<![0-9])[0-9]{1,3}(?:,[0-9]{3}){2,}(?![0-9])")),
    ("data-comma-amount",
     "مبلغ بفواصل الآلاف في ملف بيانات (سعر/مقدم/قسط حقيقي؟)",
     re.compile(r"(?<![0-9])[0-9]{1,3}(?:,[0-9]{3})+(?![0-9])")),
    ("data-contact-value",
     "خانة whatsapp/phone فيها قيمة مش placeholder",
     re.compile(r'"(?:whatsapp|phone)"\s*:\s*"([^"]{4,})"')),
]

MASK_KEEP = 2


def mask(text):
    if len(text) <= MASK_KEEP * 2:
        return "*" * len(text)
    return text[:MASK_KEEP] + "…" + text[-MASK_KEEP:]


def is_placeholder_number(value):
    """01000000000 وأمثالها (01 + ثمان أصفار) = placeholder، مش رقم حقيقي."""
    digits = re.sub(r"[^0-9]", "", value)
    if not digits:
        return True
    if set(digits) == {"0"}:
        return True
    return bool(re.fullmatch(r"0*1[0125]0{8}", digits))


def is_data_file(path):
    return path.replace("\\", "/").startswith(DATA_PREFIXES)


def git_ls(path):
    cmd = ["git", "ls-files"]
    if path:
        cmd += ["--", path]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        return []
    return [line for line in res.stdout.splitlines() if line.strip()]


def tracked_files(paths):
    if paths:
        out = []
        for p in paths:
            if p.endswith("/") or "." not in p.split("/")[-1]:
                out.extend(git_ls(p))
            else:
                out.append(p)
        return sorted(set(out))
    return sorted(git_ls(None))


def load_patterns(path):
    """ملف قيم معروفة اتسربت قبل كده — سطر لكل قيمة. الملف ده مش متتبَّع في git."""
    try:
        with open(path, encoding="utf-8") as fh:
            return [line.strip() for line in fh if line.strip() and not line.startswith("#")]
    except FileNotFoundError:
        return []


def scan_file(path, literals):
    try:
        with open(path, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
    except (UnicodeDecodeError, FileNotFoundError, IsADirectoryError):
        return []

    found = []
    data_file = is_data_file(path)

    for number, line in enumerate(lines, 1):
        for rule_id, _desc, regex in RULES:
            for m in regex.finditer(line):
                if is_placeholder_number(m.group(0)):
                    continue
                found.append((rule_id, path, number, mask(m.group(0))))

        if data_file and not path.replace("\\", "/").startswith(EXEMPT_PREFIXES):
            for rule_id, _desc, regex in DATA_RULES:
                for m in regex.finditer(line):
                    value = m.group(1) if m.groups() else m.group(0)
                    if rule_id in ("data-contact-value", "data-long-number", "data-big-amount") \
                            and is_placeholder_number(value):
                        continue
                    found.append((rule_id, path, number, mask(value)))

        for literal in literals:
            if literal in line:
                found.append(("known-leak", path, number, mask(literal)))

    return found


def main(argv=None):
    parser = argparse.ArgumentParser(description="فحص تسريب بيانات المشروعات")
    parser.add_argument("paths", nargs="*", help="مسارات محددة (افتراضي: كل الملفات المتتبعة)")
    parser.add_argument("--patterns-file", default=".leak-patterns.local",
                        help="ملف فيه قيم معروفة اتسربت قبل كده (مش متتبَّع في git)")
    args = parser.parse_args(argv)

    literals = load_patterns(args.patterns_file)
    files = tracked_files(args.paths)

    findings = []
    for path in files:
        findings.extend(scan_file(path, literals))

    if not findings:
        extra = f" + {len(literals)} قيمة معروفة" if literals else ""
        print(f"نضيف: {len(files)} ملف اتفحص، صفر تسريب{extra}.")
        return 0

    descriptions = {rid: desc for rid, desc, _ in RULES + DATA_RULES}
    descriptions["known-leak"] = "قيمة معروفة إنها اتسربت قبل كده"
    offenders = len({path for _rid, path, _num, _val in findings})
    print(f"مخالفات: {len(findings)} في {offenders} ملف (من {len(files)} ملف مفحوص)")
    for rule_id, path, number, value in findings:
        print(f"  {path}:{number}  [{rule_id}] {descriptions.get(rule_id, '')} → {value}")
    print("\nالملفات دي فيها بيانات المفروض متكونش في المستودع. شيلها قبل الكوميت.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
