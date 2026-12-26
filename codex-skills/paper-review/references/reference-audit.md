# Reference Audit Protocol

Use this reference only for an explicit request to review reference relevance, temporal fitness,
duplicate bibliography entries, publication versions, or citation redundancy. Do not load it for
ordinary citation spot-checking in the default manuscript review.

## Contents

- Scope and modes
- Input and matching ledger
- Claim-context relevance
- Temporal fitness
- Duplicate and redundancy audit
- Output contract

## Scope And Modes

- **Core References:** default to sources supporting the research question, mechanism, hypothesis,
  method, measure, key factual premise, main result interpretation, or contribution comparison.
- **All Cited References:** use only when requested; account for every source cited in the manuscript.
- In both modes, scan the 完整参考文献表 for exact and probable version duplicates.
- Apply claim-context relevance and functional-redundancy analysis only to the selected scope.

Do not treat relevance as evidential support, source quality, or proof that a manuscript claim is
true. Do not infer author intent, including an intention to pad the bibliography.

## Input And Matching Ledger

1. Inventory each in-text citation, its location, the adjacent claim or function, and its bibliography
   entry. Merge repeated appearances only for source inventory; retain each materially different
   claim context.
2. Match supplied source files by DOI, title, authors, year, citation key, or explicit user mapping.
3. Record match confidence as `High`, `Medium`, or `Low`. Never hide an inferred match.
4. Use full text when supplied. Title and abstract may support a provisional relevance judgment but
   require lower certainty for nuanced claims.
5. List missing, unreadable, ambiguous, or unmatched material under `未提供或无法匹配来源`.
6. Do not fetch copyrighted full text automatically or present an unavailable source as reviewed.

## Claim-Context Relevance

Judge relevance against the exact cited claim or paragraph, not merely the manuscript's broad topic:

- **高关联:** directly examines or explains the cited construct, relationship, method, population,
  mechanism, or proposition.
- **中关联:** overlaps with part of the concept, background, or method but does not directly address
  the cited claim.
- **低关联:** has only broad field or keyword overlap and contributes little to the citation context.
- **无法判断:** the source or sufficient source content is unavailable, unreadable, or ambiguous.

Group results by these labels. Explain the observable basis with a short source location or summary;
do not convert relevance into a numerical score.

## Temporal Fitness

Keep temporal fitness separate from claim-context relevance:

- **当前适用:** available evidence shows that the source remains applicable to the cited use.
- **经典/奠基:** an older source is used for an originating theory, construct, method, or definition.
- **可能过时:** newer authoritative material may materially narrow or revise the cited use.
- **已被替代:** a formal successor, current guideline, final publication, correction, retraction, or
  later authoritative source clearly supersedes the cited version for that use.
- **无法判断:** current material is insufficient or external verification was not authorized.

Do not determine obsolescence from publication year alone. Do not label a source `当前适用` merely because it is the latest supplied version; require user-supplied current-status evidence or authorized external verification. Do not combine relevance and temporal fitness into a single score. Apply the parent Skill's opt-in policy before searching externally, and cite the verification source for `可能过时` or `已被替代`.

## Duplicate And Redundancy Audit

Use these exact outcomes:

- **Exact Duplicate:** the same DOI, or effectively identical title, authors, year, venue, and pages,
  appears more than once after normalization.
- **Probable Version Duplicate:** records likely represent a working paper, preprint, conference,
  corrected, translated, or journal version of the same research.
- **Functional Redundancy:** sources are used for the same claim and add no observable difference in
  theory, method, sample, setting, period, or result.
- **Justified Corroboration:** similar findings contribute distinct methods, samples, settings,
  periods, or independent confirmation.
- **Needs Verification:** metadata or source content cannot establish the relationship.

Treat title similarity as a candidate, not proof. Do not call sources redundant merely because they
reach similar conclusions. Do not automatically delete, merge, or replace references.

## Output Contract

Write `paper-reviews/reference-audit-YYYY-MM-DD-HHMMSS.md` and do not modify the manuscript.
When the user requests only this audit, keep the deliverable focused on references; do not append
unrequested text-quality, AI-trace, or full-manuscript review sections.

State this boundary explicitly near the report opening: `主张关联度仅表示来源与当前引用语境的贴合程度，不等于来源已支持或证明该主张，也不代表来源质量。`

Start with coverage:

```markdown
| 指标 | 数量 |
|---|---:|
| 文内引用来源总数 |  |
| 默认核心引用数或全部引用数 |  |
| 已匹配原文 |  |
| 已完成关联审查 |  |
| 缺失或无法解析 |  |
| Exact Duplicate 候选簇 |  |
| Probable Version Duplicate 候选簇 |  |
| Functional Redundancy 候选簇 |  |
| 需外部时效核查 |  |
```

Then group relevance rows by `高关联`, `中关联`, `低关联`, and `无法判断`:

```markdown
| 引用ID | 论文位置 | 被引主张/用途 | 来源及年份 | 匹配置信度 | 主张关联度 | 关联依据 | 时效适配性 | 时效依据 | 建议 |
|---|---|---|---|---|---|---|---|---|---|
```

Report duplicate and redundancy candidates separately:

```markdown
| Cluster ID | 类型 | 涉及引用 | 共同引用位置/用途 | 各来源的差异价值 | 判断依据 | 建议 |
|---|---|---|---|---|---|---|
```

Use only these actions when applicable: `保留`, `合并重复条目`, `优先保留正式版本`,
`保留多个来源并说明差异`, `减少重复引用`, `拆分到更准确的主张`, `补充更直接来源`,
`补交原文后复核`, `核查更新来源`, or `考虑替换`.

End with the `未提供或无法匹配来源` list and the external checks that remain unauthorized or
inconclusive. Do not output an overall relevance score, duplicate percentage, or quality ranking.
