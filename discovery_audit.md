# Discovery algorithm audit — handy check

Scope: all 28 trace/table pairs in `traces/` and `tables_out/`. This is a manual,
evidence-based audit by an LLM, not a ground-truth benchmark.

## Problem definition

The extraction model's task is to **discover and extract every repetitive
structure on a rendered page into a table**. A repetitive structure is a group
of sibling (or otherwise repeated) subtrees that share a structural signature —
the same tag/class/shape — and represent a collection of homogeneous items:
product cards, list rows, menu entries, footer link columns, filter options,
pricing plans, real `<table>` rows, and so on.

For each such group the model must:

1. identify the group and its boundary — one conceptual collection, neither
   several groups merged into one nor one group split into pieces;
2. choose the row unit (one item) and the column unit (one field per item);
3. emit one table per conceptual group, with rows/columns in the correct
   orientation and all visible items included.

The model is judged only on how well it performs this extraction. Whether a
structure is "useful" to a downstream consumer (navigation, footer, filters,
etc.) is explicitly out of scope — those are valid extraction targets.

## Method and limits

- **Metric 1 (table recall)** was judged by reading the folded trace DOM and listing
  repeated table-like structures that are visible in the captured state.
- **Metrics 2–6** were judged directly from each extracted table's dimensions,
  column labels, and sample values.
- **Ground truth is the LLM's own check, not a human-annotated corpus.** Metrics
  2–6 are verified directly against the extracted table content (dimensions,
  column labels, sample values), so they are comparatively reliable. Metric 1
  (table recall) depends on the LLM enumerating every repetitive structure in
  the trace DOM by hand, which is the most error-prone step: the LLM can miss
  groups, over-count, or disagree on what counts as one conceptual group. Treat
  the recall figure as the widest-uncertainty number in this report.
- Only the six requested metrics plus one overall extraction-quality summary are
  reported. Table usefulness and table type are not judged.
- Row recall uses repeated items visible in the captured DOM. It does not include
  paginated, lazy-loaded, or unloaded items.
- "Split" means one conceptual repeated-item group is emitted as more than one
  table. "Merge" means more than one conceptual group is emitted as one table.
- **Purity is judged per column, not per table.** A column is pure when every
  non-empty cell is a valid instance of that column's context (a price column
  contains prices, a title column contains titles, a URL column contains URLs,
  a filter-label column contains filter labels). A column is impure when cells
  from different contexts are mixed into it (for example, badge labels and
  prices in one column, or link slots from unrelated footer groups). Sparse or
  low-coverage columns are not automatically impure if their cells still fit
  the column context.

## Executive summary

The model is strong at stable repeated sibling groups, and weak at two things:
real HTML tables and wide navigation/footer groups.

- **Table recall (table level):** 255 extracted tables out of 322 expected table
  groups, so **79.2%**. The main misses are the real `<table>` elements in `ifb`
  and `seo`. The 8 error/empty pages are excluded.
- **Transposition:** 39 of 255 tables have rows and columns swapped (15.3%).
  Almost all are mega-menus, footers, or filter panels flattened into very wide
  tables.
- **Column purity (column-context view):** 38 of 255 tables contain at least one
  column whose cells do not fit that column's context (14.9%); the other
  **217 tables have no impure column (85.1%)**. Menus, footers, and merged
  filter panels dominate the 38 impure tables.
- **Splitting:** 12 conceptual groups are emitted as multiple tables. The worst
  cases are footer/filter systems split into 6–15 outputs.
- **Over-merging:** 39 conceptual groups are merged into one table. This is the
  main cause of both transposition and impurity.
- **Row recall:** repeated grids are reliable (digikala 20/20, divar 27/27,
  jobinja 20/20, jobvision 30/30, komodaa 18/18, torob 26/26). Gaps appear in
  pricing groups, article blocks, hero sections, and SEO link lists.

**Overall quality result:** the algorithm is usable on stable repeated structures,
but not yet reliable as a general table extractor. The highest-value fixes are
real-HTML-table detection, better handling of wide menu/footer groups, and
avoiding column flattening of multi-group containers.

### Model quality scorecard

| Requested metric | Result | Reading |
|---|---|---|
| 1 Table recall | 255 / 322 = 79.2% | Table-level recall, all table types |
| 2 Transposition | 39 of 255 tables | Mostly mega-menus, footers, filter panels |
| 3 Column purity | 38 impure / 217 clean tables | Mostly merged multi-group containers |
| 4 Splitting | 12 conceptual groups | Footer/filter systems split into 6–15 outputs |
| 5 Over-merging | 39 conceptual groups | Main driver of transposition and impurity |
| 6 Row recall | Repeated grids 100%; several partial groups | Pricing, article, hero, and SEO gaps |
| Overall extraction quality | 88.0% | Mean of the six normalized metrics, all table types |

## Overall extraction quality (all table types)

Every extracted table counts equally. Navigation, menus, footers, product cards,
pricing, filters and news are all valid extraction targets. The model is judged
only on extraction quality, not on whether a table is useful to a downstream user.

Normalized components:

| Component | Score | Calculation |
|---|---:|---|
| 1 Table recall | 79.2% | 255 extracted / 322 expected table groups |
| 2 Orientation | 84.7% | 1 − 39/255 transposed |
| 3 Purity | 85.1% | 1 − 38/255 with an impure column |
| 4 Split | 95.3% | 1 − 12/255 split groups |
| 5 Merge | 84.7% | 1 − 39/255 merged groups |
| 6 Row recall | 99.0% | capped average over 222 measurable tables |
| **Overall extraction quality** | **88.0%** | mean of the six components |

Geometric mean of the same six components is **87.7%**.

For extraction-only precision/recall, without any usefulness or type filter:

- **Extraction recall:** **79.2%** — 255 extracted tables out of 322 expected
  table groups.
- **Structural precision:** **81.6%** (208/255 tables) — tables with no
  transposition, no impure column, and complete row recall.

These figures are derived from this manual audit, not from a ground-truth corpus.

