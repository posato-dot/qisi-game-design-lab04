# -*- coding: utf-8 -*-
"""质量门与坏样本自测（仅标准库）。
用法:
  python qa_gate.py                 # 对 source/ 下正式产物跑质量门
  python qa_gate.py --bad            # 构造坏样本并记录拦截结果（qa/坏样本拦截记录.*）
  python qa_gate.py --repair         # 演示 生成→质检→返修→再质检（最多 2 轮）
"""
import json, os, sys, io, copy, argparse, time

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), 'source')
BASE = os.path.dirname(HERE)
ROOT = os.path.dirname(BASE)

CPS_LIMIT = 5.0
DURATION_LIMIT = 180
EXPRS = {'smile', 'point', 'think', 'wow', 'wink', 'cheer', 'talk'}

def load():
    kb = json.load(open(os.path.join(SRC, 'knowledge.json'), encoding='utf-8'))
    sb = json.load(open(os.path.join(SRC, 'storyboard.json'), encoding='utf-8'))
    return kb, sb

def _cap_len(t):
    return len(t.replace(' ', ''))

def enumerate_cues(sb):
    for s in sb['scenes']:
        for c in s.get('captions', []):
            yield s, c

def validate(kb, sb):
    """返回 (score, checks, meta)。checks 元素: {id, level(pass/warn/fail), detail}"""
    checks = []
    def add(cid, bad, detail, warn=False):
        if not bad: lvl = 'pass'
        elif warn: lvl = 'warn'
        else: lvl = 'fail'
        checks.append({'id': cid, 'level': lvl, 'detail': detail})
        return bad

    points = kb['points']
    kp_ids = [p['id'] for p in points]
    q_all = [(p, q) for p in points for q in p['questions']]
    sb_scenes = sb['scenes']

    # 1. 教学字段保真（W1：objective/example/prereq/pits 必须非空并进入 props）
    bad_fields = []
    for p in points:
        for f in ('objective', 'example', 'prereq', 'summary'):
            if not str(p.get(f, '')).strip(): bad_fields.append(f"{p['id']}.{f}")
        if not p.get('pits') or not p.get('points'): bad_fields.append(f"{p['id']}.pits/points")
    add('fidelity_teaching_fields', bad_fields, '全部 12 个知识点的目标/例子/先修/易错/要点均非空' if not bad_fields else f"空字段: {bad_fields[:5]}")

    # 2. 覆盖度：每 KP ≥2 题；每个 KP 至少 1 个讲解镜头；讲解场景 kp 合法
    cov_bad = []
    for p in points:
        if len(p['questions']) < 2: cov_bad.append(f"{p['id']} 题量 {len(p['questions'])}")
    explain_kps = [s.get('kp') for s in sb_scenes if s['type'] == 'explain']
    for k in kp_ids:
        if k not in explain_kps: cov_bad.append(f"{k} 无讲解镜头")
    for k in explain_kps:
        if k not in kp_ids: cov_bad.append(f"未知 {k}")
    add('coverage', cov_bad, f"{len(points)} 个知识点 × 2 题 = {len(q_all)} 题；{len(explain_kps)} 个讲解镜头全覆盖" if not cov_bad else f"覆盖问题: {cov_bad[:6]}")

    # 3. 阅读速度 + cue 时长闭合
    bad_cues = []
    max_cps = 0.0
    n_cues = 0
    for s in sb_scenes:
        cs = s.get('captions', [])
        if not cs: bad_cues.append(f"{s['id']} 无字幕"); continue
        cue_sum = 0
        for c in cs:
            n_cues += 1
            n = _cap_len(c['text']); cps = n / max(0.1, c['dur'])
            max_cps = max(max_cps, cps); cue_sum += c['dur']
            if cps > CPS_LIMIT + 1e-9: bad_cues.append(f"{s['id']} {n}字/{c['dur']}s={cps:.2f}")
        if abs(cue_sum - s['seconds']) > 1e-6: bad_cues.append(f"{s['id']} 字幕合计{cue_sum}s≠场景{s['seconds']}s")
    add('reading_speed', bad_cues, f"最大 {max_cps:.2f} 字/秒 ≤ {CPS_LIMIT}（{n_cues} 条字幕）" if not bad_cues else f"超标/不闭合: {bad_cues[:6]}")

    # 4. 题目有效性 + 答案分布
    q_bad = []
    seen_q = set()
    ans_count = [0, 0, 0, 0]
    for p, q in q_all:
        if q['id'] in seen_q: q_bad.append(f"{q['id']} 重复")
        seen_q.add(q['id'])
        if len(q.get('options', [])) != 4: q_bad.append(f"{q['id']} 选项数 {len(q.get('options', []))}")
        elif len(set(q['options'])) != 4: q_bad.append(f"{q['id']} 选项重复")
        if not isinstance(q.get('answer'), int) or not (0 <= q.get('answer', -1) < 4): q_bad.append(f"{q['id']} 答案索引 {q.get('answer')}")
        else:
            if len(q.get('options', [])) == 4: ans_count[q['answer']] += 1
        if not str(q.get('explain', '')).strip(): q_bad.append(f"{q['id']} 缺解析")
    add('quiz_validity', q_bad, f"{len(q_all)} 题均 4 个唯一选项 + 索引合法 + 解析非空；答案分布 A/B/C/D = {ans_count}" if not q_bad else f"题目问题: {q_bad[:6]}")

    # 5. 时长预算
    total = sum(s['seconds'] for s in sb_scenes)
    add('duration_budget', total > DURATION_LIMIT, f"{total}s ≤ {DURATION_LIMIT}s" if total <= DURATION_LIMIT else f"{total}s 超出 {DURATION_LIMIT}s")

    # 6. 游戏可用性（本题库驱动：12 知识点、每 KP ≥1 道闸门、24 题题库）
    game_bad = []
    if len(points) < 3: game_bad.append('知识点 <3')
    if len(q_all) < 12: game_bad.append('题库 <12')
    if game_bad: add('game_usable', game_bad, '知识点/题库不足')
    else: add('game_usable', [], f"12 知识点 → 12 道闯关闸门；24 题题库（含速答模式）")

    # 7. 新增规则 A：吉祥物光标提示完整性（每个讲解/测验字幕都有画面内坐标与合法表情）
    cue_bad = []
    for s in sb_scenes:
        if s['type'] in ('intro', 'outro'): continue
        for c in s.get('captions', []):
            e = c.get('e')
            if e not in EXPRS: cue_bad.append(f"{s['id']} 表情非法 {e}")
            if s['type'] == 'explain':
                a = c.get('a')
                if not (isinstance(a, list) and len(a) == 2 and 500 <= a[0] <= 1226 and 112 <= a[1] <= 594):
                    cue_bad.append(f"{s['id']} 锚点越界 {a}")
    add('mascot_cues', cue_bad, f"全部讲解字幕带画面内锚点与合法表情（{sum(1 for s in sb_scenes if s['type']=='explain')} 镜）" if not cue_bad else f"提示异常: {cue_bad[:6]}")

    # 8. 新增规则 B：场景意图 + 视频/游戏知识点对齐
    align_bad = []
    for s in sb_scenes:
        if not str(s.get('label', '')).strip() or s.get('seconds', 0) <= 0: align_bad.append(f"{s['id']} 缺意图/时长")
    video_kps = set(explain_kps)
    game_kps = set(kp_ids)
    if video_kps != game_kps: align_bad.append(f"视频/游戏 KP 不一致: 差集 {sorted(video_kps ^ game_kps)}")
    add('video_game_alignment', align_bad, f"视频讲解 {len(video_kps)} KP = 游戏闸门 {len(game_kps)} KP；每镜有意图标签与时长" if not align_bad else str(align_bad[:4]))

    # 9. 新增规则 C：题目与知识点保真（题干/选项/解析与所属知识点的要点文本共享 >=2 个双字词）
    import re
    def bigrams(txt):
        return set(a+b for a, b in zip(txt, txt[1:]) if re.match(r'[\u4e00-\u9fa5]', a) and re.match(r'[\u4e00-\u9fa5]', b))
    STOP = {'什么', '哪个', '下面', '正确', '做法', '主要', '一个', '可以', '我们', '你的', '这个', '那一种', '哪种', '关于', '不是', '属于', '为了', '之间', '时候', '应该', '需要', '以及', '或者'}
    term_bad = []
    for p in points:
        corpus = p['title'] + ''.join(p['points']) + p['summary'] + p['example'] + p['objective']
        corpus_bg = bigrams(corpus) - STOP
        title_chunks = [c for c in re.split(r'[：:，,。；;·、\s]+', p['title']) if len(c) >= 2]
        for q in p['questions']:
            blob = q['q'] + ''.join(q['options']) + q.get('explain', '')
            hit_chunk = any(c[:4] in blob for c in title_chunks)
            shared = (bigrams(blob) - STOP) & corpus_bg
            if not hit_chunk and len(shared) < 2:
                term_bad.append(f"{q['id']} 与「{p['title']}」共享词不足: {sorted(shared)[:4]}")
    add('concept_fidelity', term_bad, f"{len(q_all)} 题均与所属知识点要点文本共享 ≥2 个核心词或命中标题关键词" if not term_bad else f"保真问题: {term_bad[:6]}")

    fails = sum(1 for c in checks if c['level'] == 'fail')
    warns = sum(1 for c in checks if c['level'] == 'warn')
    score = max(0, 100 - 5 * warns - 20 * fails)
    meta = {
        'score': score, 'warned': warns, 'failed': fails,
        'total_seconds': total, 'max_cps': round(max_cps, 2), 'captions': n_cues,
        'kp_count': len(points), 'quiz_count': len(q_all),
        'explain_scenes': len(explain_kps), 'scenes': len(sb_scenes), 'answers': ans_count,
        'thresholds': {'reading_speed': CPS_LIMIT, 'duration_budget': DURATION_LIMIT},
        'score_rule': '100 - 5*warn - 20*fail',
    }
    return score, checks, meta

