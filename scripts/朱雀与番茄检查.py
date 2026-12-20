# -*- coding: utf-8 -*-
"""章节交付前自检（对应 00-写作规则 第27条 + 文风套路腔 + 破第四面墙检测）。
用法：python "<本Skill目录>/scripts/朱雀与番茄检查.py" 待确认/第010章-v2-候选.md
"""
import re
import sys
import io

DAYS = re.compile(r'第[一二三四五六七八九十]+天')
# 只有出现「第一天」这种清单式起点，或 400 字内挤了 3 个以上日期，才算清单
LIST_HEAD = re.compile(r'第[一二三]天[，,。]')
NOTES = ['待确认事项', '本章要点', '说明：', '（不属正文）']


def load(path):
    return io.open(path, encoding='utf-8').read()


def main(path):
    t = load(path)
    cn = re.findall(r'[\u4e00-\u9fff]', t)
    quotes = re.findall(r'[“"]([^”"]{1,400})[”"]', t)
    q_cn = re.findall(r'[\u4e00-\u9fff]', ''.join(quotes))
    paras = [p.strip() for p in t.split('\n') if p.strip()]
    short = [p for p in paras if re.fullmatch(r'“[^”]{1,12}”', p)]
    seps = t.count('\n---\n')
    days = DAYS.findall(t)
    dense = False
    if len(days) >= 3:
        pos = [m.start() for m in DAYS.finditer(t)]
        for i in range(len(pos) - 2):
            if pos[i + 2] - pos[i] < 400:
                dense = True
                break
    is_list = bool(LIST_HEAD.search(t)) or dense
    notes = [n for n in NOTES if n in t]

    # 回声检测：相邻问答，答句以问句末尾 2—4 字开头
    echoes = []
    for i in range(len(paras) - 1):
        a, b = paras[i], paras[i + 1]
        if not (a.startswith('“') and a.endswith('？”')):
            continue
        if not b.startswith('“'):
            continue
        q = a.strip('“”').rstrip('？')
        ans = b.strip('“”')
        for n in (4, 3, 2):
            if len(q) >= n and ans.startswith(q[-n:]):
                echoes.append((a, b))
                break

    words = len(cn)
    dia = 100.0 * len(q_cn) / words if words else 0
    sp = 100.0 * len(short) / len(paras) if paras else 0

    print('文件：', path)
    print('字数 %d｜对白 %.0f%%｜段数 %d｜短单句 %d（%.0f%%）｜分隔线 %d'
          % (words, dia, len(paras), len(short), sp, seps))
    print('日期出现 %d 处%s' % (len(days), '，成清单' if is_list else '，不算清单'))
    print('文档附注：', '有 ' + '、'.join(notes) if notes else '无')
    print('回声问答：%d 处' % len(echoes))
    for a, b in echoes:
        print('   ', a, '→', b)

    fail = []
    if seps > 1:
        fail.append('分隔线超过 1 条')
    limit = 30 if dia >= 40 else 25
    if sp >= limit:
        fail.append('短单句对白占比 %.0f%% ≥ %d%%' % (sp, limit))
    if echoes:
        fail.append('回声问答 %d 处' % len(echoes))
    if is_list:
        fail.append('日期成清单')
    if notes:
        fail.append('文档内有附注')
    if not (2000 <= words <= 4800):
        fail.append('字数 %d 超出 2000—4800' % words)
    if not (20 <= dia <= 50):
        fail.append('对白 %.0f%% 超出 20%%—50%%' % dia)

    # —— 番茄项 ——
    def cn_len(x):
        return len(re.findall(r'[\u4e00-\u9fff]', x))

    long_paras = [(i, cn_len(p0)) for i, p0 in enumerate(paras) if cn_len(p0) > 150]
    longest = max((cn_len(p0) for p0 in paras), default=0)

    head = ''.join(paras[:3])[:200]
    head_words = ['醒来', '起床', '洗漱', '洗脸', '用过饭', '吃了饭', '赶路', '天亮了']
    bad_head = [w for w in head_words if head in w or w in head]
    has_dialog = '“' in head
    action = re.search(r'[走站看推抬抓扔坐跪问说过拿捏按去回进出停靠躺提拽拉]', head)

    tail = paras[-2:] if len(paras) >= 2 else paras
    tail_text = ''.join(tail)
    tail_q = tail_text.rstrip().endswith('？') or tail_text.rstrip().endswith('?”') or tail_text.rstrip().endswith('？”')
    tail_sum = any(w in tail_text for w in ['这就是', '原来', '这才是', '他终于明白', '他忽然明白', '从此'])

    print('——')
    print('番茄项：')
    print('  最长段 %d 字｜超 150 字段数 %d' % (longest, len(long_paras)))
    print('  开篇 200 字：%s' % ('有对话' if has_dialog else ('有动作' if action else '既无对话也无动作')))
    if bad_head:
        print('  ✗ 疑似流水账开场（%s）' % '、'.join(bad_head))
    if tail_q:
        print('  ✗ 章末是问句（俗套反问）')
    if tail_sum:
        print('  ✗ 章末是总结句')

    if longest > 200:
        fail.append('有段落超过 200 字（手机阅读会糊成一片）')
    if len(long_paras) >= 5:
        fail.append('超 150 字的段落 %d 个，太密' % len(long_paras))
    if not has_dialog and not action:
        fail.append('开篇 200 字既无对话也无动作')
    if bad_head:
        fail.append('流水账开场')
    if tail_q:
        fail.append('章末问句')
    if tail_sum:
        fail.append('章末总结句')

    # —— 文风与玄幻套路腔检测 ——
    hard_cliches = [
        '大惊失色', '凶光毕露', '青白交加', '声色俱厉', '惊呼一声',
        '瞳孔骤缩', '有眼无珠', '谈不上怪罪', '丝毫不逊', '暴虐',
        '一字一顿', '沉声道', '冷声道', '厉声道', '淡淡道',
        '暗自冷笑', '杀意毕露', '不敢置信', '浑身一震'
    ]
    soft_cliches = [
        '骤然', '登时', '硬生生', '冷冽', '宛如', '瞬间', '猛地', '死死',
        '目瞪口呆', '惊魂未定', '神色复杂', '面色惨白', '倒吸一口凉气', '落针可闻'
    ]
    hard_hits = [f'{w}({t.count(w)})' for w in hard_cliches if t.count(w) > 0]
    soft_count = sum(t.count(w) for w in soft_cliches)
    soft_hits = [f'{w}({t.count(w)})' for w in soft_cliches if t.count(w) > 0]

    print('——')
    print('文风项：')
    print('  硬套路词：%d 类%s' % (len(hard_hits), '（' + '、'.join(hard_hits) + '）' if hard_hits else '（无）'))
    print('  高频软套路词：%d 次%s' % (soft_count, '（' + '、'.join(soft_hits) + '）' if soft_hits else '（无）'))
    if hard_hits:
        fail.append('含玄幻书面/话剧硬套路词：' + '、'.join(hard_hits))
    if soft_count >= 4:
        fail.append('高频软套路词过多（%d 次 ≥ 4）：%s' % (soft_count, '、'.join(soft_hits)))

    # —— 破第四面墙词汇检测（跳过首行章节标题） ——
    body_only = '\n'.join(t.splitlines()[1:])
    meta_words = ['第一卷', '第二卷', '第三卷', '第四卷', '几十章', '数十章', '上一章', '下一章', '本书']
    meta_hits = [w for w in meta_words if w in body_only]
    if meta_hits:
        fail.append('正文含破第四面墙词汇：' + '、'.join(meta_hits))

    print('——')
    if fail:
        print('不通过：')
        for f in fail:
            print('  ✗', f)
        raise SystemExit(1)
    else:
        print('通过')


if __name__ == '__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("chapter")
    try:
        main(parser.parse_args().chapter)
    except (OSError, UnicodeError) as exc:
        parser.error(str(exc))
