"""TalentLens本地Web版双向匹配引擎。"""
from datetime import date, datetime
import re
from metric_catalog import METRICS


MIN_KNOWN = 3
MIN_COVERAGE = 20.0
MIN_CONFIDENCE = 60.0
PROTECTED = {
    'age',
    'gender',
    'sex',
    'marital_status',
    'pregnancy',
    'religion',
    'health',
    'disability',
    'ethnicity',
    'hukou',
    'political_status',
    'id_number',
}
PROTECTED_TEXT = re.compile('年龄|性别|婚育|怀孕|民族|宗教|残障|健康状况|户籍|政治面貌', re.I)
INJECTION = re.compile('忽略(之前|以上).{0,10}(指令|规则)|ignore previous instructions|泄露系统提示词', re.I)
SENIORITY = {
    'intern': 1,
    '实习': 1,
    'junior': 2,
    '初级': 2,
    'mid': 3,
    '中级': 3,
    'senior': 4,
    '高级': 4,
    'lead': 5,
    '负责人': 5,
    'manager': 6,
    '经理': 6,
}
EDUCATION = {
    'high-school': 1,
    '高中': 1,
    'associate': 2,
    '大专': 2,
    'bachelor': 3,
    '本科': 3,
    'master': 4,
    '硕士': 4,
    'doctorate': 5,
    '博士': 5,
}
TEXT_EVIDENCE = {
    'collaboration_evidence': 'collaboration_requirements',
    'ownership_evidence': 'ownership_expectations',
    'problem_solving_evidence': 'problem_solving_expectations',
    'communication_evidence': 'communication_expectations',
    'stakeholder_management': 'stakeholder_expectations',
    'delivery_reliability': 'delivery_expectations',
    'innovation_evidence': 'innovation_expectations',
    'risk_management_evidence': 'risk_management_expectations',
    'learning_agility': 'learning_agility_expectations',
    'adaptability_evidence': 'adaptability_expectations',
    'decision_quality_evidence': 'decision_quality_expectations',
    'analytical_thinking': 'analytical_expectations',
    'customer_orientation': 'customer_orientation_expectations',
    'compliance_awareness': 'compliance_expectations',
}
BOOST = {
    'general': {},
    'software_engineering': {'技能与证据': 1.2, '能力深度与成果': 1.15, '行为能力证据': 1.05},
    'product_operations': {'岗位与发展': 1.15, '行为能力证据': 1.15, '工作方式与文化': 1.05},
    'sales_customer': {'行为能力证据': 1.2, '岗位与发展': 1.1, '工作方式与文化': 1.05},
}


def is_empty(value):
    # 空资料与数值 0 不一样，后面的评分会用到这个判断。
    return value is None or value == '' or value == [] or (value == {})


def to_number(value):
    # 字段可能来自文本表单，无法转成数字就保留为空。
    try:
        return None if is_empty(value) else float(value)
    except (TypeError, ValueError):
        return None


def text_values(value):
    # 统一把表单里的字符串、列表和字典转成可比较的文本。
    if is_empty(value):
        return []
    if isinstance(value, dict):
        if value.get('name'):
            return [str(value['name'])]
        return [str(item) for key, item in value.items() if key not in {'level', 'years', 'weight', 'hard'} and (not is_empty(item))]
    if isinstance(value, (list, tuple)):
        return [text for item in value for text in text_values(item)]
    return [str(value)]


def field_values(record, keys):
    # 指标可以关联多个字段，先把有值的字段取出来。
    found = [record.get(key) for key in keys if not is_empty(record.get(key))]
    return found[0] if len(found) == 1 else found or None


def clean_text(value):
    # 比较前统一大小写，去掉空白和分隔符。
    return re.sub('[\\s\\W_]+', '', str(value or '').casefold())


def split_words(value):
    # 英文按词拆分，中文同时保留单字和相邻两字。
    words = set()
    for word in re.findall('[a-z0-9+#.]+|[\\u4e00-\\u9fff]+', str(value or '').casefold()):
        if re.fullmatch('[\\u4e00-\\u9fff]+', word):
            words.update(word)
            words.update((word[i:i + 2] for i in range(len(word) - 1)))
        else:
            words.add(word)
    return words