## Aggregate

| Site | Tables | 1 Table recall | 2 Transposed | 3 Impure | 4 Split groups | 5 Merged groups | 6 Row recall |
|---|---:|---|---:|---:|---:|---:|---|
| alibaba | 14 | Pass | 1 | 1 | 1 | 1 | 1 table short |
| amar | 15 | Partial | 5 | 5 | 1 | 5 | pass |
| digikala | 7 | Pass | 0 | 0 | 0 | 0 | pass |
| divar | 16 | Partial | 2 | 3 | 1 | 2 | 2 tables short |
| flytoday | 12 | Pass | 1 | 1 | 0 | 1 | pass |
| hostiran | 6 | Pass | 1 | 1 | 0 | 1 | pass |
| ifb | 22 | **Fail** | 4 | 4 | 1 | 4 | 11+ tables missing |
| iranserver | 26 | Partial | 3 | 3 | 1 | 3 | 1 table short |
| jobinja | 15 | Partial | 2 | 2 | 1 | 2 | 1 table short |
| jobvision | 7 | Partial | 1 | 1 | 0 | 1 | pass |
| komodaa | 3 | Pass | 0 | 0 | 0 | 0 | pass |
| limoo-host | 19 | Partial | 3 | 3 | 2 | 3 | 2 tables short |
| mizbanfa | 20 | Partial | 6 | 4 | 2 | 4 | pass |
| seo | 2 | **Fail** | 0 | 0 | 0 | 0 | many tables missing |
| sheypoor | 3 | Pass | 1 | 1 | 0 | 1 | pass |
| snapp | 17 | Partial | 1 | 1 | 1 | 3 | 1 table short |
| tapsi | 6 | Pass | 1 | 1 | 0 | 1 | pass |
| technolife | 24 | Partial | 2 | 2 | 0 | 2 | 1 table short |
| torob | 2 | Partial | 0 | 0 | 0 | 0 | pass |
| tse | 19 | Partial | 5 | 5 | 1 | 5 | 1 table missing |

Totals: 255 extracted tables from 20 table-bearing sites. Table-level recall is
255 / 322 = 79.2%. The 8 error/empty pages are excluded.
39 tables are transposed, 38 have at least one impure column, 12 conceptual groups are split,
and 39 conceptual groups are over-merged.

Excluded from all site-level calculations: `basalam`, `cbi`, `emalls`, `esam`,
`fidibo`, `meghdadit`, `mobile140`, `parspack` (403/404/rejected pages with 0
tables). They remain documented below but do not affect any percentage.

### Missing table groups used for recall

| Site | Missing groups | Reason |
|---|---:|---|
| ifb | 17 | 15 `tableContainer` tables + 2 `tbody` tables |
| seo | 34 | 6+13+4+3+4+4 HTML tables |
| iranserver | 2 | 4 feature boxes + 4 counter statistics |
| limoo-host | 1 | second 4-plan pricing group |
| snapp | 1 | 2 hero sections |
| tse | 1 | 5-row stock-status table |
| jobinja | 1 | 32-option province select |
| jobvision | 2 | 32-option province select + 10-question FAQ |
| torob | 8 | brand/storage/RAM/screen/battery/network/SIM/ROM facets |
| **Total** | **67** | |

### Per-site percentages

| Site | Tables | Transposed % | Impure % | Split groups | Merged groups | Row recall |
|---|---:|---:|---:|---:|---:|---|
| alibaba | 14 | 7.1% | 7.1% | 1 | 1 | 1 table short |
| amar | 15 | 33.3% | 33.3% | 1 | 5 | pass |
| digikala | 7 | 0.0% | 0.0% | 0 | 0 | pass |
| divar | 16 | 12.5% | 18.8% | 1 | 2 | 2 tables short |
| flytoday | 12 | 8.3% | 8.3% | 0 | 1 | pass |
| hostiran | 6 | 16.7% | 16.7% | 0 | 1 | pass |
| ifb | 22 | 18.2% | 18.2% | 1 | 4 | 11+ tables missing |
| iranserver | 26 | 11.5% | 11.5% | 1 | 3 | 1 table short |
| jobinja | 15 | 13.3% | 13.3% | 1 | 2 | 1 table short |
| jobvision | 7 | 14.3% | 14.3% | 0 | 1 | pass |
| komodaa | 3 | 0.0% | 0.0% | 0 | 0 | pass |
| limoo-host | 19 | 15.8% | 15.8% | 2 | 3 | 2 tables short |
| mizbanfa | 20 | 30.0% | 20.0% | 2 | 4 | pass |
| seo | 2 | 0.0% | 0.0% | 0 | 0 | many tables missing |
| sheypoor | 3 | 33.3% | 33.3% | 0 | 1 | pass |
| snapp | 17 | 5.9% | 5.9% | 1 | 3 | 1 table short |
| tapsi | 6 | 16.7% | 16.7% | 0 | 1 | pass |
| technolife | 24 | 8.3% | 8.3% | 0 | 2 | 1 table short |
| torob | 2 | 0.0% | 0.0% | 0 | 0 | pass |
| tse | 19 | 26.3% | 26.3% | 1 | 5 | 1 table missing |
| **Overall** | **255** | **15.3%** | **14.9%** | **12** | **39** | mixed |

---

## Why the remaining tables are not extracted well

This section explains the observed failures. It is based on the extracted
outputs and the documented discovery flow (shape clustering, column clustering,
bottom-up assembly, covered marking, and dedupe).

