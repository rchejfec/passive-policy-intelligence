#!/usr/bin/env python3
"""
Diagnostic script to measure resource requirements for GitHub Actions migration.
Measures: ChromaDB size, vector counts, model sizes, and typical runtime metrics.
"""

import os
import sys
import time
import psutil
import chromadb
from pathlib import Path

# Add project root to path
SCRIPT_DIR = Path(__file__).parent
ROOT_DIR = SCRIPT_DIR.parent.parent
sys.path.insert(0, str(ROOT_DIR))

from src.management.db_utils import get_db_connection

DATA_DIR = ROOT_DIR / 'data'
CHROMA_DB_PATH = DATA_DIR / 'chroma_db'
COLLECTION_NAME = 'irpp_research'

def get_directory_size(path: Path) -> tuple[float, int]:
    """Get total size and file count of a directory."""
    total_size = 0
    file_count = 0

    if not path.exists():
        return 0.0, 0

    for item in path.rglob('*'):
        if item.is_file():
            total_size += item.stat().st_size
            file_count += 1

    return total_size / (1024**3), file_count  # Convert to GB

def measure_chromadb():
    """Measure ChromaDB storage and vector counts."""
    print("=" * 60)
    print("CHROMADB ANALYSIS")
    print("=" * 60)

    # Check directory size
    db_size_gb, file_count = get_directory_size(CHROMA_DB_PATH)
    print(f"📦 ChromaDB Directory Size: {db_size_gb:.3f} GB ({file_count} files)")

    # Connect and get collection info
    try:
        client = chromadb.PersistentClient(path=str(CHROMA_DB_PATH))
        collections = client.list_collections()

        print(f"📚 Collections: {len(collections)}")

        for coll in collections:
            count = coll.count()
            print(f"   - {coll.name}: {count:,} vectors")

            if count > 0:
                # Sample to understand data structure
                sample = coll.get(limit=1, include=["embeddings", "metadatas"])
                if sample['embeddings']:
                    embedding_dim = len(sample['embeddings'][0])
                    embedding_size = len(str(sample['embeddings'][0])) / 1024  # Rough KB estimate
                    print(f"     • Embedding dimensions: {embedding_dim}")
                    print(f"     • Approx size per vector: {embedding_size:.2f} KB")
                    print(f"     • Estimated total: {(count * embedding_size / 1024):.2f} MB")
    except Exception as e:
        print(f"❌ Error accessing ChromaDB: {e}")

def measure_database_stats():
    """Measure PostgreSQL database statistics."""
    print("\n" + "=" * 60)
    print("DATABASE STATISTICS")
    print("=" * 60)

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Count articles
        cursor.execute("SELECT COUNT(*) FROM articles")
        total_articles = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM articles WHERE indexed_at IS NOT NULL")
        indexed_articles = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM articles WHERE analyzed_at IS NOT NULL")
        analyzed_articles = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM article_anchor_links")
        total_links = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM semantic_anchors WHERE is_active = true")
        active_anchors = cursor.fetchone()[0]

        print(f"📰 Total Articles: {total_articles:,}")
        print(f"📇 Indexed Articles: {indexed_articles:,} ({indexed_articles/total_articles*100:.1f}%)")
        print(f"🔍 Analyzed Articles: {analyzed_articles:,} ({analyzed_articles/total_articles*100:.1f}%)")
        print(f"🔗 Article-Anchor Links: {total_links:,}")
        print(f"⚓ Active Anchors: {active_anchors:,}")

        # Get recent activity to understand daily increment
        cursor.execute("""
            SELECT DATE(published_at) as date, COUNT(*) as count
            FROM articles
            WHERE published_at > CURRENT_DATE - INTERVAL '30 days'
            GROUP BY DATE(published_at)
            ORDER BY date DESC
            LIMIT 10
        """)

        print("\n📅 Recent Daily Article Counts (last 10 days):")
        recent_counts = []
        for row in cursor.fetchall():
            date, count = row
            print(f"   {date}: {count} articles")
            recent_counts.append(count)

        if recent_counts:
            avg_daily = sum(recent_counts) / len(recent_counts)
            print(f"\n📊 Average daily increment: ~{avg_daily:.0f} articles/day")
            print(f"📊 Monthly estimate: ~{avg_daily * 30:.0f} articles/month")

        conn.close()

    except Exception as e:
        print(f"❌ Error accessing database: {e}")

