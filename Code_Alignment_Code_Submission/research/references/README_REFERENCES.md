# Thesis references: verification and extension

Thesis: *Code Understanding and Documentation Alignment Agent: Context Management in Large Software Repositories*.
Generated 2026-10-26 07:28 UTC by `final/tools/refs/` (stdlib-only Python, run with `-I`).

## Method

Every candidate reference was checked **live** at build time; nothing was accepted from memory.

1. **Crossref by DOI** (`https://api.crossref.org/works/<doi>?mailto=...`). Accepted when the returned title
   (title plus subtitle, which Crossref stores separately for ACM records) matches the expected title with
   `difflib` similarity >= 0.85. The Crossref record supplies authors, venue, year, volume/issue/pages, publisher.
2. **Crossref bibliographic search** (`query.bibliographic` + `query.author`, 5 rows) when no DOI was given or the
   DOI did not match. arXiv-deposited DOIs (`10.48550/...`) are not accepted as venue records.
3. **arXiv API** (`http://export.arxiv.org/api/query?id_list=...`, or a `ti:` search), spaced >= 3 s per arXiv's
   terms, with retry on HTTP 429. The arXiv id is recorded for every preprint and for venue papers that have one.
4. **Venue page check** for papers Crossref does not index (ICLR, ICML/PMLR, NeurIPS): HTTP 200 and `<title>`
   match required before the venue is cited. OpenReview pages/API refuse automated clients (browser check / 403),
   so four papers whose only venue record is on OpenReview are cited as **arXiv preprints** with the intended
   venue noted in `notes` (DocPrompting, OpenHands, SWE-bench Multimodal, RULER).
5. **Grey literature** (GitHub repositories and docs, mini-SWE-agent docs, Ollama docs): HTTP GET must return 200
   and the page `<title>` is recorded.

Requests carried a descriptive User-Agent with a `mailto`, ~0.4 s between Crossref/web requests, ~3 s for arXiv.
Where Crossref holds a peer-reviewed version of an arXiv paper (e.g. Agentless -> PACMSE/FSE 2025; SWE-agent,
CrossCodeEval, SWE-smith -> NeurIPS proceedings DOIs), the peer-reviewed version is cited and the arXiv id kept.

## Counts

| Set | Candidates | VERIFIED | MISMATCH | NOT_FOUND |
|---|---|---|---|---|
| Draft reference list (Step 1) | 17 | 17 | 0 | 0 |
| New candidates (Step 2) | 38 | 38 | 0 | 0 |
| **Total** | 55 | 55 | 0 | 0 |

Included in `references_verified.json`: **55** entries = 17 retained draft entries +
25 recommended additions (`priority: core`) + 13 optional additions (`priority: optional`).
By type: {'inproceedings': 32, 'web': 6, 'article': 8, 'preprint': 6, 'book': 3}. By verification method: {'crossref_doi': 32, 'http_get': 6, 'arxiv': 13, 'crossref_search': 4}. Lookups logged: 90.

Dropped as unverifiable: none.

**Statement:** every entry in `references_verified.json` was verified live against Crossref, the arXiv API or the
cited web page at the recorded `checked_utc`; no entry was included on the basis of recollection alone, and no
unverified entry was included. Venue claims that could not be confirmed live were downgraded to arXiv preprints.

## Notes on the draft list (see `legacy_reference_audit.csv`)

- All 17 draft entries verified. Minor fixes only: Liu et al. "Just-In-Time Obsolete Comment
  Detection and Update" appears in TSE 49(1) **2023** (online 2021) and is re-keyed to 2023; SWE-agent now has a
  Crossref proceedings DOI; SWE-Explore (arXiv:2606.07297) exists but has no peer-reviewed version yet.
- Grey-literature access dates should be refreshed at submission; the APA strings use "October 26, 2026".

## Files

- `references_verified.json` : one record per included reference (key, type, authors, title, container, year,
  doi, arxiv, url, verification, apa, relevance, priority, notes).
- `legacy_reference_audit.csv` : every draft entry with status and recommendation.
- `reference_verification_log.csv` : every HTTP lookup (key, method, url, http_status, checked_utc, note).
- `raw_verification_results.json`, `venue_checks.json` : intermediate machine output.
- Tools: `final/tools/refs/refs_verify.py`, `venue_check.py`, `build_outputs.py`, `candidates.json`.

