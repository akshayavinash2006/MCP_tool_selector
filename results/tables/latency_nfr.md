| config             | device   |   p50_ms |   p95_ms |   budget_ms | met   |
|:-------------------|:---------|---------:|---------:|------------:|:------|
| hybrid_rrf_cpu     | cpu      |   52.408 |   64.084 |         100 | True  |
| hybrid_rrf_cuda    | cuda     |   15.847 |   19.889 |         100 | True  |
| hybrid_rerank_cpu  | cpu      | 1064.442 | 1448.748 |         500 | False |
| hybrid_rerank_cuda | cuda     |   65.994 |   82.115 |         500 | True  |