def measure_model_cache():
    """Measure sentence-transformers model cache size."""
    print("\n" + "=" * 60)
    print("MODEL CACHE ANALYSIS")
    print("=" * 60)

    # Check default sentence-transformers cache location
    cache_dir = Path.home() / '.cache' / 'huggingface' / 'hub'

    if cache_dir.exists():
        cache_size_gb, file_count = get_directory_size(cache_dir)
        print(f"🤗 HuggingFace Cache: {cache_size_gb:.3f} GB ({file_count} files)")
    else:
        print("🤗 HuggingFace Cache: Not found (models not downloaded)")

    # Check for torch cache
    torch_cache = Path.home() / '.cache' / 'torch'
    if torch_cache.exists():
        torch_size_gb, _ = get_directory_size(torch_cache)
        print(f"🔥 PyTorch Cache: {torch_size_gb:.3f} GB")

def estimate_github_actions_resources():
    """Estimate resource requirements for GitHub Actions."""
    print("\n" + "=" * 60)
    print("GITHUB ACTIONS FEASIBILITY")
    print("=" * 60)

    # GitHub Actions specs
    gh_cpu_cores = 2
    gh_ram_gb = 7
    gh_storage_gb = 14

    # Current system specs
    cpu_count = psutil.cpu_count()
    ram_gb = psutil.virtual_memory().total / (1024**3)

    print(f"Current System: {cpu_count} cores, {ram_gb:.1f} GB RAM")
    print(f"GitHub Actions: {gh_cpu_cores} cores, {gh_ram_gb} GB RAM, {gh_storage_gb} GB storage")

    # Check ChromaDB size against GitHub Actions storage
    db_size_gb, _ = get_directory_size(CHROMA_DB_PATH)

    print(f"\n💾 Storage Requirements:")
    print(f"   ChromaDB: {db_size_gb:.2f} GB")
    print(f"   Dependencies (est.): ~2-3 GB (PyTorch + transformers)")
    print(f"   Code + workspace: ~0.5 GB")
    print(f"   Total estimate: ~{db_size_gb + 3:.2f} GB")

    if db_size_gb + 3 < gh_storage_gb:
        print(f"   ✅ Fits within GitHub Actions {gh_storage_gb} GB limit")
    else:
        print(f"   ⚠️  May exceed GitHub Actions storage limit")
        print(f"   Recommendation: Use cloud vector DB (Pinecone/Qdrant)")

def test_dependency_install_time():
    """Simulate dependency installation time (for reference)."""
    print("\n" + "=" * 60)
    print("DEPENDENCY INSTALLATION ESTIMATE")
    print("=" * 60)

    print("📦 Key Dependencies:")
    print("   - torch (~800 MB) - 30-60s")
    print("   - sentence-transformers (~100 MB) - 10-20s")
    print("   - chromadb (~50 MB) - 5-10s")
    print("   - Other packages (~50 MB) - 10-20s")
    print("\n⏱️  Total estimated install time: 1-2 minutes")
    print("💡 GitHub Actions caches dependencies between runs")
    print("   First run: ~1-2 min, Subsequent runs: ~10-30s")

def main():
    """Run all diagnostic checks."""
    print("\n🔍 GitHub Actions Migration Diagnostics")
    print(f"📁 Project Root: {ROOT_DIR}\n")

    measure_chromadb()
    measure_database_stats()
    measure_model_cache()
    estimate_github_actions_resources()
    test_dependency_install_time()

    print("\n" + "=" * 60)
    print("RECOMMENDATIONS")
    print("=" * 60)

    db_size_gb, _ = get_directory_size(CHROMA_DB_PATH)

    if db_size_gb < 1:
        print("✅ Small ChromaDB - Consider pgvector (free) or Pinecone free tier")
    elif db_size_gb < 5:
        print("✅ Medium ChromaDB - Pinecone free tier should work")
    else:
        print("⚠️  Large ChromaDB - Consider Qdrant Cloud or pgvector")

    print("\n💡 Next Steps:")
    print("   1. Review vector counts and daily increment")
    print("   2. Choose cloud vector DB based on size")
    print("   3. Test embedding pipeline runtime with time measurements")
    print("   4. Implement incremental updates (only new articles)")

if __name__ == "__main__":
    main()
