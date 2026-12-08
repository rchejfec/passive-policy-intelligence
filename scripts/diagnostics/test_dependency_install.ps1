# Test dependency installation time (simulates GitHub Actions fresh install)
# Run this in PowerShell to measure install times

Write-Host "======================================" -ForegroundColor Cyan
Write-Host "Dependency Installation Test" -ForegroundColor Cyan
Write-Host "======================================" -ForegroundColor Cyan
Write-Host ""

# Create temp venv
$TempVenv = "$env:TEMP\ppi_test_venv_$(Get-Date -Format 'yyyyMMddHHmmss')"
Write-Host "📦 Creating test environment: $TempVenv" -ForegroundColor Yellow
python -m venv $TempVenv
& "$TempVenv\Scripts\Activate.ps1"

Write-Host "⏱️  Starting timer..." -ForegroundColor Yellow
$StartTime = Get-Date

# Install core dependencies
Write-Host ""
Write-Host "Installing core AI dependencies..." -ForegroundColor Cyan
$CoreStart = Get-Date
pip install --quiet torch sentence-transformers chromadb 2>&1 | Out-Null
$CoreEnd = Get-Date
$CoreDuration = ($CoreEnd - $CoreStart).TotalSeconds
Write-Host "✅ Core AI libs: $([math]::Round($CoreDuration, 1))s" -ForegroundColor Green

Write-Host ""
Write-Host "Installing data processing dependencies..." -ForegroundColor Cyan
$DataStart = Get-Date
pip install --quiet pandas numpy scipy 2>&1 | Out-Null
$DataEnd = Get-Date
$DataDuration = ($DataEnd - $DataStart).TotalSeconds
Write-Host "✅ Data processing: $([math]::Round($DataDuration, 1))s" -ForegroundColor Green

Write-Host ""
Write-Host "Installing ingestion dependencies..." -ForegroundColor Cyan
$IngStart = Get-Date
pip install --quiet beautifulsoup4 feedparser requests trafilatura PyMuPDF 2>&1 | Out-Null
$IngEnd = Get-Date
$IngDuration = ($IngEnd - $IngStart).TotalSeconds
Write-Host "✅ Ingestion libs: $([math]::Round($IngDuration, 1))s" -ForegroundColor Green

Write-Host ""
Write-Host "Installing database dependencies..." -ForegroundColor Cyan
$DbStart = Get-Date
pip install --quiet psycopg2-binary python-dotenv 2>&1 | Out-Null
$DbEnd = Get-Date
$DbDuration = ($DbEnd - $DbStart).TotalSeconds
Write-Host "✅ Database libs: $([math]::Round($DbDuration, 1))s" -ForegroundColor Green

$EndTime = Get-Date
$TotalDuration = ($EndTime - $StartTime).TotalSeconds

Write-Host ""
Write-Host "======================================" -ForegroundColor Cyan
Write-Host "INSTALLATION SUMMARY" -ForegroundColor Cyan
Write-Host "======================================" -ForegroundColor Cyan
Write-Host "Core AI libs:       $([math]::Round($CoreDuration, 1))s"
Write-Host "Data processing:    $([math]::Round($DataDuration, 1))s"
Write-Host "Ingestion libs:     $([math]::Round($IngDuration, 1))s"
Write-Host "Database libs:      $([math]::Round($DbDuration, 1))s"
Write-Host "--------------------------------------"
Write-Host "TOTAL:              $([math]::Round($TotalDuration, 1))s ($([math]::Round($TotalDuration/60, 1)) min)" -ForegroundColor Yellow
Write-Host ""

# Check sizes
Write-Host "======================================" -ForegroundColor Cyan
Write-Host "INSTALLATION SIZES" -ForegroundColor Cyan
Write-Host "======================================" -ForegroundColor Cyan
$SitePackages = Get-ChildItem -Path "$TempVenv\Lib\site-packages" -Directory
$TotalSize = ($SitePackages | Get-ChildItem -Recurse -File | Measure-Object -Property Length -Sum).Sum / 1GB
Write-Host "Total site-packages: $([math]::Round($TotalSize, 2)) GB"
Write-Host ""
Write-Host "Largest packages:"
$SitePackages | ForEach-Object {
    $size = (Get-ChildItem -Path $_.FullName -Recurse -File -ErrorAction SilentlyContinue | Measure-Object -Property Length -Sum).Sum / 1MB
    [PSCustomObject]@{
        Name = $_.Name
        SizeMB = [math]::Round($size, 1)
    }
} | Sort-Object -Property SizeMB -Descending | Select-Object -First 10 | Format-Table -AutoSize

Write-Host ""
Write-Host "======================================" -ForegroundColor Cyan
Write-Host "GITHUB ACTIONS IMPLICATIONS" -ForegroundColor Cyan
Write-Host "======================================" -ForegroundColor Cyan
Write-Host "First run (no cache):  ~$([math]::Round($TotalDuration, 0))s" -ForegroundColor Yellow
Write-Host "Cached runs:           ~10-30s (dependencies cached)" -ForegroundColor Green
Write-Host ""
Write-Host "GitHub Actions provides:"
Write-Host "  - actions/setup-python@v4 with pip caching"
Write-Host "  - actions/cache for custom caching"
Write-Host ""
Write-Host "💡 Recommendation: Cache pip dependencies between runs" -ForegroundColor Yellow
Write-Host "💡 Expected overhead per run: ~30s-2min on first run, <30s cached" -ForegroundColor Yellow

# Cleanup
deactivate
Remove-Item -Recurse -Force $TempVenv
Write-Host ""
Write-Host "✅ Test complete. Temp environment cleaned up." -ForegroundColor Green
