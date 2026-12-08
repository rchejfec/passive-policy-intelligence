#!/usr/bin/env python3
"""
Profile the pipeline to measure actual resource usage during execution.
Tracks: CPU, memory, execution time per stage.
"""

import os
import sys
import time
import psutil
from pathlib import Path
from datetime import datetime

# Add project root to path
SCRIPT_DIR = Path(__file__).parent
ROOT_DIR = SCRIPT_DIR.parent.parent
sys.path.insert(0, str(ROOT_DIR))

from src.management import db_utils

class ResourceMonitor:
    """Monitor CPU and memory usage during pipeline execution."""

    def __init__(self):
        self.process = psutil.Process()
        self.start_time = None
        self.stages = []

    def start_stage(self, stage_name: str):
        """Start monitoring a pipeline stage."""
        self.start_time = time.time()
        self.start_cpu = self.process.cpu_percent()
        self.start_mem = self.process.memory_info().rss / (1024**2)  # MB

        print(f"\n{'='*60}")
        print(f"▶️  Starting: {stage_name}")
        print(f"{'='*60}")
        print(f"⏰ Time: {datetime.now().strftime('%H:%M:%S')}")
        print(f"💾 Memory: {self.start_mem:.1f} MB")

    def end_stage(self, stage_name: str, items_processed: int = 0):
        """End monitoring and report stats."""
        duration = time.time() - self.start_time
        end_mem = self.process.memory_info().rss / (1024**2)
        mem_delta = end_mem - self.start_mem

        # Get peak memory (approximation via current reading)
        peak_mem = end_mem

        stats = {
            'name': stage_name,
            'duration': duration,
            'memory_start': self.start_mem,
            'memory_end': end_mem,
            'memory_delta': mem_delta,
            'peak_memory': peak_mem,
            'items_processed': items_processed
        }

        self.stages.append(stats)

        print(f"\n✅ Completed: {stage_name}")
        print(f"⏱️  Duration: {duration:.2f}s ({duration/60:.1f} min)")
        print(f"💾 Memory Used: {end_mem:.1f} MB (Δ {mem_delta:+.1f} MB)")

        if items_processed > 0:
            print(f"📊 Items Processed: {items_processed}")
            print(f"⚡ Throughput: {items_processed/duration:.1f} items/sec")

        return stats

    def print_summary(self):
        """Print summary of all stages."""
        print("\n" + "="*60)
        print("PIPELINE SUMMARY")
        print("="*60)

        total_duration = sum(s['duration'] for s in self.stages)
        peak_memory = max(s['peak_memory'] for s in self.stages)
        total_items = sum(s['items_processed'] for s in self.stages)

        print(f"\n⏱️  Total Runtime: {total_duration:.2f}s ({total_duration/60:.1f} min)")
        print(f"💾 Peak Memory: {peak_memory:.1f} MB ({peak_memory/1024:.2f} GB)")
        print(f"📊 Total Items: {total_items:,}")

        print("\n📋 Stage Breakdown:")
        print(f"{'Stage':<30} {'Duration':<15} {'Memory':<15} {'Items':<10}")
        print("-" * 70)

        for stage in self.stages:
            duration_str = f"{stage['duration']:.1f}s ({stage['duration']/total_duration*100:.0f}%)"
            memory_str = f"{stage['memory_delta']:+.1f} MB"
            items_str = f"{stage['items_processed']:,}" if stage['items_processed'] > 0 else "-"

            print(f"{stage['name']:<30} {duration_str:<15} {memory_str:<15} {items_str:<10}")

        print("\n" + "="*60)
        print("GITHUB ACTIONS COMPATIBILITY CHECK")
        print("="*60)

        # GitHub Actions limits
        gh_time_limit_min = 360  # 6 hours
        gh_ram_gb = 7

        time_ok = total_duration/60 < gh_time_limit_min
        mem_ok = peak_memory/1024 < gh_ram_gb

        print(f"⏱️  Runtime: {total_duration/60:.1f} min / {gh_time_limit_min} min limit")
        print(f"   {'✅ PASS' if time_ok else '❌ FAIL'}")

        print(f"💾 Memory: {peak_memory/1024:.2f} GB / {gh_ram_gb} GB limit")
        print(f"   {'✅ PASS' if mem_ok else '❌ FAIL'}")

        if time_ok and mem_ok:
            print(f"\n✅ Pipeline is compatible with GitHub Actions!")
            print(f"💡 Consider adding 30% buffer for variability")
        else:
            print(f"\n⚠️  Pipeline may struggle on GitHub Actions")
            print(f"💡 Consider optimization or larger runner")

