# -*- coding: utf-8 -*-
"""单源构建 v2：knowledge.json + storyboard.json -> 课件 / 分镜 / 视频HTML / 游戏HTML / props.json / workflow.json
仅用 Python 标准库。用法:
  python build.py                         # 标准构建
  python build.py --learner learner.json  # 额外生成个性化复习版（视频 HTML + 游戏 HTML + 计划）
"""
import json, os, sys, io, time, argparse, copy, hashlib

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)                      # 06_流程与脚本
ROOT = os.path.dirname(BASE)                      # 项目根
SRC = os.path.join(BASE, 'source')
sys.path.insert(0, HERE)
import qa_gate

T0 = time.perf_counter()
def ms(): return int((time.perf_counter() - T0) * 1000)

ap = argparse.ArgumentParser()
ap.add_argument('--learner', default='')
args = ap.parse_args()

KB = json.load(open(os.path.join(SRC, 'knowledge.json'), encoding='utf-8'))
SB = json.load(open(os.path.join(SRC, 'storyboard.json'), encoding='utf-8'))
PTS = KB['points']
QMAP = {}
for k in PTS:
    for q in k['questions']:
        QMAP[q['id']] = dict(q, kp={'id': k['id'], 'no': k['no'], 'title': k['title'], 'points': k['points'], 'example': k['example']})
QS = [QMAP[q['id']] for k in PTS for q in k['questions']]
TOTAL = sum(s['seconds'] for s in SB['scenes'])
FPS = SB['fps']

# ---------- 质量门（正式产物） ----------
QA_SCORE, QA_CHECKS, QA_META = qa_gate.validate(KB, SB)
assert QA_META['failed'] == 0, f"正式产物未通过质量门: {[c for c in QA_CHECKS if c['level']!='pass']}"

def inject(html, mapping):
    for k, v in mapping.items():
        html = html.replace(k, json.dumps(v, ensure_ascii=False).replace('</', '<\\/'))
    return html

# ---------- 1) 课件 Markdown ----------
lines = [f"# {KB['course']['title']}", '',
         f"> {KB['course']['series']} ｜ {KB['course']['knowledge_base']} ｜ {len(PTS)} 个知识点 · {len(QS)} 题随堂题库 ｜ v{KB['course']['version']}", '',
         '## 学习目标', '',
         '学完后，你能用「核心循环 / 跳跃力度 / 土狼时间 / 跳跃缓冲 / 即时反馈 / 心流 / 节奏 / 引导 / 动机 / MDA / 原型」判断一处游戏设计好不好，并说出改法。', '']
for m in KB['modules']:
    lines += ['---', '', f"## {m['name']}", '']
    for kid in m['kps']:
        k = next(p for p in PTS if p['id'] == kid)
        lines += [f"### 知识点 {k['no']}　{k['title']}（{k['id']}）", '',
                  f"**学习目标**：{k['objective']}　**先修**：{k['prereq']}", '']
        lines += [f"- **要点**：{p}" for p in k['points']]
        lines += [f"- **易错**：{k['pits'][0] if k['pits'] else '—'}",
                  f"- **例子**：{k['example']}", '',
                  f"> 一句话：{k['summary']}", '']
        lines += ['**随堂题**', '']
        for qi, q in enumerate(k['questions'], 1):
            opts = '　'.join(f"{'ABCD'[i]}. {o}" for i, o in enumerate(q['options']))
            lines += [f"{qi}. {q['q']}　{opts}", f"   - 答案：{'ABCD'[q['answer']]}　解析：{q['explain']}"]
        lines += ['']
lines += ['---', '', f"*课件版本 {KB['course']['version']} ｜ 与知识库、分镜、视频、游戏同源（knowledge.json）*", '']
os.makedirs(os.path.join(ROOT, '02_课件'), exist_ok=True)
open(os.path.join(ROOT, '02_课件', '游戏策划与设计基础_课件.md'), 'w', encoding='utf-8').write('\n'.join(lines))
t_course = ms()

# ---------- 2) 分镜表 + storyboard.json ----------
md = [f"# {SB['title']}", '',
      f"总时长 {TOTAL} 秒（{TOTAL//60} 分 {TOTAL%60} 秒）｜ {SB['resolution'][0]}×{SB['resolution'][1]} @ {FPS}fps ｜ 旁白最大 {QA_META['max_cps']} 字/秒（阈值 ≤5.0）｜ {len(SB['scenes'])} 镜", '',
      '> 吉祥物光标「小启」：每句字幕带画面锚点（a）与表情（e）：point 指示 / think 思考 / smile 微笑 / wink 眨眼 / wow 惊喜 / cheer 欢呼',
      '', '| 镜号 | 时间码 | 时长 | 类型 | 画面 | 知识点/题目 | 旁白字幕（锚点·表情） | 意图 |',
      '|---|---|---|---|---|---|---|---|']
