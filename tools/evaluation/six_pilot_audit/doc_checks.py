"""Structural checks plus reviewed, source-bound documentation/public-text contracts.

An approved hash is a regression whitelist, not an English semantic leak detector.
Changes to chapter 6/7 or their implementation require explicit review of both.
"""
import hashlib
import importlib
import json
import re
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlsplit

from six_audit_artifacts import TASKS, LEVELS, digest, write, read

HEADINGS = ['类型','科学问题','仪器与工具','视角','题面','难度','通过要求','可比性说明']
GOLDEN = Path(__file__).with_name('reviewed_contracts.json')


def sections(text):
    parts = re.split(r'^## (.+)\n', text, flags=re.M)
    return dict(zip(parts[1::2], parts[2::2]))


def table(text):
    return [[v.strip() for v in line.strip().strip('|').split('|')]
            for line in text.splitlines() if line.startswith('|')]


def anchors(text):
    counts, result = {}, set()
    for title in re.findall(r'^#{1,6} (.+)$', text, re.M):
        title = re.sub(r'\[([^]]+)\]\([^)]+\)', r'\1', title)
        slug = re.sub(r'[^\w\-\s]', '', title.lower()).replace(' ', '-')
        count = counts.get(slug, 0); counts[slug] = count + 1
        result.add(slug + (f'-{count}' if count else ''))
    result.update(re.findall(r'(?:id|name)=["\']([^"\']+)["\']', text))
    return result


def check_links(path):
    rows = []
    for target in re.findall(r'\]\(([^)]+)\)', path.read_text(encoding='utf-8')):
        target = target.strip('<>')
        url = urlsplit(target)
        if url.scheme or url.netloc:
            continue
        dest = path.parent / unquote(url.path) if url.path else path
        anchor_ok = not url.fragment or (dest.is_file() and dest.suffix == '.md'
                    and unquote(url.fragment) in anchors(dest.read_text(encoding='utf-8')))
        rows.append(dict(file=str(path), target=target, exists=dest.exists(), anchor_valid=anchor_ok))
    return rows


def contract_entry(root, task, lab):
    from phybench.studio.catalog import TASKS as catalog
    contract = importlib.import_module(f'phybench.tasks.{task}.contract')
    card = sections((root/'src/phybench/tasks'/task/'README.md').read_text(encoding='utf-8'))
    public = dict(prompt=contract.TASK_PROMPT, tools=catalog[task].tools, help=lab.help())
    public_hash = hashlib.sha256(json.dumps(public,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    names = ('model.py','contract.py','prediction_contract.py','evidence.py','evaluator.py','robot_free.py')
    return dict(public_sha256=public_hash,
                reviewed_chapters={key:card[key].strip() for key in ('难度','通过要求')},
                implementation_sha256={name:digest(root/'src/phybench/tasks'/task/name) for name in names},
                shared_sha256={name:digest(root/name) for name in ('src/phybench/core/scoring.py',
                    'src/phybench/core/outcomes.py','src/phybench/core/prospective.py',
                    'src/phybench/core/evidence_outcomes.py','src/phybench/robot_free/evidence_receipts.py')})


def run(root, out):
    from phybench.tasks import BUILTIN_TASKS
    from phybench.studio.catalog import TASKS as catalog
    golden = read(GOLDEN)
    rows, files = [], []
    with tempfile.TemporaryDirectory() as tmp:
        for task in TASKS:
            folder=root/'src/phybench/tasks'/task
            api=importlib.import_module(f'phybench.tasks.{task}.robot_free')
            contract=importlib.import_module(f'phybench.tasks.{task}.contract')
            card=(folder/'README.md').read_text(encoding='utf-8'); parts=sections(card)
            labs=[api.create_lab(seed=7,difficulty=l,output_dir=Path(tmp)/task/l) for l in LEVELS]
            helps=[lab.help() for lab in labs]; numeric=set(helps[0]['observation']['tools'])
            visual={t['name']:t for t in catalog[task].tools}
            views=set(visual['observe']['parameters']['properties']['view']['enum'])
            tool_table=table(parts.get('仪器与工具','')); view_table=table(parts.get('视角',''))
            tool_names=[r[0].strip('`') for r in tool_table[2:]]
            view_names=[r[0].strip('`') for r in view_table[2:]]
            prompt='\n'.join(line[2:] for line in parts.get('题面','').splitlines() if line.startswith('> '))
            public=json.dumps(dict(prompt=catalog[task].task_prompt,tools=catalog[task].tools,help=helps),ensure_ascii=False)
            current=contract_entry(root,task,labs[0]); expected=golden['tasks'][task]
            checks=dict(registered=task in BUILTIN_TASKS.ids(),
                eight_chapters=re.findall(r'^## (.+)$',card,re.M)==HEADINGS,
                exact_prompt=prompt==contract.TASK_PROMPT==catalog[task].task_prompt,
                exact_tools=tool_table[:1]==[['工具','作用','数值轨返回','视觉轨返回']]
                    and len(tool_names)==len(numeric|set(visual)) and set(tool_names)==numeric|set(visual),
                exact_views=view_table[:1]==[['视角','拍摄对象','关键读数或现象','触发方式与观察限制']]
                    and len(view_names)==len(views) and set(view_names)==views,
                level_blind_help=helps[0]==helps[1]==helps[2],
                level_blind_setup=labs[0].public_setup()==labs[1].public_setup()==labs[2].public_setup(),
                english_and_no_levels=not re.search(r'[一-鿿]|\bL[123]\b',public),
                reviewed_public_whitelist=current['public_sha256']==expected['public_sha256'],
                reviewed_ranges_and_thresholds=current['reviewed_chapters']==expected['reviewed_chapters']
                    and current['implementation_sha256']==expected['implementation_sha256']
                    and current['shared_sha256']==expected['shared_sha256'],
                exact_prediction_guide=('> '+importlib.import_module(f'phybench.tasks.{task}.prediction_contract').PREDICTION_GUIDE)
                    in parts.get('通过要求',''))
            rows.append(dict(task=task,checks=checks))
            files.extend([folder/'README.md',folder/'configs/README.md',root/'assets'/task/'README.md'])
    files.extend(root/'docs'/f for f in ('README.md','experiment-spec.md','architecture.md',
                 'adding-an-experiment.md','outcome-protocol.md','six-experiment-prospective.md'))
    links=[row for file in files for row in check_links(file)]
    data=dict(tasks=rows,links=links,passed=all(all(r['checks'].values()) for r in rows)
              and all(r['exists'] and r['anchor_valid'] for r in links),
              limitation='English semantic isolation and chapter 6/7 numerical mapping were reviewed manually; '
              'exact public/source/chapter whitelists detect drift and require review, not automatic semantic proof.')
    write(out/'static.json',data)
    print('static',data['passed'],[r for r in rows if not all(r['checks'].values())],
          [r for r in links if not r['exists'] or not r['anchor_valid']],flush=True)
    return data['passed']