## APA 7 strings

- Cheng, W., Wu, Y., & Hu, W. (2024). Dataflow-Guided Retrieval Augmentation for Repository-Level Code Completion. In Proceedings of the 62nd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers) (pp. 7957–7977). https://doi.org/10.18653/v1/2024.acl-long.431
- Dau, A., Guo, J. L. C., & Bui, N. (2024). DocChecker: Bootstrapping Code Large Language Model for Detecting and Resolving Code-Comment Inconsistencies. In Proceedings of the 18th Conference of the European Chapter of the Association for Computational Linguistics: System Demonstrations (pp. 187–194). https://doi.org/10.18653/v1/2024.eacl-demo.20
- GitHub (2026). encode/httpx. GitHub. Retrieved October 26, 2026, from https://github.com/encode/httpx
- GitHub (2026). pallets/click. GitHub. Retrieved October 26, 2026, from https://github.com/pallets/click
- GitHub (2026). psf/requests. GitHub. Retrieved October 26, 2026, from https://github.com/psf/requests
- GitHub (2026). REST API endpoints for commits. GitHub Docs. Retrieved October 26, 2026, from https://docs.github.com/en/rest/commits/commits
- Jimenez, C. E., Yang, J., Wettig, A., Yao, S., Pei, K., Press, O., & Narasimhan, K. (2024). SWE-bench: Can Language Models Resolve Real-World GitHub Issues? In The Twelfth International Conference on Learning Representations (ICLR 2024). https://proceedings.iclr.cc/paper_files/paper/2024/hash/edac78c3e300629acfe6cbe9ca88fb84-Abstract-Conference.html
- Lee, H., An, G., & Yoo, S. (2025). Metamon: Finding Inconsistencies between Program Documentation and Behavior using Metamorphic LLM Queries. In 2025 IEEE/ACM International Workshop on Large Language Models for Code (LLM4Code) (pp. 120–127). https://doi.org/10.1109/LLM4Code66737.2025.00020
- Liu, N. F., Lin, K., Hewitt, J., Paranjape, A., Bevilacqua, M., Petroni, F., & Liang, P. (2024). Lost in the Middle: How Language Models Use Long Contexts. Transactions of the Association for Computational Linguistics, 12, 157–173. https://doi.org/10.1162/tacl_a_00638
- Liu, T., Xu, C., & McAuley, J. (2024). RepoBench: Benchmarking Repository-Level Code Auto-Completion Systems. In The Twelfth International Conference on Learning Representations (ICLR 2024). https://proceedings.iclr.cc/paper_files/paper/2024/hash/d191ba4c8923ed8fd8935b7c98658b5f-Abstract-Conference.html
- Macke, W., & Doyle, M. (2024). Testing the Effect of Code Documentation on Large Language Model Code Understanding. In Findings of the Association for Computational Linguistics: NAACL 2024 (pp. 1044–1050). https://doi.org/10.18653/v1/2024.findings-naacl.66
- SWE-agent contributors (2026). mini-SWE-agent documentation: Quickstart and mini CLI usage. mini-swe-agent.com. Retrieved October 26, 2026, from https://mini-swe-agent.com/latest/quickstart/ and https://mini-swe-agent.com/latest/usage/mini/
- Tan, W. S., Wagner, M., & Treude, C. (2024). Detecting outdated code element references in software repository documentation. Empirical Software Engineering, 29(1), Article 5. https://doi.org/10.1007/s10664-023-10397-6
- Wu, D., Ahmad, W. U., Zhang, D., Ramanathan, M. K., & Ma, X. (2024). Repoformer: Selective Retrieval for Repository-Level Code Completion. In Proceedings of the 41st International Conference on Machine Learning, PMLR 235. https://proceedings.mlr.press/v235/wu24a.html
- Yang, J., Jimenez, C., Wettig, A., Lieret, K., Yao, S., Narasimhan, K., & Press, O. (2024). SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering. In Advances in Neural Information Processing Systems 37 (pp. 50528–50652). Neural Information Processing Systems Foundation, Inc. (NeurIPS). https://doi.org/10.52202/079017-1601
- Zhang, F., Chen, B., Zhang, Y., Keung, J., Liu, J., Zan, D., Mao, Y., Lou, J.-G., & Chen, W. (2023). RepoCoder: Repository-Level Code Completion Through Iterative Retrieval and Generation. In Proceedings of the 2023 Conference on Empirical Methods in Natural Language Processing (pp. 2471–2484). Association for Computational Linguistics. https://doi.org/10.18653/v1/2023.emnlp-main.151
- Zhang, S., Wang, Y., Liang, J., Shi, Y., Zeng, W., Wang, M., He, S., Xu, N., Ye, S., Cai, K., & Gu, X. (2026). SWE-Explore: Benchmarking How Coding Agents Explore Repositories (arXiv:2606.07297). arXiv. https://arxiv.org/abs/2606.07297
- Aghajani, E., Nagy, C., Linares-Vásquez, M., Moreno, L., Bavota, G., Lanza, M., & Shepherd, D. C. (2020). Software documentation: the practitioners' perspective. In Proceedings of the ACM/IEEE 42nd International Conference on Software Engineering (pp. 590–601). https://doi.org/10.1145/3377811.3380405
- Aghajani, E., Nagy, C., Vega-Marquez, O. L., Linares-Vasquez, M., Moreno, L., Bavota, G., & Lanza, M. (2019). Software Documentation Issues Unveiled. In 2019 IEEE/ACM 41st International Conference on Software Engineering (ICSE) (pp. 1199–1210). https://doi.org/10.1109/ICSE.2019.00122
- Bairi, R., Sonwane, A., Kanade, A., C., V. D., Iyer, A., Parthasarathy, S., Rajamani, S., Ashok, B., & Shet, S. (2024). CodePlan: Repository-Level Coding using LLMs and Planning. Proceedings of the ACM on Software Engineering, 1(FSE), 675–698. https://doi.org/10.1145/3643757
- Ding, Y., Wang, Z., Ahmad, W., Ding, H., Tan, M., Jain, N., Ramanathan, M. K., Nallapati, R., Bhatia, P., Roth, D., & Xiang, B. (2023). CrossCodeEval: A Diverse and Multilingual Benchmark for Cross-File Code Completion. In Advances in Neural Information Processing Systems 36 (pp. 46701–46723). Neural Information Processing Systems Foundation, Inc. (NeurIPS). https://doi.org/10.52202/075280-2023
- Efron, B., & Tibshirani, R. J. (1993). An Introduction to the Bootstrap. Springer US. https://doi.org/10.1007/978-1-4899-4541-9
- Fluri, B., Wursch, M., & Gall, H. C. (2007). Do Code and Comments Co-Evolve? On the Relation between Source Code and Comment Changes. In 14th Working Conference on Reverse Engineering (WCRE 2007) (pp. 70–79). IEEE. https://doi.org/10.1109/WCRE.2007.21
- Hui, B., Yang, J., Cui, Z., Liu, D., Zhang, L., Liu, T., Zhang, J., Yu, B., Lu, K., Dang, K., Fan, Y., Zhang, Y., Yang, A., Men, R., Huang, F., Zheng, B., Miao, Y., Quan, S., Feng, Y., . . . Lin, J. (2024). Qwen2.5-Coder Technical Report (arXiv:2409.12186). arXiv. https://arxiv.org/abs/2409.12186
- Lethbridge, T. C., Singer, J., & Forward, A. (2003). How software engineers use documentation: the state of the practice. IEEE Software, 20(6), 35–39. https://doi.org/10.1109/MS.2003.1241364
- Levy, M., Jacoby, A., & Goldberg, Y. (2024). Same Task, More Tokens: the Impact of Input Length on the Reasoning Performance of Large Language Models. In Proceedings of the 62nd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers) (pp. 15339–15353). https://doi.org/10.18653/v1/2024.acl-long.818
- Liu, Z., Xia, X., Lo, D., Yan, M., & Li, S. (2023). Just-In-Time Obsolete Comment Detection and Update. IEEE Transactions on Software Engineering, 49(1), 1–23. https://doi.org/10.1109/TSE.2021.3138909
- Lu, S., Duan, N., Han, H., Guo, D., Hwang, S.-W., & Svyatkovskiy, A. (2022). ReACC: A Retrieval-Augmented Code Completion Framework. In Proceedings of the 60th Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers) (pp. 6227–6240). https://doi.org/10.18653/v1/2022.acl-long.431
- Luo, Q., Ye, Y., Liang, S., Zhang, Z., Qin, Y., Lu, Y., Wu, Y., Cong, X., Lin, Y., Zhang, Y., Che, X., Liu, Z., & Sun, M. (2024). RepoAgent: An LLM-Powered Open-Source Framework for Repository-level Code Documentation Generation. In Proceedings of the 2024 Conference on Empirical Methods in Natural Language Processing: System Demonstrations (pp. 436–464). Association for Computational Linguistics. https://doi.org/10.18653/v1/2024.emnlp-demo.46
- Ollama (2026). Ollama documentation. docs.ollama.com. Retrieved October 26, 2026, from https://docs.ollama.com/ and https://github.com/ollama/ollama/blob/main/docs/api.md
- Panthaplackel, S., Li, J. J., Gligoric, M., & Mooney, R. J. (2021). Deep Just-In-Time Inconsistency Detection Between Comments and Source Code. In Proceedings of the AAAI Conference on Artificial Intelligence (pp. 427–435). Association for the Advancement of Artificial Intelligence (AAAI). https://doi.org/10.1609/aaai.v35i1.16119
- Panthaplackel, S., Nie, P., Gligoric, M., Li, J. J., & Mooney, R. (2020). Learning to Update Natural Language Comments Based on Code Changes. In Proceedings of the 58th Annual Meeting of the Association for Computational Linguistics (pp. 1853–1868). https://doi.org/10.18653/v1/2020.acl-main.168
- Ratol, I. K., & Robillard, M. P. (2017). Detecting fragile comments. In 2017 32nd IEEE/ACM International Conference on Automated Software Engineering (ASE) (pp. 112–122). https://doi.org/10.1109/ASE.2017.8115624
- Robertson, S., & Zaragoza, H. (2009). The Probabilistic Relevance Framework: BM25 and Beyond. Foundations and Trends in Information Retrieval, 4(1-2), 1–174. https://doi.org/10.1561/1500000019
- Shi, F., Chen, X., Misra, K., Scales, N., Dohan, D., Chi, E., Schärli, N., & Zhou, D. (2023). Large Language Models Can Be Easily Distracted by Irrelevant Context. In Proceedings of the 40th International Conference on Machine Learning, PMLR 202. https://proceedings.mlr.press/v202/shi23a.html
- Shrivastava, D., Larochelle, H., & Tarlow, D. (2023). Repository-Level Prompt Generation for Large Language Models of Code. In Proceedings of the 40th International Conference on Machine Learning, PMLR 202. https://proceedings.mlr.press/v202/shrivastava23a.html
- Wang, X., Li, B., Song, Y., Xu, F. F., Tang, X., Zhuge, M., Pan, J., Singh, J., Tran, H. H., Li, F., Ma, R., Zheng, M., Qian, B., Shao, Y., Muennighoff, N., Zhang, Y., Hui, B., Lin, J., Brennan, R., . . . Neubig, G. (2024). OpenHands: An Open Platform for AI Software Developers as Generalist Agents (arXiv:2407.16741). arXiv. https://arxiv.org/abs/2407.16741
- Wen, F., Nagy, C., Bavota, G., & Lanza, M. (2019). A Large-Scale Empirical Study on Code-Comment Inconsistencies. In 2019 IEEE/ACM 27th International Conference on Program Comprehension (ICPC) (pp. 53–64). https://doi.org/10.1109/ICPC.2019.00019
- Wohlin, C., Runeson, P., Höst, M., Ohlsson, M. C., Regnell, B., & Wesslén, A. (2012). Experimentation in Software Engineering. Springer Berlin Heidelberg. https://doi.org/10.1007/978-3-642-29044-2
- Xia, C. S., Deng, Y., Dunn, S., & Zhang, L. (2025). Demystifying LLM-Based Software Engineering Agents. Proceedings of the ACM on Software Engineering, 2(FSE), 801–824. https://doi.org/10.1145/3715754
- Yang, J., Jimenez, C. E., Zhang, A. L., Lieret, K., Wu, X., Press, O., Muennighoff, N., Synnaeve, G., Narasimhan, K. R., Yang, D., & Wang, S. I. (2024). SWE-bench Multimodal: Do AI Systems Generalize to Visual Software Domains? (arXiv:2410.03859). arXiv. https://arxiv.org/abs/2410.03859
- Zhong, H., & Su, Z. (2013). Detecting API documentation errors. In Proceedings of the 2013 ACM SIGPLAN international conference on Object oriented programming systems languages & applications (pp. 803–816). https://doi.org/10.1145/2509136.2509523
- Ahmed, T., & Devanbu, P. (2022). Few-shot training LLMs for project-specific code-summarization. In Proceedings of the 37th IEEE/ACM International Conference on Automated Software Engineering (pp. 1–5). https://doi.org/10.1145/3551349.3559555
- Bai, Y., Lv, X., Zhang, J., Lyu, H., Tang, J., Huang, Z., Du, Z., Liu, X., Zeng, A., Hou, L., Dong, Y., & Li, J. (2024). LongBench: A Bilingual, Multitask Benchmark for Long Context Understanding. In Proceedings of the 62nd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers) (pp. 3119–3137). https://doi.org/10.18653/v1/2024.acl-long.172
- Dagenais, B., & Robillard, M. P. (2010). Creating and evolving developer documentation: understanding the decisions of open source contributors. In Proceedings of the eighteenth ACM SIGSOFT international symposium on Foundations of software engineering (pp. 127–136). https://doi.org/10.1145/1882291.1882312
- Davison, A. C., & Hinkley, D. V. (1997). Bootstrap Methods and their Application. Cambridge University Press. https://doi.org/10.1017/CBO9780511802843
- Hsieh, C.-P., Sun, S., Kriman, S., Acharya, S., Rekesh, D., Jia, F., Zhang, Y., & Ginsburg, B. (2024). RULER: What's the Real Context Size of Your Long-Context Language Models? (arXiv:2404.06654). arXiv. https://arxiv.org/abs/2404.06654
- Ibrahim, W. M., Bettenburg, N., Adams, B., & Hassan, A. E. (2012). On the relationship between comment update practices and Software Bugs. Journal of Systems and Software, 85(10), 2293–2304. https://doi.org/10.1016/j.jss.2011.09.019
- Lewis, P., Perez, E., Piktus, A., Petroni, F., Karpukhin, V., Goyal, N., Küttler, H., Lewis, M., Yih, W.-T., Rocktäschel, T., Riedel, S., & Kiela, D. (2020). Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks. In Advances in Neural Information Processing Systems 33 (NeurIPS 2020). https://proceedings.neurips.cc/paper/2020/hash/6b493230205f780e1bc26945df7481e5-Abstract.html
- Nam, D., Macvean, A., Hellendoorn, V., Vasilescu, B., & Myers, B. (2024). Using an LLM to Help With Code Understanding. In Proceedings of the IEEE/ACM 46th International Conference on Software Engineering (pp. 1–13). https://doi.org/10.1145/3597503.3639187
- Tan, L., Yuan, D., Krishna, G., & Zhou, Y. (2007). /*icomment: bugs or bad comments?*/. In Proceedings of twenty-first ACM SIGOPS symposium on Operating systems principles (pp. 145–158). https://doi.org/10.1145/1294261.1294276
- Wang, X., Chen, Y., Yuan, L., Zhang, Y., Li, Y., Peng, H., & Ji, H. (2024). Executable Code Actions Elicit Better LLM Agents. In Proceedings of the 41st International Conference on Machine Learning, PMLR 235. https://proceedings.mlr.press/v235/wang24h.html
- Yang, J., Lieret, K., Jimenez, C., Wettig, A., Khandpur, K., Zhang, Y., Hui, B., Press, O., Schmidt, L., & Yang, D. (2025). SWE-smith: Scaling Data for Software Engineering Agents. In Advances in Neural Information Processing Systems 38 (pp. 107402–107452). Neural Information Processing Systems Foundation, Inc. (NeurIPS). https://doi.org/10.52202/085713-3239
- Zhang, Y., Ruan, H., Fan, Z., & Roychoudhury, A. (2024). AutoCodeRover: Autonomous Program Improvement. In Proceedings of the 33rd ACM SIGSOFT International Symposium on Software Testing and Analysis (pp. 1592–1604). https://doi.org/10.1145/3650212.3680384
- Zhou, S., Alon, U., Xu, F. F., Wang, Z., Jiang, Z., & Neubig, G. (2022). DocPrompting: Generating Code by Retrieving the Docs (arXiv:2207.05987). arXiv. https://arxiv.org/abs/2207.05987