def run_profiled_pipeline():
    """Run the full pipeline with resource monitoring."""
    monitor = ResourceMonitor()

    # Import pipeline modules
    from src.ingestion import rss_fetcher, index_articles
    from src.analysis import analyze_articles, enrich_articles
    from src.delivery import engine as delivery_engine

    conn = None
    try:
        print("🚀 Starting Profiled Pipeline Run")
        print(f"📅 Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"🖥️  System: {psutil.cpu_count()} cores, {psutil.virtual_memory().total/(1024**3):.1f} GB RAM")

        conn = db_utils.get_db_connection()
        print("✅ Database connection established")

        # Stage 1: RSS Fetching
        monitor.start_stage("RSS Fetching")
        articles_fetched = rss_fetcher.main(conn) or 0
        monitor.end_stage("RSS Fetching", articles_fetched)

        # Stage 2: Article Indexing (Embeddings)
        monitor.start_stage("Article Indexing (Embeddings)")
        articles_indexed = index_articles.main(conn) or 0
        monitor.end_stage("Article Indexing (Embeddings)", articles_indexed)

        # Stage 3: Article Analysis
        monitor.start_stage("Article Analysis")
        articles_analyzed = analyze_articles.main(conn) or 0
        monitor.end_stage("Article Analysis", articles_analyzed)

        # Stage 4: Article Enrichment
        monitor.start_stage("Article Enrichment")
        highlights = enrich_articles.main(conn) or 0
        monitor.end_stage("Article Enrichment", highlights)

        # Stage 5: Delivery
        monitor.start_stage("Delivery Engine")
        delivery_engine.main(conn)
        monitor.end_stage("Delivery Engine", 0)

        conn.commit()
        print("\n✅ Pipeline completed successfully")

    except Exception as e:
        print(f"\n❌ Pipeline failed: {e}")
        if conn:
            conn.rollback()
        raise

    finally:
        if conn:
            conn.close()

        monitor.print_summary()

def run_embedding_benchmark():
    """Benchmark just the embedding generation (most expensive part)."""
    print("\n" + "="*60)
    print("EMBEDDING GENERATION BENCHMARK")
    print("="*60)

    from sentence_transformers import SentenceTransformer

    monitor = ResourceMonitor()

    # Test samples
    test_texts = [
        "This is a short article summary.",
        "This is a medium length article that discusses policy implications of artificial intelligence in government services and how it might affect citizens." * 3,
        "This is a long article with detailed analysis. " * 20
    ]

    batch_sizes = [1, 10, 50, 100]

    monitor.start_stage("Model Loading")
    model = SentenceTransformer('all-MiniLM-L6-v2')
    monitor.end_stage("Model Loading", 0)

    print("\n📊 Embedding Speed Tests:")
    print(f"{'Batch Size':<15} {'Duration':<15} {'Throughput':<20}")
    print("-" * 50)

    for batch_size in batch_sizes:
        batch = test_texts * batch_size

        monitor.start_stage(f"Batch-{batch_size}")
        start = time.time()
        embeddings = model.encode(batch, show_progress_bar=False)
        duration = time.time() - start
        monitor.end_stage(f"Batch-{batch_size}", len(batch))

        throughput = len(batch) / duration
        print(f"{batch_size:<15} {duration:.3f}s{'':<8} {throughput:.1f} docs/sec")

    print("\n💡 Typical pipeline has ~50-200 new articles/day")
    print("💡 At 50 docs/sec, 200 articles = ~4 seconds embedding time")

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Profile pipeline resource usage")
    parser.add_argument("--full", action="store_true", help="Run full pipeline profiling")
    parser.add_argument("--benchmark", action="store_true", help="Run embedding benchmark only")
    parser.add_argument("--both", action="store_true", help="Run both tests")

    args = parser.parse_args()

    if args.both or (not args.full and not args.benchmark):
        # Default: run both
        run_embedding_benchmark()
        print("\n\n")
        run_profiled_pipeline()
    elif args.full:
        run_profiled_pipeline()
    elif args.benchmark:
        run_embedding_benchmark()
