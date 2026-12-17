"""TalentLens 80项指标目录：岗位方42项、求职者38项。"""
RAW = [
    ('required_skill_coverage', '必备技能覆盖', 'skills', 'required_skills'),
    ('preferred_skill_coverage', '优先技能覆盖', 'skills', 'preferred_skills'),
    ('skill_proficiency', '技能熟练程度', 'skills', 'required_skills'),
    ('skill_experience_years', '技能实践年限', 'skills', 'required_skills'),
    ('skill_recency', '技能使用新鲜度', 'skills', 'required_skills'),
    ('evidence_strength', '能力证据强度', 'skills|experiences', ''),
    ('quantified_impact', '量化成果表现', 'skills|experiences', ''),
    ('responsibility_overlap', '岗位职责重合度', 'summary|experiences', 'responsibilities'),
    ('total_experience', '总体工作经验', 'experience_years', 'min_experience_years'),
    ('industry_experience', '行业经验匹配', 'industry_experience|industries', 'industries'),
    ('seniority_alignment', '职级匹配', 'current_seniority', 'seniority'),
    ('project_complexity', '项目复杂度匹配', 'project_complexity', 'project_complexity_required'),
    ('education_fit', '教育背景匹配', 'education', 'education'),
    ('certification_fit', '资格证书匹配', 'certifications', 'certifications'),
    ('language_fit', '语言能力匹配', 'languages', 'languages'),
    ('leadership_experience', '团队领导经验', 'leadership_years', 'leadership_required_years'),
    ('collaboration_evidence', '协作能力证据', 'collaboration_evidence', 'collaboration_requirements'),
    ('location_feasibility', '工作地点可行性', 'preferred_locations', 'location'),
    ('work_mode_feasibility', '办公方式可行性', 'preferred_work_modes', 'work_modes'),
    ('employment_type_feasibility', '用工类型可行性', 'employment_types', 'employment_type'),
    ('availability_feasibility', '到岗时间可行性', 'availability', 'availability_required'),
    ('skill_breadth', '技能覆盖广度', 'skills', 'required_skills|preferred_skills'),
    ('core_skill_depth', '核心技能深度', 'skills', 'required_skills'),
    ('transferable_skill_readiness', '可迁移技能准备度', 'transferable_skills', 'transferable_skill_requirements'),
    ('toolchain_compatibility', '工具链兼容性', 'toolchains', 'toolchains'),
    ('domain_knowledge', '领域知识匹配', 'domain_knowledge', 'domain_knowledge'),
    ('achievement_consistency', '成果连续性', 'experiences', ''),
    ('evidence_recency', '证据时效性', 'skills|experiences', ''),
    ('outcome_relevance', '成果相关性', 'experiences|skills', 'responsibilities'),
    ('ownership_evidence', '责任担当证据', 'ownership_evidence', 'ownership_expectations'),
    ('problem_solving_evidence', '问题解决证据', 'problem_solving_evidence', 'problem_solving_expectations'),
    ('communication_evidence', '沟通表达证据', 'communication_evidence', 'communication_expectations'),
    ('stakeholder_management', '相关方管理证据', 'stakeholder_evidence', 'stakeholder_expectations'),
    ('delivery_reliability', '交付可靠性证据', 'delivery_evidence', 'delivery_expectations'),
    ('innovation_evidence', '创新实践证据', 'innovation_evidence', 'innovation_expectations'),
    ('risk_management_evidence', '风险管理证据', 'risk_management_evidence', 'risk_management_expectations'),
    ('learning_agility', '学习敏捷性证据', 'learning_evidence', 'learning_agility_expectations'),
    ('adaptability_evidence', '适应变化证据', 'adaptability_evidence', 'adaptability_expectations'),
    ('decision_quality_evidence', '决策质量证据', 'decision_evidence', 'decision_quality_expectations'),
    ('analytical_thinking', '分析思维证据', 'analytical_evidence', 'analytical_expectations'),
    ('customer_orientation', '客户导向证据', 'customer_evidence', 'customer_orientation_expectations'),
    ('compliance_awareness', '合规意识证据', 'compliance_evidence', 'compliance_expectations'),
    ('target_role_alignment', '目标岗位匹配', 'target_roles', 'title'),
    ('growth_goal_alignment', '成长目标匹配', 'growth_goals', 'growth_offerings'),
    ('learning_opportunity_alignment', '学习机会匹配', 'learning_goals', 'learning_offerings'),
    ('compensation_alignment', '薪酬区间匹配', 'salary_expectation', 'salary_range'),
    ('location_preference_alignment', '地点偏好匹配', 'preferred_locations', 'location'),
    ('work_mode_preference_alignment', '办公偏好匹配', 'preferred_work_modes', 'work_modes'),
    ('employment_type_preference', '雇佣类型偏好', 'employment_types', 'employment_type'),
    ('start_date_alignment', '入职日期匹配', 'availability', 'availability_required'),
    ('values_alignment', '价值观匹配', 'values', 'values'),
    ('industry_interest_alignment', '行业兴趣匹配', 'industry_interests', 'industries'),
    ('seniority_preference_alignment', '期望职级匹配', 'desired_seniority', 'seniority'),
    ('workload_preference_alignment', '工作负荷偏好', 'preferred_workload', 'workload'),
    ('travel_preference_alignment', '出差偏好匹配', 'travel_preference', 'travel_requirement'),
    ('team_culture_alignment', '团队文化匹配', 'team_culture_preferences', 'team_culture'),
    ('role_stability_alignment', '岗位稳定性偏好', 'role_stability_preference', 'role_stability'),
    ('benefits_alignment', '福利偏好匹配', 'benefit_preferences', 'benefits'),
    ('manager_style_alignment', '管理风格匹配', 'manager_style_preferences', 'manager_style'),
    ('career_path_alignment', '职业路径匹配', 'career_path_goals', 'career_paths'),
    ('role_mission_alignment', '岗位使命匹配', 'role_mission_preferences', 'role_mission'),
    ('daily_task_interest', '日常任务兴趣', 'daily_task_interests', 'daily_tasks'),
    ('autonomy_preference_alignment', '自主权偏好', 'autonomy_preference', 'autonomy_level'),
    ('feedback_frequency_alignment', '反馈频率偏好', 'feedback_frequency_preference', 'feedback_frequency'),
    ('collaboration_style_alignment', '协作方式偏好', 'collaboration_style_preferences', 'collaboration_style'),
    ('decision_style_alignment', '决策方式偏好', 'decision_style_preferences', 'decision_style'),
    ('pace_preference_alignment', '工作节奏偏好', 'pace_preference', 'pace'),
    ('innovation_environment_alignment', '创新环境偏好', 'innovation_environment_preferences', 'innovation_environment'),
    ('learning_budget_alignment', '学习预算匹配', 'learning_budget_expectation', 'learning_budget'),
    ('mentorship_access_alignment', '导师资源匹配', 'mentorship_preferences', 'mentorship'),
    ('promotion_clarity_alignment', '晋升透明度偏好', 'promotion_clarity_preference', 'promotion_clarity'),
    ('compensation_structure_alignment', '薪酬结构偏好', 'compensation_structure_preferences', 'compensation_structure'),
    ('bonus_expectation_alignment', '奖金预期匹配', 'bonus_expectation', 'bonus_range'),
    ('annual_leave_alignment', '年假天数匹配', 'min_annual_leave_days', 'annual_leave_days'),
    ('schedule_flexibility_alignment', '时间弹性偏好', 'schedule_flexibility_preferences', 'schedule_flexibility'),
    ('commute_feasibility', '通勤时间可行性', 'max_commute_minutes', 'commute_minutes'),
    ('travel_burden_alignment', '出差负担匹配', 'max_travel_days_per_month', 'travel_days_per_month'),
    ('job_security_alignment', '工作稳定性匹配', 'job_security_preference', 'job_security'),
    ('purpose_alignment', '工作意义偏好', 'purpose_preferences', 'purpose'),
    ('psychological_safety_alignment', '心理安全感匹配', 'psychological_safety_preferences', 'psychological_safety'),
]


def category(i):
    # 前 42 项为岗位方指标，后 38 项按求职者方向分类。
    if i < 7:
        return '技能与证据'
    if i < 16:
        return '经验与资质'
    if i < 21:
        return '岗位条件'
    if i < 29:
        return '能力深度与成果'
    if i < 42:
        return '行为能力证据'
    if i < 53:
        return '岗位与发展'
    if i < 68:
        return '工作方式与文化'
    return '薪酬福利与稳定性'
METRICS = [{
    'id': r[0],
    'name': r[1],
    'side': 'recruiter' if i < 42 else 'candidate',
    'side_label': '岗位方视角' if i < 42 else '求职者视角',
    'category': category(i),
    'candidate_fields': r[2].split('|') if r[2] else [],
    'job_fields': r[3].split('|') if r[3] else [],
    'coefficient': 1.0,
    'missing_policy': 'exclude',
} for i, r in enumerate(RAW)]
