# -*- coding: utf-8 -*-
"""R18 · 决定修复策略：Tales_Job.xml 等 4 个文件，能不能直接用官方覆盖。

判据：
  · 如果「非 <li> 部分的文本」我们与官方**完全一致**（或差异都是有意修正且很少），
    那就直接用官方文件覆盖 —— 最干净，不会引入新的不一致；
  · 如果我们在 label/description 上有**较多有意修正**，那就只替换 <li> 部分，保留我们的修正。

先量化「非 li 部分」的差异。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import count_l10n_keys as C          # noqa: E402

REPO = os.path.dirname(HERE)
RIM17 = r'D:\steam\steamapps\common\RimWorld'
LANG = os.path.join(REPO, 'Languages')
LANG_PREFIX = 'ChineseSimplified (简体中文)/'

official = {}
for pk, rel, data in C.load_tars(RIM17):
    official.setdefault(rel, data)

FILES = [
    'DefInjected/TaleDef/Tales_Job.xml',
    'DefInjected/QuestScriptDef/Script_AncientStructures.xml',
    'DefInjected/InteractionDef/Interactions_Speech.xml',
    'DefInjected/RulePackDef/RulePacks_LeaderTitles.xml',
]

import re


def non_li_texts(data):
    """取所有「不是 <li> 里的」叶子文本，按顺序。"""
    s = data.decode('utf-8-sig', errors='replace')
    # 去掉 <!-- --> 注释
    s = re.sub(r'<!--.*?-->', '', s, flags=re.S)
    return [(t[0], t[1].strip()) for t in re.findall(r'<([A-Za-z0-9_.]+)>([^<]+)</\1>', s)
            if t[0] != 'li' and t[1].strip()]


for rel in FILES:
    print('=' * 92)
    print(rel)
    p = os.path.join(LANG, LANG_PREFIX + rel)
    o = non_li_texts(official[rel])
    m = non_li_texts(open(p, 'rb').read())
    print('  非 li 条目：官方 %d 条 ｜ 我们 %d 条' % (len(o), len(m)))
    if len(o) != len(m):
        print('  ⚠ 条数不同 —— 不能直接覆盖，需人工看')
        continue
    diff = [(i, a, b) for i, (a, b) in enumerate(zip(o, m)) if a[1] != b[1]]
    print('  其中内容不同：%d 条' % len(diff))
    for i, a, b in diff[:8]:
        print('    [%d] %-22s 官方：%s' % (i, a[0], a[1][:60]))
        print('        %-22s 我们：%s' % ('', b[1][:60]))
    if len(diff) > 8:
        print('    …（另有 %d 条）' % (len(diff) - 8))
    print('  → 结论：%s' % ('可以直接用官方覆盖（非 li 部分完全一致）' if not diff
                            else '不能直接覆盖，需保留我们的 %d 处修正' % len(diff)))
    print()