t0 = 0
for s in SB['scenes']:
    tc = f"{t0//60:02d}:{t0%60:02d}–{(t0+s['seconds'])//60:02d}:{(t0+s['seconds'])%60:02d}"
    kind = {'intro': '开场', 'explain': '讲解', 'quiz': '随堂测', 'outro': '收尾'}[s['type']]
    content = QMAP[s['qid']]['q'] if s['type'] == 'quiz' else (f"{s['kp']} {next(p['title'] for p in PTS if p['id']==s['kp'])}" if s.get('kp') else '—')
    narr = ' / '.join(f"{c['text']}〔{c.get('e','')}{'' if not c.get('a') else '·'+','.join(map(str,c['a']))}〕" for c in s['captions'])
    intent = {'intro': '抛出主题与 12 个知识点路线图，小启登场', 'explain': '概念可视化 + 短句字幕 + 小启光标指认重点', 'quiz': '5 秒后揭晓答案，形成一次提取练习', 'outro': '四组关键词回收 + 引导到横板闯关'}[s['type']]
    md.append(f"| {s['id']} | {tc} | {s['seconds']}s | {kind} | {s.get('visual','')} | {content} | {narr} | {intent} |")
    t0 += s['seconds']
md += ['', '## 节奏说明', '',
       '- 每个讲解镜头 12 秒，切成 3 条 4 秒字幕（每条 ≤19 字），最大阅读速度 ≤4.75 字/秒（阈值 5.0）。',
       '- 讲解 → 随堂测 → 讲解交替 3 次，对应「教学—练习—测试」节奏；片尾回扣 4 组关键词并导流到游戏。',
       '- 新增手感三件套（跳跃力度 / 土狼时间 / 跳跃缓冲）与即时反馈，全部在游戏里有对应可玩机制。',
       '- 视频与游戏使用同一份题库（24 题）：视频抽 3 题示范，闯关用 12 题，速答模式用 24 题。', '']
