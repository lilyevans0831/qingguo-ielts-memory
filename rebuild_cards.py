#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
重做「记忆点」切分与出题方向（只改 cards / q / groups，绝不动 blocks）。
原则：
  1) 原文里「英文词条行」与紧随的「含义/搭配/例句…」说明行合并为一个词条组，一组一张卡；
  2) 统一出英文、回忆中文（en2zh）：题面保留整组完整英文（含彩色标注词），中文释义与翻译遮住，
     揭晓后先给中文答案，再附完整彩色原文对照；
  3) 一个词的多条中文释义 / 例句集中在同一张卡的答案里，不再散成多张；
  4) q.rows 存整组每行的原始 segments，前端负责「英文显示 / 中文遮罩」与提取中文答案；
  5) blocks 数组长度、顺序、内容、分组、cards 全部保持不变 —— status / streak / edits 以 bi 为键，进度不错位。
用法：python3 rebuild_cards.py        （自动备份 memory_data.json）
"""
import json, re, shutil, os, collections, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'memory_data.json')
D = json.load(open(DATA, encoding='utf-8'))
B = D['blocks']
OLD_CARDS = list(D['cards'])

# ---------- 英文提取 ----------
CJK = re.compile(r'[\u4e00-\u9fff]')
EN_TOKEN = re.compile(r"[A-Za-z][A-Za-z\-'’]*(?:\s+[A-Za-z][A-Za-z\-'’]*)*")
STOP = {'a','an','the','to','of','in','on','for','and','or','as','is','are','be','with',
        'that','this','it','its','not','no','one','two','more','most','can','will','be',
        'do','does','did','have','has','had','by','at','from','into','than','then','so',
        'such','very','used','use','using','e','g','ie','eg','etc','adj','adv','v','n'}
SPLIT = re.compile(r'[：:；;，,。（(【\[]')

def clean_word(s):
    s = s.replace('`', '').strip(' .、-–—·/')
    s = re.sub(r'\s+', ' ', s)
    return s.strip()

def en_prompt(text):
    """题面英文：优先「第一个中文/冒号之前」的英文，否则取全文英文词组。"""
    t = text.replace('`', '')
    # 截到第一个中文字符或分隔符
    cut = len(t)
    for i, ch in enumerate(t):
        if CJK.match(ch) or ch in '：:；;，,。（(【[':
            cut = i
            break
    head_en = clean_word(t[:cut])
    cands = []
    if len(head_en) >= 2 and re.search(r'[A-Za-z]{2,}', head_en):
        cands = [head_en]
    else:
        for m in EN_TOKEN.finditer(t):
            w = clean_word(m.group(0))
            if len(w) < 3:
                continue
            low = w.lower()
            if low in STOP or low.split(' ')[0] in STOP and len(w.split(' ')) == 1:
                continue
            if w not in cands:
                cands.append(w)
    out = []
    total = 0
    for w in cands:
        if len(w) > 70:                       # 长英文观点句：截到词组边界，题面仍是英文
            w = w[:67].rsplit(' ', 1)[0] + '…'
        if total + len(w) > 78:
            break
        out.append(w)
        total += len(w) + 3
        if len(out) >= 3:
            break
    return out

# ---------- 附属行判定 ----------
SUB_PREFIX = re.compile(
    r'^\s*[-–—•]?\s*'
    r'(含义|释义|意思|搭配|常用搭配|固定搭配|例句|示例|例|词根分析|词根|词源|口语应用|'
    r'观点句示例|变化过程|名词引申|动词用法|形容词用法|用法|语法|注意|区分|辨析|对比|比较|'
    r'反义|近义|同义|派生|扩展|补充|说明|应用|语境|话题|常见|口语|写作|句子|'
    r'背景|特点|译文|多义词逻辑|义项|定义|概念|引申|场景|考点|逻辑|主题|'
    r'地上部分|地下根茎部分|常见搭配|相关表达|拓展|备注|提示)'
    r'\s*[:：]?'
)
# 纯中文翻译 / 补充行（括号句，允许尾部句号等标点）—— 应并进前一组，绝不单独出「只有中文」的卡
SUB_PURE = re.compile(r'^\s*[（(][\s\S]{0,110}[)）]\s*[。.，,；;！!？?]?\s*$')

def starts_zh(t):
    s = t.lstrip(' -–—•\t')
    return bool(s) and bool(CJK.match(s[0]))

def is_sub(b, head):
    t = text(b)
    prefix_ok = bool(SUB_PREFIX.match(t)) or bool(SUB_PURE.match(t))
    if prefix_ok:
        return True
    ht = text(head)
    # 长英文例句 / 观点句不是词条，不能吞掉后面一串不相干的词条行
    if not CJK.search(ht) and (len(ht.strip()) > 42 or ht.strip().endswith(('.', '。', '!', '?', '；'))):
        return False
    # 只有「中文说明行」才能并进前一组；以英文开头的行一律视为新词条
    if not starts_zh(t) or len(t) > 120:
        return False
    # 零散的纯中文短说明行，不该单独出一张卡
    if not re.search(r'[A-Za-z]', t) and len(t.strip()) <= 60:
        return True
    # head 是纯英文短行 或 中文提示行（无独立英文词条）时，后续中文说明并入
    if not CJK.search(ht):
        return True
    if not en_prompt(ht):
        return True
    return False

def text(b):
    return ''.join(x[0] for x in b['g'])

# ---------- 分组 ----------
CARD_Y = {'card'}
BOUND = {'part', 'topic', 'section', 'note'}
MAXLINES = 8         # 一组最多几行，防止把整个 section 吞成一张卡
groups = []          # [[bi,...], ...]
cur = []

def flush():
    global cur
    if cur:
        groups.append(cur)
        cur = []

for i, b in enumerate(B):
    if b['y'] in BOUND:
        flush()
        continue
    if b['y'] != 'card':
        flush()
        continue
    if not text(b).strip():
        continue
    if cur and len(cur) < MAXLINES and is_sub(b, B[cur[0]]):
        cur.append(i)
    else:
        flush()
        cur = [i]
flush()

# ---------- 生成 q / cards / groups ----------
GROUPS = {}
CARDS = []
qdist = collections.Counter()
zh_only = []
def has_en(g):
    return bool(re.search(r'[A-Za-z]{2,}', ''.join(x[0] for x in g)))

for g in groups:
    head = g[0]
    subs = g[1:]
    # 整组每行的原始彩色片段：题面按行渲染，英文（含彩色词）显示、中文遮住
    rows = [[[x[0], x[1]] for x in B[k]['g']] for k in g]
    pg = [[x[0], x[1]] for x in B[head]['g']]      # 兼容旧存档 / 编辑器 / 发音的兜底题面
    if any(has_en(r) for r in rows):
        hint = '读完整英文（彩色词是重点），回忆对应的中文释义与整句翻译。'
        if subs:
            hint += '（同组共 %d 行，答案一并给出）' % (len(subs) + 1)
        q = {'type': 'en2zh', 'rows': rows, 'pg': pg, 'hint': hint, 'src': head}
        qdist['en2zh'] += 1
    else:
        q = {'type': 'recall', 'pg': None, 'hint': '这条知识点，你记得吗？（凭印象自评即可）', 'src': head}
        qdist['recall'] += 1
        zh_only.append((head, text(B[head])[:50]))
    B[head]['q'] = q
    for bi in subs:
        B[bi]['q'] = {'type': 'sub', 'src': head}
    GROUPS[str(head)] = g
    CARDS.append(head)

# ---------- 写回 ----------
bak = DATA + '.before_rebuild_cards'
if not os.path.exists(bak):
    shutil.copy2(DATA, bak)
D['cards'] = CARDS
D['groups'] = GROUPS
D['meta']['card_groups'] = len(groups)
json.dump(D, open(DATA, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))

print('blocks 保持:', len(B), '（原 %d）' % len(D['blocks']))
print('cards: %d -> %d' % (len(OLD_CARDS), len(CARDS)))
print('词条组:', len(groups), '| 题型:', dict(qdist))
sz = collections.Counter(len(g) for g in groups)
print('每组行数分布:', dict(sorted(sz.items())))
print('无英文、退化为自评的卡片:', len(zh_only))
for x in zh_only[:12]:
    print('   ', x)

print('\n--- 抽样：截图里的几组 ---')
for key in ['Regress', 'Digress', 'Plum 的地道引申义', '集约化畜牧业', 'adjourn ', 'High water content']:
    for g in groups:
        if key in text(B[g[0]]):
            print('\n组 head=%d  共 %d 行' % (g[0], len(g)))
            qq = B[g[0]]['q']
            if qq.get('rows'):
                print('  题面（英文显示 / 中文遮住）:')
                for r in qq['rows']:
                    print('     |', ''.join(x[0] for x in r)[:160])
            else:
                print('  题面: (自评)')
            for bi in g:
                print('   -', text(B[bi])[:95].replace('\n', '|'))
            break
