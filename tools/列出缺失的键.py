# -*- coding: utf-8 -*-
"""列出「本模组 vs 官方中文包」的具体差异 —— 缺哪些键、哪些键文本不同。

为什么需要它：`count_l10n_keys.py` 只报数字（缺 19 / 文本不同 49+7），
但修的时候要知道**具体是哪几个键**。

复用 count_l10n_keys.py 的四个基础函数（load_tars / load_dir / parse_pairs / top_of），
不重复造轮子。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import count_l10n_keys as C          # noqa: E402

REPO = os.path.dirname(HERE)
RIM17 = r'D:\steam\steamapps\common\RimWorld'
LANG_ROOT = os.path.join(REPO, 'Languages')


def collect(official_items):
    """[(包名, 相对路径, 字节)] 或 [(None, rel, 字节)] -> {(顶层, key): (文本, 包名, 文件)}"""
    d = {}
    for item in official_items:
        pk, rel, data = item
        pairs = C.parse_pairs(rel, data)
        if pairs is None:
            continue
        top = C.top_of(rel)
        for k, v in pairs:
            d.setdefault((top, k), (v, pk, rel))
    return d


print('读取官方 1.7 中文包……')
official = collect([(pk, rel, data) for pk, rel, data in C.load_tars(RIM17)])
print('  官方 %d 个键' % len(official))

print('读取本仓库……')
mine_raw = C.load_dir(LANG_ROOT)
# ⚠ 官方 tar 里的相对路径是 `DefInjected/ThingDef/X.xml`，
#   而本仓库是 `ChineseSimplified (简体中文)/DefInjected/ThingDef/X.xml`。
#   `top_of()` 只看第一段，不剥这个语言目录前缀的话两边永远对不上
#   （第一版就栽在这：34194 个官方键被全部报成「缺失」）。
LANG_PREFIX = 'ChineseSimplified (简体中文)/'
mine = collect([(None,
                 rel[len(LANG_PREFIX):] if rel.startswith(LANG_PREFIX) else rel,
                 data)
                for rel, data in mine_raw.items()])
print('  本仓库 %d 个键' % len(mine))

# ── ① 缺的键 ──
missing = sorted(set(official) - set(mine))
print('\n=== ① 官方有、本仓库没有的键：%d 个 ===' % len(missing))
for top, k in missing:
    v, pk, rel = official[(top, k)]
    print('  [%-12s] %-58s %-28s  官方文本：%s' % (top, k[:58], pk, v[:40]))
    print('                 来源：%s' % rel)

# ── ② 多出的键（我们比官方多）──
extra = sorted(set(mine) - set(official))
print('\n=== ② 本仓库有、官方没有的键：%d 个 ===' % len(extra))
for top, k in extra[:30]:
    v, pk, rel = mine[(top, k)]
    print('  [%-12s] %-58s  %s' % (top, k[:58], v[:40]))
if len(extra) > 30:
    print('  …（另有 %d 个）' % (len(extra) - 30))

# ── ③ 文本不同 ──
diff = []
for key in set(official) & set(mine):
    ov = official[key][0]
    mv = mine[key][0]
    if ov != mv:
        diff.append((key[0], key[1], ov, mv))
diff.sort()
print('\n=== ③ 同键但文本不同：%d 个 ===' % len(diff))
for top, k, ov, mv in diff:
    same_if_blank = (ov.strip() == mv.strip())
    flag = '（仅空白差异）' if same_if_blank else ''
    print('  [%-12s] %s %s' % (top, k[:56], flag))
    print('      官方：%s' % ov[:90])
    print('      我们：%s' % mv[:90])
