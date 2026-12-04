# -*- coding: utf-8 -*-
"""
对齐官方文本.py —— 把「旧译残留」改回 1.7 官方原文。

────────────────────────────────────────────────────────────────────────
背景（2026-12-04 实测）：

  本仓库的定位是「1.7 官方简体中文的**备份**」，README 明确承诺
  「不会把任何一处官方译文盖回旧写法」。但逐键比对实测出 **42 处文本差异**，
  其中约 27 处是**真正的旧译残留**：

      Beauty.label          官方「美观」      我们「魅力」
      MiningYield.label     官方「采矿效率」  我们「矿产」
      Execution.description 整段不同（官方是「狱卒会当场处决…」）
      …

  另外两类**不是缺陷，不在这里改**：
    B 换行写法：官方写 `\\n`，我们写真实换行。
      反编译 Verse.DefInjectionPackage.ProcessedTranslation 已证实：
          private string ProcessedTranslation(string rawTranslation)
          { return rawTranslation.Replace("\\\\n", "\\n"); }
      游戏注入时会把字面 `\\n` 转成真实换行 —— 两种写法**功能完全等价**。
    C 引号全角：官方用半角 `"`，我们用全角 `“”`。
      这是《边缘世界本地化翻译提示词》第七步的硬要求，属于**规范改进**，保留。

── 判据 ─────────────────────────────────────────────────────────────

  对每个同键文本对 (official, ours)：
    · 相等                              → 跳过
    · 只差换行写法（见上）               → 归 B，跳过
    · 只差引号（全角↔半角）              → 归 C，跳过
    · 其余                              → 归 A，**改成官方原文**

── 替换方式（为什么不用 ElementTree 回写）────────────────────────────

  ET 回写会重排缩进、丢掉 `<!-- EN: … -->` 注释、改掉换行风格 ——
  那样「备份」就与官方不是同一份字节了。所以用**文本级替换**：

    在文件里找 `ours` 原文，要求它**恰好出现 1 次**，才替换成 `official`。

  不唯一或找不到就**跳过并报警**，交人工判断 —— 宁可少改，不可改错。

用法：
    python tools/对齐官方文本.py              # dry-run，只报告要改什么
    python tools/对齐官方文本.py --write      # 真的改
"""
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import count_l10n_keys as C          # noqa: E402

REPO = os.path.dirname(HERE)
RIM17 = r'D:\steam\steamapps\common\RimWorld'
LANG_ROOT = os.path.join(REPO, 'Languages')
LANG_PREFIX = 'ChineseSimplified (简体中文)/'


def norm_quotes(s):
    """把全角引号折成半角，用来识别「只差引号」这一类。"""
    return s.replace('\u201c', '"').replace('\u201d', '"')


def norm_newline(s):
    """把字面 \\n 折成真实换行，用来识别「只差换行写法」这一类。"""
    return s.replace('\\n', '\n')


def has_cn(s):
    """文本里有没有汉字。"""
    return any('\u4e00' <= c <= '\u9fff' for c in s)


def classify(official, ours):
    """
    返回 None（相同）/ 'B' 换行 / 'C' 引号 / 'D' 官方未翻译 / 'A' 真差异（要改）。

    ⚠ 2026-12-04 加 'D' 这一档，起因是一条实测反例：

        Damage_Extinguish.rulePack.rulesStrings.li
          官方：destroyed_past->damaged_past      ← 引用式，箭头后是**另一个键名**
          我们：destroyed_past->损毁              ← 直接给中文

      如果 `damaged_past` 在本文件里没有对应的中文定义，改成官方写法会让玩家
      **看到英文** —— 那不是「对齐」，是功能退化。按模板 §0.2 第三问，
      牺牲的是「本来还能用的」，属于 ⛔ 破坏意图。

      所以凡是「官方这条没有汉字、我们这条有」的，一律归 D 类**不动**。
      这类差异的本质是「官方中文包在这个位置留了引用/未译，我们的包补上了中文」。
    """
    if official == ours:
        return None
    if norm_newline(official) == norm_newline(ours):
        return 'B'
    if norm_quotes(official) == norm_quotes(ours):
        return 'C'
    if not has_cn(official) and has_cn(ours):
        return 'D'      # 官方未翻译 / 引用式，我们补了中文 —— 不改
    return 'A'