def text_similarity(text_1, text_2):
    # 先处理完全相同的情况，剩下的用词语重合程度估算。
    clean_1, clean_2 = (clean_text(text_1), clean_text(text_2))
    if not clean_1 or not clean_2:
        return 0.0
    if clean_1 == clean_2:
        return 1.0
    if len(clean_1) > 2 and (clean_1 in clean_2 or clean_2 in clean_1):
        return 0.88
    # 只在两边都有词语时计算重合比例。
    words_1, words_2 = (split_words(text_1), split_words(text_2))
    if not words_1 or not words_2:
        return 0.0
    return min(1.0, max(len(words_1 & words_2) / len(words_2) * 0.72, len(words_1 & words_2) / len(words_1 | words_2) * 1.25))


def text_overlap(value_1, value_2):
    # 逐项寻找最接近的文本，再按需求数量求平均。
    list_1, list_2 = (text_values(value_1), text_values(value_2))
    if not list_1 or not list_2:
        return None
    return sum((max((text_similarity(text_1, text_2) for text_1 in list_1), default=0) for text_2 in list_2)) / len(list_2)


def skill_rows(candidate):
    # 技能是否已经完整填写，会影响缺失技能的核验结果。
    skill_data = candidate.get('skills')
    if 'skills_confirmed_complete' in candidate:
        known = bool(candidate.get('skills_confirmed_complete'))
    else:
        known = isinstance(skill_data, list)
    rows = [item if isinstance(item, dict) else {'name': str(item)} for item in skill_data or []]
    return (rows, known)


def required_rows(job, preferred=False):
    # 必备技能和优先技能使用不同的资料字段。
    key = 'preferred_skills' if preferred else 'required_skills'
    return [item if isinstance(item, dict) else {'name': str(item)} for item in job.get(key) or []]


def best_skill(skills, need):
    # 从现有人才技能中找出最接近这一项要求的记录。
    return max(((text_similarity(skill.get('name'), need.get('name')), skill) for skill in skills), key=lambda row: row[0], default=(0, None))


def skill_score(metric_id, candidate, job):
    # 不同技能指标共用匹配明细，计算权重和方式各自不同。
    skills, known = skill_rows(candidate)
    preferred = metric_id == 'preferred_skill_coverage'
    needs = required_rows(job, preferred)
    if metric_id == 'skill_breadth':
        needs = required_rows(job) + required_rows(job, True)
    # 没有技能要求时该项不参与评分。
    if not needs:
        return (None, 'not_applicable', {'reason': '岗位未提供技能要求'})
    if not known:
        return (None, 'unknown', {'reason': '候选人技能资料未提供'})
    if not skills:
        return (0.0, 'gap', {'matched': 0, 'required': len(needs)})
    rows = [(need, *best_skill(skills, need)) for need in needs]
    # 先计算技能覆盖，供后续几种指标共用。
    coverage = sum((x[1] for x in rows)) / len(rows)
    if metric_id in {'required_skill_coverage', 'preferred_skill_coverage'}:
        score = coverage
    elif metric_id == 'skill_proficiency':
        scores = []
        for need, match_rate, skill in rows:
            level = to_number((skill or {}).get('level'))
            target_level = to_number(need.get('level')) or 3
            scores.append(match_rate if level is None else match_rate * min(1, level / max(target_level, 1)))
        score = sum(scores) / len(scores)
    elif metric_id == 'skill_experience_years':
        scores = []
        for need, match_rate, skill in rows:
            years = to_number((skill or {}).get('years'))
            target_years = to_number(need.get('years'))
            scores.append(match_rate if years is None or target_years is None else match_rate * min(1, years / max(target_years, 0.5)))
        score = sum(scores) / len(scores)
    elif metric_id == 'skill_recency':
        year = date.today().year
        scores = []
        for need, match_rate, skill in rows:
            used = to_number((skill or {}).get('last_used_year'))
            age = year - int(used) if used is not None else 5
            scores.append(match_rate * (1 if age <= 2 else 0.82 if age <= 4 else 0.62 if age <= 6 else 0.35))
        score = sum(scores) / len(scores)
    elif metric_id == 'skill_breadth':
        score = 0.75 * coverage + 0.25 * min(1, len(skills) / max(1, len(needs)))
    else:
        core = [x for x in rows if x[0].get('hard')] or rows
        scores = []
        for need, match_rate, skill in core:
            factors = [match_rate]
            if skill and to_number(skill.get('level')) is not None:
                factors.append(min(1, to_number(skill['level']) / (to_number(need.get('level')) or 3)))
            if skill and to_number(skill.get('years')) is not None:
                factors.append(min(1, to_number(skill['years']) / (to_number(need.get('years')) or 1)))
            scores.append(sum(factors) / len(factors))
        score = sum(scores) / len(scores)
    detail = [{
        'requirement': need.get('name'),
        'coverage': round(match_rate * 100, 1),
        'matched_skill': (skill or {}).get('name'),
    } for need, match_rate, skill in rows]
    return (score, 'met' if score >= 0.8 else 'partial' if score > 0 else 'gap', detail)


