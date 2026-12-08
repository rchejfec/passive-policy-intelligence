# GitHub Actions Migration Guide

## Executive Summary

**Can your pipeline run on GitHub Actions?** **Yes**, with one caveat: ChromaDB needs to be replaced with a cloud vector database.

**Should you migrate?** Depends on cost/benefit:
- **Savings**: $10-15/month (no VM)
- **New Cost**: $0-25/month (cloud vector DB)
- **Net**: Potentially $0 cost or similar cost with better reliability

## Your Key Questions Answered

### 1. "Should we run local tests first?"

**Yes, absolutely!** We've created three diagnostic scripts for you:

```bash
# Run these in order:
python scripts/diagnostics/measure_resources.py
python scripts/diagnostics/profile_pipeline.py --both
powershell scripts/diagnostics/test_dependency_install.ps1
```

See [scripts/diagnostics/README.md](../scripts/diagnostics/README.md) for detailed instructions.

**What these tests tell you**:
- ✅ Current database sizes (ChromaDB, PostgreSQL)
- ✅ Actual memory and CPU usage during pipeline execution
- ✅ How many articles you process daily (incremental load)
- ✅ How long dependencies take to install
- ✅ Whether you fit within GitHub Actions limits

**Run these before making any decisions!**

### 2. "How do we handle dependencies like sentence-transformers?"

Great question! Here's the reality:

#### **Installation Time**

**First run** (cold cache):
- `torch`: ~800 MB, 30-60 seconds
- `sentence-transformers`: ~100 MB, 10-20 seconds
- `chromadb`/vector DB client: ~50 MB, 5-10 seconds
- Other packages: ~50 MB, 10-20 seconds
- **Total: 1-2 minutes**

**Subsequent runs** (with caching):
- GitHub Actions caches pip packages automatically
- **Cached time: 10-30 seconds**

#### **Is This a Problem?**

**No**, for several reasons:

1. **One-time overhead per day**: You run once daily, so 1-2 min is negligible compared to your 10-25 min runtime
2. **Automatic caching**: GitHub Actions provides `actions/setup-python@v4` with built-in pip caching
3. **Predictable**: Unlike VM maintenance, this overhead is consistent and reliable

#### **Caching Strategy** (built into GitHub Actions)

```yaml
- name: Setup Python
  uses: actions/setup-python@v4
  with:
    python-version: '3.10'
    cache: 'pip'  # ← Automatically caches based on requirements.txt
```

**First run timeline**:
```
Checkout code:           30s
Install dependencies:    120s  ← Only happens first time
Run pipeline:           900s (15 min)
Upload artifacts:        30s
---
Total:                  1,080s (~18 min)
```

**Cached run timeline**:
```
Checkout code:           30s
Restore cache:           20s   ← Much faster!
Run pipeline:           900s (15 min)
Upload artifacts:        30s
---
Total:                  980s (~16 min)
```

**Impact**: +1-2 minutes on first run, +30 seconds on cached runs. **Not an issue.**

### 3. "Are dependencies installed every time?"

**Technically yes, but from cache** (which is very fast).

#### How GitHub Actions Caching Works

```
Run 1 (Monday):
  → Download torch, sentence-transformers, etc. (2 min)
  → Save to cache
  → Run pipeline

Run 2 (Tuesday):
  → Check cache (finds Monday's packages) ✅
  → Restore from cache (30 seconds)
  → Run pipeline

Run 3 (Wednesday):
  → Check cache (finds Monday's packages) ✅
  → Restore from cache (30 seconds)
  → Run pipeline
```

Cache is **valid for 7 days** and **automatically refreshed** when you update requirements.

#### Model Downloads (sentence-transformers)

The `all-MiniLM-L6-v2` model (~80 MB) is downloaded on first use:

```python
model = SentenceTransformer('all-MiniLM-L6-v2')  # Downloads from HuggingFace
```

**Solution**: Add model caching to your workflow:

```yaml
- name: Cache HuggingFace Models
  uses: actions/cache@v3
  with:
    path: ~/.cache/huggingface
    key: huggingface-models-${{ hashFiles('**/requirements.txt') }}
```

**Result**: Model downloaded once, then cached. Adds ~5-10 seconds to restore from cache.

### 4. "What about the incremental strategy?"

This is **the critical issue** with GitHub Actions + local ChromaDB.

#### Current Setup (Works on VM)
```
PostgreSQL (Azure) ← Persistent across runs ✅
    ↓
ChromaDB (VM local storage) ← Persistent across runs ✅
    ↓
Your pipeline processes ONLY new articles ← Efficient! ✅
```

Daily run:
1. Fetch ~87 new articles from RSS
2. Embed and store in ChromaDB (~87 embeddings)
3. Query ChromaDB to analyze against ALL historical vectors
4. Takes 10-25 minutes

#### Problem with GitHub Actions + Local ChromaDB
```
PostgreSQL (Azure) ← Persistent ✅
    ↓
ChromaDB (GitHub Actions runner) ← WIPED after each run! ❌
    ↓
Must rebuild ALL vectors every day ← Slow! ❌
```

Daily run would become:
1. Fetch ~87 new articles
2. **Re-embed ALL 45,000+ historical articles** ← Would take hours!
3. Store in ephemeral ChromaDB
4. Analyze
5. Runner wiped, ChromaDB lost

**This is NOT viable.**

#### Solution: Cloud Vector Database

Replace ChromaDB with a hosted vector database that persists across runs:

```
PostgreSQL (Azure) ← Persistent ✅
    ↓
Pinecone/Qdrant (Cloud) ← Persistent ✅
    ↓
Your pipeline processes ONLY new articles ← Efficient! ✅
```