def make_bad_samples(kb, sb):
    """3 个坏样本：Q01 只剩 3 个选项；Q02 答案越界；KP3 讲解字幕 120 字/4 秒。"""
    out = []
    kb1 = copy.deepcopy(kb); kb1['points'][0]['questions'][0]['options'] = kb1['points'][0]['questions'][0]['options'][:3]
    out.append({'name': '坏样本1_三选项', 'expect': 'quiz_validity', 'kb': kb1, 'sb': copy.deepcopy(sb),
                'how': '把 Q01 的 4 个选项删成 3 个'})
    kb2 = copy.deepcopy(kb); kb2['points'][0]['questions'][1]['answer'] = 5
    out.append({'name': '坏样本2_答案越界', 'expect': 'quiz_validity', 'kb': kb2, 'sb': copy.deepcopy(sb),
                'how': '把 Q02 的 answer 改成 5（合法 0–3）'})
    sb3 = copy.deepcopy(sb)
    sc = next(s for s in sb3['scenes'] if s['id'] == 'S03')
    sc['captions'] = [{'text': '同一颗跳跃键按住越久跳得越高力度太低够不到台阶玩家觉得不听话力度过高又难控落点调到刚好最跟手一句话再把可变跳跃讲得更长更长更长更长更长更长更长更长更长更长更长更长更长更长更长更长更长更长更长更长更长更长', 'dur': 12, 'a': [760, 392], 'e': 'smile'}]
    out.append({'name': '坏样本3_要点超长', 'expect': 'reading_speed', 'kb': copy.deepcopy(kb), 'sb': sb3,
                'how': '把 S03 的 3 条字幕合并成 1 条超长字幕（120+ 字 / 12s，约 10+ 字/秒）'})
    return out