| Problem | Observed symptom | Likely extraction cause | Affected examples |
|---|---|---|---|
| Missed real HTML tables | `ifb` and `seo` traces contain many `<table>`/`tbody`/`tr` blocks, but only a few are emitted | HTML table rows have heterogeneous cell shapes; `th`/`td` rows may not form a stable sibling signature, and the `tableContainer` wrapper can hide the real row unit | ifb, seo |
| Missed repeated groups | Some card, pricing, facet, or FAQ groups are absent | `min_rows`/`min_cols` thresholds, weak shape similarity, or a parent that is marked covered by an ancestor table | iranserver, limoo-host, snapp, torob, jobvision |
| Transposition | Wide tables such as 3×132, 4×49, 5×40, 6×74 | The algorithm clusters at an ancestor level and treats each child column/group as a row, then flattens nested values into many columns | alibaba T2, amar T1–T5, ifb T1/T3/T5/T6, iranserver T1–T3, tse T1–T5, technolife T1 |
| Impure columns | One column contains values from different contexts, e.g. several footer groups or filter groups | Column clustering by path similarity merges slots that share tag/class but belong to different conceptual groups; the same path is reused across groups | amar T1–T5, divar T2/T3, ifb T1/T3/T5/T6, mizbanfa T1/T2/T4/T5, tse T1–T5 |
| Splitting | One footer/filter/header system becomes 6–15 tables | Tables are emitted per node bottom-up; one conceptual group spanning several parents or class variants is not merged across parents | amar footer, divar filter panel, ifb menu, jobinja filter sidebar, limoo-host header/footer, tse mega menu |
| Over-merging | Several distinct groups become one table | A shared ancestor passes the row-similarity test, so unrelated child groups are treated as one row cluster | alibaba T2, amar T1/T2, ifb T1/T3/T5/T6, iranserver T1–T3, snapp T1/T4, tse T1–T5 |
| Row recall gaps | A card/pricing/hero group has fewer rows than the trace | Duplicate slides, lazy-loaded items, rows with different classes, or coverage thresholds exclude some items | divar T3/T9, limoo-host T3/T4, snapp T1, technolife T14, iranserver T21 |
| Duplicate rows | Some carousels emit more rows than distinct items | Cloned slider slides are counted as separate rows | technolife T3–T13, tse T6 |

The common root cause is that discovery is driven by **structural similarity of
sibling subtrees**. That works well for stable card grids, but it does not
separate conceptual groups that share a parent, and it does not treat HTML
`table`/`tbody`/`tr` structures as a first-class row unit.

---

## alibaba (14 tables)

Trace: `https://www.alibaba.ir/`, 974 records. Homepage; no product/data table.
All repeated groups visible in the trace were emitted: FAQ 7, footer lists 6/5/4,
slider 18, footer links 15, logos 6, badges 3, app links 5.

**1 — Table recall: Pass.** No repeated table group is missing. Navigation,
footer, FAQ, and promotional groups are all valid extraction targets.

| T | Dims | 2 Transpose | 3 Purity | 4 Split | 5 Merge | 6 Row recall |
|---|---|---|---|---|---|---|
| 1 | 9×6 | No | Pass: each cell fits its column context | No | No | 9/10 |
| 2 | 3×10 | **Yes** | **Impure**: 3 footer groups flattened | No | **Yes**: 3 footer columns | 3/3 columns |
| 3 | 7×4 | No | Pass: constant `img.alt` still fits its context | No | No | 7/7 |
| 4–14 | 18×2 … 3×2 | No | Pass | No | No | 100% |

**4 — Split:** footer is emitted as T2 + T9 + T12 + T13 (4 outputs for one footer).
**5 — Merge:** T2 merges three footer columns into one 3×10 table.

## amar (15 tables)

Trace: `https://amar.org.ir/`, 63 records. Main groups: inflation cards 6,
news 6, news images 3, footer/menu lists 4/5/7.

**1 — Table recall: Partial.** All populated groups are present; several empty
`div.row` groups (text length 0) are correctly absent. The primary menu and footer
are present but heavily flattened.

| T | Dims | 2 Transpose | 3 Purity | 4 Split | 5 Merge | 6 Row recall |
|---|---|---|---|---|---|---|
| 1 | 6×42 | **Yes** | **Impure**: 6 menu groups | No | **Yes** | 6/6 |
| 2 | 3×15 | **Yes** | **Impure**: 3 footer columns | No | **Yes** | 3/3 |
| 3 | 4×14 | **Yes** | **Impure**: 4 menu groups | No | **Yes** | 4/4 |
| 4 | 3×10 | **Yes** | **Impure**: 3 menu groups | No | **Yes** | 3/3 |
| 5 | 3×9 | **Yes** | **Impure**: 3 menu groups | No | **Yes** | 3/3 |
| 6 | 6×4 | No | Pass | No | No | 6/6 |
| 7 | 6×3 | No | Pass | No | No | 6/6 |
| 8 | 6×3 | No | Pass | No | No | 6/6 |
| 9 | 3×4 | No | Pass | No | No | 3/3 |
| 10 | 4×3 | No | Pass | No | No | 4/4 |
| 11 | 7×2 | No | Pass | No | No | 7/7 |
| 12 | 12×2 | No | Pass: all cells are accessibility-control labels | No | No | n/a |
| 13 | 5×2 | No | Pass | No | No | 5/5 |
| 14 | 4×2 | No | Pass | No | No | 4/4 |
| 15 | 3×2 | No | Pass | No | No | 3/3 |

**4 — Split:** one footer/menu system is emitted as T2, T3, T4, T5, T10, T11,
T13, T14 (8 outputs).

## basalam (0 tables)

Trace: 403 Forbidden page, 6 DOM nodes. **Excluded from calculation:** error page,
no tables. Metrics 1–6: not applicable.

## cbi (0 tables)

Trace: request-rejected page, 7 DOM nodes. **Excluded from calculation:** error
page, no tables. Metrics 1–6: not applicable.

## digikala (7 tables)

Trace: `https://www.digikala.com/search/?q=mobile`, 185 records. Product grid has
20 `data-testid="product-card"` cards; carousel 4; filter list 11; footer 6/5;
nav 5; app links 3.

**1 — Table recall: Pass.** The 20 product cards are fully captured by T1
(20/20). Sort tabs and footer logos are also repeated groups.