os.makedirs(os.path.join(ROOT, '03_分镜'), exist_ok=True)
open(os.path.join(ROOT, '03_分镜', '游戏策划与设计基础_分镜表.md'), 'w', encoding='utf-8').write('\n'.join(md))
json.dump({'fps': FPS, 'resolution': SB['resolution'], 'total_seconds': TOTAL, 'scenes': SB['scenes']},
          open(os.path.join(ROOT, '03_分镜', 'storyboard.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
t_sb = ms()

# ---------- 3) 视频 HTML ----------
VT = open(os.path.join(HERE, 'video_template.html'), encoding='utf-8').read()
VH = inject(VT, {'__KB_JSON__': KB, '__SB_JSON__': SB})
os.makedirs(os.path.join(ROOT, '04_视频'), exist_ok=True)
open(os.path.join(ROOT, '04_视频', '游戏策划与设计基础_微课.html'), 'w', encoding='utf-8').write(VH)
t_video = ms()

# ---------- 4) 游戏 HTML ----------
GT = open(os.path.join(HERE, 'game_template.html'), encoding='utf-8').read()
GH = inject(GT, {'__KB_JSON__': KB, '__QUESTIONS_JSON__': QS, '__PERSONAL_JSON__': None})
os.makedirs(os.path.join(ROOT, '05_游戏Demo'), exist_ok=True)
open(os.path.join(ROOT, '05_游戏Demo', '横板2D知识闯关.html'), 'w', encoding='utf-8').write(GH)
t_game = ms()

# ---------- 5) 帧数 / 时长口径 ----------
N = len(PTS); Q = sum(1 for s in SB['scenes'] if s['type'] == 'quiz')
frames_baseline_formula = 120 + 210 * N + 300 * Q + 60 * (N - Q) + 150
frames_speed_formula = 120 + 210 * N + 150
frames_quiz_formula = 120 + 300 * Q + 150
frames_actual = TOTAL * FPS
explain_n = sum(1 for s in SB['scenes'] if s['type'] == 'explain')
intro_s = next(s['seconds'] for s in SB['scenes'] if s['type'] == 'intro')
quiz_s = next(s['seconds'] for s in SB['scenes'] if s['type'] == 'quiz')
outro_s = next(s['seconds'] for s in SB['scenes'] if s['type'] == 'outro')
explain_s = explain_n and (TOTAL - intro_s - Q * quiz_s - outro_s) / explain_n

# ---------- 6) props.json（视频 props + qa + stages 摘要） ----------
props_scenes = []
acc_s = 0
for s in SB['scenes']:
    sc = {'id': s['id'], 'type': s['type'], 'label': s['label'], 'visual': s.get('visual', s['type']),
          'start': acc_s, 'end': acc_s + s['seconds'], 'seconds': s['seconds'], 'cues': []}
    ca = 0
    for c in s['captions']:
        sc['cues'].append({'text': c['text'], 'start': ca, 'end': ca + c['dur'], 'dur': c['dur'],
                           'mascotAnchor': c.get('a'), 'expr': c.get('e')})
        ca += c['dur']
    if s['type'] == 'explain':
        k = next(p for p in PTS if p['id'] == s['kp'])
        sc['knowledge'] = {key: k[key] for key in ('id', 'no', 'title', 'objective', 'points', 'pits', 'example', 'prereq', 'summary', 'visual')}
    if s['type'] == 'quiz':
        sc['quiz'] = QMAP[s['qid']]
    props_scenes.append(sc)
    acc_s += s['seconds']
props = {
    'meta': {'title': '游戏策划与设计基础 · 微课', 'fps': FPS, 'resolution': SB['resolution'], 'total_seconds': TOTAL,
             'total_frames': frames_actual, 'style': 'standard-v2', 'mascot': {'name': '小启', 'role': '讲解光标与表情',
             'expressions': ['point', 'think', 'smile', 'wink', 'wow', 'cheer']}},
    'knowledge': KB,
    'scenes': props_scenes,
    'formula': {
        'baseline': {'standard': '120 + 210N + 300Q + 60(N-Q) + 150', 'N': N, 'Q': Q, 'frames': frames_baseline_formula, 'seconds': round(frames_baseline_formula / FPS, 2)},
        'speed_ref': {'formula': '120 + 210N + 150', 'frames': frames_speed_formula, 'seconds': round(frames_speed_formula / FPS, 2)},
        'quiz_ref': {'formula': '120 + 300Q + 150', 'frames': frames_quiz_formula, 'seconds': round(frames_quiz_formula / FPS, 2)},
        'v2': {'explain_s': explain_s, 'quiz_s': quiz_s, 'intro_s': intro_s, 'outro_s': outro_s,
               'formula': 'intro*30 + explain_n*(explain_s*30) + Q*(quiz_s*30) + outro*30',
               'frames': frames_actual, 'seconds': TOTAL}
    },
    'qa': {'score': QA_SCORE, 'checks': QA_CHECKS, 'meta': QA_META},
}
json.dump(props, open(os.path.join(BASE, 'props.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=2)

# ---------- 7) 个性化复习版（A 个性化工作流 + C 学习闭环 的“回流”落点） ----------
personal_summary = None
if args.learner:
    lpath = args.learner if os.path.isabs(args.learner) else os.path.join(BASE, args.learner)
    LP = json.load(open(lpath, encoding='utf-8'))
    per = LP.get('perKP', {})
    weak, strong = [], []
    for p in PTS:
        k = p['id']; st = per.get(k, {'seen': 0, 'firstOK': 0})
        rate = (st['firstOK'] / st['seen']) if st['seen'] else 1.0
        (weak if rate < 1 else strong).append({'kp': k, 'rate': round(rate, 2), 'seen': st.get('seen', 0)})
    weak.sort(key=lambda x: x['rate'])
    weak_ids = [w['kp'] for w in weak]
    strong_ids = [s['kp'] for s in strong]
    # 个性化分镜：只讲薄弱点（讲解 12s），紧接该知识点第 2 道变式题（7s）；强项跳过
    psc = []
    psc.append({'id': 'P00', 'type': 'intro', 'seconds': 5, 'visual': 'intro', 'label': '个性化复习 · 开场',
                'captions': [{'text': '小启按你的学习档案，只复习薄弱点。', 'dur': 5, 'e': 'cheer'}]})
    tcur = 5
    kcount = 0
    for w in weak:
        k = next(p for p in PTS if p['id'] == w['kp'])
        src_scene = next(s for s in SB['scenes'] if s.get('kp') == k['id'])
        kcount += 1
        ns = copy.deepcopy(src_scene)
        ns['id'] = f'P{kcount:02d}'
        ns['label'] = f'重点 {k["no"]:02d} {k["title"]}'
        ns['seconds'] = 12
        psc.append(ns)
        tcur += 12
        # 该知识点第 2 题作为变式检测
        q2 = k['questions'][1]
        qscene = {'id': f'P{kcount:02d}Q', 'type': 'quiz', 'qid': q2['id'], 'seconds': 7, 'revealAt': 5,
                  'label': f'变式检测 · KP{k["no"]:02d}',
                  'captions': [{'text': '再测一次：这个知识点掌握了吗？', 'dur': 7, 'e': 'think'}]}
        psc.append(qscene); tcur += 7
    psc.append({'id': 'P99', 'type': 'outro', 'seconds': 5, 'visual': 'outro', 'label': '个性化复习 · 收尾',
                'captions': [{'text': '薄弱点先过关，再回游戏里检验。', 'dur': 5, 'e': 'cheer'}]})
    tcur += 5
    PSB = {'fps': FPS, 'resolution': SB['resolution'], 'title': '游戏策划与设计基础 · 个性化复习微课', 'scenes': psc}
    # 个性化分镜也要过阅读速度校验（暂时替换 KB 中题目？直接调用 qa_gate 的阅读速度手算）
    for s in psc:
        for c in s.get('captions', []):
            cps = len(c['text'].replace(' ', '')) / c['dur']
            assert cps <= 5.0, f"个性化分镜阅读速度超标 {s['id']} {cps}"
    PH = inject(VT, {'__KB_JSON__': KB, '__SB_JSON__': PSB})
    open(os.path.join(ROOT, '04_视频', '个性化复习_微课.html'), 'w', encoding='utf-8').write(PH)
    PERS = {'weak': weak_ids, 'strong': strong_ids, 'updatedAt': LP.get('updatedAt', ''), 'source': os.path.basename(lpath)}
    PGH = inject(GT, {'__KB_JSON__': KB, '__QUESTIONS_JSON__': QS, '__PERSONAL_JSON__': PERS})
    open(os.path.join(ROOT, '05_游戏Demo', '个性化闯关.html'), 'w', encoding='utf-8').write(PGH)
    # 计划与对比
    def weak_covered_first_60(scenes):
        covered, t = [], 0
        for s in scenes:
            if t >= 60: break
            if s.get('kp') in weak_ids: covered.append(s['kp'])
            t += s['seconds']
        return sorted(set(covered))
    std_first60 = weak_covered_first_60(SB['scenes'])
    per_first60 = weak_covered_first_60(psc)
    plan = {'learner': {'updatedAt': LP.get('updatedAt'), 'totalAnswered': LP.get('totalAnswered'), 'totalFirstOK': LP.get('totalFirstOK')},
            'weak': weak, 'strong': strong,
            'strategy': {'order': '薄弱知识点优先讲，每个薄弱点讲完立刻做 1 道变式题；已掌握知识点跳过',
                         'extra_practice': '速答模式 24 题：薄弱点题目置顶；闯关模式薄弱点闸门标注「薄弱点强化」并给要点提示'},
            'before_standard': {'scenes': len(SB['scenes']), 'seconds': TOTAL, 'weak_kps_covered_in_first_60s': std_first60, 'weak_cover_count_first60': len(std_first60)},
            'after_personalized': {'scenes': len(psc), 'seconds': tcur, 'weak_kps_covered_in_first_60s': per_first60, 'weak_cover_count_first60': len(per_first60), 'weak_time_ratio': round(sum(s['seconds'] for s in psc if s.get('kp') in weak_ids) / tcur, 2)},
            'outputs': {'storyboard_personalized': '03_分镜/storyboard_personalized.json', 'video_html': '04_视频/个性化复习_微课.html', 'game_html': '05_游戏Demo/个性化闯关.html'}}
    json.dump(plan, open(os.path.join(BASE, 'personalized_plan.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    json.dump({'fps': FPS, 'resolution': SB['resolution'], 'total_seconds': tcur, 'scenes': psc},
              open(os.path.join(ROOT, '03_分镜', 'storyboard_personalized.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    personal_summary = plan

# ---------- 8) workflow.json ----------
stages = [
    {'name': 'knowledge_base', 'input': '公开游戏设计理论（核心循环 / 手感三件套 / 心流 / SDT / MDA / 迭代）', 'output': 'source/knowledge.json（12 KP / 24 题）', 'rule': '人工整理 + 结构校验', 'elapsed_ms': 0},
    {'name': 'parse_extract', 'input': 'knowledge.json', 'output': f'{N} 个知识点 / {len(QS)} 题（objective/example/prereq 进入 props）', 'rule': 'schema + 字段保真', 'elapsed_ms': 0},
    {'name': 'storyboard', 'input': 'storyboard.json', 'output': f'{len(SB["scenes"])} 镜 / {TOTAL}s / {QA_META["captions"]} 条字幕 + 小启锚点', 'rule': f'reading_speed ≤5.0（实测 {QA_META["max_cps"]}）', 'elapsed_ms': t_sb - t_course},
    {'name': 'video_script', 'input': 'storyboard.json + knowledge.json', 'output': '04_视频/游戏策划与设计基础_微课.html（Canvas 1280×720）', 'rule': '时间轴确定性渲染 + 吉祥物光标/表情', 'elapsed_ms': t_video - t_sb},
    {'name': 'courseware_md', 'input': 'knowledge.json', 'output': '02_课件/游戏策划与设计基础_课件.md', 'rule': '同源渲染', 'elapsed_ms': t_course},
    {'name': 'game_script', 'input': 'knowledge.json', 'output': '05_游戏Demo/横板2D知识闯关.html（3 关 / 12 闸门 / 2 玩法）', 'rule': '知识点覆盖校验 + 物理/教学机制', 'elapsed_ms': t_game - t_video},
    {'name': 'quality_gate', 'input': '全部产物', 'output': 'qa（9 条规则）', 'rule': f'score={QA_SCORE}', 'elapsed_ms': ms() - t_game},
]
wf = {
    'course': KB['course'],
    'pipeline': 'pipeline/build.py（单源构建）+ pipeline/qa_gate.py（质量门）+ pipeline/record.js（录制）+ pipeline/test_game.js（自动通关）',
    'stages': stages,
    'knowledge': {'kp_count': N, 'quiz_count': len(QS), 'modules': len(KB['modules']),
                  'fields': ['objective', 'points', 'pits', 'example', 'prereq', 'summary', 'visual'],
                  'answers_distribution': QA_META['answers']},
    'storyboard': {'scenes': len(SB['scenes']), 'explain': explain_n, 'quiz': Q,
                   'total_seconds': TOTAL, 'max_cps': QA_META['max_cps'], 'captions': QA_META['captions'],
                   'mascot_cues': sum(1 for s in SB['scenes'] if s['type'] == 'explain') * 3},
    'qa': {'score': QA_SCORE, 'thresholds': QA_META['thresholds'], 'checks': QA_CHECKS, 'meta': QA_META},
    'game': {'mode_adventure': {'levels': 3, 'gates': 12, 'mechanics': ['跳跃力度调参台（5 档，目标 128px 台阶）', '土狼时间（7 帧，时停 + 放大特写 + 残影）', '跳跃缓冲（9 帧输入缓冲 + 落地自动起跳）', '即时反馈（粒子/音效/飘字）', '心流自适应（连摔 2 次自动关闭尖刺 + 补满生命）', '风险与奖励（心流峡谷高空星星）', '喘息段', '三枚动机徽章', '学习档案导出']},
            'mode_rush': {'time_limit_s': 120, 'questions': len(QS), 'order': '薄弱点优先（接入学习档案时）'},
            'single_file': True, 'external_links': 0, 'answer_visible_in_html': True, 'answer_note': '离线单文件无后端，答案以明文/索引存在 HTML 与内存中，F12 可见；计分只作练习反馈，不做防作弊'},
    'fallback': {'used': True, 'reason': '本机未提供 LLM 通道（/api/llm/status 不可用；基线环境 404/429），全流程使用确定性规则与模板生成，未冒充 AI 生成', 'generator': 'template-rules'},
    'personalization': personal_summary,
    'outputs': {'knowledge_base': '01_知识库/游戏设计知识库.md', 'courseware': '02_课件/游戏策划与设计基础_课件.md',
                'storyboard': '03_分镜/游戏策划与设计基础_分镜表.md', 'video_html': '04_视频/游戏策划与设计基础_微课.html',
                'video_mp4': '04_视频/游戏策划与设计基础_微课.mp4', 'game_html': '05_游戏Demo/横板2D知识闯关.html',
                'props': '06_流程与脚本/props.json'},
}
json.dump(wf, open(os.path.join(BASE, 'workflow.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
print(f'BUILD OK  total={TOTAL}s ({TOTAL//60}:{TOTAL%60:02d})  max_cps={QA_META["max_cps"]}  KPs={N}  Q={len(QS)}  scenes={len(SB["scenes"])}  QA={QA_SCORE}')
print(f'  video_html={len(VH.encode("utf-8"))/1024:.1f}KB  game_html={len(GH.encode("utf-8"))/1024:.1f}KB  frames_actual={frames_actual}  baseline_formula_frames={frames_baseline_formula}')
if personal_summary:
    print('  personalized:', json.dumps(personal_summary['after_personalized'], ensure_ascii=False))
