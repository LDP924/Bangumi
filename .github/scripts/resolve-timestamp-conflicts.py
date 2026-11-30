#!/usr/bin/env python3
"""merge 冲突自动解决器: 只处理"两侧仅时间戳注释行不同"的冲突块。

背景: 上游作者用 VSCode Last Modified Time 插件, 每次编辑都会把文件头的
`* @Last Modified time: ...` 行刷成新时间。fork 落后于上游时再 merge,
这行在 base / ours / theirs 三方各不相同, git 必然报冲突 — 但它是纯噪音。

策略: 冲突块两侧剔除 @Last Modified time 行后内容完全一致 → 整块取上游侧
(上游的时间戳才是真实编辑时间)。仍有实质差异的块原样保留, 交给上层
"剩余冲突 exit 1" 逻辑拦截。
"""
import re
import subprocess
import sys

CONFLICT = re.compile(
    r'<<<<<<< HEAD\n(.*?)\n=======\n(.*?)\n>>>>>>> [^\n]*\n', re.S
)

def main():
    files = subprocess.run(
        ['git', 'diff', '--name-only', '--diff-filter=U'],
        capture_output=True, text=True
    ).stdout.split()

    total_blocks = 0
    for f in files:
        try:
            s = open(f, encoding='utf-8').read()
        except (OSError, UnicodeDecodeError):
            continue

        def resolve(m):
            nonlocal total_blocks
            ours = [l for l in m.group(1).splitlines()
                    if '@Last Modified time:' not in l]
            theirs = [l for l in m.group(2).splitlines()
                      if '@Last Modified time:' not in l]
            if ours == theirs:
                total_blocks += 1
                return m.group(2) + '\n'  # 取上游侧整块(含其真实时间戳)
            return m.group(0)  # 真冲突, 保留

        s2 = CONFLICT.sub(resolve, s)
        if s2 != s:
            open(f, 'w', encoding='utf-8').write(s2)
            if '<<<<<<< HEAD' not in s2:
                subprocess.run(['git', 'add', '--', f], check=False)
                print(f'[resolved] {f} (全块均为时间戳差异, 已取上游侧)')
            else:
                print(f'[partial] {f} (部分块解决, 仍有实质冲突保留)')

    print(f'时间戳噪音冲突自动解决 {total_blocks} 块')
    # 全部冲突文件都清干净时退出 0, 上层用 git diff --diff-filter=U 判断是否收工
    left = subprocess.run(
        ['git', 'diff', '--name-only', '--diff-filter=U'],
        capture_output=True, text=True
    ).stdout.split()
    if left:
        print(f'剩余实质冲突: {left}')
        sys.exit(2)

if __name__ == '__main__':
    main()