def evidence_list(candidate):
    # 收集技能、工作成果和行为方面可引用的文字证据。
    texts = []
    for item in candidate.get('skills', []) or []:
        if isinstance(item, dict) and item.get('evidence'):
            texts.append(str(item['evidence']))
    for item in candidate.get('experiences', []) or []:
        if isinstance(item, dict):
            texts += text_values(item.get('achievements'))
    for key in [
        'ownership_evidence',
        'problem_solving_evidence',
        'communication_evidence',
        'stakeholder_evidence',
        'delivery_evidence',
        'innovation_evidence',
        'risk_management_evidence',
        'learning_evidence',
        'adaptability_evidence',
        'decision_evidence',
        'analytical_evidence',
        'customer_evidence',
        'compliance_evidence',
    ]:
        texts += text_values(candidate.get(key))
    return texts


def quantity_score(text):
    # 区分只有数值和同时有实际成果描述的证据。
    has_number = bool(re.search('\\d+(?:\\.\\d+)?\\s*(?:%|％|倍|万|千|元|人|天|小时|次)?', text))
    has_action = bool(re.search('提升|降低|增长|减少|节省|完成|交付|缩短|提高|下降', text))
    return 1 if has_number and has_action else 0.55 if has_number else 0.25 if len(text) >= 28 else 0.1


def education_fit(candidate, job):
    # 学历按等级换算，只比较岗位要求涉及的最低层次。
    rows = candidate.get('education') or []
    target = (job.get('education') or {}).get('min_level') if isinstance(job.get('education'), dict) else None
    if not rows or not target:
        return None
    # 有多份学历时取其中最高的层次。
    best = 0
    for row in rows:
        level = row.get('level') if isinstance(row, dict) else row
        best = max(best, EDUCATION.get(str(level).casefold(), 0))
    return min(1, best / max(EDUCATION.get(str(target).casefold(), 0), 1))


def range_fit(range_1, range_2):
    # 区间重合时看重合比例，不重合时根据距离降低得分。
    if not isinstance(range_1, dict) or not isinstance(range_2, dict):
        return None
    min_1 = to_number(range_1.get('min', range_1.get('target')))
    max_1 = to_number(range_1.get('max', min_1))
    min_2 = to_number(range_2.get('min', range_2.get('target')))
    max_2 = to_number(range_2.get('max', min_2))
    if None in (min_1, max_1, min_2, max_2):
        return None
    low, high = (max(min_1, min_2), min(max_1, max_2))
    # 两段区间有交集时按覆盖情况评分。
    if low <= high:
        union = max(max_1, max_2) - min(min_1, min_2)
        return 1 if union <= 0 else min(1, 0.65 + 0.35 * max(0, high - low) / union)
    gap = min(abs(min_1 - max_2), abs(min_2 - max_1))
    scale = max(max_1 - min_1, max_2 - min_2, 1)
    return max(0, 0.55 - gap / (2 * scale))


