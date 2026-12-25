# -*- coding: utf-8 -*-
"""从 source/knowledge.json 生成可读版知识库 Markdown（01_知识库/游戏设计知识库.md），保证单一内容源。"""
import json, os, sys, io

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SRC = os.path.join(os.path.dirname(HERE), 'source', 'knowledge.json')
OUT = os.path.join(ROOT, '01_知识库', '游戏设计知识库.md')

NOTES = {
    'KP1': '来源：GameDesignSkills《What Does a Game Designer Do?》与行业通行的一页纸/GDD 实践。',
    'KP2': '来源：Brazie, A. (GameDesignSkills)《Designing the Core Gameplay Loop》；gamedev.net (2026) 核心循环 30 秒自检四问。',
    'KP3': '来源：游戏手感与可变跳跃（variable jump height）的通行做法；Celeste、Super Mario 系列的平台跳跃调参经验；Steve Swink《Game Feel》(2008) 关于「可调、可预期」的输入反馈。',
    'KP4': '来源：Celeste 等平台跳跃游戏普遍采用的 Coyote Time（犬狼/土狼时间）设计，常取 0.08–0.12 秒（60fps 下约 5–8 帧）；Game Maker\'s Toolkit《Why Does Celeste Feel So Good to Play?》。',
    'KP5': '来源：Jump Buffering（跳跃输入缓冲），常取 0.1–0.15 秒；与土狼时间并称平台跳跃「容错三件套」之二。',
    'KP6': '来源：Jesse Schell《The Art of Game Design》「 kite / 反馈」与 Swink《Game Feel》关于即时、可读、不遮挡的反馈原则。',
    'KP7': '来源：Csikszentmihalyi, M.《Flow: The Psychology of Optimal Experience》；Jenova Chen《Flow in Games》(2006) 的动态难度调节（DDA）。',
    'KP8': '来源：关卡节奏的「教学—练习—测试」与张弛曲线，见 Game Maker\'s Toolkit《Super Mario 3D World 的节奏设计》与 MDA 美学节奏讨论。',
    'KP9': '来源：关卡引导的「光、动、形」与兴趣点理论，见环境引导（environmental storytelling / leading lines）相关资料。',
    'KP10': '来源：Deci, E. L. & Ryan, R. M.《Self-Determination Theory》；Bartle, R. (1996) 玩家类型模型（仅作观察视角）。',
    'KP11': '来源：Hunicke, R., LeBlanc, M. & Zubek, R. (2004)《MDA: A Formal Approach to Game Design and Game Research》。',
    'KP12': '来源：GameDesignSkills《How to Apply the Iterative Process in Game Design》；《The Art of Game Design》原型与玩家测试章节。',
}

REFS = """## 参考来源

1. Hunicke, R., LeBlanc, M., & Zubek, R. (2004). *MDA: A Formal Approach to Game Design and Game Research*.
2. Csikszentmihalyi, M. *Flow: The Psychology of Optimal Experience*.
3. Deci, E. L., & Ryan, R. M. *Self-Determination Theory*.
4. Brazie, A. (GameDesignSkills). *Designing the Core Gameplay Loop: A Beginner's Guide*.
5. GameDesignSkills. *How to Apply the Iterative Process in Game Design*.
6. gamedev.net (2026). *Jump, match, build, or explore? How to find your core game loop*.
7. Bartle, R. (1996). *Hearts, Clubs, Diamonds, Spades: Players Who Suit MUDs*.
8. Swink, S. (2008). *Game Feel: A Game Designer's Guide to Virtual Sensation*.
9. Schell, J. *The Art of Game Design: A Book of Lenses*.
10. Game Maker's Toolkit. *Why Does Celeste Feel So Good to Play?* / *Super Mario 3D World's 4 Step Level Design*.
11. Chen, J. (2006). *Flow in Games*.
12. 平台跳跃「容错三件套」：土狼时间（Coyote Time）≈0.1s、跳跃缓冲（Jump Buffering）≈8 帧、可变跳跃（Variable Jump Height）——来自 Celeste 等作品的公开设计经验与开发者访谈。

> 说明：本知识库为课程自建内容，面向零基础学员压缩提炼，数值为常见经验区间而非唯一标准；引用来源用于标注概念出处，题目与表述为原创。
"""


