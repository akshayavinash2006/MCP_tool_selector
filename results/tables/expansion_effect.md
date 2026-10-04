| config        | expansion   |   ambiguous |   multi |   single |   all |
|:--------------|:------------|------------:|--------:|---------:|------:|
| bm25          | False       |       0.538 |   0.484 |    0.480 | 0.490 |
| bm25          | True        |       0.692 |   0.587 |    0.680 | 0.659 |
| dense_bge     | False       |       0.692 |   0.659 |    0.700 | 0.688 |
| dense_bge     | True        |       0.769 |   0.508 |    0.780 | 0.710 |
| dense_e5      | False       |       0.538 |   0.484 |    0.660 | 0.597 |
| dense_e5      | True        |       0.769 |   0.421 |    0.720 | 0.653 |
| hybrid_rrf    | False       |       0.615 |   0.627 |    0.700 | 0.669 |
| hybrid_rrf    | True        |       0.692 |   0.643 |    0.820 | 0.756 |
| hybrid_rerank | False       |       0.538 |   0.746 |    0.760 | 0.722 |
| hybrid_rerank | True        |       0.769 |   0.722 |    0.760 | 0.752 |