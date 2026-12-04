# -*- coding: utf-8 -*-
"""R18 · 拿官方原文对照，量化「整列表注入错位」到底有多严重。

方法：
  对每个可疑文件，把我们的条目与官方同路径文件的条目**按出现顺序对齐**，
  逐个比较。错位的特征是：**我们的第 i 条 == 我们的第 j 条（i≠j），
  而官方的第 i 条 != 官方的第 j 条**。

  这比「数重复次数」精确得多 —— 它排除了「官方本身就用同一模板」的合法情况
  （例如 `r_name->[firstName] [lastName]`，官方 8 个种族都用同一个名字模板）。
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import count_l10n_keys as C          # noqa: E402

REPO = r'E:\TAML\RimWorld-CoreZh-GNH'
RIM17 = r'D:\steam\steamapps\common\RimWorld'
LANG = os.path.join(REPO, 'Languages')
LANG_PREFIX = 'ChineseSimplified (简体中文)/'

# 官方 1.7：路径 -> 字节
official = {}
for pk, rel, data in C.load_tars(RIM17):
    official.setdefault(rel, data)

print('官方 1.7 语言包文件：%d 个\n' % len(official))

# 我们的文件
our_files = {}
for dp, dn, fn in os.walk(LANG):
    for f in fn:
        if not f.endswith('.xml'):
            continue
        p = os.path.join(dp, f)
        rel = os.path.relpath(p, LANG).replace('\\', '/')
        if rel.startswith(LANG_PREFIX):
            rel = rel[len(LANG_PREFIX):]
        our_files[rel] = open(p, 'rb').read()


def leaves(data):
    """按文档顺序取所有叶子文本（strip 后非空）。"""
    import xml.etree.ElementTree as ET
    try:
        root = ET.fromstring(data)
    except Exception:
        return None
    out = []

    def walk(el):
        kids = [c for c in el if isinstance(c.tag, str)]
        if not kids:
            t = (el.text or '').strip()
            if t:
                out.append((el.tag, t))
            return
        for c in kids:
            walk(c)

    walk(root)
    return out


print('%-62s %-8s %-8s %s' % ('文件', '我们条目', '错位条', '说明'))
print('-' * 104)
total_bad = 0
bad_files = []
for rel in sorted(our_files):
    if rel not in official:
        continue
    o = leaves(official[rel])
    m = leaves(our_files[rel])
    if o is None or m is None:
        continue
    if len(o) != len(m):
        # 条数不同：说明结构就不一样，单独标出
        print('%-62s %-8d %-8s ⚠ 条数与官方不同（官方 %d）'
              % (rel[:62], len(m), '—', len(o)))
        continue
    # 找「我们把官方的不同内容写成了同一个」
    bad = 0
    for i in range(len(o)):
        for j in range(i + 1, len(o)):
            if o[i][1] == o[j][1]:
                continue          # 官方本来就一样 → 我们一样是正常的
            if m[i][1] == m[j][1]:
                bad += 1
                break             # 同一个 i 只记一次
    if bad:
        bad_files.append((rel, len(m), bad))
        total_bad += bad
        print('%-62s %-8d %-8d ❌' % (rel[:62], len(m), bad))

print()
print('=== 汇总 ===')
print('  有错位的文件：%d 个' % len(bad_files))
print('  错位条目合计：%d 条' % total_bad)
if bad_files:
    print('\n  按错位条数排序（前 15）：')
    for rel, n, bad in sorted(bad_files, key=lambda x: -x[2])[:15]:
        print('    %-58s %4d / %4d 条' % (rel[:58], bad, n))
