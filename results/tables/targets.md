| target                                                  | value                                                                                        | met   |
|:--------------------------------------------------------|:---------------------------------------------------------------------------------------------|:------|
| Best config Recall@5 at 500 tools >= 0.85               | 0.770 (ablation_no_dense)                                                                    | NO    |
| Hybrid (RRF) Recall@5 > best single retriever           | 0.669 vs 0.688                                                                               | NO    |
| Expansion effect on Recall@5 positive                   | bm25: +0.169, dense_bge: +0.022, dense_e5: +0.056, hybrid_rerank: +0.030, hybrid_rrf: +0.087 | yes   |
| search_tools p95 < 100 ms (hybrid_rrf_cpu, cpu)         | 64.1 ms                                                                                      | yes   |
| search_tools p95 < 100 ms (hybrid_rrf_cuda, cuda)       | 19.9 ms                                                                                      | yes   |
| search_tools p95 < 500 ms (hybrid_rerank_cpu, cpu)      | 1448.7 ms                                                                                    | NO    |
| search_tools p95 < 500 ms (hybrid_rerank_cuda, cuda)    | 82.1 ms                                                                                      | yes   |
| Prompt-token reduction at 500 tools vs baseline >= 80%  | 98.4%                                                                                        | yes   |
| Retrieval tool context within +-20% of its 10-tool size | +1.0%                                                                                        | yes   |