Same efficient incremental processing as your current setup!

## Recommended Architecture

### Option A: Pinecone Free Tier (Recommended)

**Best for**: < 100K vectors

```
Components:
- GitHub Actions (free tier)
- Azure PostgreSQL (existing)
- Pinecone free tier (100K vectors, $0)

Monthly Cost: $0 for pipeline + existing PostgreSQL cost
```

**Migration effort**:
- Update 2 files ([index_articles.py:118-119](../src/ingestion/index_articles.py#L118-L119), [analyze_articles.py:199-200](../src/analysis/analyze_articles.py#L199-L200))
- ~2-4 hours of work
- API is similar to ChromaDB

### Option B: pgvector (Most Economical)

**Best for**: Staying within existing infrastructure

```
Components:
- GitHub Actions (free tier)
- Azure PostgreSQL + pgvector (existing, $0 additional)

Monthly Cost: $0 for pipeline + existing PostgreSQL cost
```

**Migration effort**:
- Restructure vector storage to use PostgreSQL tables
- ~4-8 hours of work
- More code changes than Pinecone

**Pros**:
- No new service
- Everything in one database
- No vendor lock-in

**Cons**:
- Not optimized for large-scale vector search
- May need indexing optimization

### Option C: Qdrant Cloud

**Best for**: Growing corpus > 100K vectors

```
Components:
- GitHub Actions (free tier)
- Azure PostgreSQL (existing)
- Qdrant Cloud ($25/month for 2GB)

Monthly Cost: $25/month + existing PostgreSQL cost
```

**When to use**:
- Pinecone free tier is insufficient
- Need more control than Pinecone
- Want open-source compatibility

## Migration Checklist

### Phase 1: Measurement (Run Tests)
- [ ] Run `measure_resources.py` to check sizes
- [ ] Run `profile_pipeline.py --full` to measure runtime
- [ ] Run `test_dependency_install.ps1` to measure install time
- [ ] Review outputs and determine if GitHub Actions viable

### Phase 2: Choose Vector Database
Based on your test results:
- [ ] If < 1 GB ChromaDB → Pinecone free tier
- [ ] If 1-5 GB ChromaDB → Pinecone free or Qdrant paid
- [ ] If > 5 GB ChromaDB → Qdrant paid or pgvector
- [ ] Calculate total monthly cost vs current VM cost

### Phase 3: Local Testing
- [ ] Sign up for chosen vector database
- [ ] Create test collection
- [ ] Migrate `index_articles.py` locally
- [ ] Migrate `analyze_articles.py` locally
- [ ] Test with subset of data
- [ ] Verify incremental updates work

### Phase 4: GitHub Actions Setup
- [ ] Create `.github/workflows/daily-pipeline.yml`
- [ ] Add secrets (DATABASE_URL, vector DB API key)
- [ ] Add dependency caching
- [ ] Add model caching
- [ ] Test with workflow_dispatch (manual trigger)

### Phase 5: Production Migration
- [ ] Run one final test with full data
- [ ] Enable scheduled trigger (cron)
- [ ] Monitor first 3 runs closely
- [ ] Keep VM running for 1 week as backup
- [ ] Decommission VM after successful migration

## Expected Performance

Based on typical pipelines of this size:

| Metric | Current (VM) | GitHub Actions (Estimated) |
|--------|-------------|---------------------------|
| **Daily Runtime** | 10-25 min | 12-27 min (+2 min overhead) |
| **Memory Peak** | Varies | < 4 GB (within 7 GB limit) |
| **Storage Used** | Persistent | ~3-5 GB per run (ephemeral) |
| **Cost** | $10-15/month | $0-25/month |
| **Reliability** | VM dependent | GitHub SLA (99.9%) |
| **Maintenance** | Manual | Automatic |

## Answering "Is This Worth It?"

### ✅ **Migrate if:**
- You want to eliminate VM maintenance
- Pinecone free tier fits your data (< 100K vectors)
- You value reliability over cost savings
- You're comfortable with ~2-4 hours of migration work

### ⚠️ **Maybe migrate if:**
- Your ChromaDB is 5-10 GB (may need paid vector DB)
- You need custom infrastructure
- You're hitting VM resource limits

### ❌ **Don't migrate if:**
- Your ChromaDB > 10 GB and Qdrant costs > VM costs
- You need maximum control over environment
- You can't tolerate 1-2 min dependency overhead

## Testing Commands Summary

```bash
# 1. Check if your data fits GitHub Actions
python scripts/diagnostics/measure_resources.py

# 2. Profile actual runtime and memory usage
python scripts/diagnostics/profile_pipeline.py --full

# 3. Test dependency installation time
powershell scripts/diagnostics/test_dependency_install.ps1

# 4. Review all outputs and make decision
# See scripts/diagnostics/README.md for interpretation
```

## Next Steps

1. **Run the diagnostic scripts** (see above commands)
2. **Review the outputs** with [scripts/diagnostics/README.md](../scripts/diagnostics/README.md)
3. **Make a decision** based on:
   - Database size from `measure_resources.py`
   - Runtime from `profile_pipeline.py`
   - Cost comparison (VM vs vector DB)
4. **If proceeding**: Start with Phase 3 (local testing with chosen vector DB)

## Need Help?

After running diagnostics, you'll have concrete numbers to decide. Feel free to reach out with:
- Your diagnostic script outputs
- Questions about specific results
- Help choosing the right vector database
- Assistance with migration

The diagnostics will give you all the data you need to make an informed decision!
