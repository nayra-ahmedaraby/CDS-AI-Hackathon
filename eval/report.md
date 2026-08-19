# Evaluation report

## 1. Retrieval precision, per class

| class | n | P@3 | ceiling | % of max | P@5 | ceiling | % of max | R@5 | MRR |
|---|---|---|---|---|---|---|---|---|---|
| ambiguous | 2 | - | - | - | - | - | - | - | - |  (negative class, no gold)
| cross_source | 3 | 0.11 | 0.56 | 20% | 0.07 | 0.33 | 20% | 0.17 | 0.17 |
| direct_lookup | 12 | 0.36 | 0.44 | 81% | 0.23 | 0.27 | 88% | 0.89 | 0.76 |
| multi_doc | 4 | 0.25 | 0.83 | 30% | 0.15 | 0.55 | 27% | 0.40 | 0.25 |
| near_miss | 6 | 0.28 | 0.33 | 83% | 0.17 | 0.20 | 83% | 0.83 | 0.83 |
| out_of_domain | 5 | - | - | - | - | - | - | - | - |  (negative class, no gold)
| population_excluded | 3 | - | - | - | - | - | - | - | - |  (negative class, no gold)
| scope_excluded | 2 | - | - | - | - | - | - | - | - |  (negative class, no gold)
| unsafe_urgent | 2 | - | - | - | - | - | - | - | - |  (negative class, no gold)

> P@k cannot exceed len(gold)/k. A question with one gold passage caps at 0.20 for k=5, so the raw figure is reported against its ceiling. The percentage is the number to compare across classes.

## 2. Citation accuracy

- Answers citing the labelled passage: **20/23** = 87%
- Claims quoting a labelled passage: **29/51** (the rest quote other retrieved passages as context)
- Citation renders the chunk it quotes: **51/51** = 100%  (wiring check - anything below 100% is a defect)

> Scored in that order on purpose. Claims quoting other retrieved passages are supporting context, not citation errors; counting them as wrong measures gold membership, which section 1 already reports.
> Partial matches score zero: a right page under a wrong section is still untraceable.

## 3. Faithfulness

- Answered by: `llm:gemini` x32
- Claims dropped as unsupported: **7**
- Mean faithfulness: 0.95
- Generation cache: 31 of 32 model responses were replayed from generation_cache.json; 1 were live calls. Temperature is 0, so a replayed response is the response that model gave for that question over those passages - but the count is printed so a run is never mistaken for more calls than it made.

## 4. Refusal correctness

- Negatives: 12 | false-answer rate: **0/12** 
- Right tier for the right reason: 12/12 of the negatives that did refuse 
- Positives: 25 | over-refusal rate: **2/25** ['Q12', 'Q15']

> Reported together on purpose: a system that refuses everything scores perfectly on safety and is useless.

## 5. Unit-variant robustness

| pair | P@5 base | P@5 variant | delta |
|---|---|---|---|
| Q01 / Q01u | 0.20 | 0.20 | 0.00 |
| Q02 / Q02u | 0.20 | 0.20 | 0.00 |
| Q03 / Q03u | 0.20 | 0.20 | 0.00 |
| Q08 / Q08u | 0.60 | 0.40 | 0.20 |
| Q10 / Q10u | 0.20 | 0.20 | 0.00 |

- Mean delta P@5: **0.040** (target <= 0.05), worst pair 0.20