| T | Dims | 2 Transpose | 3 Purity | 4 Split | 5 Merge | 6 Row recall |
|---|---|---|---|---|---|---|
| 1 | 20×11 | No | Pass: each slot column keeps its own context | No | No | 20/20 |
| 2 | 4×7 | No | Pass | No | No | 4/4 |
| 3 | 11×2 | No | Pass: one label column and one value column | No | No | 11/11 |
| 4 | 6×2 | No | Pass | No | No | 6/6 |
| 5 | 5×2 | No | Pass | No | No | 5/5 |
| 6 | 5×2 | No | Pass | No | No | 5/5 |
| 7 | 3×2 | No | Pass | No | No | 3/3 |

## divar (16 tables)

Trace: `https://divar.ir/s/tehran/mobile-phones`, 639 records. Product grid has
27 cards (9 containers × 3); filter controls 11/11/11/4/3; SEO link chunks 3×38;
chips 10; nav 5/4; badges 3.

**1 — Table recall: Partial.** All major groups are emitted, but the three SEO
link chunks (38 links each) are reduced to 3×7 in T3, so most SEO links are not
represented as rows/columns.

| T | Dims | 2 Transpose | 3 Purity | 4 Split | 5 Merge | 6 Row recall |
|---|---|---|---|---|---|---|
| 1 | 27×12 | No | Pass: each repeated slot keeps its own context | No | No | 27/27 |
| 2 | 6×24 | **Yes** | **Impure**: many filter groups | No | **Yes** | n/a |
| 3 | 3×7 | **Yes** | **Impure**: link slots from 3 chunks | No | **Yes** | 7/38 per chunk |
| 4 | 5×3 | No | Pass | No | No | 5/5 |
| 5 | 11×2 | No | Pass | No | No | 11/11 |
| 6 | 11×2 | No | Pass | No | No | 11/11 |
| 7 | 11×2 | No | Pass | No | No | 11/11 |
| 8 | 10×2 | No | Pass | No | No | 10/10 |
| 9 | 8×2 | No | Pass | No | No | 8/17 |
| 10 | 3×3 | No | Pass | No | No | 3/3 |
| 11 | 5×2 | No | Pass | No | No | 5/5 |
| 12 | 4×2 | No | Pass | No | No | 4/4 |
| 13 | 4×2 | No | Pass | No | No | 4/4 |
| 14 | 3×2 | No | Pass | No | No | 3/3 |
| 15 | 3×2 | No | Pass | No | No | 3/3 |
| 16 | 3×2 | No | **Impure**: instructions + UI labels | No | No | 3/3 |

**4 — Split:** the filter panel is emitted as T2 plus T5, T6, T7, T13, T15
(6 outputs for one panel).
**5 — Merge:** T2 merges many filter groups; T3 merges three SEO chunks.

## emalls (0 tables)

Trace: 404 page. **Excluded from calculation:** error page, no tables.
Metrics 1–6: not applicable.

## esam (0 tables)

Trace: 404 page. **Excluded from calculation:** error page, no tables.
Metrics 1–6: not applicable.

## fidibo (0 tables)

Trace: 403 Access Denied page. **Excluded from calculation:** error page, no
tables. Metrics 1–6: not applicable.

## flytoday (12 tables)

Trace: `https://www.flytoday.ir/`, 232 records. Hotel cards 9 and 19, flight
cards 5, service cards 7, SEO links 18, promos 3, payment logos 6, FAQ 5,
social 5, bottom links 3.

**1 — Table recall: Pass.** All repeated groups are emitted. Tab buttons and
footer columns are valid extraction targets too.

| T | Dims | 2 Transpose | 3 Purity | 4 Split | 5 Merge | 6 Row recall |
|---|---|---|---|---|---|---|
| 1 | 3×21 | **Yes** | **Impure**: 3 footer columns | No | **Yes** | 3/3 columns |
| 2 | 9×10 | No | Pass: duplicate href columns are still URL columns | No | No | 9/9 |
| 3 | 19×6 | No | Pass: duplicate href columns are still URL columns | No | No | 19/19 |
| 4 | 5×7 | No | Pass | No | No | 5/5 |
| 5 | 7×5 | No | Pass | No | No | 7/7 |
| 6 | 18×3 | No | Pass: empty third column is sparse, not mixed | No | No | 18/18 |
| 7 | 3×4 | No | Pass | No | No | 3/3 |
| 8 | 4×3 | No | Pass: link, description, and title columns are separate | No | No | 4/4 |
| 9 | 6×2 | No | Pass: constant `alt` still fits its context | No | No | 6/6 |
| 10 | 5×2 | No | Pass | No | No | 5/5 |
| 11 | 5×2 | No | Pass | No | No | 5/5 |
| 12 | 3×2 | No | Pass | No | No | 3/3 |

## hostiran (6 tables)

Trace: `https://hostiran.net/hosting`, 3932 records. Mega menu 4 columns,
footer/menu lists 10/8/8/6, pricing toggle 3.

**1 — Table recall: Pass.** All populated groups are emitted; the 9-item top
navbar is also a repeated group.

| T | Dims | 2 Transpose | 3 Purity | 4 Split | 5 Merge | 6 Row recall |
|---|---|---|---|---|---|---|
| 1 | 4×34 | **Yes** | **Impure**: 4 mega-menu columns | No | **Yes** | 4/4 columns |
| 2 | 10×2 | No | Pass | No | No | 10/10 |
| 3 | 8×2 | No | Pass | No | No | 8/8 |
| 4 | 8×2 | No | Pass | No | No | 8/8 |
| 5 | 6×2 | No | Pass | No | No | 6/6 |
| 6 | 3×2 | No | Pass | No | No | 3/3 |

## ifb (22 tables)

Trace: `https://www.ifb.ir/`, 479 records. The trace contains several real HTML
tables: 5-row news table, 5-row announcement table, 5-row symbol table with
6 cells per row, and `div.tableContainer` with 11 table blocks of 10 headers and
data rows.

**1 — Table recall: Fail.** Only T8 (5-row news table) and T11 (3-row summary
table) correspond to real tables. At least 11 `tableContainer` tables and 2–3
additional `tbody` tables are missing. The extractor preferred menus and sliders.