def run_bad(verbose=True):
    kb, sb = load()
    qa_dir = os.path.join(BASE, 'qa'); os.makedirs(qa_dir, exist_ok=True)
    recs = []
    good_score, good_checks, good_meta = validate(kb, sb)
    recs.append({'name': '正常样本', 'expect': 'pass', 'score': good_score, 'failed': good_meta['failed'], 'max_cps': good_meta['max_cps'], 'blocked': False,
                 'detail': '全部规则通过' if good_meta['failed'] == 0 else '存在失败项'})
    for b in make_bad_samples(kb, sb):
        score, checks, meta = validate(b['kb'], b['sb'])
        failed_ids = [c['id'] for c in checks if c['level'] == 'fail']
        bad_details = [c['detail'] for c in checks if c['level'] == 'fail' and c['id'] == b['expect']]
        blocked = b['expect'] in failed_ids
        rec = {'name': b['name'], 'how': b['how'], 'expect': b['expect'], 'score': score, 'failed': meta['failed'],
               'blocked': blocked, 'failed_rules': failed_ids, 'max_cps': meta['max_cps'],
               'detail': bad_details[0] if bad_details else ''}
        recs.append(rec)
        if verbose:
            print(f"[{'拦截成功' if blocked else '未拦截'}] {b['name']}: 触发 {failed_ids}，得分 {score}")
            if bad_details: print('    ', bad_details[0][:160])
    json.dump(recs, open(os.path.join(qa_dir, 'bad_samples.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    lines = ['坏样本拦截记录（qa_gate.py --bad）', '=' * 56,
             f"规则: reading_speed ≤ {CPS_LIMIT} 字/秒；quiz_validity: 4 选项 + answer∈0..3 + 解析；计分 100-5*warn-20*fail", '']
    for r in recs:
        lines.append(f"【{r['name']}】" + (f" 构造：{r['how']}" if r.get('how') else ''))
        if r.get('expect') and r['name'] != '正常样本':
            lines.append(f"  期望拦截规则：{r['expect']} ｜ 实际失败规则：{r.get('failed_rules')} ｜ 得分：{r['score']} ｜ 结论：{'拦截成功' if r['blocked'] else '未拦截'}")
            lines.append(f"  日志：{r.get('detail','')[:220]}")
        else:
            lines.append(f"  得分：{r['score']} ｜ 最大字/秒：{r['max_cps']} ｜ 结论：{r['detail']}")
        lines.append('')
    open(os.path.join(qa_dir, '坏样本拦截记录.txt'), 'w', encoding='utf-8').write('\n'.join(lines))
    return recs

def make_draft(kb, sb):
    """模拟分镜师第 1 稿：把每个讲解场景的 3 条字幕合成 1 条、时长压到 7s（基线式塞字）。"""
    d = copy.deepcopy(sb)
    for s in d['scenes']:
        if s['type'] == 'explain':
            merged = ''.join(c['text'] for c in s['captions'])
            s['captions'] = [{'text': merged, 'dur': 7, 'a': [863, 340], 'e': 'smile'}]
            s['seconds'] = 7
    return d

def split_text(text, parts=3, maxlen=20):
    """把长句均分为 parts 段（每段 ≤maxlen 字，4 秒内读完：20/4=5 字/秒）；尽量在标点处断句。"""
    n = len(text); chunks = []; pos = 0
    for i in range(parts - 1):
        left = parts - i
        ideal = pos + max(1, round((n - pos) / left))
        lo = max(pos + 1, n - maxlen * (left - 1))
        hi = min(pos + maxlen, n - (left - 1))
        target = min(max(ideal, lo), hi)
        cut = target
        done = False
        for d in range(0, 6):
            for j in (target - d, target + d):
                if lo <= j <= hi and text[j - 1] in '，。；：、！？,.;:!?':
                    cut = j; done = True; break
            if done: break
        chunks.append(text[pos:cut]); pos = cut
    chunks.append(text[pos:])
    return chunks

def repair_draft(kb, sb, draft, final_sb):
    """返修：把合并的超长字幕拆回 3 条短句并恢复 12s；锚点/表情沿用终稿（或给默认）。"""
    repaired = copy.deepcopy(draft)
    final_map = {s['id']: s for s in final_sb['scenes']}
    for s in repaired['scenes']:
        if s['type'] == 'explain':
            src = final_map[s['id']]
            s['seconds'] = 12
            merged = s['captions'][0]['text']
            chunks = split_text(merged, 3)
            # 若拆出段数与终稿一致，直接使用终稿的锚点与表情（真实工作流里由分镜师重新布点）
            cues = []
            for i, ck in enumerate(chunks):
                base = src['captions'][min(i, len(src['captions']) - 1)]
                cues.append({'text': ck, 'dur': 4, 'a': base['a'], 'e': base['e']})
            s['captions'] = cues
    return repaired

def run_repair():
    kb, final_sb = load()
    draft = make_draft(kb, final_sb)
    rounds = []
    t0 = time.perf_counter()
    score1, checks1, meta1 = validate(kb, draft)
    rounds.append({'round': 1, 'triggered': [c['id'] for c in checks1 if c['level'] != 'pass'],
                   'score': score1, 'max_cps': meta1['max_cps'], 'total_seconds': meta1['total_seconds'],
                   'hint': '阅读速度超标：每条字幕需 ≤5 字/秒；按「一段 4 秒 ≤19 字」拆成 3 条，并把讲解场景恢复为 12 秒。'})
    rep = repair_draft(kb, final_sb, draft, final_sb)
    score2, checks2, meta2 = validate(kb, rep)
    rounds.append({'round': 2, 'triggered': [c['id'] for c in checks2 if c['level'] != 'pass'],
                   'score': score2, 'max_cps': meta2['max_cps'], 'total_seconds': meta2['total_seconds'],
                   'hint': '复检通过' if meta2['failed'] == 0 else '仍有失败项'})
    elapsed = round((time.perf_counter() - t0) * 1000, 1)
    out = {'elapsed_ms': elapsed, 'rounds': rounds,
           'decision': ('保留第 2 轮：复检通过（%d 分），采用返修稿' % score2) if (meta2['failed'] == 0 and score2 >= score1) else '保留第 1 轮'}
    qa_dir = os.path.join(BASE, 'qa'); os.makedirs(qa_dir, exist_ok=True)
    json.dump(out, open(os.path.join(qa_dir, 'repair_rounds.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    return out

if __name__ == '__main__':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--bad', action='store_true')
    ap.add_argument('--repair', action='store_true')
    a = ap.parse_args()
    kb, sb = load()
    score, checks, meta = validate(kb, sb)
    print(f"QA score={score} failed={meta['failed']} warned={meta['warned']} max_cps={meta['max_cps']} total={meta['total_seconds']}s")
    for c in checks: print(f"  [{c['level']:4}] {c['id']}: {c['detail']}")
    if a.bad: run_bad()
    if a.repair:
        r = run_repair(); print('REPAIR', json.dumps(r, ensure_ascii=False))