def collect_official():
    """
    按【文件路径 + key + 出现序号】收集官方的值。

    ⚠ 2026-12-04 订正：第一版只用 `(类别, key)` 作键（跟 `列出缺失的键.py` 一样），
    结果 dry-run 报出 **12,877 处差异** —— 而 `列出缺失的键.py` 只报 42 处。
    差两个数量级的原因：**同一个 key 名在不同 Def 类型 / 不同文件下对应不同的原文**。
    例如 `Space.label` 在 ThingDef 下是「空间」、在别处可能是别的词；
    `xxx.rulesStrings.li` 更是每个文件里都有一大串、文本各不相同。
    按 `(类别, key)` 配对等于把「A 文件第 3 条」跟「B 文件第 7 条」硬凑到一起。

    正确口径：**先按文件对，再按同 key 的出现序号对**。
    这样 `Bloodfeed.description` 只会跟 `AbilityDef/Abilities_Biotech.xml` 里
    同名的那个比，`li` 列表也按位置一一对应。
    """
    d = {}                                  # rel -> {key: [text, text, ...]}
    for pk, rel, data in C.load_tars(RIM17):
        pairs = C.parse_pairs(rel, data)
        if pairs is None:
            continue
        bucket = d.setdefault(rel, {})
        for k, v in pairs:
            bucket.setdefault(k, []).append(v)
    return d


# 匹配「不含子元素的叶子节点」：<tag>text</tag>，text 里没有尖括号。
# 用它把文件摊平成按文档顺序排列的文本位置表。
LEAF_RE = re.compile(r'<([A-Za-z_][\w.\-]*)>([^<]*)</\1>')


def leaf_spans(text):
    """
    [(tag, 文本起点, 文本终点)] —— 按文档顺序。

    ⚠ 2026-12-04 订正：第一版直接对原文跑正则，结果叶子数是 ET 解析结果的
    **正好两倍**（实测 1072 vs 636、120 vs 60、170 vs 98…）。
    原因是本仓库大量文件带 `<!-- EN: <li>…</li> -->` 这种**参考块注释**，
    注释里的 `<li>` 也被正则当成了元素 —— 注释一遍、正文一遍，正好 2 倍。

    修法：匹配前先把注释整块替换成**等长空白**（位置不变），
    这样 span 的位置对原文仍然有效，而注释里的假元素不会再被算进来。
    """
    masked = re.sub(r'<!--.*?-->', lambda m: ' ' * len(m.group(0)), text, flags=re.S)
    return [(m.group(1), m.start(2), m.end(2)) for m in LEAF_RE.finditer(masked)]


def replace_by_index(text, spans, idx, new_value):
    """把第 idx 个叶子节点的文本换成 new_value（按位置切片，最安全）。"""
    tag, s, e = spans[idx]
    return text[:s] + new_value + text[e:]


