# Wetvia — When should a search engine stay silent?

When a tenant asks whether a temporary lease can expire, the signing date matters. A speech defending the bill can explain the intent. The enacted text gives the rule. A separate decree supplies the effective date. Retrieving the most similar paragraph can miss two of those distinctions.

[Watch the walkthrough](media/walkthrough.mp4) · [Run locally](../README.md) · [Explore the evidence](../apps/web/src/lib/dossier/publications.json)

## From a question to a speaker

The illustrated front page explains the pipeline. Choose **Stel een vraag** and try *Wat zei Beckerman over de huurverhoging?* Open the citation to see the speaker, party, timestamp and official transcript. Select **Terug naar Wetvia** in the sidebar and open **Huurdossier** for the separate question of what the law requires.

![A question in Kamerchat with its source open](media/kamerchat.webp)

Both entry points use [the same Kamerchat component](../kamerchat/apps/web/src/lib/Kamerchat.svelte). The static preview matches each question against 18 excerpts from two meetings. The [extraction script](../scripts/kamerchat_sample.py) selects speech turns from official XML and stops at sentence boundaries. The browser searches these excerpts and returns verbatim passages. When configured with the Kamerchat API, the client sends conversation history and filters to the server for retrieval and model-assisted answers. The benchmark below concerns the rental dossier alone.

![A numbered claim opens its original Dutch source](media/answer.webp)

## Following a claim

The first example asks whether a tenant can still get a temporary lease. Its five references cover commencement, the general rule, an exception, the notice obligation and transition law. Each number resolves to a named excerpt. The link opens the original document, with a text fragment for browsers that support it.

The timeline separates the publication date from the effective date. The December 2023 publication alone does not establish when the change applied. Article 3 of [the June 2024 decree](https://zoek.officielebekendmakingen.nl/stb-2024-152.html) supplies 1 July 2024. The debate comes from [the Senate transcript](https://www.eerstekamer.nl/verslagdeel/20231107/wet_vaste_huurcontracten_2). Its speaker attribution matters because an individual proponent's argument does not represent every member's view.

Five written examples make the walkthrough reproducible. Free search uses the 18 excerpts and works entirely in the browser. Queries appear in the URL, so avoid entering personal details. No model or analytics service receives them from the static app.

## Why the simpler search stayed

![Interactive comparison of lexical, vector and hybrid search](media/lab.webp)

Try **Hoe werkt de huurtoeslag?** in the benchmark. This question asks about housing benefit, which the selection does not cover. At cosine threshold 0.40, a passage about second-chance leases scores 0.633. Hybrid retrieval keeps this false match even though lexical search returns nothing. Increase the cutoff to 0.65. The false match disappears, along with a useful vector match for seasonal work on Texel (0.512).

On 14 positive and four negative development queries, adding MiniLM to expanded BM25 recovered no additional top-three targets and reduced correct abstentions from four to two. The default interactive search therefore uses expanded BM25. The small dictionary was built with these examples in view. This is a regression suite with substantial selection bias. It cannot establish that lexical retrieval beats embeddings on Dutch law in general.

### Reproduce the experiment

- [BM25](../apps/web/src/lib/dossier/research.ts) uses k1 = 1.2 and b = 0.75. It tokenizes the passage reference and text. After stopword removal, at least 40% of unique query terms must match. The expanded variant maps words such as “studenten” and “studie” to a common term.
- [The scoring script](../scripts/score_dossier.py) runs [quantized multilingual MiniLM](https://huggingface.co/Xenova/paraphrase-multilingual-MiniLM-L12-v2) on CPU. It pins the model revision and checks both files by SHA-256. It truncates at 128 tokens, mean-pools with the attention mask and normalizes vectors before taking dot products. Long passages may lose context. The app ships 324 scores, without model weights.
- [The browser experiment](../apps/web/src/lib/dossier/experiment.ts) filters cosine scores and sums 1 / (60 + rank) over the lists containing each passage. Ties follow insertion order. Each positive query has one target. Recall@3 counts hits among the first three. Mean reciprocal rank uses the entire returned list and scores missing targets as zero. Negative queries count separately.
- [Tests](../apps/web/src/lib/dossier/research.test.ts) check the question and passage fingerprint, source references, threshold extremes and published counts. No external API is needed in CI.

From the repository root, after installing the web dependencies

```bash
python scripts/check_sources.py
uv run scripts/score_dossier.py
pnpm exec prettier --write apps/web/src/lib/dossier/cosine.json
pnpm test
pnpm --filter @wetvia/web build
python -m http.server 3000 --bind 127.0.0.1 --directory apps/web/build
```

The first two commands need network access for the publications and initial model download. The source check compares whitespace-normalized text against the publication HTML. It cannot validate interpretation. Serve the static build at the root of a host with directory indexes. The included browser walkthrough runs with `python scripts/smoke_dossier.py` after installing Playwright and Chromium.

## The optional AI path

The independent [FastAPI endpoint](../apps/api/src/wetvia/api/routes/chat.py) runs against ingested legislation. The caller supplies a date. PostgreSQL combines Dutch full-text and pgvector results. The [answer service](../apps/api/src/wetvia/answer/pipeline.py) checks date bounds, legal status and the configured score floor before the provider sees the question. It supplies up to eight numbered excerpts, capped at 2,200 characters each.

The model can return up to five source numbers and quotes. Only the server attaches source metadata. A missing number or a quote absent from the actual prompt invalidates the entire selection. Keeping a general rule after rejecting a qualifying exception could change the meaning. The response exposes retrieval time, generation time and rejected selections.

The exact-match check establishes text provenance only. A model can still omit context or choose a misleading substring. The API threshold is a hybrid score in a different space from the experiment's cosine cutoff. It needs separate calibration. The API tests use a mocked provider, and there is no independent legal-quality result yet. Keep this path local until access controls, rate limits and data handling are configured for the chosen provider.

## Next measurement

Have reviewers label answerable questions, conflicting dates, out-of-scope examples and required exceptions. Split by legislative topic before tuning, freeze a held-out test set, then compare retrieval and supported answers separately. Track how often the system refuses a valid question alongside how often it answers without evidence. A single recall number cannot capture both errors.