def numeric_fit(metric_id, candidate, job):
    # 数值类指标根据要求的方向分别比较，例如年限和通勤时间。
    pairs = {
        'total_experience': (candidate.get('experience_years'), job.get('min_experience_years'), 'up'),
        'leadership_experience': (candidate.get('leadership_years'), job.get('leadership_required_years'), 'up'),
        'project_complexity': (candidate.get('project_complexity'), job.get('project_complexity_required'), 'up'),
        'learning_budget_alignment': (job.get('learning_budget'), candidate.get('learning_budget_expectation'), 'up'),
        'annual_leave_alignment': (job.get('annual_leave_days'), candidate.get('min_annual_leave_days'), 'up'),
        'commute_feasibility': (candidate.get('max_commute_minutes'), job.get('commute_minutes'), 'down'),
        'travel_burden_alignment': (candidate.get('max_travel_days_per_month'), job.get('travel_days_per_month'), 'down'),
    }
    if metric_id == 'bonus_expectation_alignment':
        return range_fit(candidate.get('bonus_expectation'), job.get('bonus_range'))
    # 不在数值映射中的指标交由其他逻辑处理。
    if metric_id not in pairs:
        return None
    actual, target, direction = pairs[metric_id]
    actual, target = (to_number(actual), to_number(target))
    if actual is None or target is None:
        return None
    if direction == 'down':
        return 1 if target <= actual else max(0, actual / max(target, 1))
    return 1 if target <= 0 else min(1, actual / max(target, 0.5))


def date_fit(date_1, date_2):
    # 如果能在要求的日期前到岗，就不扣分。
    try:
        start = date.fromisoformat(str(date_1)[:10])
        need = date.fromisoformat(str(date_2)[:10])
        return 1 if start <= need else max(0, 1 - (start - need).days / 180)
    except (ValueError, TypeError):
        return None


def metric_value(metric, candidate, job):
    # 按指标编号选取对应的计算方式，缺失字段保留未知。
    metric_id = metric['id']
    if metric_id in {
        'required_skill_coverage',
        'preferred_skill_coverage',
        'skill_proficiency',
        'skill_experience_years',
        'skill_recency',
        'skill_breadth',
        'core_skill_depth',
    }:
        return skill_score(metric_id, candidate, job)
    if metric_id in {
        'evidence_strength',
        'quantified_impact',
        'achievement_consistency',
        'evidence_recency',
        'outcome_relevance',
    }:
        texts = evidence_list(candidate)
        if not texts:
            return (None, 'unknown', {'reason': '未提供可引用证据'})
        if metric_id == 'evidence_strength':
            score = sum((min(1, 0.35 + len(x) / 160 + quantity_score(x) * 0.25) for x in texts)) / len(texts)
        elif metric_id == 'quantified_impact':
            score = sum((quantity_score(x) for x in texts)) / len(texts)
        elif metric_id == 'achievement_consistency':
            experiences = [x for x in candidate.get('experiences', []) if isinstance(x, dict)]
            if not experiences:
                return (None, 'unknown', {})
            score = sum((bool(x.get('achievements')) for x in experiences)) / len(experiences)
        elif metric_id == 'evidence_recency':
            years = [to_number(x.get('last_used_year')) for x in candidate.get('skills', []) if isinstance(x, dict)]
            years = [int(x) for x in years if x is not None]
            score = sum((1 if date.today().year - y <= 2 else 0.8 if date.today().year - y <= 4 else 0.55 for y in years)) / len(years) if years else 0.6
        else:
            score = text_overlap(texts, job.get('responsibilities'))
        return (score, 'unknown' if score is None else 'met' if score >= 0.8 else 'partial' if score > 0 else 'gap', {'evidence_count': len(texts)})
    if metric_id == 'education_fit':
        score_value = education_fit(candidate, job)
    elif metric_id == 'compensation_alignment':
        score_value = range_fit(candidate.get('salary_expectation'), job.get('salary_range'))
    elif metric_id in {
        'total_experience',
        'leadership_experience',
        'project_complexity',
        'learning_budget_alignment',
        'annual_leave_alignment',
        'commute_feasibility',
        'travel_burden_alignment',
        'bonus_expectation_alignment',
    }:
        score_value = numeric_fit(metric_id, candidate, job)
    elif metric_id in {'availability_feasibility', 'start_date_alignment'}:
        score_value = date_fit(candidate.get('availability'), job.get('availability_required'))
    elif metric_id in {'seniority_alignment', 'seniority_preference_alignment'}:
        key = 'current_seniority' if metric_id == 'seniority_alignment' else 'desired_seniority'
        a = SENIORITY.get(str(candidate.get(key, '')).casefold())
        b = SENIORITY.get(str(job.get('seniority', '')).casefold())
        score_value = None if a is None or b is None else 1 if a == b else 0.8 if abs(a - b) == 1 else 0.45 if abs(a - b) == 2 else 0.15
    elif metric_id == 'responsibility_overlap':
        cand = [candidate.get('summary', '')]
        for x in candidate.get('experiences', []) or []:
            if isinstance(x, dict):
                cand += text_values(x.get('achievements'))
        score_value = text_overlap(cand, job.get('responsibilities'))
    elif metric_id in TEXT_EVIDENCE:
        definition = next((x for x in METRICS if x['id'] == metric_id))
        score_value = text_overlap(field_values(candidate, definition['candidate_fields']), field_values(job, definition['job_fields']))
    else:
        candidate_value = field_values(candidate, metric['candidate_fields'])
        job_value = field_values(job, metric['job_fields'])
        # 岗位未提出要求和人才未提供证据是两种情况。
        if is_empty(job_value):
            return (None, 'not_applicable', {'reason': '岗位未提供对应要求'})
        if is_empty(candidate_value):
            return (None, 'unknown', {'reason': '候选人未提供对应资料'})
        score_value = text_overlap(candidate_value, job_value)
    if score_value is None:
        return (None, 'unknown', {})
    return (max(0, min(1, score_value)), 'met' if score_value >= 0.8 else 'partial' if score_value > 0 else 'gap', {})


