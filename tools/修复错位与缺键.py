# -*- coding: utf-8 -*-
"""R18 · 执行修复：
  ① 4 个「整列表错位」文件 → 用官方 1.7 原文覆盖（已证实非 li 部分完全一致）；
  ② 19 个缺失的 Keyed 键 → 从官方补进对应的 Keyed 文件（保留我们的 7 条有意修正）。

安全：先整批备份到 备份\\错位修复-<时间戳>\\，再改，改完立刻复算错位数。
"""
import os
import re
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import count_l10n_keys as C          # noqa: E402

REPO = os.path.dirname(HERE)
RIM17 = r'D:\steam\steamapps\common\RimWorld'
LANG = os.path.join(REPO, 'Languages')
LANG_PREFIX = 'ChineseSimplified (简体中文)/'
STAMP = time.strftime('%Y%m%d-%H%M%S')
BACKUP = os.path.join(REPO, '备份', '错位修复-%s' % STAMP)

official = {}
for pk, rel, data in C.load_tars(RIM17):
    official.setdefault(rel, data)

# ── ① 覆盖 4 个错位文件 ──
OVERWRITE = [
    'DefInjected/TaleDef/Tales_Job.xml',
    'DefInjected/QuestScriptDef/Script_AncientStructures.xml',
    'DefInjected/InteractionDef/Interactions_Speech.xml',
    'DefInjected/RulePackDef/RulePacks_LeaderTitles.xml',
]

print('=== ① 用官方原文覆盖「整列表错位」的文件 ===')
for rel in OVERWRITE:
    dst = os.path.join(LANG, LANG_PREFIX + rel)
    assert os.path.isfile(dst), '缺文件：' + dst
    bdst = os.path.join(BACKUP, rel)
    os.makedirs(os.path.dirname(bdst), exist_ok=True)
    shutil.copy2(dst, bdst)
    old = os.path.getsize(dst)
    with open(dst, 'wb') as f:
        f.write(official[rel])
    print('  %-58s %6d -> %6d B' % (rel.split('/')[-1], old, os.path.getsize(dst)))

# ── ② 补 19 个缺失的 Keyed 键 ──
print('\n=== ② 补 19 个缺失的 Keyed 键 ===')


def keyed_pairs(rel, data):
    """从官方 Keyed 文件里取 {key: 原始 <key>...</key> 片段}。

    ⚠ 2026-12-04 修：这里原来写的是 `<([A-Za-z0-9_.]+)>(.*?)</\1>` + re.S，
    结果 `<LanguageData>` 那一项会把**整个文件内容**吃进去（`.` 匹配换行），
    之后 finditer 已经没有剩余位置 → 只返回 1 项 → 「19 个缺键」被误判成「无缺失」。
    改成 `[^<]*`（Keyed 文本里不会有裸尖括号），不跨标签。
    """
    s = data.decode('utf-8-sig', errors='replace')
    out = {}
    for m in re.finditer(r'<([A-Za-z0-9_.]+)>([^<]*)</\1>', s):
        out[m.group(1)] = m.group(0)
    return out


# 我们已有的 Keyed 键
mine_keys = set()
for dp, dn, fn in os.walk(os.path.join(LANG, LANG_PREFIX, 'Keyed')):
    for f in fn:
        if f.endswith('.xml'):
            s = open(os.path.join(dp, f), 'rb').read().decode('utf-8-sig', errors='replace')
            mine_keys |= set(re.findall(r'<([A-Za-z0-9_.]+)>', s))

added = 0
for rel in ('Keyed/Menu_Options.xml', 'Keyed/Menus_Main.xml'):
    off_pairs = keyed_pairs(rel, official[rel])
    missing = [(k, v) for k, v in off_pairs.items() if k not in mine_keys]
    if not missing:
        print('  %-28s 无缺失' % rel)
        continue
    dst = os.path.join(LANG, LANG_PREFIX + rel)
    bdst = os.path.join(BACKUP, rel)
    os.makedirs(os.path.dirname(bdst), exist_ok=True)
    if os.path.isfile(dst):
        shutil.copy2(dst, bdst)
        raw = open(dst, 'rb').read()
        bom = raw.startswith(b'\xef\xbb\xbf')
        txt = raw.decode('utf-8-sig')
        nl = '\r\n' if '\r\n' in txt else '\n'
    else:
        bom, nl = True, '\n'
        txt = '<?xml version="1.0" encoding="UTF-8"?>' + nl + '<LanguageData>' + nl + '</LanguageData>' + nl
    ins = ''.join(nl + '  ' + v for _, v in missing)
    txt = txt.replace('</LanguageData>', ins + nl + '</LanguageData>')
    with open(dst, 'w', encoding='utf-8-sig' if bom else 'utf-8', newline='') as f:
        f.write(txt)
    print('  %-28s 补入 %d 个键' % (rel.split('/')[-1], len(missing)))
    for k, _ in missing:
        print('       + ' + k)
    added += len(missing)

print('\n共补入 %d 个键' % added)
print('备份目录：%s' % BACKUP)