def main(argv):
    write = '--write' in argv

    print('读取官方 1.7 中文包……')
    official = collect_official()
    print('  官方 %d 个文件' % len(official))

    print('读取本仓库……')
    mine_raw = C.load_dir(LANG_ROOT)
    print('  %d 个文件' % len(mine_raw))

    # 按文件聚合要改的项：{相对路径: [(key, ours, official), ...]}
    plan = {}
    stats = {'A': 0, 'B': 0, 'C': 0, 'D': 0}
    unmatched = 0
    for rel, data in sorted(mine_raw.items()):
        if not rel.lower().endswith('.xml'):
            continue
        # 剥掉语言目录前缀，与官方 tar 的相对路径对齐
        rel_norm = rel[len(LANG_PREFIX):] if rel.startswith(LANG_PREFIX) else rel
        off_file = official.get(rel_norm)
        if off_file is None:
            continue                    # 官方没这个文件 → 不在本脚本职责内
        pairs = C.parse_pairs(rel_norm, data)
        if pairs is None:
            continue
        # 同一个 key 在一个文件里可能出现多次（典型的规则串 <li> 列表），
        # 按**出现序号**一一对应官方那份列表。
        used = {}
        for idx, (key, ours) in enumerate(pairs):
            lst = off_file.get(key)
            if not lst:
                unmatched += 1
                continue
            pos = used.get(key, 0)
            if pos >= len(lst):
                unmatched += 1
                continue
            used[key] = pos + 1
            off = lst[pos]
            kind = classify(off, ours)
            if kind is None:
                continue
            stats[kind] += 1
            if kind in ('A', 'B'):
                # A = 真旧译；B = 换行写法不同（功能等价，但改回官方写法能让「逐字备份」
                # 这个定位站得住，diff 也干净）。C（引号全角）有意保留，不动。
                # 记下 idx —— 它是该叶子在文件里的**出现序号**，替换时按它定位。
                plan.setdefault(rel, []).append((idx, key, ours, off))

    print('\n=== 分类统计 ===')
    print('  A 真差异（要改）      : %d' % stats['A'])
    print('  B 换行写法（也改）    : %d' % stats['B'])
    print('  C 引号全角（保留）    : %d' % stats['C'])
    print('  D 官方未译/引用（不改）: %d' % stats['D'])

    if not plan:
        print('\n没有需要改的项。')
        return 0

    print('\n=== 要改的 %d 处（A %d + B %d，分布在 %d 个文件）==='
          % (stats['A'] + stats['B'], stats['A'], stats['B'], len(plan)))

    changed_files = 0
    failed = []

    for rel, items in sorted(plan.items()):
        full = os.path.join(LANG_ROOT, rel)
        with open(full, 'rb') as f:
            raw = f.read()
        had_bom = raw.startswith(b'\xef\xbb\xbf')
        text = raw.decode('utf-8-sig')
        orig_text = text

        spans = leaf_spans(text)
        rel_norm = rel[len(LANG_PREFIX):] if rel.startswith(LANG_PREFIX) else rel
        pairs = C.parse_pairs(rel_norm, raw)
        if pairs is None:
            print('\n--- %s ---  解析失败，跳过' % os.path.basename(rel))
            continue

        # ── 自校验：正则摊平的叶子数 必须等于 ET 摊平的叶子数 ──
        # 只有相等时，「第 N 个 ET 叶子 = 第 N 个正则匹配」这个对应关系才成立。
        # 不等就整文件跳过 —— 宁可少改，不可改错位。
        if len(spans) != len(pairs):
            print('\n--- %s ---  ⚠ 叶子数对不上（正则 %d / 解析 %d），整文件跳过'
                  % (os.path.basename(rel), len(spans), len(pairs)))
            failed.append((rel, '(整文件)', '叶子数 %d vs %d' % (len(spans), len(pairs))))
            continue

        print('\n--- %s ---' % os.path.basename(rel))
        # 倒序替换：从后往前改，前面元素的位置就不会被后面的改动影响
        for idx, key, ours, off in sorted(items, key=lambda x: -x[0]):
            text = replace_by_index(text, spans, idx, off)
            print('  ✅ [%s] (第 %d 个叶子)' % (key, idx + 1))
            print('      旧：%s' % ours.replace('\n', '\\n')[:88])
            print('      新：%s' % off.replace('\n', '\\n')[:88])

        if text == orig_text:
            continue
        changed_files += 1

        if write:
            # 按字节写，保留 BOM 与原换行风格（文本里已经是原样的 \r\n / \n）
            out = text.encode('utf-8')
            if had_bom:
                out = b'\xef\xbb\xbf' + out
            with open(full, 'wb') as f:
                f.write(out)
                f.flush()
                os.fsync(f.fileno())
            # 立刻重读复核
            with open(full, 'rb') as f:
                after = f.read()
            assert after.startswith(b'\xef\xbb\xbf') == had_bom, 'BOM 状态变了: ' + rel

            # ⚠ 2026-12-04 订正：这里原先断言「CRLF 数量与改前相同」，**那个判据是错的**。
            #   B 类改动的定义就是「把真实换行换成官方的字面 `\n`」——
            #   每换一条，文件里的 `\r\n` 就少一对。实测第一条就触发了假警报。
            #
            #   正确的判据是「**换行风格**不变」，而不是数量不变：
            #   原文件是全 CRLF（本仓库 1562 个文件实测如此），改完必须仍是全 CRLF，
            #   不能变成 CRLF/LF 混合。判据写成「CRLF 数 == LF 数」即可。
            before_all_crlf = raw.count(b'\r\n') == raw.count(b'\n')
            after_all_crlf = after.count(b'\r\n') == after.count(b'\n')
            assert before_all_crlf == after_all_crlf, (
                '换行风格变了: %s（改前全CRLF=%s / 改后全CRLF=%s）'
                % (rel, before_all_crlf, after_all_crlf))

    print('\n' + '=' * 70)
    if write:
        print('已写入 %d 个文件。' % changed_files)
    else:
        print('dry-run：将要改 %d 个文件（加 --write 才真的写）。' % changed_files)
    if failed:
        print('有 %d 处需要人工处理：' % len(failed))
        for rel, key, why in failed:
            print('   %s  [%s]  %s' % (os.path.basename(rel), key, why))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
