# Run all diagnostic tests for GitHub Actions migration evaluation
# This script runs all three diagnostic tools and generates a summary report

param(
    [switch]$SkipPipeline,  # Skip the full pipeline profiling (saves time)
    [switch]$SkipInstall     # Skip dependency install test (saves time)
)

$ErrorActionPreference = "Continue"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RootDir = Split-Path -Parent (Split-Path -Parent $ScriptDir)
$ReportFile = Join-Path $ScriptDir "diagnostic_report_$(Get-Date -Format 'yyyyMMdd_HHmmss').txt"

Write-Host "======================================" -ForegroundColor Cyan
Write-Host "GitHub Actions Migration Diagnostics" -ForegroundColor Cyan
Write-Host "======================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "📊 Running comprehensive diagnostics..." -ForegroundColor Yellow
Write-Host "📝 Report will be saved to: $ReportFile" -ForegroundColor Yellow
Write-Host ""

# Start report
@"
========================================
GitHub Actions Migration Diagnostic Report
Generated: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')
========================================

"@ | Out-File -FilePath $ReportFile

# Test 1: Measure Resources
Write-Host "Test 1/3: Measuring database sizes and statistics..." -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Gray
"Test 1: Resource Measurement" | Out-File -FilePath $ReportFile -Append
"========================================`n" | Out-File -FilePath $ReportFile -Append

try {
    $output = python "$ScriptDir\measure_resources.py" 2>&1
    Write-Host $output
    $output | Out-File -FilePath $ReportFile -Append
    Write-Host "`n✅ Resource measurement complete" -ForegroundColor Green
} catch {
    Write-Host "❌ Resource measurement failed: $_" -ForegroundColor Red
    "ERROR: $_" | Out-File -FilePath $ReportFile -Append
}

Write-Host "`n"

# Test 2: Profile Pipeline (optional, takes 10-25 min)
if (-not $SkipPipeline) {
    Write-Host "Test 2/3: Profiling pipeline execution..." -ForegroundColor Cyan
    Write-Host "⚠️  This will run your full pipeline and take 10-25 minutes" -ForegroundColor Yellow
    Write-Host "   Press Ctrl+C to skip, or wait to continue..." -ForegroundColor Yellow
    Start-Sleep -Seconds 5
    Write-Host "========================================" -ForegroundColor Gray
    "`n`nTest 2: Pipeline Profiling" | Out-File -FilePath $ReportFile -Append
    "========================================`n" | Out-File -FilePath $ReportFile -Append

    try {
        $output = python "$ScriptDir\profile_pipeline.py" --full 2>&1
        Write-Host $output
        $output | Out-File -FilePath $ReportFile -Append
        Write-Host "`n✅ Pipeline profiling complete" -ForegroundColor Green
    } catch {
        Write-Host "❌ Pipeline profiling failed: $_" -ForegroundColor Red
        "ERROR: $_" | Out-File -FilePath $ReportFile -Append
    }
} else {
    Write-Host "Test 2/3: Skipping pipeline profiling (--SkipPipeline)" -ForegroundColor Yellow
    "`n`nTest 2: Pipeline Profiling - SKIPPED" | Out-File -FilePath $ReportFile -Append
}

Write-Host "`n"

# Test 3: Dependency Install Test (optional, takes 2-5 min)
if (-not $SkipInstall) {
    Write-Host "Test 3/3: Testing dependency installation time..." -ForegroundColor Cyan
    Write-Host "⚠️  This will create a temporary venv and take 2-5 minutes" -ForegroundColor Yellow
    Write-Host "========================================" -ForegroundColor Gray
    "`n`nTest 3: Dependency Installation" | Out-File -FilePath $ReportFile -Append
    "========================================`n" | Out-File -FilePath $ReportFile -Append

    try {
        $output = & "$ScriptDir\test_dependency_install.ps1" 2>&1
        Write-Host $output
        $output | Out-File -FilePath $ReportFile -Append
        Write-Host "`n✅ Dependency test complete" -ForegroundColor Green
    } catch {
        Write-Host "❌ Dependency test failed: $_" -ForegroundColor Red
        "ERROR: $_" | Out-File -FilePath $ReportFile -Append
    }
} else {
    Write-Host "Test 3/3: Skipping dependency install test (--SkipInstall)" -ForegroundColor Yellow
    "`n`nTest 3: Dependency Installation - SKIPPED" | Out-File -FilePath $ReportFile -Append
}

# Generate summary
Write-Host "`n`n======================================" -ForegroundColor Cyan
Write-Host "DIAGNOSTIC SUMMARY" -ForegroundColor Cyan
Write-Host "======================================" -ForegroundColor Cyan

@"

========================================
SUMMARY & RECOMMENDATIONS
========================================

"@ | Out-File -FilePath $ReportFile -Append

Write-Host "`n📊 Report saved to:" -ForegroundColor Green
Write-Host "   $ReportFile" -ForegroundColor White

Write-Host "`n📖 Next Steps:" -ForegroundColor Yellow
Write-Host "   1. Review the report file for detailed results" -ForegroundColor White
Write-Host "   2. Check docs/GITHUB_ACTIONS_MIGRATION_GUIDE.md for interpretation" -ForegroundColor White
Write-Host "   3. Use scripts/diagnostics/README.md to understand each metric" -ForegroundColor White

Write-Host "`n🔍 Quick Check:" -ForegroundColor Yellow
Write-Host "   - Look for 'ChromaDB Directory Size' in the report" -ForegroundColor White
Write-Host "   - If < 5 GB: ✅ Good for Pinecone free tier" -ForegroundColor Green
Write-Host "   - If 5-10 GB: ⚠️  May need paid vector DB" -ForegroundColor Yellow
Write-Host "   - If > 10 GB: ❌ Carefully evaluate costs" -ForegroundColor Red

Write-Host "`n   - Look for 'Peak Memory' in the report" -ForegroundColor White
Write-Host "   - If < 4 GB: ✅ Well within GitHub Actions limit" -ForegroundColor Green
Write-Host "   - If 4-6 GB: ⚠️  Close to limit, monitor carefully" -ForegroundColor Yellow
Write-Host "   - If > 6 GB: ❌ May hit GitHub Actions memory limit" -ForegroundColor Red

Write-Host "`n   - Look for 'Total Runtime' in the report" -ForegroundColor White
Write-Host "   - If < 20 min: ✅ Excellent for GitHub Actions" -ForegroundColor Green
Write-Host "   - If 20-40 min: ⚠️  Acceptable, but slower" -ForegroundColor Yellow
Write-Host "   - If > 40 min: ❌ Consider optimization" -ForegroundColor Red

Write-Host "`n✅ Diagnostics complete!" -ForegroundColor Green
Write-Host ""

# Open report in default text editor (optional)
$openReport = Read-Host "Open the report file now? (y/n)"
if ($openReport -eq "y") {
    Start-Process $ReportFile
}
