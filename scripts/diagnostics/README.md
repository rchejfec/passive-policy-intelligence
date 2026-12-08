# Pipeline Diagnostics for GitHub Actions Migration

This directory contains diagnostic tools to evaluate whether your pipeline can run on GitHub Actions and help plan the migration strategy.

## Quick Start

Run all diagnostics to get a complete picture:

```bash
# 1. Check current database sizes and statistics
python scripts/diagnostics/measure_resources.py

# 2. Profile actual pipeline execution
python scripts/diagnostics/profile_pipeline.py --both

# 3. Test dependency installation time (Windows)
powershell scripts/diagnostics/test_dependency_install.ps1

# Or on Linux/Mac
bash scripts/diagnostics/test_dependency_install.sh
```

## What Each Script Does

### 1. `measure_resources.py` - Static Analysis

**Purpose**: Analyzes your current setup without running the pipeline

**Measures**:
- ChromaDB database size and vector counts
- PostgreSQL article counts and daily increment rates
- Model cache sizes (HuggingFace, PyTorch)
- Comparison against GitHub Actions limits

**Run time**: ~10-30 seconds

**Example Output**:
```
📦 ChromaDB Directory Size: 1.234 GB (8,432 files)
📚 Collections: 1
   - irpp_research: 45,678 vectors
📰 Total Articles: 12,345
📊 Average daily increment: ~87 articles/day
✅ Fits within GitHub Actions 14 GB limit
```

### 2. `profile_pipeline.py` - Dynamic Analysis

**Purpose**: Runs your actual pipeline while monitoring resource usage

**Measures**:
- CPU and memory usage per pipeline stage
- Execution time breakdown
- Throughput (articles/second)
- Peak memory usage
- GitHub Actions compatibility assessment

**Run time**: Same as your normal pipeline (10-25 min)

**Options**:
```bash
# Full pipeline profiling (recommended)
python scripts/diagnostics/profile_pipeline.py --full

# Just benchmark embedding generation (fast)
python scripts/diagnostics/profile_pipeline.py --benchmark

# Both (default)
python scripts/diagnostics/profile_pipeline.py --both
```

**Example Output**:
```
⏱️  Total Runtime: 847.3s (14.1 min)
💾 Peak Memory: 2,341 MB (2.28 GB)
📊 Total Items: 247 articles

Stage                          Duration        Memory          Items
----------------------------------------------------------------------
RSS Fetching                   23.1s (3%)      +45 MB          87
Article Indexing (Embeddings)  412.5s (49%)    +1,234 MB       87
Article Analysis               398.7s (47%)    +892 MB         87
...

✅ Pipeline is compatible with GitHub Actions!
```

### 3. `test_dependency_install.ps1/sh` - Installation Timing

**Purpose**: Simulates a fresh GitHub Actions install to measure dependency overhead

**Measures**:
- Installation time for each dependency group
- Total package sizes
- Identifies largest packages

**Run time**: 2-5 minutes (depending on network speed)

**Example Output**:
```
Core AI libs:       89.2s
Data processing:    34.1s
Ingestion libs:     12.3s
Database libs:      8.7s
--------------------------------------
TOTAL:              144.3s (2.4 min)

Total site-packages: 2.34 GB

💡 First run (no cache):  ~144s
💡 Cached runs:           ~10-30s
```

## Key Questions These Scripts Answer

### 1. **Will it fit in GitHub Actions?**
- **Storage**: 14 GB limit (code + dependencies + ChromaDB)
- **Memory**: 7 GB limit (peak usage during pipeline)
- **Time**: 6 hour limit (your 10-25 min is well within this)

**Answer**: Run `measure_resources.py` and check storage estimate

### 2. **How much overhead do dependencies add?**
- **sentence-transformers**: ~800 MB (includes PyTorch)
- **chromadb**: ~50 MB
- **Total**: ~2-3 GB for all dependencies

**Answer**: Run `test_dependency_install.ps1` for exact timing

### 3. **Is the pipeline fast enough?**
- GitHub Actions runners have 2 cores vs your VM's specs
- Embedding generation is CPU-intensive

**Answer**: Run `profile_pipeline.py --full` and compare to GitHub Actions specs

### 4. **How much is incremental vs full rebuild?**
- Currently, your pipeline processes NEW articles only (efficient!)
- ChromaDB persists vectors, so no daily rebuild needed
- Only concern: ChromaDB won't persist in GitHub Actions