def main():
    kb = json.load(open(SRC, encoding='utf-8'))
    c = kb['course']
    pts = kb['points']
    mods = kb['modules']
    L = []
    A = L.append
    A('# 游戏设计知识库（启思 · 游戏策划与设计培训）\n')
    A('> 版本 v%s ｜ 面向零基础学员的入门知识库 ｜ 覆盖 %d 个模块、%d 个知识点、%d 道随堂题' % (
        c['version'], len(mods), len(pts), sum(len(p['questions']) for p in pts)))
    A('> 主题：%s —— %s' % (c['title'], c['subtitle']))
    A('> 用途：本项目所有产物（课件、分镜、微课视频、横板闯关游戏）的唯一内容源为 `06_流程与脚本/source/knowledge.json`，本文由 `06_流程与脚本/pipeline/gen_kb_md.py` 从该文件生成，二者保持一致。\n')
    A('## 0. 知识地图\n')
    A('| 模块 | 知识点 | 一句话目标 | 学员应能做到 |')
    A('|---|---|---|---|')
    for m in mods:
        for kid in m['kps']:
            p = next(x for x in pts if x['id'] == kid)
            A('| %s %s | KP%d %s | %s | %s |' % (m['id'], m['name'], p['no'], p['title'], p['summary'], p['objective']))
    A('')
    A('学习路径（先修关系）：' + ' → '.join('%s(%s)' % (p['id'], p['prereq'] or '起点') for p in pts))
    A('')
    A('## 1. 知识点详解\n')
    for m in mods:
        A('### %s %s\n' % (m['id'], m['name']))
        for kid in m['kps']:
            p = next(x for x in pts if x['id'] == kid)
            A('#### KP%d %s\n' % (p['no'], p['title']))
            A('- **目标**：%s' % p['objective'])
            A('- **要点**：')
            for pt in p['points']:
                A('  - %s' % pt)
            A('- **例子**：%s' % p['example'])
            A('- **常见误区**：%s' % '；'.join(p['pits']))
            A('- **先修**：%s ｜ **可视化**：%s' % (p['prereq'] or '无', p['visual']))
            A('- **出处**：%s' % NOTES.get(p['id'], ''))
            A('')
            A('随堂题：')
            for q in p['questions']:
                Lb = 'ABCD'
                A('- **%s** %s' % (q['id'], q['q']))
                for i, o in enumerate(q['options']):
                    A('  - %s. %s%s' % (Lb[i], o, ' ✅' if i == q['answer'] else ''))
                A('  - 解析：%s' % q['explain'])
            A('')
    A('## 2. 手感三件套速查（视频 S03–S05 · 游戏第 1 关）\n')
    A('| 概念 | 常见取值 | 解决的问题 | 设计要点 |')
    A('|---|---|---|---|')
    A('| 可变跳跃（跳跃力度可调） | 轻点小跳、长按高跳；本课示例力度 5 档，目标台阶 128px，绿区约 141px | 玩家觉得「按键不听话」或「太飘」 | 力度太低够不到，太高滞空久、落点难控；让玩家自己调到刚好，比直接给答案更有获得感 |')
    A('| 土狼时间 Coyote Time | 约 0.1 秒（约 7 帧） | 玩家在平台边缘「差一点」才按键的挫败 | 只对离台后的第一小段生效；窗口太长会让跳跃失去边界 |')
    A('| 跳跃缓冲 Jump Buffering | 约 8 帧 | 玩家落地前提前按键被吞 | 落地瞬间自动兑现这次输入，无需卡帧按键 |')
    A('| 即时反馈三件套 | 粒子（看见）+ 音效（听见）+ 飘字/进度（读懂） | 操作后世界没有回应，玩家不确定自己是否生效 | 反馈要即时、可读、不遮挡画面 |')
    A('')
    A('## 3. 动机与心流速查（视频 S08 · S12 · 游戏第 2、3 关）\n')
    A('- **自主**：有意义的选项与后果（如玩家自己调跳跃力度、选择走高风险高路拿星）。')
    A('- **胜任**：看得见的成长（徽章、连对、收集进度、结算单）。')
    A('- **归属**：与他人或世界的连接（小启陪伴、知识星、通关认证）。')
    A('- **心流自适应**：连续失败说明挑战高于技能，自动降低难度（关掉尖刺、补满生命）比让玩家硬扛更留人；成功太快则加挑战。')
    A('')
    A(REFS)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, 'w', encoding='utf-8').write('\n'.join(L) + '\n')
    print('KB_MD OK', OUT, len('\n'.join(L)), 'chars')


if __name__ == '__main__':
    if hasattr(sys.stdout, 'buffer'):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    main()