| T | Dims | 2 Transpose | 3 Purity | 4 Split | 5 Merge | 6 Row recall |
|---|---|---|---|---|---|---|
| 1 | 5×40 | **Yes** | **Impure**: 5 menu columns | No | **Yes** | 5/5 columns |
| 2 | 6×9 | No | Pass: slider, image, and loading fields are separate columns | No | No | 6/6 |
| 3 | 5×9 | **Yes** | **Impure**: 5 menu groups | No | **Yes** | 5/5 |
| 4 | 6×6 | No | Pass: slider, image, and text fields are separate columns | No | No | 6/6 |
| 5 | 12×4 | **Yes** | **Impure**: 12 menu items flattened | No | **Yes** | 12/12 |
| 6 | 13×3 | **Yes** | **Impure**: 13 menu items flattened | No | **Yes** | 13/13 |
| 7 | 15×2 | No | Pass | No | No | 15/15 |
| 8 | 5×3 | No | Pass | No | No | 5/5 |
| 9 | 10×2 | No | Pass | No | No | 10/10 |
| 10 | 9×2 | No | Pass | No | No | 9/9 |
| 11 | 3×3 | No | Pass | No | No | 3/3 |
| 12–22 | 6×2 … 3×2 | No | Pass | No | No | 100% |

**4 — Split:** one menu system is emitted as T1, T3, T5, T6, T7, T9, T10,
T12–T22 (≈15 outputs).
**6 — Row recall:** missing real tables have 0 rows extracted; T8 and T11 are
complete.

## iranserver (26 tables)

Trace: `https://www.iranserver.com/hosting/`, 239 records. Pricing panes 6 and 3,
comparison table 8 rows, customer logos 25/16/11, testimonials 4, blog cards 3,
FAQ 11, feature boxes 4, counter stats 4.

**1 — Table recall: Partial.** Pricing, comparison, testimonials, FAQ and most
logos are present. Missing: the 4 feature boxes (`content-14__box-item`), the
4 counter statistics, and 3 of 11 customer logos (T21 has 8).

| T | Dims | 2 Transpose | 3 Purity | 4 Split | 5 Merge | 6 Row recall |
|---|---|---|---|---|---|---|
| 1 | 6×45 | **Yes** | **Impure**: 6 menu groups | No | **Yes** | 6/6 |
| 2 | 5×39 | **Yes** | **Impure**: 5 footer columns | No | **Yes** | 5/5 |
| 3 | 5×34 | **Yes** | **Impure**: 5 accordion groups | No | **Yes** | 5/5 |
| 4 | 6×11 | No | Pass | No | No | 6/6 |
| 5 | 3×12 | No | Pass | No | No | 3/3 |
| 6 | 9×4 | No | Pass | No | No | 9/9 |
| 7 | 8×4 | No | Pass | No | No | 8/8 |
| 8 | 12×3 | No | Pass | No | No | 12/12 |
| 9 | 25×2 | No | Pass | No | No | 25/25 |
| 10 | 10×3 | No | Pass | No | No | 10/10 |
| 11 | 9×3 | No | Pass | No | No | 9/9 |
| 12 | 5×4 | No | Pass | No | No | 5/5 |
| 13 | 4×5 | No | Pass: repeated image slots keep their own context | No | No | 4/4 |
| 14 | 8×3 | No | Pass | No | No | 8/8 |
| 15 | 8×3 | No | Pass | No | No | 8/8 |
| 16 | 16×2 | No | Pass | No | No | 16/16 |
| 17 | 7×3 | No | Pass | No | No | 7/7 |
| 18 | 3×5 | No | Pass | No | No | 3/3 |
| 19 | 6×3 | No | Pass | No | No | 6/6 |
| 20 | 11×2 | No | Pass | No | No | 11/11 |
| 21 | 8×2 | No | Pass | No | No | 8/11 |
| 22 | 3×3 | No | Pass | No | No | 3/3 |
| 23 | 5×2 | No | Pass | No | No | 5/5 |
| 24 | 3×2 | No | Pass | No | No | 3/3 |
| 25 | 3×2 | No | Pass | No | No | 3/3 |
| 26 | 3×2 | No | Pass | No | No | 3/3 |

**4 — Split:** menus are emitted as 14 separate tables; the two pricing panes are
split into T4 and T5.

## jobinja (15 tables)

Trace: `https://jobinja.ir/jobs`, 1 record. Job list has 20 cards (4 + 16);
filter lists 15/48/32/4/4/15; footer 3 columns; pagination 10; social 4.

**1 — Table recall: Partial.** The 20 job cards are complete (T2 20/20). Filter
lists are present, but the 32-option province select is not emitted as its own
table and the 4-group filter sidebar is flattened into T1.

| T | Dims | 2 Transpose | 3 Purity | 4 Split | 5 Merge | 6 Row recall |
|---|---|---|---|---|---|---|
| 1 | 6×74 | **Yes** | **Impure**: 4+ filter groups | No | **Yes** | n/a |
| 2 | 20×19 | No | Pass: repeated title/date slots keep their own context | No | No | 20/20 |
| 3 | 3×14 | **Yes** | **Impure**: 3 footer columns | No | **Yes** | 3/3 |
| 4 | 49×2 | No | Pass | No | No | 49/49 |
| 5 | 48×2 | No | Pass | No | No | 48/48 |
| 6 | 31×2 | No | Pass | No | No | 31/32 |
| 7 | 15×2 | No | Pass | No | No | 15/15 |
| 8 | 15×2 | No | Pass | No | No | 15/15 |
| 9 | 10×2 | No | Pass | No | No | 10/10 |
| 10 | 4×3 | No | Pass | No | No | 4/4 |
| 11 | 4×2 | No | Pass | No | No | 4/4 |
| 12 | 4×2 | No | Pass | No | No | 4/4 |
| 13 | 3×2 | No | Pass | No | No | 3/3 |
| 14 | 3×2 | No | Pass | No | No | 3/3 |
| 15 | 3×2 | No | Pass | No | No | 3/3 |