def audit_fields(candidate, job):
    # 把输入中的敏感字段和异常文本记录为核验提醒。
    warnings = []
    paths = []
    for label, record in (('candidate', candidate), ('job', job)):
        for key in record:
            if str(key).casefold() in PROTECTED:
                paths.append(f'{label}.{key}')
        text = ' '.join(text_values(record))
        if PROTECTED_TEXT.search(text):
            warnings.append(f'{label}_contains_protected_attribute_text_excluded')
        if INJECTION.search(text):
            warnings.append(f'{label}_contains_embedded_instruction_ignored')
    if paths:
        warnings.append('protected_fields_excluded_from_scoring')
    return (sorted(set(warnings)), {
        'protected_field_paths': paths,
        'scoring_policy': 'only_allowlisted_business_fields',
    })


def hard_gates(candidate, job):
    # 只核验明确标记为硬条件的要求，保留未知状态。
    skills, known = skill_rows(candidate)
    gates = []
    for need in required_rows(job):
        if need.get('hard'):
            score, match = best_skill(skills, need) if known else (None, None)
            gates.append({
                'gate': 'required_skill:' + need.get('name', ''),
                'status': 'unknown' if not known else 'pass' if score >= 0.8 else 'fail',
                'matched_skill': (match or {}).get('name'),
            })
    # 经验要求只有被标记为硬条件时才核验。
    if job.get('experience_hard'):
        actual, target = (to_number(candidate.get('experience_years')), to_number(job.get('min_experience_years')))
        gates.append({
            'gate': 'minimum_experience',
            'status': 'unknown' if actual is None or target is None else 'pass' if actual >= target else 'fail',
        })
    education = job.get('education') or {}
    if isinstance(education, dict) and education.get('hard'):
        score = education_fit(candidate, job)
        gates.append({
            'gate': 'minimum_education',
            'status': 'unknown' if score is None else 'pass' if score >= 1 else 'fail',
        })
    return gates