**Answer**: Run `measure_resources.py` and check "Average daily increment"

## Interpreting Results

### ✅ **Good Signs** (GitHub Actions will work well):
- ChromaDB < 5 GB
- Daily increment < 500 articles
- Peak memory < 5 GB
- Runtime < 20 minutes

### ⚠️ **Warning Signs** (may need optimization):
- ChromaDB > 10 GB → Consider cloud vector DB
- Daily increment > 1000 articles → May need batching
- Peak memory > 6 GB → Risk of OOM
- Runtime > 30 minutes → Consider parallelization

### ❌ **Red Flags** (not suitable for GitHub Actions):
- ChromaDB > 14 GB → Must use cloud vector DB
- Peak memory > 7 GB → Need larger runner (expensive)
- Runtime > 1 hour → Too slow for daily runs

## Understanding the Incremental Strategy

### Current Pipeline (VM with ChromaDB):
```
Day 1: Fetch 87 articles → Embed → Store in ChromaDB → Analyze
Day 2: Fetch 92 articles → Embed → Store in ChromaDB → Analyze
  ↳ ChromaDB keeps all previous vectors (persistent storage)
```

### GitHub Actions Challenge:
```
Day 1: Fetch 87 articles → Embed → Store in ChromaDB ✅
  ↳ Runner wiped after job
Day 2: ChromaDB is EMPTY! Must rebuild all ~45,000 vectors ❌
  ↳ Would take hours instead of minutes
```

### Solution: Cloud Vector Database
```
Day 1: Fetch 87 articles → Embed → Store in Pinecone/Qdrant ✅
Day 2: Fetch 92 articles → Embed → Store in Pinecone/Qdrant ✅
  ↳ Pinecone persists vectors across runs
  ↳ Only new articles are processed (incremental)
```

## Recommendations Based on Results

### If ChromaDB < 1 GB:
1. **Pinecone Free Tier** (100K vectors) - Best option
2. **pgvector** (use existing PostgreSQL) - Most economical

### If ChromaDB 1-5 GB:
1. **Pinecone Free Tier** - Should still work
2. **Qdrant Cloud** ($25/month for 2GB) - If Pinecone limits hit

### If ChromaDB > 5 GB:
1. **Qdrant Cloud** (paid tier) - Scalable
2. **pgvector** - May struggle with performance
3. **Keep VM** - If cost of cloud vector DB exceeds VM cost

## Next Steps After Running Diagnostics

1. **Review all three script outputs**
2. **Calculate total daily processing requirements**:
   - Articles fetched per day
   - Embedding generation time
   - Analysis time

3. **Choose cloud vector database** based on corpus size:
   - Small (< 1 GB): Pinecone free or pgvector
   - Medium (1-5 GB): Pinecone free or Qdrant paid
   - Large (> 5 GB): Qdrant paid or pgvector

4. **Estimate costs**:
   - Current: $10-15/month (VM)
   - GitHub Actions: $0 (free tier)
   - Vector DB: $0-25/month
   - **Total**: $0-25/month vs $10-15/month

5. **Plan migration**:
   - Test Pinecone/Qdrant locally first
   - Migrate ChromaDB code (2-4 hours)
   - Create GitHub Actions workflow
   - Test with dry run
   - Switch over

## Troubleshooting

### "ModuleNotFoundError" when running scripts
```bash
# Make sure you're in the project root and venv is activated
cd /path/to/AI_DailyDigest
source .venv/bin/activate  # Linux/Mac
.venv\Scripts\activate     # Windows
```

### "Can't connect to database"
```bash
# Check your .env file has correct DATABASE_URL
# For diagnostics that don't need DB, this is optional
```

### Scripts run slowly
- `measure_resources.py` is fast (~30s)
- `profile_pipeline.py --full` will take 10-25 min (normal)
- `test_dependency_install` takes 2-5 min (network dependent)

### Out of memory during profiling
- Your pipeline may already be close to GitHub Actions limits
- Check peak memory in output
- Consider optimization or keeping VM

## Questions?

After running these scripts, you'll have concrete data to decide:
1. ✅ Can it run on GitHub Actions? (Yes/No + why)
2. 💰 What will it cost? (Vector DB pricing)
3. ⏱️ How long will migration take? (Based on code changes needed)
4. 🚀 What's the performance impact? (Runtime comparison)

Open an issue if you need help interpreting results!