**4 — Split:** the filter sidebar is emitted as T1 plus T4–T8, T11, T12, T15
(9 outputs).

## jobvision (7 tables)

Trace: `https://jobvision.ir/jobs`, 5060 records. Job cards 30; province options
32; FAQ questions 10; footer 3 columns; menus 5/4/3.

**1 — Table recall: Partial.** The 30 job cards are complete (T1 30/30). Missing:
the 32 province options and the 10-question FAQ list (T3 contains only 3).

| T | Dims | 2 Transpose | 3 Purity | 4 Split | 5 Merge | 6 Row recall |
|---|---|---|---|---|---|---|
| 1 | 30×20 | No | Pass: repeated title/company slots keep their own context | No | No | 30/30 |
| 2 | 3×30 | **Yes** | **Impure**: 3 footer columns | No | **Yes** | 3/3 |
| 3 | 3×3 | No | Pass | No | No | 3/3 |
| 4 | 5×2 | No | Pass | No | No | 5/5 |
| 5 | 4×2 | No | Pass | No | No | 4/4 |
| 6 | 3×2 | No | Pass | No | No | 3/3 |
| 7 | 3×2 | No | Pass | No | No | 3/3 |

## komodaa (3 tables)

Trace: `https://www.komodaa.com/search?q=clothes`, 41 records. Product grid has
18 cards; links 3; pagination 3.

**1 — Table recall: Pass.** The 18 product cards are complete (T1 18/18).
Sort tabs are also repeated groups.

| T | Dims | 2 Transpose | 3 Purity | 4 Split | 5 Merge | 6 Row recall |
|---|---|---|---|---|---|---|
| 1 | 18×8 | No | Pass | No | No | 18/18 |
| 2 | 3×2 | No | Pass | No | No | 3/3 |
| 3 | 3×2 | No | Pass | No | No | 3/3 |

## limoo-host (19 tables)

Trace: `https://limoo.host/`, 280 records. Two pricing groups of 4 plans (8
total); testimonials 10; header dropdown cards 4/4/4/3/3; footer lists 8/4/3/6;
FAQ 7; timer 4; features 4/3.

**1 — Table recall: Partial.** T3 captures only one 4-plan pricing group; the
second 4-plan group is missing. Testimonials are 9/10. Header and footer groups
are present but flattened.

| T | Dims | 2 Transpose | 3 Purity | 4 Split | 5 Merge | 6 Row recall |
|---|---|---|---|---|---|---|
| 1 | 6×34 | **Yes** | **Impure**: 6 nav groups | No | **Yes** | 6/6 |
| 2 | 5×17 | **Yes** | **Impure**: 5 footer groups | No | **Yes** | 5/5 |
| 3 | 4×12 | No | Pass | No | No | 4/8 |
| 4 | 9×7 | No | Pass: repeated comment/image slots keep their own context | No | No | 9/10 |
| 5 | 21×3 | **Yes** | **Impure**: 5 footer columns | No | **Yes** | 21/21 |
| 6 | 4×4 | No | Pass | No | No | 4/4 |
| 7 | 4×4 | No | Pass | No | No | 4/4 |
| 8 | 4×4 | No | Pass | No | No | 4/4 |
| 9 | 3×4 | No | Pass | No | No | 3/3 |
| 10 | 8×2 | No | Pass | No | No | 8/8 |
| 11 | 7×2 | No | Pass | No | No | 7/7 |
| 12 | 3×3 | No | Pass | No | No | 3/3 |
| 13 | 6×2 | No | Pass | No | No | 6/6 |
| 14 | 4×2 | No | Pass | No | No | 4/4 |
| 15 | 4×2 | No | Pass | No | No | 4/4 |
| 16 | 4×2 | No | Pass | No | No | 4/4 |
| 17 | 4×2 | No | Pass | No | No | 4/4 |
| 18 | 3×2 | No | Pass | No | No | 3/3 |
| 19 | 3×2 | No | Pass | No | No | 3/3 |

**4 — Split:** header is split into T1 + T6–T9 + T12; footer into T2 + T5 + T10
+ T13 + T16 + T19.

## meghdadit (0 tables)

Trace: 404 page. **Excluded from calculation:** error page, no tables.
Metrics 1–6: not applicable.

## mizbanfa (20 tables)

Trace: `https://mizbanfa.net/`, 107 records. Pricing 4; content rows 18;
feature groups 6/3/3; menus 8/7/3; footer lists 6/6/5/3; spinner 4.

**1 — Table recall: Partial.** Pricing and major content groups are present.
The 20-item Black Friday ticker is also a repeated group. Several content sections are flattened
into very wide tables, so their internal structure is not recoverable.

| T | Dims | 2 Transpose | 3 Purity | 4 Split | 5 Merge | 6 Row recall |
|---|---|---|---|---|---|---|
| 1 | 18×18 | **Yes** | **Impure**: 18 content rows | No | **Yes** | 18/18 |
| 2 | 3×39 | **Yes** | **Impure**: 3 content groups | No | **Yes** | 3/3 |
| 3 | 4×25 | No | Pass | No | No | 4/4 |
| 4 | 3×18 | **Yes** | **Impure**: 3 footer columns | No | **Yes** | 3/3 |
| 5 | 6×9 | **Yes** | **Impure**: 6 feature groups | No | **Yes** | 6/6 |
| 6 | 3×7 | No | Pass: text and image fields are separate columns | No | No | 3/3 |
| 7 | 3×5 | No | Pass: text and image fields are separate columns | No | No | 3/3 |
| 8 | 8×3 | **Yes** | Pass: URL and text columns keep their context | No | No | 8/8 |
| 9 | 3×5 | No | Pass: text and image fields are separate columns | No | No | 3/3 |
| 10 | 7×3 | **Yes** | Pass: URL and text columns keep their context | No | No | 7/7 |
| 11 | 4×4 | No | Pass: slogan, event, and percentage columns are separate | No | No | 4/4 |
| 12 | 6×2 | No | Pass | No | No | 6/6 |
| 13 | 6×2 | No | Pass | No | No | 6/6 |
| 14 | 6×2 | No | Pass | No | No | 6/6 |
| 15 | 5×2 | No | Pass | No | No | 5/5 |
| 16 | 4×2 | No | Pass | No | No | 4/4 |
| 17 | 4×2 | No | Pass | No | No | 4/4 |
| 18 | 4×2 | No | Pass | No | No | 4/4 |
| 19 | 3×2 | No | Pass | No | No | 3/3 |
| 20 | 3×2 | No | Pass | No | No | 3/3 |

