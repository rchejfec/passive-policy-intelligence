#!/bin/bash
# Test dependency installation time (simulates GitHub Actions fresh install)
# Run this in a clean environment to measure install times

set -e

echo "======================================"
echo "Dependency Installation Test"
echo "======================================"
echo ""

# Create temp venv
TEMP_VENV="/tmp/ppi_test_venv_$(date +%s)"
echo "📦 Creating test environment: $TEMP_VENV"
python3 -m venv "$TEMP_VENV"
source "$TEMP_VENV/bin/activate"

echo "⏱️  Starting timer..."
START_TIME=$(date +%s)

# Install core dependencies (what GitHub Actions would install)
echo ""
echo "Installing core AI dependencies..."
CORE_START=$(date +%s)
pip install --quiet torch sentence-transformers chromadb
CORE_END=$(date +%s)
CORE_DURATION=$((CORE_END - CORE_START))
echo "✅ Core AI libs: ${CORE_DURATION}s"

echo ""
echo "Installing data processing dependencies..."
DATA_START=$(date +%s)
pip install --quiet pandas numpy scipy
DATA_END=$(date +%s)
DATA_DURATION=$((DATA_END - DATA_START))
echo "✅ Data processing: ${DATA_DURATION}s"

echo ""
echo "Installing ingestion dependencies..."
ING_START=$(date +%s)
pip install --quiet beautifulsoup4 feedparser requests trafilatura PyMuPDF
ING_END=$(date +%s)
ING_DURATION=$((ING_END - ING_START))
echo "✅ Ingestion libs: ${ING_DURATION}s"

echo ""
echo "Installing database dependencies..."
DB_START=$(date +%s)
pip install --quiet psycopg2-binary python-dotenv
DB_END=$(date +%s)
DB_DURATION=$((DB_END - DB_START))
echo "✅ Database libs: ${DB_DURATION}s"

END_TIME=$(date +%s)
TOTAL_DURATION=$((END_TIME - START_TIME))

echo ""
echo "======================================"
echo "INSTALLATION SUMMARY"
echo "======================================"
echo "Core AI libs:       ${CORE_DURATION}s"
echo "Data processing:    ${DATA_DURATION}s"
echo "Ingestion libs:     ${ING_DURATION}s"
echo "Database libs:      ${DB_DURATION}s"
echo "--------------------------------------"
echo "TOTAL:              ${TOTAL_DURATION}s ($(echo "scale=1; $TOTAL_DURATION/60" | bc) min)"
echo ""

# Check sizes
echo "======================================"
echo "INSTALLATION SIZES"
echo "======================================"
SITE_PACKAGES="$TEMP_VENV/lib/python*/site-packages"
TOTAL_SIZE=$(du -sh $SITE_PACKAGES | cut -f1)
echo "Total site-packages: $TOTAL_SIZE"
echo ""
echo "Largest packages:"
du -sh $SITE_PACKAGES/* 2>/dev/null | sort -rh | head -10

echo ""
echo "======================================"
echo "GITHUB ACTIONS IMPLICATIONS"
echo "======================================"
echo "First run (no cache):  ~${TOTAL_DURATION}s"
echo "Cached runs:           ~10-30s (dependencies cached)"
echo ""
echo "GitHub Actions provides:"
echo "  - actions/setup-python@v4 with pip caching"
echo "  - actions/cache for custom caching"
echo ""
echo "💡 Recommendation: Cache pip dependencies between runs"
echo "💡 Expected overhead per run: ~30s-2min on first run, <30s cached"

# Cleanup
deactivate
rm -rf "$TEMP_VENV"
echo ""
echo "✅ Test complete. Temp environment cleaned up."