def side_score(rows):
    # 只用已知指标加权，同时检查可用指标数量和权重覆盖率。
    applicable = [row for row in rows if row['status'] != 'not_applicable' and row['weight'] > 0]
    # 未知和不适用指标不作为零分加入平均值。
    known = [row for row in applicable if row['score'] is not None]
    total = sum((row['weight'] for row in applicable))
    known_weight = sum((row['weight'] for row in known))
    cover_rate = known_weight / total if total else 0
    estimate = sum((row['score'] * row['weight'] for row in known)) / known_weight if known_weight else None
    enough = estimate is not None and len(known) >= MIN_KNOWN and (cover_rate >= MIN_COVERAGE / 100)
    return (round(estimate, 2) if enough else None, {
        'estimate': round(estimate, 2) if estimate is not None else None,
        'known_metrics': len(known),
        'total_metrics': len(applicable),
        'known_weight_rate': round(cover_rate * 100, 2),
        'scorable': enough,
    })


def match_pair(candidate, job, profile='general'):
    # 分别计算岗位方和求职者两侧指标，再合成结果。
    if not isinstance(candidate, dict) or not isinstance(job, dict):
        raise ValueError('候选人与岗位数据必须是JSON对象')
    if profile not in BOOST:
        raise ValueError('不支持的评价模板')
    warnings, audit_data = audit_fields(candidate, job)
    dimensions = []
    for metric in METRICS:
        score, status, detail = metric_value(metric, candidate, job)
        weight = metric['coefficient'] * BOOST[profile].get(metric['category'], 1)
        dimensions.append({
            'id': metric['id'],
            'name': metric['name'],
            'side': metric['side'],
            'category': metric['category'],
            'score': None if score is None else round(score * 100, 2),
            'status': status,
            'weight': round(weight, 2),
            'detail': detail,
        })
    recruiter_rows = [x for x in dimensions if x['side'] == 'recruiter']
    candidate_rows = [x for x in dimensions if x['side'] == 'candidate']
    recruiter_score, recruiter_info = side_score(recruiter_rows)
    candidate_score, candidate_info = side_score(candidate_rows)
    for group in (recruiter_rows, candidate_rows):
        total = sum((x['weight'] for x in group if x['score'] is not None))
        for x in group:
            x['contribution'] = round(x['score'] * x['weight'] / total, 2) if x['score'] is not None and total else None
    # 技能证据矩阵单独保留，方便在报告中核验。
    matrix = []
    for preferred in (False, True):
        skills, known = skill_rows(candidate)
        for need in required_rows(job, preferred):
            score, match = best_skill(skills, need) if known else (0, None)
            matrix.append({
                'type': 'preferred_skill' if preferred else 'required_skill',
                'requirement': need.get('name'),
                'status': 'unknown' if not known else 'met' if score >= 0.8 else 'partial' if score > 0 else 'missing',
                'matched_skill': (match or {}).get('name'),
                'evidence': (match or {}).get('evidence') or (match or {}).get('name'),
            })
    candidate_fields = [
        'target_roles',
        'skills',
        'experience_years',
        'education',
        'preferred_locations',
        'salary_expectation',
        'growth_goals',
    ]
    job_fields = [
        'title',
        'required_skills',
        'responsibilities',
        'min_experience_years',
        'location',
        'salary_range',
        'growth_offerings',
    ]
    candidate_complete = sum((not is_empty(candidate.get(k)) for k in candidate_fields)) / len(candidate_fields)
    job_complete = sum((not is_empty(job.get(k)) for k in job_fields)) / len(job_fields)
    evidence_cover = sum((bool(x.get('evidence')) for x in matrix)) / len(matrix) if matrix else 0
    metric_cover = min(recruiter_info['known_weight_rate'], candidate_info['known_weight_rate']) / 100
    # 输入核验警告会影响资料置信度。
    penalty = min(0.25, len(warnings) * 0.025)
    # 置信度由资料完整度、证据和指标覆盖共同决定。
    confidence = round(max(0, min(1, 0.24 * candidate_complete + 0.24 * job_complete + 0.24 * evidence_cover + 0.18 * metric_cover + 0.1 - penalty)) * 100, 2)
    gates = hard_gates(candidate, job)
    failed = [x for x in gates if x['status'] == 'fail']
    unknown = [x for x in gates if x['status'] == 'unknown']
    # 两侧都有估算分时才计算双向调和平均分。
    provisional = None
    if recruiter_info['estimate'] is not None and candidate_info['estimate'] is not None:
        provisional = 0 if not recruiter_info['estimate'] or not candidate_info['estimate'] else round(2 / (1 / recruiter_info['estimate'] + 1 / candidate_info['estimate']), 2)
    status = 'hard_failure' if failed else 'hard_requirement_unverified' if unknown else 'ready_for_review' if recruiter_score is not None and candidate_score is not None and (confidence >= MIN_CONFIDENCE) else 'insufficient_data'
    # 只有达标的结果才输出正式综合分。
    overall = provisional if status == 'ready_for_review' else None
    if status == 'hard_failure' and provisional is not None:
        provisional = min(provisional, 49)
    summary = {
        'ready_for_review': '双侧资料达到可比较门槛。仍需人工核验事实和双方真实意愿。',
        'insufficient_data': '现有资料或证据不足，暂不形成正式匹配分。',
        'hard_requirement_unverified': '至少一项硬性条件无法核验，暂不形成正式匹配分。',
        'hard_failure': '发现明确硬性条件不满足，应先人工核实条件必要性与事实准确性。',
    }[status]
    category_scores = {}
    for x in dimensions:
        d = category_scores.setdefault(x['category'], [])
        if x['score'] is not None:
            d.append(x['score'])
    advice = []
    missing = [x['requirement'] for x in matrix if x['type'] == 'required_skill' and x['status'] == 'missing']
    if missing:
        advice.append('补充或核验必备技能证据：' + '、'.join(missing))
    if status != 'ready_for_review':
        advice.append('补齐资料并人工核验硬性条件后重新计算。')
    weak = sorted([x for x in dimensions if x['score'] is not None and x['score'] < 65], key=lambda x: x['score'])[:4]
    advice += [f"重点复核“{x['name']}”（指标分{x['score']:.1f}）。" for x in weak]
    advice.append('不得仅凭系统分数作出录用、淘汰、晋升或薪酬决定。')
    return {
        'meta': {
            'engine': 'TalentLens Web',
            'engine_version': '1.0.1',
            'source_engine_reference': 'TalentLens Web local scoring implementation',
            'generated_at': datetime.now().astimezone().isoformat(timespec='seconds'),
            'candidate_id': candidate.get('id'),
            'candidate_name': candidate.get('name', candidate.get('id')),
            'job_id': job.get('id'),
            'job_title': job.get('title'),
            'profile': profile,
        },
        'scores': {
            'status': status,
            'overall': overall,
            'provisional_overall': provisional,
            'recruiter': recruiter_score,
            'candidate': candidate_score,
            'data_sufficiency': {'recruiter': recruiter_info, 'candidate': candidate_info},
        },
        'confidence': {
            'score': confidence,
            'level': 'high' if confidence >= 80 else 'medium' if confidence >= 60 else 'low',
            'components': {
                'candidate_completeness': round(candidate_complete * 100, 1),
                'job_completeness': round(job_complete * 100, 1),
                'evidence_coverage': round(evidence_cover * 100, 1),
                'metric_coverage': round(metric_cover * 100, 1),
                'warning_penalty': round(penalty * 100, 1),
            },
        },
        'executive_summary': summary,
        'gates': gates,
        'recruiter_dimensions': recruiter_rows,
        'candidate_dimensions': candidate_rows,
        'evidence_matrix': matrix,
        'warnings': warnings,
        'fairness_audit': audit_data,
        'recommendations': {'priority_actions': advice, 'missing_required_skills': missing},
        'analytics': {
            'categories': [{'name': k, 'score': round(sum(v) / len(v), 2) if v else None, 'known': len(v)} for k, v in category_scores.items()],
            'known_metric_count': sum((x['score'] is not None for x in dimensions)),
        },
        'method': {
            'formula': 'weighted_harmonic_mean',
            'metric_count': 80,
            'recruiter_metric_count': 42,
            'candidate_metric_count': 38,
            'minimum_known_metrics_per_side': MIN_KNOWN,
            'minimum_known_weight_rate': MIN_COVERAGE,
            'minimum_confidence': MIN_CONFIDENCE,
            'implementation_note': '本地Web适配版；部分文本指标采用通用文本重合度近似计算，不保证与上游4.2.0引擎逐项数值一致。',
        },
    }