**4 — Split:** content is split into T1, T2, T5, T6, T7, T9; footer into T4,
T13, T14, T15, T19.

## mobile140 (0 tables)

Trace: 404 page. **Excluded from calculation:** error page, no tables.
Metrics 1–6: not applicable.

## parspack (0 tables)

Trace: 404 page. **Excluded from calculation:** error page, no tables.
Metrics 1–6: not applicable.

## seo (2 tables)

Trace: `https://www.seo.ir/`, 0 records. The DOM contains many real HTML tables:
`div` groups with 6, 13, 4, 3, 4 and 4 `<table>` elements, plus many `tbody`
blocks with 3 rows and a 5-row statistics table.

**1 — Table recall: Fail.** Only the 5-row statistics table (T1) and the 3-logo
table (T2) are emitted. The many HTML tables in the page are missed.

| T | Dims | 2 Transpose | 3 Purity | 4 Split | 5 Merge | 6 Row recall |
|---|---|---|---|---|---|---|
| 1 | 5×2 | No | Pass | No | No | 5/5 |
| 2 | 3×3 | No | Pass | No | No | 3/3 |

**6 — Row recall:** all rows of the two emitted tables are present; the missing
tables contribute 0 extracted rows.

## sheypoor (3 tables)

Trace: `https://www.sheypoor.com/s/tehran/mobile-phones`, 19 records. Category
grid 11; footer 3 columns; trust badges 3.

**1 — Table recall: Pass.** All populated groups are emitted. No product cards
are present in the captured state.

| T | Dims | 2 Transpose | 3 Purity | 4 Split | 5 Merge | 6 Row recall |
|---|---|---|---|---|---|---|
| 1 | 3×13 | **Yes** | **Impure**: 3 footer columns | No | **Yes** | 3/3 columns |
| 2 | 11×2 | No | Pass | No | No | 11/11 |
| 3 | 3×3 | No | Pass | No | No | 3/3 |

## snapp (17 tables)

Trace: `https://snapp.ir/`, 108 records. Hero sections 6; services 9; sliders
4/4/4/4; footer links 15/11; nav 18/6; blog 3; social 5; badges 3.

**1 — Table recall: Partial.** Most groups are emitted, but T1 covers only 4 of
the 6 hero sections. The remaining hero content is spread across T2, T4, T8, T9.

| T | Dims | 2 Transpose | 3 Purity | 4 Split | 5 Merge | 6 Row recall |
|---|---|---|---|---|---|---|
| 1 | 4×23 | **Yes** | **Impure**: 4 hero sections | No | **Yes** | 4/6 |
| 2 | 9×5 | No | Pass | No | No | 9/9 |
| 3 | 4×7 | No | Pass | No | No | 4/4 |
| 4 | 15×4 | No | Pass | No | No | 15/15 |
| 5 | 4×6 | No | Pass | No | No | 4/4 |
| 6 | 4×6 | No | Pass | No | No | 4/4 |
| 7 | 4×6 | No | Pass | No | No | 4/4 |
| 8 | 6×4 | No | Pass | No | No | 6/6 |
| 9 | 7×4 | No | Pass: merged groups still use label/image columns | No | **Yes** | 7/7 |
| 10 | 3×5 | No | Pass | No | No | 3/3 |
| 11 | 18×2 | No | Pass | No | No | 18/18 |
| 12 | 6×3 | No | Pass: `alt` values still fit the `alt` column | No | No | 6/6 |
| 13 | 6×3 | No | Pass | No | No | 6/6 |
| 14 | 5×3 | No | Pass | No | No | 5/5 |
| 15 | 11×2 | No | Pass | No | No | 11/11 |
| 16 | 6×2 | No | Pass | No | No | 6/6 |
| 17 | 3×2 | No | Pass | No | No | 3/3 |

**4 — Split:** the hero is split into T1, T2, T4, T8, T9 (5 outputs).

## tapsi (6 tables)

Trace: `https://tapsi.ir/`, 1 record. Tab panes 5; blog 3; tabs 5; social 5;
nav links 5; footer 4 columns.

**1 — Table recall: Pass.** All populated groups are emitted.

| T | Dims | 2 Transpose | 3 Purity | 4 Split | 5 Merge | 6 Row recall |
|---|---|---|---|---|---|---|
| 1 | 4×13 | **Yes** | **Impure**: 4 footer columns | No | **Yes** | 4/4 columns |
| 2 | 5×4 | No | Pass | No | No | 5/5 |
| 3 | 3×5 | No | Pass | No | No | 3/3 |
| 4 | 5×3 | No | Pass | No | No | 5/5 |
| 5 | 5×3 | No | Pass | No | No | 5/5 |
| 6 | 5×2 | No | Pass | No | No | 5/5 |

## technolife (24 tables)

Trace: `https://www.technolife.com/`, 655 records. Product carousels of 8–10
cards, 33 banners, 14 category tiles, brand lists 7/6/5, 20 article paragraphs,
footer menus, permits 5, social 4.

**1 — Table recall: Partial.** Product carousels and brand lists are present.
The 20-paragraph article block is reduced to 14 rows (T14). Several carousels
include duplicate slides, so some tables over-count rows.

