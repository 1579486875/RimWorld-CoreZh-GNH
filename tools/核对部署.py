# -*- coding: utf-8 -*-
"""
核对部署.py —— 比对「仓库」与「游戏 Mods 目录」，并按需同步。

────────────────────────────────────────────────────────────────────────
为什么需要它（2026-12-04 实测事故）：

  这个仓库是**纯数据包**（没有 dll），所以一直没写部署脚本 ——
  GNH 有 `deploy-dll.py`、NMM 有 `sync-deploy.py`，唯独它靠**手工复制**。

  结果：本轮审计发现 Mods 侧**落后 40 个语言文件**（其中 28 个是上一轮就漏掉的），
  外加 `About.xml` 与 `README.md` 也不是最新。

  **手工复制的必然结果就是「改一次漏一次」，而且没有任何机制能发现。**
  更麻烦的是：**玩家装的是 Mods 侧那份**，仓库再新也没用。

────────────────────────────────────────────────────────────────────────
判据：逐文件 **SHA256**。

  三类差异分开报，因为它们的处置完全不同：

    ① 「不一致」  文件两边都有、内容不同   → 该用仓库覆盖 Mods
    ② 「只在仓库」 Mods 侧没有             → 可能是新文件，也可能是**该删的**
    ③ 「只在 Mods」仓库里没有              → 可能是别人塞的，也可能是**仓库漏提交**

  ② ③ 一律**只报告、不自动处理** —— 自动删别人的文件是危险的。

跳过：`.git/`、`备份/`、`_backup/`、`__pycache__/`、`.gitignore`、`.gitattributes`

用法：
    python tools/核对部署.py                  # 只报告
    python tools/核对部署.py --write          # 用仓库覆盖「不一致」的那些
    python tools/核对部署.py --mods <路径>    # 指定 Mods 侧目录

退出码：0 = 完全一致 / 1 = 有差异 / 2 = 路径不存在
"""
import hashlib
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)

DEFAULT_MODS = r'D:\steam\steamapps\common\RimWorld\Mods\原版中文补全-GNH'

SKIP_DIRS = {'.git', '备份', '_backup', '__pycache__', 'tools'}
SKIP_FILES = {'.gitignore', '.gitattributes'}

# ⚠ `tools\` 必须跳过：那是**开发工具**，玩家不需要，也不该进 Mods。
#   第一次跑这个脚本时它报了 6 个「只在仓库」，全是 tools\ 下的 .py —— 属于误报。


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def walk_rel(root):
    """返回 {相对路径: 绝对路径}，跳过不该部署的东西。"""
    out = {}
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in SKIP_DIRS]
        for f in fn:
            if f in SKIP_FILES:
                continue
            full = os.path.join(dp, f)
            rel = os.path.relpath(full, root).replace('\\', '/')
            out[rel] = full
    return out


def main(argv):
    mods = DEFAULT_MODS
    if '--mods' in argv:
        k = argv.index('--mods')
        if k + 1 < len(argv):
            mods = argv[k + 1]
    write = '--write' in argv

    if not os.path.isdir(REPO):
        print('仓库目录不存在: ' + REPO)
        return 2
    if not os.path.isdir(mods):
        print('Mods 目录不存在: ' + mods)
        print('（用 --mods 指定正确路径）')
        return 2

    r = walk_rel(REPO)
    m = walk_rel(mods)
    print('=' * 74)
    print('核对部署 · 仓库 vs Mods')
    print('  仓库: %-50s %d 个文件' % (REPO, len(r)))
    print('  Mods: %-50s %d 个文件' % (mods, len(m)))
    print('=' * 74)

    only_repo = sorted(set(r) - set(m))
    only_mods = sorted(set(m) - set(r))
    both = sorted(set(r) & set(m))

    diff = []
    for rel in both:
        if sha(r[rel]) != sha(m[rel]):
            diff.append(rel)

    print('\n① 内容不一致（仓库新、Mods 旧）: %d 个' % len(diff))
    for rel in diff[:20]:
        print('   %s' % rel)
    if len(diff) > 20:
        print('   … 另有 %d 个' % (len(diff) - 20))

    print('\n② 只在仓库（Mods 侧没有）: %d 个' % len(only_repo))
    for rel in only_repo[:15]:
        print('   %s' % rel)
    if len(only_repo) > 15:
        print('   … 另有 %d 个' % (len(only_repo) - 15))

    print('\n③ 只在 Mods（仓库里没有）: %d 个' % len(only_mods))
    for rel in only_mods[:15]:
        print('   %s' % rel)
    if len(only_mods) > 15:
        print('   … 另有 %d 个' % (len(only_mods) - 15))

    # ② ③ 一律不自动处理
    if write and diff:
        print('\n正在用仓库覆盖 %d 个不一致文件……' % len(diff))
        for rel in diff:
            dst = os.path.join(mods, rel.replace('/', os.sep))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(r[rel], dst)
        # 复核
        left = [rel for rel in diff if sha(r[rel]) != sha(os.path.join(mods, rel.replace('/', os.sep)))]
        print('  同步后仍不一致: %d 个' % len(left))
        if left:
            for rel in left[:5]:
                print('    ❌ %s' % rel)
            return 1
        print('  ✅ 全部同步完成')
        diff = []

    print('-' * 74)
    if diff or only_repo or only_mods:
        if not write:
            print('有差异（加 --write 才会同步「不一致」的那一类；② ③ 不自动处理）')
        return 1
    print('✅ 完全一致。')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
