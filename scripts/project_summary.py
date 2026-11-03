#!/usr/bin/env python3
"""Read-only, on-demand summary of the ChemAI Project. Requires authenticated gh."""
import collections
import json
import subprocess
import sys


def main():
    command = ['gh', 'project', 'item-list', '1', '--owner', 'Stone441', '--limit', '1000', '--format', 'json']
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode:
        print('无法读取 GitHub Project：' + result.stderr.strip(), file=sys.stderr)
        return result.returncode
    data = json.loads(result.stdout)
    items = data['items']
    print('# ChemAI 项目实时摘要')
    print('来源：https://github.com/users/Stone441/projects/1')
    print('共读取', len(items), '项；工作状态不代表业务验收。')
    if len(items) >= 1000:
        print('注意：已达到读取上限，结果可能不完整。')
    counts = collections.Counter(x.get('status', '未设置') for x in items)
    print('状态：' + '，'.join(f'{k} {v}' for k, v in sorted(counts.items())))
    for status in ('In Progress', 'Todo', 'In Review', 'Blocked'):
        group = [x for x in items if x.get('status') == status]
        print(f'\n## {status} ({len(group)})')
        for item in group:
            content = item.get('content', {})
            title = item.get('title', '无标题')
            url = content.get('url', '')
            acceptance = item.get('acceptance', '未设置')
            print(f'- {title} [{acceptance}] {url}')
    print('\n详细依赖、原因、解除条件和证据请打开对应 Issue。')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