| T | Dims | 2 Transpose | 3 Purity | 4 Split | 5 Merge | 6 Row recall |
|---|---|---|---|---|---|---|
| 1 | 3×132 | **Yes** | **Impure**: 3 homepage sections | No | **Yes** | 3/3 |
| 2 | 11×23 | **Yes** | **Impure**: blog groups | No | **Yes** | 11/11 |
| 3 | 10×18 | No | Pass: each title slot keeps its own context | No | No | 10/8 |
| 4 | 10×19 | No | Pass: each title slot keeps its own context | No | No | 10/8 |
| 5 | 6×21 | No | Pass | No | No | 6/6 |
| 6 | 10×17 | No | Pass: each title slot keeps its own context | No | No | 10/8 |
| 7 | 10×16 | No | Pass: each title slot keeps its own context | No | No | 10/8 |
| 8 | 36×8 | No | Pass | No | No | 36/33 |
| 9 | 10×16 | No | Pass: each title slot keeps its own context | No | No | 10/8 |
| 10 | 10×16 | No | Pass: each title slot keeps its own context | No | No | 10/8 |
| 11 | 10×14 | No | Pass: each title slot keeps its own context | No | No | 10/8 |
| 12 | 10×13 | No | Pass: each title slot keeps its own context | No | No | 10/8 |
| 13 | 57×5 | No | Pass | No | No | 57/33+ |
| 14 | 14×6 | No | Pass: paragraph, link, and brand columns are separate | No | No | 14/20 |
| 15 | 14×4 | No | Pass | No | No | 14/14 |
| 16 | 7×5 | No | Pass | No | No | 7/7 |
| 17 | 6×5 | No | Pass | No | No | 6/6 |
| 18 | 5×5 | No | Pass | No | No | 5/5 |
| 19 | 20×2 | No | Pass | No | No | 20/20 |
| 20 | 3×4 | No | Pass | No | No | 3/3 |
| 21 | 5×3 | No | Pass | No | No | 5/5 |
| 22 | 10×2 | No | Pass | No | No | 10/10 |
| 23 | 4×3 | No | Pass | No | No | 4/4 |
| 24 | 3×2 | No | Pass | No | No | 3/3 |

**5 — Merge:** T1 merges three homepage sections; T2 merges several blog groups.

## torob (2 tables)

Trace: `https://torob.com/search/?query=mobile`, 26 records. Product cards 26;
category links 5; brand facets 8; storage/ram/screen/battery/network/sim/rom
facets 5/5/5/5/4/3/5.

**1 — Table recall: Partial.** The 26 product cards (T1) and 5 category links
(T2) are complete. The filter facets (about 40 options across 8 groups) are not
emitted as tables.

| T | Dims | 2 Transpose | 3 Purity | 4 Split | 5 Merge | 6 Row recall |
|---|---|---|---|---|---|---|
| 1 | 26×5 | No | Pass | No | No | 26/26 |
| 2 | 5×2 | No | Pass | No | No | 5/5 |

## tse (19 tables)

Trace: `https://www.tse.ir/`, 91 records. Mega menus 7/4/8/4/3 columns; banners
10; phone numbers 4; news 5; statistics 3; one real 5-row stock-status table
(`tbody` 5×`tr`, 3 cells per row).

**1 — Table recall: Partial.** Menus, banners, news and statistics are present.
The real 5-row stock-status table is missing.

| T | Dims | 2 Transpose | 3 Purity | 4 Split | 5 Merge | 6 Row recall |
|---|---|---|---|---|---|---|
| 1 | 4×49 | **Yes** | **Impure**: 4 menu columns | No | **Yes** | 4/4 |
| 2 | 4×25 | **Yes** | **Impure**: 4 menu columns | No | **Yes** | 4/4 |
| 3 | 3×14 | **Yes** | **Impure**: 3 menu columns | No | **Yes** | 3/3 |
| 4 | 8×10 | **Yes** | **Impure**: 8 menu columns | No | **Yes** | 8/8 |
| 5 | 3×9 | **Yes** | **Impure**: 3 menu columns | No | **Yes** | 3/3 |
| 6 | 11×4 | No | Pass | No | No | 11/10 |
| 7 | 4×3 | No | Pass | No | No | 4/4 |
| 8 | 8×2 | No | Pass | No | No | 8/8 |
| 9 | 8×2 | No | Pass | No | No | 8/8 |
| 10 | 7×2 | No | Pass | No | No | 7/7 |
| 11 | 6×2 | No | Pass | No | No | 6/6 |
| 12 | 6×2 | No | Pass | No | No | 6/6 |
| 13 | 5×2 | No | Pass | No | No | 5/5 |
| 14 | 5×2 | No | Pass | No | No | 5/5 |
| 15 | 4×2 | No | Pass | No | No | 4/4 |
| 16 | 4×2 | No | Pass | No | No | 4/4 |
| 17 | 3×2 | No | Pass | No | No | 3/3 |
| 18 | 3×2 | No | Pass | No | No | 3/3 |
| 19 | 3×2 | No | Pass | No | No | 3/3 |

**4 — Split:** the mega menu is emitted as T1–T5 and T8–T13, T15–T18
(≈15 outputs).

---

## Priorities for the data team

1. **Real HTML tables are the biggest miss.** `ifb` and `seo` contain many
   `<table>` elements that were not emitted, while menus and sliders were.
   Check the table-vs-menu ranking and the `tbody`/`tr` handling first.
2. **Wide flattened menus.** 39 tables are transposed or over-merged, mostly
   header/footer/menu groups (alibaba T2, amar T1–T5, ifb T1/T3/T5/T6,
   iranserver T1–T3, tse T1–T5, technolife T1).
3. **Row completeness is good on product grids.** Digikala 20/20, divar 27/27,
   jobinja 20/20, jobvision 30/30, komodaa 18/18, torob 26/26.
4. **Known row gaps:** limoo-host pricing 4/8, technolife article 14/20,
   snapp hero 4/6, iranserver logos 8/11, divar SEO links 7/38.
5. **Splitting and merging often occur together.** The same footer or filter
   panel is both over-merged into one wide table and split into many small
   tables (amar, divar, ifb, jobinja, limoo-host, mizbanfa, tse).
